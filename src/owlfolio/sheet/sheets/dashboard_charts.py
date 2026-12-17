"""The dashboard's four embedded charts (#499), at the places #498 left empty.

Each chart reads cells of the sheet and nothing else: the weekly assets (#494) for the asset
trend, the weekly benchmark (#495) for the two cumulative returns, the class shares (#493) and
the currency sheet's shares for the doughnuts. A build with no trade has the charts, with the
same references to cells that are empty.

What the conversion to Google Sheets did to the throwaway workbook (decided in #499): it kept
the area-and-line chart, the grey 8 pt axis text, the 0.5 pt lines and the per-slice colours;
it drew a light grey border round a chart whose line was set to none, drew the x axis' tick
marks bright white, printed every week on a category axis, and drew an area at half its
opacity. So the border is a solid line in the ground's colour, the x axis has no tick marks,
the asset chart's x axis is a date axis, and the area's fill says its opacity is full.
"""

from __future__ import annotations

from xml.etree.ElementTree import Element, SubElement

from openpyxl.chart import AreaChart, DoughnutChart, LineChart, Reference
from openpyxl.chart._chart import ChartBase
from openpyxl.chart.axis import DateAxis
from openpyxl.chart.marker import DataPoint
from openpyxl.chart.series import Series
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.colors import ColorChoice
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties
from openpyxl.drawing.xdr import XDRPositiveSize2D
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .. import layout
from ..context import Build
from ..labels import Sheet
from ..style import BAND, BG, MUTED, TEXT

EMBER, CREAM = "C9650C", "FFE2B0"
GRID = "1F1F24"
#: The doughnuts' slices, largest first: white, ember, then greys; amber is the total's alone.
#: Twelve, as many as the currency sheet has slots, so that no two slices share a colour.
SLICES = (TEXT, EMBER, MUTED, CREAM, "5A5A66", "8E6A3C", "A8A8B0", "6E380C", "7C7C8A",
          "B89A6A", "484852", "D8D8DC")  # fmt: skip
EMU_PX = 9525
DEFAULT_ROW_PT = 15.0
#: Each chart's place: the first column and row, the last row, and a doughnut's size.
TREND = ("B", 10, 18)  # to Y
BENCH = ("B", 29, 39)  # to K
CLASS_AT, CURRENCY_AT = ("M", 55), ("T", 55)  # the doughnuts' places, M:N and T:V
CLASS_SIZE, CURRENCY_SIZE = 84, 126


class _Opaque(ColorChoice):
    """A colour written with its opacity said: `srgbClr` with `alpha` at 100%."""

    def __init__(self, rgb: str) -> None:
        super().__init__()
        self.rgb = rgb

    def to_tree(self, tagname=None, idx=None, namespace=None):  # type: ignore[no-untyped-def]
        ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
        node = Element(f"{ns}{tagname or 'solidFill'}")
        color = SubElement(node, f"{ns}srgbClr", val=self.rgb)
        SubElement(color, f"{ns}alpha", val="100000")
        return node


def _px_wide(width: float | None) -> int:
    return int((width or 8.43) * 7 + 5)


def _span(ws: Worksheet, first: str, last: str) -> int:
    """The pixels of columns `first` to `last`, from the widths the dashboard sets."""
    a, b = column_index_from_string(first), column_index_from_string(last)
    return sum(_px_wide(ws.column_dimensions[get_column_letter(c)].width) for c in range(a, b + 1))


def _tall(ws: Worksheet, first: int, last: int) -> int:
    pts = (ws.row_dimensions[r].height or DEFAULT_ROW_PT for r in range(first, last + 1))
    return round(sum(pts) * 4 / 3)


def _place(
    chart: ChartBase, ws: Worksheet, at: tuple[str, int], width: int, height: int, down: int = 0
) -> None:
    """Anchor `chart` at a cell, `down` pixels below its top, `width` by `height` pixels."""
    col, row = column_index_from_string(at[0]) - 1, at[1] - 1
    marker = AnchorMarker(col=col, row=row, rowOff=down * EMU_PX)
    chart.anchor = OneCellAnchor(  # type: ignore[assignment]  # the stub says a cell's name
        _from=marker, ext=XDRPositiveSize2D(width * EMU_PX, height * EMU_PX)
    )
    ws.add_chart(chart)


def _text() -> RichText:
    props = CharacterProperties(sz=800, solidFill=MUTED)
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=props), endParaRPr=props)])


def _ground(chart: ChartBase) -> None:
    """The dark ground, no gradient, and a border in the ground's own colour."""
    chart.graphical_properties = GraphicalProperties(solidFill=BG, ln=LineProperties(solidFill=BG))
    chart.plot_area.graphicalProperties = GraphicalProperties(
        solidFill=BG, ln=LineProperties(solidFill=BG)
    )
    chart.roundedCorners = False
    chart.visible_cells_only = False  # the data is on hidden sheets
    chart.legend = None


def _axes(chart: AreaChart | LineChart, *, zero_line: bool = False) -> None:
    """Grey 8 pt text, thin lines; no tick marks on the x axis, which Sheets draws bright."""
    for axis in (chart.x_axis, chart.y_axis):
        axis.delete = False
        axis.txPr = _text()
        axis.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill=BAND, w=6350))
        axis.majorTickMark = "none"
    chart.y_axis.majorTickMark = "out"
    if chart.y_axis.majorGridlines is not None:
        chart.y_axis.majorGridlines.spPr = GraphicalProperties(
            ln=LineProperties(solidFill=GRID, w=6350)
        )
    if zero_line:  # the x axis crosses at 0: its line is the brighter 0% line
        chart.x_axis.graphicalProperties = GraphicalProperties(
            ln=LineProperties(solidFill=TEXT, w=12700)
        )


def _dates(chart: AreaChart | LineChart) -> None:
    """A date axis in place of the text one, and the value axis crossing it."""
    chart.x_axis = DateAxis(crossAx=chart.y_axis.axId)
    chart.x_axis.number_format = "yyyy-mm"
    chart.y_axis.crossAx = chart.x_axis.axId


def _line(series: Series, color: str) -> None:
    series.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill=color, w=19050))
    series.smooth = False


def _col(index: str) -> int:
    return column_index_from_string(index)


def _trend(ctx: Build, ws: Worksheet) -> None:
    """Total assets as a filled area, net deposits as a line, by week (#494)."""
    src, area_cells = ctx[Sheet.WEEKLY_ASSETS], layout.WEEKLY_ASSETS
    first, last = area_cells.first_row, area_cells.last_row
    day, total, deposits = (_col(c) for c in ("A", "B", "C"))
    chart = AreaChart()
    chart.grouping = "standard"
    chart.add_data(
        Reference(src, min_col=total, min_row=first - 1, max_row=last), titles_from_data=True
    )
    chart.set_categories(Reference(src, min_col=day, min_row=first, max_row=last))
    fill = chart.series[0]
    fill.graphicalProperties = GraphicalProperties(ln=LineProperties(noFill=True))
    fill.graphicalProperties.solidFill = _Opaque(EMBER)
    line = LineChart()
    line.add_data(
        Reference(src, min_col=deposits, min_row=first - 1, max_row=last), titles_from_data=True
    )
    _line(line.series[0], CREAM)
    line.set_categories(Reference(src, min_col=day, min_row=first, max_row=last))
    # One date axis for both, so that empty weeks after the history add no width.
    _dates(chart)
    chart.y_axis.number_format = "#,##0"
    line.x_axis, line.y_axis = chart.x_axis, chart.y_axis
    _axes(chart)
    _ground(chart)
    chart += line
    _place(chart, ws, (TREND[0], TREND[1]), _span(ws, "B", "Y"), _tall(ws, TREND[1], TREND[2]))


def _benchmark(ctx: Build, ws: Worksheet) -> None:
    """The portfolio's and the benchmark's return since the first day, by week (#495)."""
    src, cells = ctx[Sheet.WEEKLY_BENCH], layout.WEEKLY_BENCHMARK
    first, last = cells.first_row, cells.last_row
    chart = LineChart()
    for col, color in ((_col("D"), EMBER), (_col("C"), CREAM)):  # portfolio, benchmark
        chart.add_data(
            Reference(src, min_col=col, min_row=first - 1, max_row=last), titles_from_data=True
        )
        _line(chart.series[-1], color)
    chart.set_categories(Reference(src, min_col=_col("A"), min_row=first, max_row=last))
    _dates(chart)
    chart.x_axis.tickLblPos = "low"
    chart.y_axis.number_format = "0%"
    _axes(chart, zero_line=True)
    _ground(chart)
    _place(chart, ws, (BENCH[0], BENCH[1]), _span(ws, "B", "K"), _tall(ws, BENCH[1], BENCH[2]))


def _doughnut(
    ws: Worksheet, names: Reference, shares: Reference, slots: int, at: tuple[str, int],
    size: int, rows: int
) -> None:  # fmt: skip
    """A doughnut of `slots` slices in their own colours, `size` pixels square, centred
    down the `rows` rows of its place."""
    chart = DoughnutChart()
    chart.holeSize = 60
    chart.add_data(shares)
    chart.set_categories(names)
    for i in range(slots):
        point = DataPoint(idx=i)
        point.graphicalProperties = GraphicalProperties(
            solidFill=SLICES[i % len(SLICES)], ln=LineProperties(solidFill=BG)
        )
        chart.series[0].dPt.append(point)
    _ground(chart)
    room = _tall(ws, at[1], at[1] + rows - 1)
    _place(chart, ws, at, size, size, max(room - size, 0) // 2)


def _mix(ctx: Build, ws: Worksheet) -> None:
    """Asset classes (#493) and currencies, in their places left of the two lists."""
    lists, classes = ctx[Sheet.LISTS], layout.CLASS_SHARES
    name, share = _col(classes.first_col), _col(classes.last_col)
    rows = (classes.first_row, classes.last_row)
    _doughnut(
        ws, Reference(lists, min_col=name, min_row=rows[0], max_row=rows[1]),
        Reference(lists, min_col=share, min_row=rows[0], max_row=rows[1]),
        classes.rows, CLASS_AT, CLASS_SIZE, 5,
    )  # fmt: skip
    cur, a, b = ctx[Sheet.CURRENCIES], layout.CURRENCY_FIRST_ROW, layout.CURRENCY_LAST_ROW
    _doughnut(
        ws, Reference(cur, min_col=_col(layout.Cur.CODE), min_row=a, max_row=b),
        Reference(cur, min_col=_col(layout.Cur.SHARE), min_row=a, max_row=b),
        b - a + 1, CURRENCY_AT, CURRENCY_SIZE, 5,
    )  # fmt: skip


def build(ctx: Build, ws: Worksheet) -> None:
    """Add the four charts to the dashboard `ws`, after its cells and row heights are set."""
    _trend(ctx, ws)
    _benchmark(ctx, ws)
    _mix(ctx, ws)
