"""Locate the L0 contract assets for Python consumers.

L0 has one authored source (this checkout) and several versioned distributions:

* the wheel embeds a generated snapshot of ``VERSION``, ``schemas/`` and
  ``spi/`` under ``/src/mrex_contracts/_assets``, so a Python install is
  self-contained;
* the sdist and the checkout keep the full layer for MATLAB, C# and the kernel.

Non-Python consumers cannot import a package, so the microkernel injects
``MREX_CONTRACTS_DIR`` to point them at the checkout.  Python honours the same variable as an explicit override (for a development checkout), but only when its ``VERSION`` matches the installed package: Python code must never validate against a different contract version than the one it was built for.

Resolution order:

1. ``MREX_CONTRACTS_DIR`` when set - a valid checkout with the same ``VERSION`` as this package; any mismatch is a hard error, not a silent fallback.
2. The asset snapshot bundled in this package.
3. :class:`ContractAssetsNotFound` - only reachable with a broken installation.
"""

from __future__ import annotations

import os
from pathlib import Path

#: Points non-Python consumers, and optionally Python, at a contracts checkout.
ENV_VAR = "MREX_CONTRACTS_DIR"

#: Files/directories that must sit together for a directory to be an L0 root.
_MARKERS = ("VERSION", "schemas", "spi")

ASSETS_DIRNAME = "_assets"


class ContractAssetsNotFound(LookupError):
    """Raised when the language-neutral contract assets cannot be located."""


class ContractVersionMismatch(ContractAssetsNotFound):
    """Raised when ``MREX_CONTRACTS_DIR`` points at a different contract version."""

# path to the bundled snapshot of the contract assets, e.g. ``mrex_contracts/_assets``.
def _bundled_root() -> Path:
    return Path(__file__).resolve().parent / ASSETS_DIRNAME


def _looks_like_contracts_root(path: Path) -> bool:
    return all((path / marker).exists() for marker in _MARKERS)


def _version_of(root: Path) -> str | None:
    version = root / "VERSION"
    if not version.is_file():
        return None
    return version.read_text(encoding="utf-8").strip()


def try_contracts_dir() -> Path | None:
    """Return the contract root, or ``None`` when the package snapshot is missing."""
    bundled = _bundled_root()
    override = os.environ.get(ENV_VAR)
    if override:
        candidate = Path(override).expanduser()
        if not _looks_like_contracts_root(candidate):
            raise ContractAssetsNotFound(
                f"{ENV_VAR} is set to {candidate!s}, but that directory does not look like "
                f"an L0 contract root (expected {', '.join(_MARKERS)})."
            )
        candidate = candidate.resolve()
        installed = _version_of(bundled)
        injected = _version_of(candidate)

        # Validate that the injected checkout matches the installed package snapshot.
        if installed is not None and injected != installed:
            raise ContractVersionMismatch(
                f"{ENV_VAR} points at contract version {injected or 'unknown'}, but "
                f"mrex-contracts {installed} is installed. Point it at the matching "
                "checkout, or install the package version that belongs to that checkout."
            )
        return candidate

    # Fallback to the bundled snapshot, if present.
    if _looks_like_contracts_root(bundled):
        return bundled
    return None


def contracts_dir() -> Path:
    """Return the contract root or raise :class:`ContractAssetsNotFound`."""
    found = try_contracts_dir()
    if found is None:
        raise ContractAssetsNotFound(
            "Cannot find the L0 contract assets in this installation. "
            f"Set {ENV_VAR} to a contracts checkout, e.g. "
            f"export {ENV_VAR}=/path/to/mrex/contracts"
        )
    return found


def asset(*parts: str) -> Path:
    """Resolve a path inside the contract root, e.g. ``asset("spi", "IManipulatorDriver.yaml")``."""
    return contracts_dir().joinpath(*parts)
