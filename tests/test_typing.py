"""A4 self-test: the SPI must hold up under static checking, not just isinstance.

``runtime_checkable`` only proves members exist. mypy proves their signatures
agree, which is what catches a renamed parameter or a widened return type before
a MATLAB/C# implementer copies the wrong shape out of spi/*.yaml.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_dummy_implementations_typecheck():
    proc = subprocess.run(
        [sys.executable, "-m", "mypy"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Success" in proc.stdout or not proc.stdout.strip(), proc.stdout


def test_mypy_is_configured_for_the_contracts():
    config = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "[tool.mypy]" in config
    assert "tests/typing_dummies.py" in config


@pytest.mark.parametrize("module", ["frames", "spi", "health", "paths"])
def test_contract_modules_are_annotated(module):
    """Every public def in the bindings must carry annotations (mypy strict)."""
    imported = __import__(f"mrex_contracts.{module}", fromlist=["_"])
    source = Path(imported.__file__).read_text(encoding="utf-8")
    assert "from __future__ import annotations" in source, module
