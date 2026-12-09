"""Bind the language-neutral SPI specs to the Python protocols.

``spi/*.yaml`` is what MATLAB and C# implement against; ``src/mrex_contracts/spi.py``
is the Python mapping. Two sources of truth always drift eventually, so these
tests fail the moment they disagree on a method name, a parameter name, or which
parameters are optional.
"""
from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

import mrex_contracts.spi as spi_module

ROOT = Path(__file__).resolve().parent.parent
SPI_DIR = ROOT / "spi"
SCHEMA_PATH = ROOT / "schemas" / "spi.schema.json"

SPEC_FILES = sorted(SPI_DIR.glob("*.yaml"))
SPEC_IDS = [p.stem for p in SPEC_FILES]


def load_spec(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def test_every_schema_document_is_valid_draft_2020_12():
    schemas = sorted((ROOT / "schemas").glob("*.json"))
    assert schemas, "no schemas found"
    for path in schemas:
        Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))


def test_spec_files_exist():
    assert SPEC_IDS, "spi/ must hold one YAML document per interface"


@pytest.mark.parametrize("path", SPEC_FILES, ids=SPEC_IDS)
def test_spec_validates(path, schema):
    problems = [e.message for e in Draft202012Validator(schema).iter_errors(load_spec(path))]
    assert not problems, f"{path.name}: {problems}"


@pytest.mark.parametrize("path", SPEC_FILES, ids=SPEC_IDS)
def test_spec_has_a_python_protocol(path):
    doc = load_spec(path)
    protocol = getattr(spi_module, doc["interface"], None)
    assert protocol is not None, f"{doc['interface']} is specified but not defined in spi.py"


def public_methods(cls) -> set[str]:
    return {
        name
        for name, value in vars(cls).items()
        if not name.startswith("_") and callable(value)
    }


@pytest.mark.parametrize("path", SPEC_FILES, ids=SPEC_IDS)
def test_method_surface_matches_python_protocol(path):
    doc = load_spec(path)
    protocol = getattr(spi_module, doc["interface"])
    spec_methods = {m["name"]: m for m in doc["methods"]}

    assert set(spec_methods) == public_methods(protocol), (
        f"{doc['interface']}: spec and Protocol disagree on the method set"
    )


@pytest.mark.parametrize("path", SPEC_FILES, ids=SPEC_IDS)
def test_parameter_names_and_optionality_match(path):
    doc = load_spec(path)
    protocol = getattr(spi_module, doc["interface"])

    for method_spec in doc["methods"]:
        signature = inspect.signature(getattr(protocol, method_spec["name"]))
        params = [p for p in signature.parameters.values() if p.name != "self"]
        spec_params = method_spec.get("params", [])

        assert [p.name for p in params] == [p["name"] for p in spec_params], (
            f"{doc['interface']}.{method_spec['name']}: parameter names differ"
        )
        for param, param_spec in zip(params, spec_params):
            has_default = param.default is not inspect.Parameter.empty
            assert has_default is bool(param_spec.get("optional", False)), (
                f"{doc['interface']}.{method_spec['name']}({param.name}): "
                "optionality differs between spec and Protocol"
            )


def test_every_python_protocol_is_specified():
    specified = {load_spec(p)["interface"] for p in SPEC_FILES}
    protocols = {
        name
        for name, value in vars(spi_module).items()
        if name.startswith("I") and isinstance(value, type)
    }
    assert protocols == specified, (
        f"Protocols without a spec: {protocols - specified}; "
        f"specs without a Protocol: {specified - protocols}"
    )


@pytest.mark.parametrize("path", SPEC_FILES, ids=SPEC_IDS)
def test_spec_version_matches_layer_version(path):
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert load_spec(path)["version"] == version
