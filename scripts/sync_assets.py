"""Mirror the authoritative contract assets into the Python package.

The repository root stays the single authored source (``VERSION``, ``schemas/``,
``spi/``, ``grammar/``).  The wheel must also be self-contained, so this script
copies that source into ``src/mrex_contracts/_assets``; the copy is an input to
the build, never an editing target.

Run after changing a contract:

    python scripts/sync_assets.py

``tests/test_paths.py`` fails when the snapshot and the checkout disagree.
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "src" / "mrex_contracts" / "_assets"
ASSETS = ("VERSION", "schemas", "spi", "grammar")


def main() -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    present = {name for name in ASSETS if (ROOT / name).exists()}
    for existing in TARGET.iterdir():
        if existing.name not in present:
            if existing.is_dir():
                shutil.rmtree(existing)
            else:
                existing.unlink()
    for name in sorted(present):
        source = ROOT / name
        destination = TARGET / name
        if source.is_dir():
            if destination.exists():
                shutil.rmtree(destination)
            shutil.copytree(source, destination)
        else:
            shutil.copy2(source, destination)
    print(f"synced contract assets -> {TARGET.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
