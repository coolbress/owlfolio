"""The committed brand assets are what `brand/make_brand.py` writes."""

from __future__ import annotations

import importlib.util
import struct
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

BRAND = Path(__file__).resolve().parents[1] / "brand"
SCRIPT = BRAND / "make_brand.py"
ASSETS = BRAND / "assets"

PNG_WIDTHS = {
    "owlfolio-mark-1024.png": 1024,
    "icon-192.png": 192,
    "icon-512.png": 512,
    "icon-maskable-512.png": 512,
    "icon-monochrome-512.png": 512,
    "apple-touch-icon.png": 180,
    "favicon-32.png": 32,
    "favicon-48.png": 48,
}


def generate(out: Path) -> dict[str, bytes]:
    """Run the command as a person does, in its own process."""
    subprocess.run([sys.executable, str(SCRIPT), "--out", str(out)], check=True)  # noqa: S603
    return contents(out)


def contents(folder: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in folder.iterdir() if p.name != ".DS_Store"}


def load_generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location("make_brand", SCRIPT)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_two_runs_are_identical_and_match_the_committed_assets(tmp_path: Path) -> None:
    first = generate(tmp_path / "first")
    second = generate(tmp_path / "second")
    committed = contents(ASSETS)

    assert first == second
    assert sorted(first) == sorted(committed)
    stale = [name for name in first if first[name] != committed[name]]
    assert not stale, f"run `uv run python brand/make_brand.py` and commit: {stale}"


@pytest.mark.parametrize(("name", "width"), PNG_WIDTHS.items())
def test_png_has_its_size(name: str, width: int) -> None:
    data = (ASSETS / name).read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack(">II", data[16:24]) == (width, width)


def test_no_svg_depends_on_a_font() -> None:
    for path in ASSETS.glob("*.svg"):
        source = path.read_text(encoding="utf-8")
        for needle in ("<text", "<tspan", "font"):
            assert needle not in source, f"{path.name} contains {needle!r}"


def test_the_safe_zone_check_rejects_an_owl_that_is_too_large() -> None:
    brand = load_generator()
    brand.check_safe_zone(brand.place(0.76, 61, 44, brand.owl()))
    # At 0.85 the ear tips are about 213 from the centre; the radius is 204.8.
    with pytest.raises(ValueError, match="safe zone"):
        brand.check_safe_zone(brand.place(0.85, 38, 19, brand.owl()))
