"""Locate the language-neutral contract assets at runtime.

L0 ships two kinds of file: Python bindings (importable) and language-neutral
assets (``schemas/*.json``, ``spi/*.yaml``, ``grammar/*.yaml``) that MATLAB, C#
and the kernel read as files. Non-Python consumers cannot import a Python
module to find them, so the microkernel injects ``MREX_CONTRACTS_DIR`` into
every plugin process (6.2 §2.1, dual-track addressing).

Resolution order:

1. ``MREX_CONTRACTS_DIR`` - authoritative when set; this is what the kernel
   passes to plugins, MATLAB workers and hardware adapters.
2. A contracts checkout discovered by walking up from this module - covers
   editable installs and any run straight from the repo.
3. :class:`ContractAssetsNotFound`, with a message that says what to set.

A plain wheel install has no assets to find, by design: the assets belong to
the contract *checkout* (also what the MATLAB SDK lives in), not to the Python
distribution. Import the bindings from the wheel; point non-Python code at the
checkout via the environment variable.
"""

from __future__ import annotations

import os
from pathlib import Path

ENV_VAR = "MREX_CONTRACTS_DIR"

#: Files/directories that must sit together for a directory to be the L0 root.
_MARKERS = ("VERSION", "schemas", "spi")


class ContractAssetsNotFound(LookupError):
    """Raised when the language-neutral contract assets cannot be located."""


def _looks_like_contracts_root(path: Path) -> bool:
    return all((path / marker).exists() for marker in _MARKERS)


def try_contracts_dir() -> Path | None:
    """Return the contract root, or ``None`` when it cannot be found."""
    override = os.environ.get(ENV_VAR)
    if override:
        candidate = Path(override).expanduser()
        if _looks_like_contracts_root(candidate):
            return candidate.resolve()
        raise ContractAssetsNotFound(
            f"{ENV_VAR} is set to {candidate!s}, but that directory does not look like "
            f"an L0 contract root (expected {', '.join(_MARKERS)})."
        )

    for parent in Path(__file__).resolve().parents:
        if _looks_like_contracts_root(parent):
            return parent
    return None


def contracts_dir() -> Path:
    """Return the contract root or raise :class:`ContractAssetsNotFound`."""
    found = try_contracts_dir()
    if found is None:
        raise ContractAssetsNotFound(
            "Cannot find the L0 contract assets (VERSION, schemas/, spi/). "
            f"Set {ENV_VAR} to the contracts checkout, e.g. "
            f"export {ENV_VAR}=/path/to/mrex/contracts"
        )
    return found


def asset(*parts: str) -> Path:
    """Resolve a path inside the contract root, e.g. ``asset("spi", "IManipulatorDriver.yaml")``."""
    return contracts_dir().joinpath(*parts)
