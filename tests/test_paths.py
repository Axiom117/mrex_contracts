"""Packaged asset addressing (6.2 §2.1).

Python reads the snapshot bundled in the wheel; non-Python consumers are pointed
at the checkout through ``MREX_CONTRACTS_DIR``. These tests pin the resolution
order, the version guard and the failure message, because a silent wrong path
would send MATLAB workers (or Python validators) to a stale contract copy.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from mrex_contracts import paths
from mrex_contracts.paths import (
    ContractAssetsNotFound,
    ContractVersionMismatch,
    asset,
    contracts_dir,
    try_contracts_dir,
)

ROOT = Path(__file__).resolve().parent.parent
BUNDLED = Path(paths.__file__).resolve().parent / "_assets"
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()


def _make_contract_root(base: Path, version: str = VERSION) -> Path:
    base.mkdir(parents=True)
    (base / "schemas").mkdir()
    (base / "spi").mkdir()
    (base / "VERSION").write_text(f"{version}\n", encoding="utf-8")
    return base


def _tree_digest(path: Path) -> dict[str, str]:
    if path.is_file():
        return {"": hashlib.sha256(path.read_bytes()).hexdigest()}
    return {
        str(item.relative_to(path)): hashlib.sha256(item.read_bytes()).hexdigest()
        for item in sorted(path.rglob("*"))
        if item.is_file()
    }


def test_resolves_bundled_snapshot_without_env(monkeypatch):
    monkeypatch.delenv(paths.ENV_VAR, raising=False)
    assert contracts_dir() == BUNDLED


def test_resolution_is_independent_of_cwd(monkeypatch, tmp_path):
    """A subrepo running its tests must not need ../../contracts."""
    monkeypatch.delenv(paths.ENV_VAR, raising=False)
    monkeypatch.chdir(tmp_path)
    assert contracts_dir() == BUNDLED


def test_env_var_wins_when_versions_match(monkeypatch, tmp_path):
    fake = _make_contract_root(tmp_path / "contracts")
    monkeypatch.setenv(paths.ENV_VAR, str(fake))

    assert contracts_dir() == fake.resolve()
    assert asset("VERSION").read_text(encoding="utf-8").strip() == VERSION


def test_env_var_with_another_version_fails_loudly(monkeypatch, tmp_path):
    fake = _make_contract_root(tmp_path / "contracts", version="9.9.9")
    monkeypatch.setenv(paths.ENV_VAR, str(fake))

    with pytest.raises(ContractVersionMismatch, match="9.9.9"):
        contracts_dir()


def test_env_var_pointing_at_a_non_contract_dir_fails_loudly(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.ENV_VAR, str(tmp_path))
    with pytest.raises(ContractAssetsNotFound, match=paths.ENV_VAR):
        contracts_dir()


def test_missing_bundled_assets_raise_with_actionable_message(monkeypatch, tmp_path):
    monkeypatch.delenv(paths.ENV_VAR, raising=False)
    # Pretend the package was installed without its asset snapshot.
    monkeypatch.setattr(paths, "__file__", str(tmp_path / "site-packages" / "mrex_contracts" / "paths.py"))

    assert try_contracts_dir() is None
    with pytest.raises(ContractAssetsNotFound, match=f"export {paths.ENV_VAR}"):
        contracts_dir()


@pytest.mark.parametrize(
    "parts",
    [("schemas", "manifest.schema.json"), ("schemas", "spi.schema.json"), ("spi", "IManipulatorDriver.yaml")],
)
def test_asset_resolves_known_contract_files(parts):
    assert asset(*parts).is_file()


@pytest.mark.parametrize("name", ["VERSION", "schemas", "spi"])
def test_bundled_snapshot_matches_the_checkout(name):
    """The wheel snapshot is generated; CI fails if it drifts from the source."""
    assert _tree_digest(BUNDLED / name) == _tree_digest(ROOT / name)
