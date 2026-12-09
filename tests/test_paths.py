"""Dual-track asset addressing (6.2 §2.1).

Non-Python consumers cannot import a module to find ``schemas/`` or ``spi/``, so
the kernel injects ``MREX_CONTRACTS_DIR``. These tests pin the resolution order
and the failure message, because a silent wrong path would send MATLAB workers
to a stale contract copy.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from mrex_contracts import paths
from mrex_contracts.paths import ContractAssetsNotFound, asset, contracts_dir, try_contracts_dir

ROOT = Path(__file__).resolve().parent.parent


def test_finds_checkout_by_walking_up(monkeypatch):
    monkeypatch.delenv(paths.ENV_VAR, raising=False)
    assert contracts_dir() == ROOT


def test_resolution_is_independent_of_cwd(monkeypatch, tmp_path):
    """A subrepo running its tests must not need ../../contracts."""
    monkeypatch.delenv(paths.ENV_VAR, raising=False)
    monkeypatch.chdir(tmp_path)
    assert contracts_dir() == ROOT


def test_env_var_wins(monkeypatch, tmp_path):
    fake = tmp_path / "contracts"
    (fake / "schemas").mkdir(parents=True)
    (fake / "spi").mkdir()
    (fake / "VERSION").write_text("9.9.9\n")
    monkeypatch.setenv(paths.ENV_VAR, str(fake))

    assert contracts_dir() == fake.resolve()
    assert asset("VERSION").read_text().strip() == "9.9.9"


def test_env_var_pointing_at_a_non_contract_dir_fails_loudly(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.ENV_VAR, str(tmp_path))
    with pytest.raises(ContractAssetsNotFound, match=paths.ENV_VAR):
        contracts_dir()


def test_missing_assets_raise_with_actionable_message(monkeypatch, tmp_path):
    monkeypatch.delenv(paths.ENV_VAR, raising=False)
    # Pretend the module lives somewhere with no checkout above it (wheel install).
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
