"""Bind binary DTO schemas to their Python and MATLAB language mappings.

The schemas own logical fields and primitive types. The existing frame tests own
binary offsets and golden bytes; this module deliberately does not duplicate them.
"""
from __future__ import annotations

import dataclasses
import json
import re
from enum import Enum
from itertools import zip_longest
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from mrex_contracts.frames import (
    FRAMES,
    DeviceId,
    ManipulatorState,
    ManipulatorStateFlags,
    MotionMode,
    Pose6D,
    Pose6DFlags,
    TargetBatch,
    TargetClass,
    TargetState,
    TargetStateFlags,
    ToolState,
    ToolStateFlags,
    TrajectoryPoint,
)

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = ROOT / "schemas"
MATLAB_DIR = ROOT / "matlab" / "+mrex" / "+contracts"
FRAME_STEMS = {
    Pose6D: "pose6d",
    ToolState: "tool_state",
    ManipulatorState: "manipulator_state",
    TrajectoryPoint: "trajectory_point",
    TargetState: "target_state",
    TargetBatch: "target_batch",
}
SCHEMAS = {
    stem: json.loads((SCHEMA_DIR / f"{stem}.schema.json").read_text(encoding="utf-8"))
    for stem in FRAME_STEMS.values()
}
REGISTRY = Registry().with_resources(
    (schema["$id"], Resource.from_contents(schema)) for schema in SCHEMAS.values()
)
ENUM_FIELDS = [
    (Pose6D, "flags", Pose6DFlags),
    (ToolState, "flags", ToolStateFlags),
    (ManipulatorState, "device_id", DeviceId),
    (ManipulatorState, "state_flags", ManipulatorStateFlags),
    (TrajectoryPoint, "mode", MotionMode),
    (TargetState, "class_id", TargetClass),
    (TargetState, "flags", TargetStateFlags),
]
MATLAB_TYPES = {
    "uint64": "uint64",
    "uint32": "uint32",
    "uint16": "uint16",
    "uint8": "uint8",
    "float64": "double",
    "float32": "single",
    "bool": "logical",
}


def json_value(value):
    if isinstance(value, dict):
        return {key: json_value(item) for key, item in value.items()}
    if isinstance(value, bytes):
        return list(value)
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    return value


def document(frame) -> dict:
    result = json_value(dataclasses.asdict(frame))
    if isinstance(frame, TargetBatch):
        result["valid_count"] = frame.valid_count
    return result


def validator(cls) -> Draft202012Validator:
    return Draft202012Validator(SCHEMAS[FRAME_STEMS[cls]], registry=REGISTRY)


def struct_field_types(format_string: str) -> list[list[str]]:
    primitive = {
        "Q": "uint64", "d": "float64", "f": "float32", "I": "uint32",
        "H": "uint16", "B": "uint8", "s": "uint8",
    }
    return [
        [primitive[kind]] * int(count or 1)
        for count, kind in re.findall(r"(\d*)([QdfIHBs])", format_string.removeprefix("<"))
    ]


def schema_field_types(spec: dict) -> list[str]:
    if spec["type"] == "array":
        return [spec["items"]["x-mrex-type"]] * spec["maxItems"]
    return [spec["x-mrex-type"]]


@pytest.mark.parametrize("cls", FRAMES, ids=lambda cls: cls.__name__)
def test_schema_matches_python_fields_and_version(cls):
    schema = SCHEMAS[FRAME_STEMS[cls]]
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    fields = {field.name for field in dataclasses.fields(cls)}
    logical_fields = fields | ({"valid_count"} if cls is TargetBatch else set())

    assert schema["$id"] == f"urn:mrex:contracts:{FRAME_STEMS[cls]}:{version}"
    assert schema["title"] == cls.__name__
    assert set(schema["properties"]) == logical_fields
    optional = {name for name in logical_fields if name.startswith("reserved")}
    assert set(schema["required"]) == logical_fields - optional


@pytest.mark.parametrize("cls", FRAMES, ids=lambda cls: cls.__name__)
def test_schema_defaults_match_python(cls):
    expected = document(cls())
    actual = {
        name: spec["default"]
        for name, spec in SCHEMAS[FRAME_STEMS[cls]]["properties"].items()
    }
    assert actual == expected


@pytest.mark.parametrize("cls", FRAMES, ids=lambda cls: cls.__name__)
def test_default_and_golden_documents_validate(cls):
    assert not list(validator(cls).iter_errors(document(cls())))
    golden = json.loads(
        (ROOT / "tests" / "fixtures" / f"{FRAME_STEMS[cls]}.golden.json").read_text(encoding="utf-8")
    )
    assert not list(validator(cls).iter_errors(golden))


@pytest.mark.parametrize("cls", FRAMES, ids=lambda cls: cls.__name__)
def test_schema_primitive_types_match_binary_bindings(cls):
    properties = SCHEMAS[FRAME_STEMS[cls]]["properties"]
    if cls is TargetBatch:
        names = ["frame_seq", "timestamp_ns", "valid_count", "camera_id", "reserved"]
        binary = TargetBatch._HEADER
        assert properties["items"]["items"]["$ref"] == SCHEMAS["target_state"]["$id"]
    elif cls is TrajectoryPoint:
        # The dataclass groups reserved fields last; the binding's existing wire order does not.
        names = [
            "point_id", "mode", "override_flag", "reserved0",
            "feedforward_dt_ms", "reserved1", "target_values",
        ]
        binary = cls._STRUCT
    else:
        names = [field.name for field in dataclasses.fields(cls)]
        binary = cls._STRUCT

    expected_types = (
        (name, primitive)
        for name in names
        for primitive in schema_field_types(properties[name])
    )
    actual_types = (
        primitive
        for group in struct_field_types(binary.format)
        for primitive in group
    )
    for expected, actual in zip_longest(expected_types, actual_types):
        assert expected is not None and actual is not None
        field_name, expected_type = expected
        if field_name == "override_flag":
            assert actual == "uint8"  # physical storage for the logical Boolean
        else:
            assert actual == expected_type, field_name


@pytest.mark.parametrize("cls, field_name, enum_type", ENUM_FIELDS)
def test_known_symbolic_values_match_python(cls, field_name, enum_type: type[Enum]):
    values = SCHEMAS[FRAME_STEMS[cls]]["properties"][field_name]["x-mrex-values"]
    expected = {member.name: member.value for member in enum_type if member.name != "NONE"}
    assert values == expected


@pytest.mark.parametrize("cls", FRAMES, ids=lambda cls: cls.__name__)
def test_matlab_properties_match_schema(cls):
    source = (MATLAB_DIR / f"{cls.__name__}.m").read_text(encoding="utf-8")
    block = source.split("    properties\n", 1)[1].split("    end", 1)[0]
    declarations = re.findall(r"^        (\w+)(?:\s+\(1,(\d+)\)\s+(\w+))?\s*=", block, re.MULTILINE)
    properties = SCHEMAS[FRAME_STEMS[cls]]["properties"]

    assert [name for name, _, _ in declarations] == [field.name for field in dataclasses.fields(cls)]
    for name, size, matlab_type in declarations:
        spec = properties[name]
        if spec["type"] == "array" and "$ref" in spec["items"]:
            assert "mrex.contracts.TargetState.empty" in block
            continue
        primitive = spec["items"] if spec["type"] == "array" else spec
        assert matlab_type == MATLAB_TYPES[primitive["x-mrex-type"]], name
        if spec["type"] == "array":
            assert int(size) == spec["maxItems"], name

    if cls is TargetBatch:
        assert re.search(r"properties \(Dependent\)\s+valid_count\s+end", source)
