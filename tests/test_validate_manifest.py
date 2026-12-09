"""T-A2 acceptance: the validator must pass good manifests and reject bad ones
with structured, located errors.

Mirrors 6.0's self-test wording: a valid manifest, one missing a required field,
and one with an illegal priority.
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest
import yaml

from mrex_contracts import (
    ManifestError,
    ManifestValidatorUnavailable,
    is_valid_manifest,
    schema_path,
    validate_manifest,
)
from mrex_contracts import manifest as manifest_module

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = sorted((ROOT / "examples").glob("manifest.*.example.yaml"))


def base_manifest() -> dict:
    return {
        "plugin_id": "hal.mock_simulator",
        "domain": "execution",
        "runtime": "python_inproc",
        "contract_version": "0.1.0",
        "entry": "adapters.mock_simulator.driver:MockManipulatorDriver",
        "provides": [{"interface": "IManipulatorDriver", "priority": 10}],
    }


def problems(document) -> list:
    with pytest.raises(ManifestError) as caught:
        validate_manifest(document)
    return list(caught.value.problems)


# ------------------------------------------------------------------ accepts


@pytest.mark.parametrize("path", EXAMPLES, ids=[p.name for p in EXAMPLES])
def test_every_example_validates(path):
    assert validate_manifest(path)["plugin_id"]


def test_returns_the_document_as_a_plain_dict():
    result = validate_manifest(base_manifest())
    assert isinstance(result, dict)
    assert result["plugin_id"] == "hal.mock_simulator"


@pytest.mark.parametrize(
    "document",
    [
        base_manifest(),
        yaml.safe_dump(base_manifest()),
        json.dumps(base_manifest()),
    ],
    ids=["mapping", "yaml-text", "json-text"],
)
def test_accepts_mapping_and_text(document):
    assert validate_manifest(document)["domain"] == "execution"


def test_does_not_mutate_the_input():
    document = base_manifest()
    before = json.loads(json.dumps(document))
    validate_manifest(document)
    assert document == before


def test_a_string_is_content_not_a_filename():
    """Documented rule: pass a Path for a file, so a bare name cannot be a path."""
    found = problems("manifest.yaml")
    assert found[0].kind == "parse", "a filename string must be parsed as YAML, not opened"


# ------------------------------------------------------------------ rejects


def test_missing_required_field_is_located():
    document = base_manifest()
    del document["runtime"]
    found = problems(document)
    assert any("'runtime' is a required property" in p.message for p in found)
    assert all(p.kind == "schema" for p in found)


def test_illegal_priority_is_located_at_the_field():
    document = base_manifest()
    document["provides"][0]["priority"] = 0
    found = problems(document)
    assert [p.location for p in found] == ["provides[0].priority"]


def test_illegal_enum_is_located():
    document = base_manifest()
    document["domain"] = "planning"
    found = problems(document)
    assert [p.location for p in found] == ["domain"]


def test_unknown_field_is_rejected():
    document = base_manifest()
    document["surprise"] = True
    found = problems(document)
    assert any("surprise" in p.message for p in found)


def test_reports_every_problem_not_just_the_first():
    document = {"plugin_id": "x"}
    found = problems(document)
    assert len(found) >= 4


def test_self_dependency_is_a_semantic_problem():
    document = base_manifest()
    document["requires"] = ["IKinematicModel", document["plugin_id"]]
    found = problems(document)
    assert len(found) == 1
    assert found[0].kind == "semantic"
    assert found[0].location == "requires"


def test_malformed_yaml_is_a_parse_problem():
    found = problems("plugin_id: [unclosed\n")
    assert found[0].kind == "parse"
    assert "cannot parse YAML" in found[0].message


def test_non_mapping_document_is_a_parse_problem():
    found = problems("- just\n- a list\n")
    assert found[0].kind == "parse"


def test_unsupported_input_type_is_a_type_error():
    with pytest.raises(TypeError, match="mapping, document text, or pathlib.Path"):
        validate_manifest(42)  # type: ignore[arg-type]


def test_error_carries_the_source_when_a_file_is_used(tmp_path):
    path = tmp_path / "manifest.yaml"
    path.write_text("plugin_id: nope\n", encoding="utf-8")
    with pytest.raises(ManifestError) as caught:
        validate_manifest(path)
    assert caught.value.source == str(path)
    assert str(path) in str(caught.value)


# ------------------------------------------------------------- conveniences


def test_is_valid_manifest_returns_false_instead_of_raising():
    assert is_valid_manifest(base_manifest())
    assert not is_valid_manifest({"plugin_id": "x"})


def test_schema_path_points_at_the_contract_asset():
    path = schema_path()
    assert path.is_file()
    assert path.name == "manifest.schema.json"


def test_missing_jsonschema_becomes_an_actionable_error(monkeypatch):
    """A bare ModuleNotFoundError must not leak: say which extra to install."""
    manifest_module._validator.cache_clear()
    monkeypatch.setitem(sys.modules, "jsonschema", None)  # any import now fails

    with pytest.raises(ManifestValidatorUnavailable) as caught:
        validate_manifest(base_manifest())

    message = str(caught.value)
    assert "mrex-contracts[validate]" in message
    assert "jsonschema" in message


def test_importing_the_package_does_not_need_the_extra(monkeypatch):
    """The optional deps are imported lazily, so L0 stays zero-dependency."""
    monkeypatch.setitem(sys.modules, "jsonschema", None)
    monkeypatch.setitem(sys.modules, "yaml", None)

    reloaded = importlib.reload(manifest_module)
    assert reloaded.schema_path().is_file()  # path helper touches no YAML/JSON lib
    importlib.reload(manifest_module)
