"""The logo in the dashboard's header row (#500), at the place #498 left empty on the left.

The image is the repository's own large art, `brand/assets/owlfolio-logo-dark.png`, at 48 px
high. It is anchored at one cell and sized in pixels: on Google Sheets (decided in #500) that
keeps its proportions and its place inside rows 1 and 2, where an anchor from a cell to a cell
pressed it about 8% in width, as the columns are drawn narrower than the widths set here.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from openpyxl.drawing.image import Image
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.xdr import XDRPositiveSize2D
from openpyxl.worksheet.worksheet import Worksheet

NAME = "owlfolio-logo-dark.png"
HEIGHT = 48
#: The art is 1102 x 400 px.
WIDTH = round(HEIGHT * 1102 / 400)
EMU = 9525  # one pixel, in the English metric units a drawing uses
AT = "B1"


def path() -> Path:
    """The art's file: the repository's `brand/assets`, or, in an installed package, the copy
    the wheel is built with (`force-include` in `pyproject.toml`), which is that same file."""
    here = Path(__file__).resolve()
    candidates = (here.parents[4] / "brand" / "assets" / NAME, here.parents[2] / "assets" / NAME)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    msg = f"the logo {NAME} is in none of {[str(c) for c in candidates]}"
    raise FileNotFoundError(msg)


def build(ws: Worksheet) -> None:
    # From memory: Image(path) would leave the file open until the workbook is saved.
    image = Image(BytesIO(path().read_bytes()))
    image.width, image.height = WIDTH, HEIGHT
    image.anchor = OneCellAnchor(
        _from=AnchorMarker(col=1, row=0),  # B1, top left
        ext=XDRPositiveSize2D(cx=WIDTH * EMU, cy=HEIGHT * EMU),
    )
    ws.add_image(image)
