"""The dashboard's four embedded charts (#499), at the places #498 left empty.

Each chart reads cells of the sheet and nothing else: the weekly assets (#494) for the asset
trend, the weekly benchmark (#495) for the two cumulative returns, the dashboard's class list
(#493) with its numbers on the lists sheet, and the currency sheet's shares for the doughnuts.
The two time charts take their axis labels from a column of cells beside the weeks, empty but
for a few of them. A build with no trade has the charts, with the same references to cells
that are empty.

What the conversion to Google Sheets did to the workbook (decided in #499): it kept the
area-and-line chart, the grey 8 pt axis text, the 0.5 pt lines and the per-slice colours; it
drew the x axis' tick marks bright white, and drew the area at half its opacity. Its columns
are narrower than the widths the dashboard sets, so a chart sized in pixels ran past its
place: each chart is anchored from one cell to another, and follows the columns.
"""

from __future__ import annotations

from openpyxl.chart import AreaChart, DoughnutChart, LineChart, Reference
from openpyxl.chart._chart import ChartBase
from openpyxl.chart.marker import DataPoint
from openpyxl.chart.series import Series
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, TwoCellAnchor
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties
from openpyxl.utils import column_index_from_string
from openpyxl.worksheet.worksheet import Worksheet

from .. import layout
from ..context import Build
from ..labels import Sheet
from ..style import BAND, BG, MUTED, TEXT

EMBER, CREAM = "C9650C", "FFE2B0"
#: The area's fill. Google Sheets draws an area at half its opacity whatever the file says, so
#: `EMBER` came out as a dark brown; this is the brighter colour that comes out as an orange.
AREA = "FF8A00"
GRID = "1F1F24"
#: The doughnuts' slices, largest first: white, ember, then greys; amber is the total's alone.
#: Twelve, as many as the currency sheet has slots, so that no two slices share a colour.
SLICES = (TEXT, EMBER, MUTED, CREAM, "5A5A66", "8E6A3C", "A8A8B0", "6E380C", "7C7C8A",
          "B89A6A", "484852", "D8D8DC")  # fmt: skip
#: Each chart's place as its first cell and the cell just past its last one: the chart runs
#: from the first cell's top left to the other's top left, so it stops at the column and row
#: before. A doughnut stops at the list's first column, so it cannot cover a name.
TREND = ("B", 10, "Z", 19)  # B10 to Y18
BENCH = ("B", 29, "L", 40)  # B29 to K39
CLASS_AT = ("M", 55, "O", 60)  # M55 to N59, left of the class list on O
CURRENCY_AT = ("T", 55, "W", 60)  # T55 to V59, left of the currency list on W


def _place(chart: ChartBase, ws: Worksheet, at: tuple[str, int, str, int]) -> None:
    """Anchor `chart` from one cell to another, so that it follows the columns' widths."""
    first, last = column_index_from_string(at[0]) - 1, column_index_from_string(at[2]) - 1
    chart.anchor = TwoCellAnchor(  # type: ignore[assignment]  # the stub says a cell's name
        editAs="twoCell",
        _from=AnchorMarker(col=first, row=at[1] - 1),
        to=AnchorMarker(col=last, row=at[3] - 1),
    )
    ws.add_chart(chart)


def _text() -> RichText:
    props = CharacterProperties(sz=800, solidFill=MUTED)
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=props), endParaRPr=props)])


def _ground(chart: ChartBase) -> None:
    """The dark ground, no gradient. No border is said: Google Sheets drew its own light grey
    one whether the line was none or the ground's colour (#499)."""
    chart.graphical_properties = GraphicalProperties(solidFill=BG)
    chart.plot_area.graphicalProperties = GraphicalProperties(solidFill=BG)
    chart.roundedCorners = False
    chart.visible_cells_only = False  # the data is on hidden sheets
    chart.legend = None


def _axes(chart: AreaChart | LineChart, *, zero_line: bool = False) -> None:
    """Grey 8 pt text, thin lines; no tick marks on the x axis, which Sheets draws bright."""
    for axis in (chart.x_axis, chart.y_axis):
        axis.delete = False
        axis.txPr = _text()
        axis.axPos = "l" if axis is chart.y_axis else "b"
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


def _line(series: Series, color: str) -> None:
    series.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill=color, w=19050))
    series.smooth = False


def _col(index: str) -> int:
    return column_index_from_string(index)


def _trend(ctx: Build, ws: Worksheet) -> None:
    """Total assets as a filled area, net deposits as a line, by week (#494)."""
    src, area_cells = ctx[Sheet.WEEKLY_ASSETS], layout.WEEKLY_ASSETS
    first, last = area_cells.first_row, area_cells.last_row
    total, deposits = _col("B"), _col("C")
    day = _col(layout.WEEKLY_LABELS.first_col)  # the label cells: empty but for a few weeks
    chart = AreaChart()
    chart.grouping = "standard"
    chart.add_data(
        Reference(src, min_col=total, min_row=first - 1, max_row=last), titles_from_data=True
    )
    chart.set_categories(Reference(src, min_col=day, min_row=first, max_row=last))
    fill = chart.series[0]
    fill.graphicalProperties = GraphicalProperties(solidFill=AREA, ln=LineProperties(noFill=True))
    line = LineChart()
    line.add_data(
        Reference(src, min_col=deposits, min_row=first - 1, max_row=last), titles_from_data=True
    )
    _line(line.series[0], CREAM)
    line.set_categories(Reference(src, min_col=day, min_row=first, max_row=last))
    chart.y_axis.number_format = "#,##0"
    line.x_axis, line.y_axis = chart.x_axis, chart.y_axis
    _axes(chart)
    _ground(chart)
    chart += line
    _place(chart, ws, TREND)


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
    labels = layout.BENCH_LABELS
    chart.set_categories(
        Reference(src, min_col=_col(labels.first_col), min_row=first, max_row=last)
    )
    chart.x_axis.tickLblPos = "low"
    chart.y_axis.number_format = "0%"
    _axes(chart, zero_line=True)
    _ground(chart)
    _place(chart, ws, BENCH)


def _doughnut(
    ws: Worksheet, names: Reference, shares: Reference, slots: int, at: tuple[str, int, str, int]
) -> None:
    """A doughnut of `slots` slices in their own colours, in its place."""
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
    _place(chart, ws, at)


def _mix(ctx: Build, ws: Worksheet) -> None:
    """Asset classes and currencies, in their places left of the two lists. The class names are
    the list's beside the doughnut and the shares are the numbers on the lists sheet that
    follow that list, a cell each, 0 where the list has none: Google Sheets drew nothing for
    the lists sheet's own block, which one formula spills into, and its text for a chart with
    no data over a list of "" (a blank sheet); the currency doughnut reads numbers, and draws
    an empty box there (#499)."""
    names, numbers = layout.CLASS_LIST_NAMES, layout.CLASS_CHART
    first, last = names.first_row, names.last_row
    _doughnut(
        ws, Reference(ws, min_col=_col(names.first_col), min_row=first, max_row=last),
        Reference(ctx[Sheet.LISTS], min_col=_col(numbers.first_col), min_row=numbers.first_row,
                  max_row=numbers.last_row),
        numbers.rows, CLASS_AT,
    )  # fmt: skip
    cur, a, b = ctx[Sheet.CURRENCIES], layout.CURRENCY_FIRST_ROW, layout.CURRENCY_LAST_ROW
    _doughnut(
        ws, Reference(cur, min_col=_col(layout.Cur.CODE), min_row=a, max_row=b),
        Reference(cur, min_col=_col(layout.Cur.SHARE), min_row=a, max_row=b),
        b - a + 1, CURRENCY_AT,
    )  # fmt: skip


def build(ctx: Build, ws: Worksheet) -> None:
    """Add the four charts to the dashboard `ws`, after its cells and row heights are set."""
    _trend(ctx, ws)
    _benchmark(ctx, ws)
    _mix(ctx, ws)
