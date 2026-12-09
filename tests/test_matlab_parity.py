"""Cross-language parity: the MATLAB SDK must decode/re-encode Python's bytes.

Skipped when MATLAB is not installed, so the Python suite still runs anywhere.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

MATLAB_CANDIDATES = [
    shutil.which("matlab"),
    "/Applications/MATLAB_R2025b.app/bin/matlab",
    "/Applications/MATLAB_R2024b.app/bin/matlab",
]


def find_matlab() -> str | None:
    for candidate in MATLAB_CANDIDATES:
        if candidate and Path(candidate).is_file():
            return candidate
    return None


MATLAB = find_matlab()


@pytest.mark.skipif(MATLAB is None, reason="MATLAB is not installed")
def test_matlab_frames_match_python_golden_bytes():
    command = (
        f"addpath('{ROOT / 'matlab'}'); "
        f"addpath('{ROOT / 'matlab' / 'tests'}'); "
        f"run_frame_tests('{ROOT}')"
    )
    proc = subprocess.run(
        [MATLAB, "-batch", command],
        capture_output=True,
        text=True,
        timeout=600,
    )
    output = proc.stdout + proc.stderr
    assert proc.returncode == 0, output
    assert "ALL MATLAB FRAME TESTS PASSED" in output, output
