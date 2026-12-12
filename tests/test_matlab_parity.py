"""Cross-language parity: the MATLAB SDK must decode/re-encode Python's bytes.

Skipped when MATLAB is not installed, so the Python suite still runs anywhere.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

def find_matlab() -> str | None:
    on_path = shutil.which("matlab")
    if on_path:
        return on_path
    # MATLAB is not always on PATH on macOS; take the newest installed bundle.
    bundles = sorted(Path("/Applications").glob("MATLAB_R*.app/bin/matlab"), reverse=True)
    return str(bundles[0]) if bundles else None


MATLAB = find_matlab()


def run_matlab_suite(entrypoint: str, marker: str) -> str:
    command = (
        f"addpath('{ROOT / 'matlab'}'); "
        f"addpath('{ROOT / 'matlab' / 'tests'}'); "
        f"{entrypoint}('{ROOT}')"
    )
    proc = subprocess.run(
        [MATLAB, "-batch", command],
        capture_output=True,
        text=True,
        timeout=600,
    )
    output = proc.stdout + proc.stderr
    assert proc.returncode == 0, output
    assert marker in output, output
    return output


@pytest.mark.skipif(MATLAB is None, reason="MATLAB is not installed")
def test_matlab_frames_match_python_golden_bytes():
    run_matlab_suite("run_frame_tests", "ALL MATLAB FRAME TESTS PASSED")


@pytest.mark.skipif(MATLAB is None, reason="MATLAB is not installed")
def test_matlab_resolves_the_same_contract_assets_as_python():
    run_matlab_suite("run_contract_tests", "ALL MATLAB CONTRACT TESTS PASSED")
