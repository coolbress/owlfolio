"""The dashboard's four charts (#499), read from the chart parts of the saved xlsx."""

from __future__ import annotations

import re
import zipfile
from xml.etree import ElementTree

import pytest

from owlfolio.sheet import labels, labels_en, layout
from owlfolio.sheet.labels import Sheet
from shared_builds import Builds

NS = {
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "xdr": "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing",
}
KINDS = (("ko", "KRW", False), ("en", "USD", False), ("ko", "KRW", True))
Node = ElementTree.Element


def parse(data: bytes) -> Node:
    return ElementTree.fromstring(data)  # noqa: S314  # the build's own file


def one(node: Node, path: str) -> Node:
    found = node.find(path, NS)
    assert found is not None, path
    return found


def val(node: Node, path: str, attr: str = "val") -> str:
    return one(node, path).get(attr) or ""


def charts(builds: Builds, lang: str, base: str, sample: bool) -> list[Node]:
    """The dashboard's chart parts, in the order of their files."""
    with zipfile.ZipFile(builds.path(lang, base=base, sample=sample)) as z:
        names = sorted(
            (n for n in z.namelist() if re.fullmatch(r"xl/charts/chart\d+\.xml", n)),
            key=lambda n: int(re.findall(r"\d+", n)[0]),
        )
        return [parse(z.read(n)) for n in names]


def where(lang: str, sheet: Sheet, cells: str) -> str:
    """A reference as the file spells it: the sheet's name in that build's language, quoted."""
    name = labels_en.SHEET_NAMES[sheet] if lang == "en" else labels.SHEET_NAMES[sheet]
    return f"'{name}'!{cells}"


def series(chart: Node) -> list[dict[str, str]]:
    """Each series' title, axis-label and value references, whole, the sheet's name included."""
    found = []
    for ser in chart.iterfind(".//c:ser", NS):
        refs = {part: ser.find(f"c:{part}//c:f", NS) for part in ("tx", "cat", "val")}
        found.append({part: f.text or "" for part, f in refs.items() if f is not None})
    return found


@pytest.mark.parametrize(("lang", "base", "sample"), KINDS)
def test_a_build_has_four_charts_over_cells_only(
    builds: Builds, lang: str, base: str, sample: bool
) -> None:
    """A blank build has them too: the same references, to cells that are empty."""
    parts = charts(builds, lang, base, sample)
    assert [p.find(".//c:areaChart", NS) is not None for p in parts] == [True, False, False, False]
    assert [len(p.findall(".//c:ser", NS)) for p in parts] == [2, 2, 1, 1]
    for part in parts:  # every series is a reference to cells: no literal value
        assert not part.findall(".//c:ser//c:numLit", NS)
        assert not part.findall(".//c:ser//c:strLit", NS)
        assert val(part, ".//c:plotVisOnly") == "0"  # the data is on hidden sheets


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_series_are_the_weekly_columns_the_shares_and_the_currencies(
    builds: Builds, lang: str
) -> None:
    """Every reference is compared whole: a chart on the right columns of another sheet fails."""
    trend, bench, classes, currencies = charts(builds, lang, "KRW", True)
    assets, last = Sheet.WEEKLY_ASSETS, layout.WEEKLY_ASSETS.last_row
    # The axis labels are the label cells beside the weeks, not the dates (#499); each series
    # is titled by the cell above its column.
    days = where(lang, assets, f"$D$5:$D${last}")
    cols = [("B", "B4"), ("C", "C4")]
    assert series(trend) == [
        {"tx": where(lang, assets, title), "cat": days,
         "val": where(lang, assets, f"${c}$5:${c}${last}")}
        for c, title in cols
    ]  # fmt: skip
    # The portfolio first, then the benchmark: the weekly benchmark sheet's D and C.
    weekly, last = Sheet.WEEKLY_BENCH, layout.WEEKLY_BENCHMARK.last_row
    days = where(lang, weekly, f"$E$5:$E${last}")
    cols = [("D", "D4"), ("C", "C4")]
    assert series(bench) == [
        {"tx": where(lang, weekly, title), "cat": days,
         "val": where(lang, weekly, f"${c}$5:${c}${last}")}
        for c, title in cols
    ]  # fmt: skip
    # The class doughnut's names are the list beside it (O) on the dashboard; its numbers are a
    # cell each on the lists sheet, 0 where the list has none, not the spilled block and not
    # text (#499). A doughnut's slices have no title cells.
    numbers = layout.CLASS_CHART
    assert series(classes) == [{
        "cat": where(lang, Sheet.DASHBOARD, "$O$55:$O$59"),
        "val": where(lang, Sheet.LISTS, f"${numbers.first_col}$5:${numbers.first_col}$9"),
    }]  # fmt: skip
    # The currency doughnut's names are the codes, its numbers the shares, both on the currency
    # calculation sheet.
    first, end, cur = layout.CURRENCY_FIRST_ROW, layout.CURRENCY_LAST_ROW, layout.Cur
    assert series(currencies) == [{
        "cat": where(lang, Sheet.CURRENCIES, f"${cur.CODE}${first}:${cur.CODE}${end}"),
        "val": where(lang, Sheet.CURRENCIES, f"${cur.SHARE}${first}:${cur.SHARE}${end}"),
    }]  # fmt: skip


def test_every_axis_crosses_an_axis_that_is_there(builds: Builds) -> None:
    for part in charts(builds, "ko", "KRW", False):
        axes = part.findall(".//c:valAx", NS) + part.findall(".//c:catAx", NS)
        ids = {val(a, "c:axId") for a in axes}
        for axis in axes:
            assert val(axis, "c:crossAx") in ids
        for series_chart in part.findall(".//c:plotArea/*", NS):
            for ax in series_chart.findall("c:axId", NS):
                assert ax.get("val") in ids or series_chart.tag.endswith("doughnutChart")


def test_the_colours_the_ground_and_the_axes_are_the_ones_decided(builds: Builds) -> None:
    trend, bench, classes, currencies = charts(builds, "ko", "KRW", False)
    area, line = trend.findall(".//c:ser", NS)
    # Sheets draws an area at half its opacity: a brighter orange than the ember comes out right.
    assert val(area, "c:spPr/a:solidFill/a:srgbClr") == "FF8A00"
    assert val(line, "c:spPr/a:ln/a:solidFill/a:srgbClr") == "FFE2B0"
    for part in (trend, bench, classes, currencies):
        ground = one(part, "c:spPr")  # the chart's own
        assert val(ground, "a:solidFill/a:srgbClr") == "0B0B0C"
        assert not ground.findall(".//a:gradFill", NS)
        assert val(part, "c:roundedCorners") == "0"
    for part in (trend, bench):
        for axis in part.findall(".//c:valAx", NS) + part.findall(".//c:catAx", NS):
            assert val(axis, "c:txPr//a:defRPr", "sz") == "800"
            assert val(axis, "c:txPr//a:defRPr/a:solidFill/a:srgbClr") == "8C8C8C"
        assert val(part, ".//c:catAx/c:majorTickMark") == "none"
        assert not part.findall(".//c:dateAx", NS)  # a text axis: Sheets thins only that one
    # The category axis crosses at 0: its line is the 0% line, brighter than the gridlines.
    assert val(bench, ".//c:catAx/c:spPr/a:ln/a:solidFill/a:srgbClr") == "EDEDED"
    assert val(bench, ".//c:valAx/c:majorGridlines/c:spPr/a:ln/a:solidFill/a:srgbClr") == "1F1F24"
    colours = [val(p, "c:spPr/a:solidFill/a:srgbClr") for p in classes.findall(".//c:dPt", NS)]
    assert len(colours) == 5  # the list's five rows
    assert len(set(colours)) == len(colours)


def test_each_chart_follows_the_columns_from_its_first_cell_to_its_last(builds: Builds) -> None:
    """Google Sheets' columns are narrower than the widths set, so a chart in pixels ran past
    its place: each is anchored from cell to cell and keeps to the columns, whatever they are."""
    with zipfile.ZipFile(builds.path("ko", base="KRW", sample=False)) as z:
        name = next(n for n in z.namelist() if re.fullmatch(r"xl/drawings/drawing\d+\.xml", n))
        drawing = parse(z.read(name))
    # The header's logo shares the drawing, anchored at one cell on purpose (#500).
    assert not [a for a in drawing.findall("xdr:oneCellAnchor", NS)
                if a.find("xdr:graphicFrame", NS) is not None]  # fmt: skip
    places = []
    for anchor in drawing.findall("xdr:twoCellAnchor", NS):
        corner = [int(one(anchor, f"xdr:{end}/xdr:{axis}").text or "")
                  for end in ("from", "to") for axis in ("col", "row")]  # fmt: skip
        assert all(one(anchor, f"xdr:{e}/xdr:{o}").text == "0"
                   for e in ("from", "to") for o in ("colOff", "rowOff"))  # fmt: skip
        places.append(corner)
    # Counted from 0 and the `to` cell is the first one past the chart: columns B 1, K 10,
    # L 11, M 12, O 14, T 19, W 22, Z 25. The two lists start at O and W, so no doughnut
    # reaches a name; the benchmark chart stops at K, before the statistics.
    assert places == [[1, 9, 25, 18], [1, 28, 11, 39], [12, 54, 14, 59], [19, 54, 22, 59]]
