"""Validators for the text contracts (``AssemblySpec``, ``EvalReport``).

Same policy as :mod:`mrex_contracts.manifest`: the JSON Schema is authoritative,
this is a thin wrapper, and the validation dependencies are optional so L0 stays
importable with nothing installed.

Cross-document rules are out of scope here as well - for example, that an
``EvalReport.model_uri`` really points at a registered artifact is an artifact
store question (T-C3), not something a single document can settle.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

# Shared with the manifest validator: identical lazy-dependency policy, one code path.
from .manifest import _dependency, _location, _validator
from .manifest import ManifestProblem as DocumentProblem


class DocumentError(ValueError):
    """A text contract failed validation. Carries every problem found."""

    def __init__(
        self,
        problems: list[DocumentProblem] | tuple[DocumentProblem, ...],
        source: str | None = None,
        document_kind: str = "document",
    ):
        self.problems = tuple(problems)
        self.source = source
        self.document_kind = document_kind
        super().__init__(str(self))

    def __str__(self) -> str:
        where = f"{self.source}: " if self.source else ""
        return f"invalid {self.document_kind} - {where}" + "; ".join(str(p) for p in self.problems)


def _parse(document: Mapping[str, Any] | str | Path) -> tuple[dict[str, Any], str | None]:
    if isinstance(document, Mapping):
        return dict(document), None

    if isinstance(document, Path):
        text, source = document.read_text(encoding="utf-8"), str(document)
    elif isinstance(document, str):
        text, source = document, "<string>"
    else:
        raise TypeError(
            "validate_document() takes a mapping, document text, or pathlib.Path, "
            f"not {type(document).__name__}"
        )

    yaml = _dependency("yaml")
    try:
        parsed = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise DocumentError(
            [DocumentProblem("<root>", f"cannot parse YAML: {exc}", "parse")], source
        ) from exc

    if not isinstance(parsed, Mapping):
        raise DocumentError(
            [DocumentProblem("<root>", "document must be a mapping", "parse")], source
        )
    return dict(parsed), source


def validate_document(
    schema_file: Path, document: Mapping[str, Any] | str | Path, *, kind: str = "document"
) -> dict[str, Any]:
    """Validate ``document`` against ``schema_file`` and return it as a dict."""
    parsed, source = _parse(document)
    validator = _validator(schema_file)
    problems = [
        DocumentProblem(_location(list(error.absolute_path)), error.message)
        for error in sorted(validator.iter_errors(parsed), key=lambda e: list(e.absolute_path))
    ]
    if problems:
        raise DocumentError(problems, source, kind)
    return parsed


def _schema(name: str) -> Path:
    from .paths import asset

    return asset("schemas", name)


def validate_assembly_spec(document: Mapping[str, Any] | str | Path) -> dict[str, Any]:
    """Validate an ``AssemblySpec`` produced by the design domain."""
    return validate_document(_schema("assembly_spec.schema.json"), document, kind="AssemblySpec")


def validate_eval_report(document: Mapping[str, Any] | str | Path) -> dict[str, Any]:
    """Validate an ``EvalReport`` produced by the evaluation suite."""
    return validate_document(_schema("eval_report.schema.json"), document, kind="EvalReport")
