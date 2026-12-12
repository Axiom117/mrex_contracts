"""T-A4 packaging checks: the published artifacts must be complete and installable.

Two properties matter:

* the **sdist** carries the whole L0 layer (MATLAB SDK and language-neutral
  assets included), otherwise a source consumer cannot use it;
* the **wheel** is self-sufficient for Python - importing, using the bindings and
  resolving the language-neutral assets needs no checkout and no
  ``../../contracts`` path.

Both are verified against real build artifacts, not by inspecting configuration.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
UV = shutil.which("uv")

pytestmark = pytest.mark.skipif(UV is None, reason="uv is required to build the distributions")


@pytest.fixture(scope="module")
def dists(tmp_path_factory) -> tuple[Path, Path]:
    out = tmp_path_factory.mktemp("dist")
    proc = subprocess.run(
        [UV, "build", "--out-dir", str(out)], cwd=ROOT, capture_output=True, text=True
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    wheels = list(out.glob("*.whl"))
    sdists = list(out.glob("*.tar.gz"))
    assert wheels and sdists, f"build produced {list(out.iterdir())}"
    return wheels[0], sdists[0]


def test_wheel_contains_the_python_bindings(dists):
    wheel, _ = dists
    names = zipfile.ZipFile(wheel).namelist()
    for expected in (
        "mrex_contracts/__init__.py",
        "mrex_contracts/frames.py",
        "mrex_contracts/spi.py",
        "mrex_contracts/paths.py",
        "mrex_contracts/py.typed",
        "mrex_contracts/_assets/VERSION",
        "mrex_contracts/_assets/schemas/manifest.schema.json",
        "mrex_contracts/_assets/spi/IManipulatorDriver.yaml",
    ):
        assert expected in names, f"{expected} missing from the wheel"


def test_sdist_carries_the_whole_l0_layer(dists):
    _, sdist = dists
    with tarfile.open(sdist) as tar:
        names = {n.split("/", 1)[-1] for n in tar.getnames()}

    required = ["VERSION", "README.md", "pyproject.toml", "schemas/manifest.schema.json"]
    required += ["spi/IManipulatorDriver.yaml", "spi/IEndEffectorDriver.yaml", "spi/IKinematicModel.yaml"]
    required += ["src/mrex_contracts/_assets/VERSION", "src/mrex_contracts/_assets/schemas/manifest.schema.json"]
    required += [f"matlab/+mrex/+contracts/{c}.m" for c in
                 ("Pose6D", "ToolState", "ManipulatorState", "TrajectoryPoint")]
    required += ["matlab/+mrex/contracts_dir.m", "matlab/+mrex/contract_asset.m",
                 "matlab/+mrex/load_contract_schema.m"]
    required += ["matlab/tests/run_frame_tests.m", "matlab/tests/run_contract_tests.m",
                 "examples/manifest.hal_microsupport.example.yaml"]

    missing = [r for r in required if r not in names]
    assert not missing, f"sdist is incomplete, missing: {missing}"


def test_wheel_imports_and_resolves_assets_without_any_checkout(dists, tmp_path):
    """Install the wheel into an isolated dir and use it from an unrelated cwd."""
    wheel, _ = dists
    extract = tmp_path / "site"
    with zipfile.ZipFile(wheel) as archive:
        archive.extractall(extract)

    elsewhere = tmp_path / "subrepo_workdir"
    elsewhere.mkdir()

    code = (
        "import sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import mrex_contracts\n"
        "from mrex_contracts import Pose6D, asset, contracts_dir\n"
        "assert mrex_contracts.__file__.startswith(sys.argv[1]), mrex_contracts.__file__\n"
        "assert contracts_dir().name == '_assets', contracts_dir()\n"
        "assert asset('schemas', 'manifest.schema.json').is_file()\n"
        "raw = Pose6D(timestamp_ns=7).to_bytes()\n"
        "assert len(raw) == 64\n"
        "assert Pose6D.from_bytes(raw).timestamp_ns == 7\n"
        "print('ISOLATED_IMPORT_OK')\n"
    )
    env = {key: value for key, value in os.environ.items() if key != "MREX_CONTRACTS_DIR"}
    proc = subprocess.run(
        [sys.executable, "-E", "-c", code, str(extract)],
        cwd=elsewhere,
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "ISOLATED_IMPORT_OK" in proc.stdout
