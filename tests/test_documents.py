"""Text contracts: AssemblySpec and EvalReport.

Only the fields the microkernel spec names are pinned. The module/port vocabulary
is provisional (the IV-chapter DSL is not specified yet), so those shapes accept
extra fields - tightening them later is MINOR, renaming a top-level field is MAJOR.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from mrex_contracts import DocumentError, validate_assembly_spec, validate_eval_report

ROOT = Path(__file__).resolve().parent.parent
ASSEMBLY_EXAMPLE = ROOT / "examples" / "assembly_spec.example.yaml"
REPORT_EXAMPLE = ROOT / "examples" / "eval_report.example.yaml"
INVALID_REPORT_EXAMPLE = ROOT / "examples" / "eval_report.invalid.example.yaml"


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def spec() -> dict:
    return copy.deepcopy(load(ASSEMBLY_EXAMPLE))


def report() -> dict:
    return copy.deepcopy(load(REPORT_EXAMPLE))


def assembly_problems(document) -> list:
    with pytest.raises(DocumentError) as caught:
        validate_assembly_spec(document)
    return list(caught.value.problems)


def assembly_is_valid(document) -> bool:
    try:
        validate_assembly_spec(document)
    except DocumentError:
        return False
    return True


def report_problems(document) -> list:
    with pytest.raises(DocumentError) as caught:
        validate_eval_report(document)
    return list(caught.value.problems)


# ------------------------------------------------------------------ schemas


@pytest.mark.parametrize("name", ["assembly_spec.schema.json", "eval_report.schema.json"])
def test_schema_is_valid_and_self_contained(name):
    schema = json.loads((ROOT / "schemas" / name).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    refs = [
        part
        for part in json.dumps(schema).split('"$ref": "')[1:]
        for part in [part.split('"')[0]]
    ]
    assert all(r.startswith("#/") for r in refs), f"{name}: external $ref found"


@pytest.mark.parametrize("name", ["assembly_spec", "eval_report"])
def test_schema_id_tracks_version_file(name):
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    schema = json.loads((ROOT / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8"))
    assert schema["$id"] == f"urn:mrex:contracts:{name}:{version}"


# ------------------------------------------------------------ AssemblySpec


def test_assembly_example_validates():
    assert validate_assembly_spec(ASSEMBLY_EXAMPLE)["assembly_id"]


def test_assembly_accepts_mapping_text_and_path():
    assert validate_assembly_spec(spec())["spec_version"] == "0.1.0"
    assert validate_assembly_spec(yaml.safe_dump(spec()))["dof_type"] == "3T2R"


def test_assembly_requires_a_module():
    document = spec()
    document["modules"] = []
    assert assembly_problems(document)


@pytest.mark.parametrize("field", ["spec_version", "assembly_id", "dof_type", "modules", "connections"])
def test_assembly_required_fields(field):
    document = spec()
    del document[field]
    assert assembly_problems(document), f"accepted AssemblySpec without {field}"


def test_assembly_rejects_unknown_top_level_field():
    document = spec()
    document["mystery"] = 1
    assert assembly_problems(document)


@pytest.mark.parametrize("value, ok", [(0, True), (65535, True), (None, True), (65536, False), (-1, False), (1.5, False)])
def test_aruco_id_fits_the_pose6d_body_id(value, ok):
    """The id travels in Pose6D.body_id (uint16); an out-of-range value would truncate."""
    document = spec()
    document["aruco_id"] = value
    assert assembly_is_valid(document) is ok


def test_aruco_id_is_optional():
    document = spec()
    del document["aruco_id"]
    assert validate_assembly_spec(document)


def test_provisional_module_fields_are_tolerated():
    """The DSL not being final is a reason to accept extra fields, not to reject."""
    document = spec()
    document["modules"][0]["future_field"] = "anything"
    assert validate_assembly_spec(document)


def test_module_requires_instance_id_and_model():
    document = spec()
    del document["modules"][0]["instance_id"]
    assert assembly_problems(document)


@pytest.mark.parametrize("bad", ["basex", "base.+z.extra", "/+x"])
def test_port_address_must_be_instance_dot_port(bad):
    document = spec()
    document["connections"][0]["from"] = bad
    assert assembly_problems(document)


def test_transform_must_be_16_numbers():
    document = spec()
    document["base_frame"] = [1, 0, 0, 0]
    assert assembly_problems(document)


# --------------------------------------------------------------- EvalReport


def test_report_example_validates():
    assert validate_eval_report(REPORT_EXAMPLE)["phi_score"] == 0.813


def test_disqualified_report_is_valid_content():
    """is_valid: false is a normal outcome, not a schema error."""
    parsed = validate_eval_report(INVALID_REPORT_EXAMPLE)
    assert parsed["is_valid"] is False
    assert parsed["failure_reason"]


@pytest.mark.parametrize(
    "field", ["assembly_id", "is_valid", "metrics", "phi_score", "weights_snapshot"]
)
def test_report_required_fields(field):
    document = report()
    del document[field]
    assert report_problems(document), f"accepted EvalReport without {field}"


def test_report_metrics_are_open_ended_numbers():
    document = report()
    document["metrics"]["brand_new_metric"] = 1.5
    assert validate_eval_report(document)

    document["metrics"]["not_a_number"] = "high"
    assert report_problems(document)


def test_report_rejects_unknown_top_level_field():
    document = report()
    document["notes"] = "extra"
    assert report_problems(document)


def test_report_failure_reason_may_be_null_or_absent():
    document = report()
    document["failure_reason"] = None
    assert validate_eval_report(document)
    del document["failure_reason"]
    assert validate_eval_report(document)


def test_document_error_names_the_contract():
    with pytest.raises(DocumentError) as caught:
        validate_eval_report({"assembly_id": "x"})
    assert "EvalReport" in str(caught.value)
    assert caught.value.document_kind == "EvalReport"
