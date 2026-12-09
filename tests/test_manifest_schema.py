"""Validate the plugin manifest contract (L0 `manifest.schema.json`).

Run from the repo root:

    uv run --no-project --with pytest --with jsonschema --with pyyaml pytest -q

The kernel's *semantic* checks (SemVer arbitration, DAG cycle detection,
priority arbitration) are L1 work and are intentionally not tested here; this
file only pins the schema shape and the invariants the kernel can rely on.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schemas" / "manifest.schema.json"
EXAMPLES = sorted((ROOT / "examples").glob("manifest.*.example.yaml"))

# Mirrors the SPI list in schemas/manifest.schema.json -> provides.items.interface.
DOCUMENTED_SPIS = ["IManipulatorDriver", "IEndEffectorDriver", "IKinematicModel"]


@pytest.fixture(scope="module")
def schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def validator(schema) -> Draft202012Validator:
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def base_manifest() -> dict:
    return {
        "plugin_id": "hal.mock_simulator",
        "domain": "execution",
        "runtime": "python_inproc",
        "contract_version": "0.1.0",
        "entry": "adapters.mock_simulator.driver:MockManipulatorDriver",
        "provides": [
            {"interface": "IManipulatorDriver", "capability": "micro_positioning_6dof", "priority": 10}
        ],
    }


def errors(validator, doc: dict) -> list[str]:
    return [e.message for e in validator.iter_errors(doc)]


def test_schema_is_valid_draft_2020_12(schema):
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    Draft202012Validator.check_schema(schema)


def test_schema_is_self_contained(schema):
    """Conventions §6: a contract must validate in isolation, so no external $ref."""
    raw = json.dumps(schema)
    refs = re.findall(r'"\$ref":\s*"([^"]+)"', raw)
    assert refs, "expected at least one internal $ref"
    assert all(r.startswith("#/") for r in refs), f"external $ref found: {refs}"


def test_schema_id_matches_version_file(schema):
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert schema["$id"] == f"urn:mrex:contracts:manifest:{version}"


def test_every_example_validates(validator):
    assert EXAMPLES, "no manifest examples found"
    for path in EXAMPLES:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        problems = errors(validator, doc)
        assert not problems, f"{path.name}: {problems}"


def test_examples_cover_every_runtime_and_domain():
    docs = [yaml.safe_load(p.read_text(encoding="utf-8")) for p in EXAMPLES]
    assert {d["runtime"] for d in docs} == {"python_inproc", "python_adapter", "matlab_headless"}
    assert {d["domain"] for d in docs} == {"synthesis", "execution"}


def test_spi_enum_matches_documented_spi_list(schema):
    enum = schema["properties"]["provides"]["items"]["properties"]["interface"]["enum"]
    assert enum == DOCUMENTED_SPIS


@pytest.mark.parametrize(
    "path, value",
    [
        # plugin_id: needs at least two dotted segments
        (("plugin_id",), "microsupport"),
        (("plugin_id",), "Hal.Microsupport"),
        # closed enums
        (("domain",), "planning"),
        (("runtime",), "cpp_native"),
        # SemVer
        (("contract_version",), "1.0"),
        (("contract_version",), "v0.1.0"),
        # unknown top-level field must fail instead of being silently ignored
        (("surprise",), True),
    ],
)
def test_rejects_invalid_scalar_fields(validator, path, value):
    doc = base_manifest()
    cursor = doc
    for key in path[:-1]:
        cursor = cursor[key]
    cursor[path[-1]] = value
    assert errors(validator, doc), f"accepted invalid {'.'.join(path)}={value!r}"


def test_rejects_missing_required_field(validator):
    for field in ("plugin_id", "domain", "runtime", "contract_version", "entry", "provides"):
        doc = base_manifest()
        del doc[field]
        assert errors(validator, doc), f"accepted manifest without {field}"


def test_rejects_empty_provides(validator):
    doc = base_manifest()
    doc["provides"] = []
    assert errors(validator, doc)


@pytest.mark.parametrize("interface", ["IManipulator", "IPlugin", "imanipulatordriver"])
def test_rejects_unknown_interface(validator, interface):
    """IPlugin is implemented by every plugin, never provided, so it is not routable."""
    doc = base_manifest()
    doc["provides"][0]["interface"] = interface
    assert errors(validator, doc)


@pytest.mark.parametrize("priority", [0, -1, 1001, 10.5, "10"])
def test_rejects_out_of_range_priority(validator, priority):
    doc = base_manifest()
    doc["provides"][0]["priority"] = priority
    assert errors(validator, doc)


def test_priority_is_optional(validator):
    doc = base_manifest()
    del doc["provides"][0]["priority"]
    assert not errors(validator, doc)


@pytest.mark.parametrize(
    "requires, ok",
    [
        ([], True),
        (["IKinematicModel"], True),          # capability dependency
        (["synthesis.kinematic_engine"], True),  # instance dependency
        (["kinematic_engine"], False),        # neither form
        (["ikinematicmodel"], False),         # I-prefix is part of the convention
        (["IManipulatorDriver", "IManipulatorDriver"], False),  # uniqueItems
    ],
)
def test_requires_forms(validator, requires, ok):
    doc = base_manifest()
    doc["requires"] = requires
    assert bool(errors(validator, doc)) is not ok


@pytest.mark.parametrize(
    "entry",
    ["adapters.mock_simulator.driver", "adapters/mock_simulator.py:Mock", "Mock", ""],
)
def test_python_runtime_requires_module_symbol_entry(validator, entry):
    doc = base_manifest()
    doc["entry"] = entry
    assert errors(validator, doc)


def test_python_adapter_without_python_venv_uses_kernel_interpreter(validator):
    """Omitting python_venv is a documented convention, not an error."""
    doc = base_manifest()
    doc["runtime"] = "python_adapter"
    assert not errors(validator, doc)


def test_python_adapter_with_python_venv_is_isolated(validator):
    doc = base_manifest()
    doc["runtime"] = "python_adapter"
    doc["python_venv"] = "modules/mock_simulator/.venv/bin/python"
    assert not errors(validator, doc)


def test_architecture_doc_example_validates(validator):
    """The typical manifest example from the architecture doc (6.1 §4.6.3)."""
    doc = {
        "plugin_id": "hal.microsupport",
        "domain": "execution",
        "runtime": "python_adapter",
        "contract_version": "1.2.0",
        "entry": "adapters.microsupport_controller.driver:MicrosupportTcpDriver",
        "provides": [
            {
                "interface": "IManipulatorDriver",
                "capability": "micro_positioning_6dof",
                "priority": 100,
            }
        ],
        "config_schema": "configs/schemas/microsupport.schema.json",
    }
    assert not errors(validator, doc)


def test_matlab_entry_may_be_a_file_path(validator):
    doc = base_manifest()
    doc["runtime"] = "matlab_headless"
    doc["entry"] = "scripts/matlab/run_modularization_case.m"
    doc["provides"][0]["interface"] = "IKinematicModel"
    assert not errors(validator, doc)


@pytest.mark.parametrize("config_schema", ["configs/schemas/x.yaml", "/abs/x.json", "x.json y"])
def test_config_schema_must_be_a_relative_json_path(validator, config_schema):
    doc = base_manifest()
    doc["config_schema"] = config_schema
    assert errors(validator, doc)


def test_valid_manifest_is_not_mutated_by_validation(validator):
    doc = base_manifest()
    before = copy.deepcopy(doc)
    assert not errors(validator, doc)
    assert doc == before
