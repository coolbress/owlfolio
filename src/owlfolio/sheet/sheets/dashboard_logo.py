"""The logo in the dashboard's header row (#500), at the place #498 left empty on the left.

The image is the repository's own large art, `brand/assets/owlfolio-logo-dark.png`, which is
not cropped or copied. It is anchored at one cell and sized in pixels: on Google Sheets
(decided in #500) that keeps its proportions and its place inside rows 1 and 2, where an anchor
from a cell to a cell pressed it about 8% in width, as the columns are drawn narrower than the
widths set here.

The file has a margin of its own ground colour (94 px above and at the left, 62 px below, 97 px
at the right, of 1102 x 400), so the art one sees is 911 x 244 px of it. The draft shows the
art about 160 px wide, which is a scale of 0.175: the image is placed 70 px high, as high as the
two rows (72 px) allow without covering the line under them, and the art then stands about 160
x 43 px, 16 px from the box's top.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from openpyxl.drawing.image import Image
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.xdr import XDRPositiveSize2D
from openpyxl.worksheet.worksheet import Worksheet

NAME = "owlfolio-logo-dark.png"
HEIGHT = 70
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
