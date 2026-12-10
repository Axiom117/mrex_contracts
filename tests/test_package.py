"""Package-level invariants: versions, exports, and the MATLAB mirror existing."""

from __future__ import annotations

import re
from pathlib import Path

import mrex_contracts

ROOT = Path(__file__).resolve().parent.parent


def test_version_matches_version_file():
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert mrex_contracts.__version__ == version


def test_all_exports_resolve():
    for name in mrex_contracts.__all__:
        assert getattr(mrex_contracts, name) is not None, name


def test_matlab_mirror_exists_for_every_frame():
    """A frame without a MATLAB class would break the cross-language contract."""
    matlab_dir = ROOT / "matlab" / "+mrex" / "+contracts"
    for cls in mrex_contracts.frames.FRAMES:
        assert (matlab_dir / f"{cls.__name__}.m").is_file(), f"{cls.__name__}.m is missing"


def test_matlab_classes_declare_the_same_frame_size():
    matlab_dir = ROOT / "matlab" / "+mrex" / "+contracts"
    for cls in mrex_contracts.frames.FRAMES:
        source = (matlab_dir / f"{cls.__name__}.m").read_text(encoding="utf-8")
        assert re.search(rf"SIZE\s*=\s*{cls.SIZE}\b", source), (
            f"{cls.__name__}.m must declare SIZE = {cls.SIZE}"
        )
