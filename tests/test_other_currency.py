"""The dashboard shows the number band in another currency (#48, #501): a drop-down on the
band holds a placeholder (nothing shown) and the currencies the build lists but the base; a
pick shows the band's five amounts (total, today's change, money put in, what was made and the
goal) in it at the rate the sheet already uses, and their labels name it. Percentages stay.

Seams: the built workbook saved and read back (the cells, their merges, the validation rule,
formula text). The numbers are computed in Google Sheets only, where the drop-down's staying
after an import is seen too.
"""

from __future__ import annotations

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.money import DECIMALS
from owlfolio.sheet import labels, layout
from owlfolio.sheet.labels import CURRENCIES, Sheet, language, sheet_name
from shared_builds import Builds

LANGS = ("ko", "en")
BASES = ("KRW", "USD", "JPY", "EUR")
#: The band's cells that hold an amount: the total, today's change, money put in, what was
#: made and the goal.
BAND_AMOUNTS = ("B6", "I6", "K6", "O6", "V6")


def band(builds: Builds, lang: str) -> Worksheet:
    """The won's dashboard in `lang`."""
    wb = builds.read(lang)
    with language(lang):
        return wb[sheet_name(Sheet.DASHBOARD)]


@pytest.mark.parametrize("base", BASES)
@pytest.mark.parametrize("lang", LANGS)
def test_the_choice_holds_the_placeholder_and_a_list_written_into_its_rule(
    builds: Builds, lang: str, base: str
) -> None:
    wb = builds.read(lang, base=base)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        cell = layout.VIEW_CURRENCY
        off = labels.DASHBOARD["view_off"]
        others = [c for c in CURRENCIES if c != base]
    assert ws[cell.a1].value == off
    rules = [dv for dv in ws.data_validations.dataValidation if cell.a1 in str(dv.sqref)]
    assert len(rules) == 1
    assert rules[0].type == "list"
    assert str(rules[0].formula1) == '"' + ",".join([off, *others]) + '"'  # not a range
    assert rules[0].showErrorMessage  # a currency the list does not hold is refused


@pytest.mark.parametrize("lang", LANGS)
def test_the_choice_sits_beside_the_total_and_the_base_stays_named(
    builds: Builds, lang: str
) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        base = layout.BASE.ref()
    merged = {str(r) for r in ws.merged_cells.ranges}
    assert {"F4:P4", "U4:Y4", "B5:H5", "B6:H8"} <= merged  # the band's heading and total
    assert str(ws["F4"].value).endswith(f"&{base}")  # "Base currency: KRW", after the day


@pytest.mark.parametrize("lang", LANGS)
def test_the_total_is_its_base_figure_over_the_pick_s_rate(builds: Builds, lang: str) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        pick, total = layout.VIEW_CURRENCY.ref(), layout.TOTAL_KRW.ref()
        rate = layout.VIEW_RATE.ref()
    for at in BAND_AMOUNTS:
        formula = str(ws[at].value)
        assert formula.startswith("=LET(")
        assert f"TRIM({pick})" in formula
        assert f"r,N({rate})" in formula  # the pick's own rate, held or not (see the next test)
        assert "x/r" in formula  # the base's figure divided by it
        assert "VLOOKUP" not in formula  # not looked up among the held currencies' rates
        assert "GOOGLEFINANCE" not in formula
        # No rate (the placeholder, the base, none had) or no amount: the figure as it was.
        assert 'IF(OR(r<=0,x=""),x,' in formula
    assert f"x,{total}," in str(ws["B6"].value)  # today's total in the base


@pytest.mark.parametrize("lang", LANGS)
def test_the_decimals_are_the_pick_s_own(builds: Builds, lang: str) -> None:
    """No decimals for a currency that has none (`money.DECIMALS`), two for the rest: not the
    base's, which the cell's number format would keep."""
    ws = band(builds, lang)
    whole = ",".join(f'c="{code}"' for code, places in DECIMALS.items() if places == 0)
    assert whole  # the won and the yen
    for at in BAND_AMOUNTS:
        formula = str(ws[at].value)
        assert f"FIXED(x/r,IF(OR({whole}),0,2))" in formula


@pytest.mark.parametrize("lang", LANGS)
def test_percentages_and_the_return_do_not_change(builds: Builds, lang: str) -> None:
    ws = band(builds, lang)
    with language(lang):
        pick, rate = layout.VIEW_CURRENCY.ref(), layout.VIEW_RATE.ref()
    for at in ("I8", "K8", "O8", "S6", "S8", "V8", "V7"):  # shares, the return, the goal bar
        formula = str(ws[at].value)
        assert pick not in formula
        assert rate not in formula
    assert str(ws["I8"].value).count("SUM(") >= 2  # the base's today's change, not the card
    assert "I6" not in str(ws["I8"].value)
    assert "B6" not in str(ws["V8"].value)
    assert "O6" not in str(ws["O8"].value)


@pytest.mark.parametrize("lang", LANGS)
def test_a_label_names_the_pick_once_its_amount_is_in_it(builds: Builds, lang: str) -> None:
    ws = band(builds, lang)
    with language(lang):
        pick, rate = layout.VIEW_CURRENCY.ref(), layout.VIEW_RATE.ref()
        t = labels.DASHBOARD
        words = {"I5": t["today"], "K5": t["net_in"], "O5": t["made"], "V5": t["goal"]}
        total, name = t["total"], t["total_name"]
    for at, word in words.items():
        label = str(ws[at].value)
        assert label == f'=IF(N({rate})>0,"{word} ("&TRIM({pick})&")","{word}")'
    assert f'"{name} ("&TRIM({pick})&")"' in str(ws["B5"].value)  # 총자산 (USD)
    assert f'"{total}"' in str(ws["B5"].value)  # in the base: as it was, 총자산 (KRW)
    assert pick not in str(ws["S5"].value)  # the return has no currency


@pytest.mark.parametrize("lang", LANGS)
def test_a_pick_with_no_rate_says_so_after_the_total_s_label(builds: Builds, lang: str) -> None:
    ws = band(builds, lang)
    with language(lang):
        pick, base = layout.VIEW_CURRENCY.ref(), layout.BASE.ref()
        t = labels.DASHBOARD
        off, mid, end = t["view_off"], t["view_none_mid"], t["view_none_end"]
    label = str(ws["B5"].value)
    # A real pick (not empty, not the placeholder, not the base) that has no rate.
    assert f'OR(TRIM({pick})="",TRIM({pick})="{off}",TRIM({pick})={base})' in label
    assert mid in label
    assert f'&{base}&"{end}"' in label


@pytest.mark.parametrize("lang", LANGS)
def test_what_the_app_reads_stays_in_the_base(builds: Builds, lang: str) -> None:
    """`owl_total_gain` is read from a cell of the lists sheet, not from the card, which shows
    it in the pick's currency; the card is that figure over the rate."""
    wb = builds.read(lang)
    with language(lang):
        lists = wb[sheet_name(Sheet.LISTS)]
        board = wb[sheet_name(Sheet.DASHBOARD)]
        made = layout.MADE
        card = f"x,{made.ref()},"
    assert made.on == Sheet.LISTS
    total, net = layout.TOTAL, layout.NET_IN
    assert lists[made.a1].value == f"=${total.col}${total.row}-${net.col}${net.row}"
    assert card in str(board["O6"].value)


@pytest.mark.parametrize("base", BASES)
@pytest.mark.parametrize("lang", LANGS)
def test_the_pick_has_a_rate_of_its_own_whether_or_not_it_is_held(
    builds: Builds, lang: str, base: str
) -> None:
    """Held: the rate the currency sheet already uses for it. Not held: Google's, today's.
    Nothing for the placeholder, the base, or a rate that could not be had."""
    wb = builds.read(lang, base=base)
    with language(lang):
        ws = wb[sheet_name(Sheet.CURRENCIES)]
        cell = layout.VIEW_RATE
        pick, own = layout.VIEW_CURRENCY.ref(), layout.BASE.ref()
        title = labels.CURRENCY_CALC["view_rate"]
    formula = str(ws[cell.a1].value)
    assert formula.startswith("=")
    assert f"TRIM({pick})" in formula
    assert "INDEX($E$5:INDEX($E:$E,ROWS($E:$E)),MATCH(" in formula  # a held currency keeps
    assert "$A$5:INDEX($A:$A,ROWS($A:$A))" in formula  # the rate used everywhere else
    assert 'GOOGLEFINANCE("CURRENCY:"&' in formula  # one that is not held: today's, Google's
    assert f"c={own}" in formula  # the base is never converted into itself
    assert 'c=""' in formula  # nor the empty cell
    assert formula.count("IFERROR(") >= 2  # no rate had: nothing, not an error
    assert ws[f"N{cell.row}"].value == title
