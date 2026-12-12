"""The dashboard's average-rate line and the currency sheet's rate cards follow the foreign
currency the person picks (#48, piece 4): a drop-down on the dashboard with `Auto (largest
foreign currency)` first, then the currencies the build lists; Auto is the default, and a
currency picked and then sold out behaves as Auto.

Seams: the built workbook saved and read back (the choice cell, its validation rule, the
currency sheet's cells and formulas, the views' formulas). Which currency is held, and the
values shown, are computed in Google Sheets only; whether the drop-down is still there after
the xlsx is converted is seen there too.
"""

from __future__ import annotations

import pytest

from owlfolio.sheet import labels, layout
from owlfolio.sheet.labels import CURRENCIES, Sheet, language, sheet_name
from shared_builds import Builds

LANGS = ("ko", "en")
BASES = ("KRW", "USD", "JPY", "EUR")


def _book(builds: Builds, lang: str, base: str):  # type: ignore[no-untyped-def]
    return builds.read(lang, base=base)


@pytest.mark.parametrize("base", BASES)
@pytest.mark.parametrize("lang", LANGS)
def test_the_choice_cell_holds_auto_and_a_list_written_into_its_rule(
    builds: Builds, lang: str, base: str
) -> None:
    wb = _book(builds, lang, base)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        cell = layout.CURRENCY_CHOICE
        auto = labels.DASHBOARD["fx_auto"]
        others = [c for c in CURRENCIES if c != base]
    assert ws[cell.a1].value == auto
    rules = [dv for dv in ws.data_validations.dataValidation if cell.a1 in str(dv.sqref)]
    assert len(rules) == 1
    rule = rules[0]
    assert rule.type == "list"
    assert str(rule.formula1) == '"' + ",".join([auto, *others]) + '"'  # not a range
    assert base not in others
    assert rule.showErrorMessage  # a currency the list does not hold is refused


@pytest.mark.parametrize("lang", LANGS)
def test_the_chosen_currency_is_the_pick_when_held_else_the_largest(
    builds: Builds, lang: str
) -> None:
    wb = _book(builds, lang, "KRW")
    with language(lang):
        ws = wb[sheet_name(Sheet.CURRENCIES)]
        chosen = layout.CHOSEN_FOREIGN
        pick = layout.CURRENCY_CHOICE.ref()
        top_ref = layout.TOP_FOREIGN.ref()
        base_ref = layout.BASE.ref()
    formula = str(ws[chosen.a1].value)
    assert pick in formula
    assert formula.count("FILTER(") == 2  # the held foreign codes, to match against and to take
    assert f"<>{base_ref}" in formula  # the base is never a foreign currency
    assert top_ref in formula  # what Auto, an empty cell or a sold-out pick gives
    assert formula.startswith("=IFERROR(")  # Auto, an empty cell, a sold-out pick: the largest
    assert "MATCH(" in formula


@pytest.mark.parametrize("lang", LANGS)
def test_the_rate_line_and_the_cards_follow_the_chosen_currency(builds: Builds, lang: str) -> None:
    wb = _book(builds, lang, "KRW")
    with language(lang):
        chosen = layout.CHOSEN_FOREIGN.ref()
        top = layout.TOP_FOREIGN.ref()
        dash, view = wb[sheet_name(Sheet.DASHBOARD)], wb[sheet_name(Sheet.CURRENCY_VIEW)]
        row = layout.SIGNALS.first_row + 3
    formulas = [dash[f"D{row}"].value, dash[f"C{row}"].value]
    formulas += [view[at].value for at in ("I3", "I4", "K3", "K4")]
    for formula in formulas:
        assert chosen in str(formula)
        assert top not in str(formula)


@pytest.mark.parametrize("lang", LANGS)
def test_the_market_strip_s_rate_stays_the_largest_currency(builds: Builds, lang: str) -> None:
    wb = _book(builds, lang, "KRW")
    with language(lang):
        top = layout.TOP_FOREIGN.ref()
        dash = wb[sheet_name(Sheet.DASHBOARD)]
    assert top in str(dash["K3"].value)  # the strip's rate place (the won has three indexes)


@pytest.mark.parametrize("lang", LANGS)
def test_the_choice_is_labelled_beside_it(builds: Builds, lang: str) -> None:
    wb = _book(builds, lang, "KRW")
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        label = labels.DASHBOARD["fx_choice"]
        cell = layout.CURRENCY_CHOICE
    assert any(c.value == label for c in ws[cell.row])
