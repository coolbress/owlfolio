"""The dashboard's header logo (#500), read from the drawing parts of the saved xlsx."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pytest

from owlfolio.sheet.sheets import dashboard_logo
from shared_builds import Builds

XDR = "{http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing}"
KINDS = (("ko", "KRW", False), ("en", "USD", False), ("ko", "KRW", True))
EMU = 9525


@pytest.mark.parametrize(("lang", "base", "sample"), KINDS)
def test_the_dashboard_holds_the_brand_art_at_b1_inside_the_header_rows(
    builds: Builds, lang: str, base: str, sample: bool
) -> None:
    with zipfile.ZipFile(builds.path(lang, base=base, sample=sample)) as z:
        drawings = [n for n in z.namelist() if re.fullmatch(r"xl/drawings/drawing\d+\.xml", n)]
        parts = [ElementTree.fromstring(z.read(n)) for n in drawings]  # noqa: S314  # our file
        pictures = [p for part in parts for p in part.iter(f"{XDR}pic")]
        media = [z.read(n) for n in z.namelist() if n.startswith("xl/media/")]
    assert len(pictures) == 1  # no other sheet carries an image
    anchors = [a for part in parts for a in part.iter(f"{XDR}oneCellAnchor")]
    assert len(anchors) == 1  # one cell, sized in pixels: not pressed by narrow columns
    (anchor,) = anchors
    start = anchor.find(f"{XDR}from")
    assert start is not None
    assert [start.findtext(f"{XDR}{k}") for k in ("col", "row")] == ["1", "0"]  # B1
    ext = anchor.find(f"{XDR}ext")
    assert ext is not None
    assert (int(ext.get("cx", 0)), int(ext.get("cy", 0))) == (
        dashboard_logo.WIDTH * EMU,
        dashboard_logo.HEIGHT * EMU,
    )
    # The repository's own file, byte for byte, not a redrawn one.
    assert media == [Path(dashboard_logo.path()).read_bytes()]
    # It stands inside rows 1 and 2 (22 and 32 points) and, from B, clear of the strip at F.
    ws = builds.book(lang, base=base, sample=sample).worksheets[0]
    assert ws.freeze_panes == "A3"  # the dashboard, the first sheet
    rows = sum(ws.row_dimensions[r].height or 0 for r in (1, 2)) * 96 / 72
    assert rows > dashboard_logo.HEIGHT
    widths = sum(ws.column_dimensions[c].width or 0 for c in "BCDE")
    assert widths * 7 > dashboard_logo.WIDTH  # Excel's 7 px a character; Sheets draws narrower


def test_the_art_is_the_one_under_brand_assets() -> None:
    root = Path(__file__).resolve().parents[1]
    assert dashboard_logo.path() == root / "brand" / "assets" / "owlfolio-logo-dark.png"
