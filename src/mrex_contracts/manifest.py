"""Validate a plugin manifest against ``schemas/manifest.schema.json``.

T-A2 asks for a Python validator, but L0 is supposed to carry zero runtime
dependencies. Both hold here: the schema is the authority, this module is a thin
wrapper, and ``jsonschema``/``PyYAML`` are imported lazily and declared as the
optional ``validate`` extra. A caller that never validates pays nothing; a caller
that does gets an actionable error if the extra is missing.

What this function checks
-------------------------
* structure - required fields, closed enums, SemVer shape, priority range,
  ``additionalProperties: false`` (the schema owns every rule);
* single-document semantics - a plugin may not ``requires`` itself.

What it deliberately does **not** check
---------------------------------------
* Cross-document concerns: plugin-id uniqueness, DAG cycles, priority arbitration
  and SemVer arbitration all need the whole plugin set, so they belong to the L1
  loader (T-B1/T-B3). Detecting a cycle here would be guessing at half the graph.
"""

from __future__ import annotations

import importlib
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping

from .paths import asset

SCHEMA_RELATIVE_PATH = ("schemas", "manifest.schema.json")


class ManifestValidatorUnavailable(RuntimeError):
    """Raised when the optional validation dependencies are not installed."""


@dataclass(frozen=True, slots=True)
class ManifestProblem:
    """One reason a document was rejected.

    ``location`` is a dotted/bracketed path into the document
    (``provides[0].priority``, ``<root>`` for a whole-document failure) so a UI or
    a log line can point at the offending field without re-parsing the message.
    """

    location: str
    message: str
    kind: str = "schema"

    def __str__(self) -> str:
        return f"{self.location}: {self.message}"


class ManifestError(ValueError):
    """A manifest failed validation. Carries every problem, not just the first."""

    def __init__(self, problems: list[ManifestProblem] | tuple[ManifestProblem, ...], source: str | None = None):
        self.problems = tuple(problems)
        self.source = source
        super().__init__(str(self))

    def __str__(self) -> str:
        where = f"{self.source}: " if self.source else ""
        lines = "; ".join(str(p) for p in self.problems)
        return f"invalid plugin manifest - {where}{lines}"


def _dependency(module: str, extra: str = "validate") -> Any:
    try:
        return importlib.import_module(module)
    except ImportError as exc:  # pragma: no cover - depends on env
        raise ManifestValidatorUnavailable(
            f"validating a manifest needs the optional '{extra}' extra "
            f"(missing module '{module}'). Install with: "
            f"uv pip install 'mrex-contracts[{extra}]'"
        ) from exc


def schema_path() -> Path:
    """Absolute path of the manifest schema in the current contract root."""
    return asset(*SCHEMA_RELATIVE_PATH)


@lru_cache(maxsize=4)
def _validator(schema_file: Path) -> Any:
    jsonschema = _dependency("jsonschema")
    schema = json.loads(schema_file.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    return jsonschema.Draft202012Validator(schema)


def _location(absolute_path: list[Any]) -> str:
    out = ""
    for part in absolute_path:
        if isinstance(part, int):
            out += f"[{part}]"
        else:
            out += (f".{part}" if out else str(part))
    return out or "<root>"


def _parse(document: Mapping[str, Any] | str | Path) -> tuple[dict[str, Any], str | None]:
    """Normalise the three accepted input forms into ``(document, source)``.

    A ``str`` is always document *content*; pass a ``Path`` for a file, so a
    filename can never be mistaken for YAML.
    """
    if isinstance(document, Mapping):
        return dict(document), None

    if isinstance(document, Path):
        text = document.read_text(encoding="utf-8")
        source: str | None = str(document)
    elif isinstance(document, str):
        text = document
        source = "<string>"
    else:
        raise TypeError(
            "validate_manifest() takes a mapping, document text, or pathlib.Path, "
            f"not {type(document).__name__}"
        )

    yaml = _dependency("yaml")
    try:
        parsed = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ManifestError([ManifestProblem("<root>", f"cannot parse YAML: {exc}", "parse")], source) from exc

    if not isinstance(parsed, Mapping):
        raise ManifestError(
            [ManifestProblem("<root>", "document must be a mapping of manifest fields", "parse")],
            source,
        )
    return dict(parsed), source


def validate_manifest(document: Mapping[str, Any] | str | Path) -> dict[str, Any]:
    """Validate one manifest and return it as a plain dict.

    Args:
        document: the parsed manifest, YAML/JSON text, or a :class:`Path` to one.

    Returns:
        The manifest as a ``dict``, so a loader can use the result directly.

    Raises:
        ManifestError: with every problem found, each carrying a ``location``.
        ManifestValidatorUnavailable: when the ``validate`` extra is missing.
        TypeError: for an unsupported input type.
    """
    manifest, source = _parse(document)
    validator = _validator(schema_path())

    problems = [
        ManifestProblem(_location(list(error.absolute_path)), error.message)
        for error in sorted(validator.iter_errors(manifest), key=lambda e: list(e.absolute_path))
    ]

    plugin_id = manifest.get("plugin_id")
    requires = manifest.get("requires") or []
    if plugin_id and isinstance(requires, list) and plugin_id in requires:
        problems.append(
            ManifestProblem(
                "requires",
                f"plugin '{plugin_id}' requires itself, which can never be resolved",
                "semantic",
            )
        )

    if problems:
        raise ManifestError(problems, source)
    return manifest


def is_valid_manifest(document: Mapping[str, Any] | str | Path) -> bool:
    """``True`` when the document validates; ``False`` for any manifest error.

    Dependency and type errors still raise - a missing validator is a bug in the
    caller's environment, not a verdict about the document.
    """
    try:
        validate_manifest(document)
    except ManifestError:
        return False
    return True
