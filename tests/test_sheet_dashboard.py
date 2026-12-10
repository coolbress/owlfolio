"""The dashboard ("대시보드") equals the old builder's, blank and sample."""

from __future__ import annotations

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


@pytest.mark.parametrize("kind", KINDS)
def test_dashboard_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(dashboard.build, Sheet.DASHBOARD, kind, tmp_path)
    assert built == stored_digest(Sheet.DASHBOARD, kind)


def test_the_rebalance_signal_counts_gaps_not_verdict_words() -> None:
    """A gap beyond the tolerance either way is a code to trade; the verdict's words are
    for reading, so renaming them cannot change the count (#36). The count is every
    gap less those the verdict keeps (ABS(gap)<=tolerance), with an empty tolerance
    read as 0 and a negative one keeping none, as the verdict reads them."""
    ctx = new_build()
    dashboard.build(ctx)
    ws = ctx[Sheet.DASHBOARD]
    signals = [str(ws[f"{col}{r}"].value) for col in "CD" for r in range(1, ws.max_row + 1)]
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
    sig = layout.SIGNALS
    return [ws[f"C{r}"] for r in range(sig.first_row, sig.last_row + 1)]


def colour_rules(ws: Worksheet) -> list[tuple[str, list[str], str | None]]:
    sig = f"C{layout.SIGNALS.first_row}:C{layout.SIGNALS.last_row}"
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
    r = layout.SIGNALS.first_row + 2
    with language(lang):
        assert ws[f"B{r}"].value == DASHBOARD["cash"]
        sentence = DASHBOARD["cash_negative"]
        cash = layout.column_area(layout.CURRENCY_READ, Cur.CASH)
        codes = layout.column_area(layout.CURRENCY_READ, Cur.CODE)
        total = f"{dashboard.CASH}<0"
        ctx = new_build()
        currency_view.build(ctx)
        view = str(ctx[Sheet.CURRENCY_VIEW]["B6"].value)
    below = f'COUNTIF({cash},"<-{DUST}")>0'
    verdict, line = str(ws[f"C{r}"].value), str(ws[f"D{r}"].value)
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
