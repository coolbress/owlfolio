"""The dashboard shows today's total assets in another currency (#48, piece 5): beside the
total, a drop-down holds a placeholder (nothing shown) and the currencies the build lists but
the base; a pick puts "≈ 70,000 USD" and that it is today's rate on the total's label. Cost
and profit are not converted.

Seams: the built workbook saved and read back (the cells, their merges, the validation rule,
formula text). The numbers are computed in Google Sheets only, where the drop-down's staying
after an import is seen too.
"""

from __future__ import annotations

import pytest

from owlfolio.sheet import labels, layout
from owlfolio.sheet.labels import CURRENCIES, Sheet, language, sheet_name
from shared_builds import Builds

LANGS = ("ko", "en")
BASES = ("KRW", "USD", "JPY", "EUR")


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
def test_the_label_adds_the_total_in_the_pick_s_currency_at_todays_rate(
    builds: Builds, lang: str
) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        pick, total = layout.VIEW_CURRENCY.ref(), layout.TOTAL_KRW.ref()
        end = labels.DASHBOARD["view_end"]
        rate = layout.VIEW_RATE.ref()
    label = str(ws["B5"].value)
    assert label.startswith("=")
    assert pick in label
    assert total in label  # today's total in the base, which the card shows
    assert rate in label  # the pick's own rate, held or not (see the next test)
    assert "VLOOKUP" not in label  # not looked up among the held currencies' rates
    assert end in label
    assert "GOOGLEFINANCE" not in label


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


@pytest.mark.parametrize("lang", LANGS)
def test_cost_and_profit_are_not_converted(builds: Builds, lang: str) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        pick = layout.VIEW_CURRENCY.ref()
    for at in ("K5", "K6", "K8", "O5", "O6", "O8"):  # money in, and what was made
        assert pick not in str(ws[at].value)
