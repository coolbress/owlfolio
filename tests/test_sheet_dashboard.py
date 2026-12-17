"""The dashboard ("대시보드") equals the old builder's, blank and sample."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from openpyxl.cell import Cell
from openpyxl.worksheet.worksheet import Worksheet

from old_build import KINDS, built_digest, stored_digest
from owlfolio.reference import DUST
from owlfolio.sheet import labels, labels_en, layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import DASHBOARD, REBALANCE, Sheet, language
from owlfolio.sheet.layout import Cur, Hold
from owlfolio.sheet.sheets import currency_view, dashboard
from shared_builds import Builds


@pytest.mark.parametrize("kind", KINDS)
def test_dashboard_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(dashboard.build, Sheet.DASHBOARD, kind, tmp_path)
    assert built == stored_digest(Sheet.DASHBOARD, kind)


def test_the_gain_bars_are_sorted_and_a_loss_and_a_gain_run_from_one_zero_line() -> None:
    """#498: a bar's length is its amount over the largest absolute amount. Both sides are
    two columns of one width, so equal amounts are equal lengths; what was made decides
    whether a share shows."""
    ctx = new_build()
    dashboard.build(ctx)
    ws = ctx[Sheet.DASHBOARD]
    spans = {str(m) for m in ws.merged_cells.ranges}
    widths = {ws.column_dimensions[c].width for c in "DEFG"}
    assert len(widths) == 1
    ranked = f"SORT({layout.PARTS.ref()},3,FALSE)"
    biggest = "MAX(MAX($H$46:$H$49),-MIN($H$46:$H$49),1)"
    made = f"N({layout.MADE.ref()})"  # the base's, on the lists sheet (#501)
    for k, r in enumerate(range(46, 50), 1):
        assert {f"D{r}:E{r}", f"F{r}:G{r}"} <= spans
        assert ws[f"B{r}"].value == f"=INDEX({ranked},{k},1)"
        assert ws[f"H{r}"].value == f"=INDEX({ranked},{k},3)"
        assert f"SPARKLINE(-H{r}/{biggest}," in str(ws[f"D{r}"].value)
        assert f"SPARKLINE(H{r}/{biggest}," in str(ws[f"F{r}"].value)
        assert ws[f"J{r}"].value == f'=IF({made}<=0,"",H{r}/{made})'
    assert ws["H50"].value == "=SUM(H46:H49)"
    assert ws["J50"].value == f'=IF({made}<=0,"",SUM(J46:J49))'


def test_the_income_block_reads_the_twelve_months_and_the_dividends_total() -> None:
    """The total is the dividends sheet's, the average its twelfth, and the columns the
    month table's twelve calendar months, this month last (#498)."""
    ctx = new_build()
    dashboard.build(ctx)
    ws, months = ctx[Sheet.DASHBOARD], layout.MONTHS
    assert ws["M45"].value == f"={layout.DIV_TTM.ref()}"
    assert ws["T45"].value == f"={layout.DIV_TTM.ref()}/12"
    # Each month's column is drawn in its name's own column, all to one top (#498).
    spans = {str(m) for m in ws.merged_cells.ranges}
    top = f"$V${months.first_row}:$V${months.last_row}"
    for i, col in enumerate("NOPQRSTUVWXY"):
        row = months.first_row + i
        assert f"{col}46:{col}49" in spans
        bar = str(ws[f"{col}46"].value)
        drawn = re.search(rf"SPARKLINE\(\{{((?:0,)+)[^,]*\$V\${row}((?:,0)+)\}},", bar)
        assert drawn
        before, after = (side.count("0") for side in drawn.groups())
        assert before == after
        # A column's width over its chart's values is the bar's thickness, the same for
        # all twelve within a tenth.
        thickness = ws.column_dimensions[col].width / (2 * before + 1)
        assert thickness == pytest.approx(ws.column_dimensions["P"].width / 3, rel=0.1)
        assert '"ymin",0;"ymax",MAX(' in bar
        assert top in bar
        assert ("#FFA028" in bar) == (col == "Y")
        assert f"$S${row}," in str(ws[f"{col}50"].value)


@pytest.mark.parametrize(
    ("base", "shown"),
    [("KRW", "/10000"), ("JPY", "/10000"), ("USD", '/1000,"+0.0;-0.0"))&"K"'),
     ("EUR", '/1000,"+0.0;-0.0"))&"K"')],
)  # fmt: skip
def test_the_realized_maps_unit_follows_the_base_and_nothing_reads_its_text(
    base: str, shown: str, builds: Builds
) -> None:
    """#498, decided 2026-12-17: units of 10,000 in a base without decimals, else `1.2K`
    from 1,000, by the base and not the language. A cell then holds text, so no other
    formula may read it: the colours read the lists sheet's amount."""
    wb = builds.read("en", base=base)
    ws = wb[labels_en.SHEET_NAMES[Sheet.DASHBOARD]]
    assert shown in ws["N63"].value
    assert ("/10000" in ws["N63"].value) == (base in ("KRW", "JPY"))
    assert base in ws["S61"].value
    cell = re.compile(r"(?<![A-Z$])\$?[N-Y]\$?6[345](?![0-9])")
    own = [str(c.value) for row in ws.iter_rows() for c in row if str(c.value).startswith("=")]
    assert [f for f in own if cell.search(re.sub(r"'[^']*'![$A-Z0-9:]+", "", f))] == []


@pytest.mark.parametrize(("base", "unit"), [("KRW", 10000), ("USD", 1)])
def test_an_amount_under_one_unit_keeps_a_decimal_and_a_month_of_zero_is_blank(
    base: str, unit: int, builds: Builds
) -> None:
    """#498, decided 2026-12-17: under 10,000 in a base without decimals (under 1 with them)
    one decimal, so a gain is never a bare 0; a month of 0 shows as an empty one."""
    ws = builds.read("en", base=base)[labels_en.SHEET_NAMES[Sheet.DASHBOARD]]
    cell = ws["N63"].value
    assert cell.startswith("=IF(ROUND(N(")
    assert re.search(rf'IF\(ABS\([^)]*\)<{unit},TEXT\([^,]*/{unit},"\+0\.0;-0\.0"\),', cell)


def test_the_maps_and_the_class_shares_texts_fit() -> None:
    """A monospaced character is 0.6 of the size in points, 4/3 pixels to a point; a unit of
    column width is about 7 pixels and the cell's padding about 6."""
    ctx = new_build()
    dashboard.build(ctx)
    ws = ctx[Sheet.DASHBOARD]

    def pixels(text: str, ref: str) -> float:
        return float(len(text) * 0.6 * ws[ref].font.sz * 4 / 3 + 6)

    narrow = ws.column_dimensions["P"].width * 7
    for text in ("-0.5", "+123", "+1.2K", "-9.9K", "+1234", "-9999", "+999K"):
        assert pixels(text, "N63") <= narrow, text
    assert "R55:S55" in {str(m) for m in ws.merged_cells.ranges}
    assert pixels("100.0%", "R55") <= 2 * narrow


def test_the_longest_gain_parts_name_has_two_lines() -> None:
    """The names come from the lists sheet by formula, so no fit check of the cells' own
    text sees them: `Dividends and interest` is 22 characters for two columns."""
    with language("en"):
        ctx = new_build()
        dashboard.build(ctx)
    ws = ctx[Sheet.DASHBOARD]
    for r in range(46, 50):
        assert ws[f"B{r}"].alignment.wrap_text
        assert ws.row_dimensions[r].height >= 30


def test_the_largest_holdings_are_bars_against_the_largest() -> None:
    ctx = new_build()
    dashboard.build(ctx)
    ws = ctx[Sheet.DASHBOARD]
    for r in range(55, 60):
        assert f"SPARKLINE(MAX(N(I{r})/N($I$55),0)," in str(ws[f"D{r}"].value)
    assert ws["B54"].value == "=I55"
    assert "SUM(I55:I57)" in str(ws["H54"].value)


def test_the_rebalance_signal_counts_gaps_not_verdict_words() -> None:
    """A gap beyond the tolerance either way is a code to trade; the verdict's words are
    for reading, so renaming them cannot change the count (#36). The count is every
    gap less those the verdict keeps (ABS(gap)<=tolerance), with an empty tolerance
    read as 0 and a negative one keeping none, as the verdict reads them."""
    ctx = new_build()
    dashboard.build(ctx)
    ws = ctx[Sheet.DASHBOARD]
    signals = [str(ws[f"{col}{r}"].value) for col in "BE" for r in range(1, ws.max_row + 1)]
    gaps = layout.holdings(Hold.RB_GAP)  # every code's, not the table's 50 rows (#299)
    tol = "N('리밸런싱'!$M$4)"
    counted = f'(COUNT({gaps})-COUNTIFS({gaps},">="&-{tol},{gaps},"<="&{tol}))'
    assert [s for s in signals if counted in s]
    words = (REBALANCE["buy"], REBALANCE["sell"], REBALANCE["keep"])
    assert [s for s in signals if layout.RB_VERDICT.ref() in s] == []
    assert [s for s in signals if any(f'"{w}"' in s for w in words)] == []


def verdicts(lang: str) -> Worksheet:
    """The dashboard of a `lang` build."""
    with language(lang):
        ctx = new_build()
        dashboard.build(ctx)
        return ctx[Sheet.DASHBOARD]


def verdict_cells(ws: Worksheet) -> list[Cell]:
    sig = layout.SIGNAL_CODES
    return [ws[f"B{r}"] for r in range(sig.first_row, sig.last_row + 1)]


def colour_rules(ws: Worksheet) -> list[tuple[str, list[str], str | None]]:
    sig = layout.SIGNAL_CODES.a1
    return [(rule.operator, list(rule.formula), rule.dxf.font.color.rgb)
            for cf in ws.conditional_formatting if str(cf.sqref) == sig
            for rule in cf.rules]  # fmt: skip


@pytest.mark.parametrize("lang", labels.LANGS)
def test_a_verdict_cell_holds_a_code_its_number_format_shows_as_a_word(lang: str) -> None:
    """1 is caution, 2 note, 3 good (#36, revised 2026-12-03): the formula writes a
    number, the format shows this language's word, and no formula holds the word."""
    ws = verdicts(lang)
    with language(lang):
        warn, note, good = DASHBOARD["warn"], DASHBOARD["note"], DASHBOARD["good"]
    assert [c.number_format for c in verdict_cells(ws)] == [
        f'[=1]"{warn}";[=2]"{note}";"{good}"'
    ] * len(verdict_cells(ws))
    words = {f'"{w}"' for t in (labels.DASHBOARD, labels_en.DASHBOARD)
             for w in (t["warn"], t["note"], t["good"])}  # fmt: skip
    assert [c.coordinate for c in verdict_cells(ws) if any(w in str(c.value) for w in words)] == []
    assert [r for r in colour_rules(ws) if r[0] != "equal"] == []
    assert sorted(r[1][0] for r in colour_rules(ws)) == ["1", "2", "3"]


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_cash_line_warns_per_currency_and_names_each_one_below_zero(lang: str) -> None:
    """One currency below zero is a warning even when the others make the sum positive, and
    the line names every such currency before the sentence: "KRW, USD 현금이 음수입니다."
    (#47, decided 2026-12-05). The sum of the cash (total less stocks) is no longer read. A
    balance within `DUST` of zero, cents spent to the last cent, is zero as on the trades
    sheet, and the currency view's line on cash below zero asks the same."""
    ws = verdicts(lang)
    r = layout.SIGNAL_CODES.first_row + 2
    with language(lang):
        assert ws[f"C{r}"].value == DASHBOARD["cash"]
        sentence = DASHBOARD["cash_negative"]
        cash = layout.column_area(layout.CURRENCY_READ, Cur.CASH)
        codes = layout.column_area(layout.CURRENCY_READ, Cur.CODE)
        total = f"{dashboard.CASH}<0"
        ctx = new_build()
        currency_view.build(ctx)
        view = str(ctx[Sheet.CURRENCY_VIEW]["B6"].value)
    below = f'COUNTIF({cash},"<-{DUST}")>0'
    verdict, line = str(ws[f"B{r}"].value), str(ws[f"E{r}"].value)
    for formula in (verdict, line, view):
        assert below in formula
        assert total not in formula
    assert f'TEXTJOIN(", ",TRUE,FILTER({codes},{cash}<-{DUST}))&"{sentence}"' in line
    assert sentence.startswith(" ")
    assert not sentence.startswith("  ")


def test_switching_the_verdict_words_keeps_each_colour() -> None:
    """A Korean and an English dashboard differ in the verdict cells' format alone: the
    formulas (once each sheet name is the other language's) and the colour rules are the
    same, so the words can change and each verdict keeps its colour."""
    ko, en = verdicts("ko"), verdicts("en")

    def in_english(formula: object) -> str:
        text = str(formula)
        for s in Sheet:
            text = text.replace(f"'{labels.SHEET_NAMES[s]}'!", f"'{labels_en.SHEET_NAMES[s]}'!")
        return text

    assert [in_english(c.value) for c in verdict_cells(ko)] == [
        str(c.value) for c in verdict_cells(en)
    ]
    assert colour_rules(ko) == colour_rules(en)
    assert [c.number_format for c in verdict_cells(ko)] != [
        c.number_format for c in verdict_cells(en)
    ]
