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
    assert {"B8:C8", "D8:E8", "B7:E7", "B6:E6"} <= merged  # the total card's four rows
    assert str(ws["B8"].value).endswith(f"&{base}")  # "Base currency: KRW", as before


@pytest.mark.parametrize("lang", LANGS)
def test_the_label_adds_the_total_in_the_pick_s_currency_at_todays_rate(
    builds: Builds, lang: str
) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        pick, total = layout.VIEW_CURRENCY.ref(), layout.TOTAL_KRW.ref()
        end = labels.DASHBOARD["view_end"]
        rates = layout.column(Sheet.CURRENCIES, layout.Cur.CODE, layout.CURRENCY_FIRST_ROW,
                              layout.Cur.RATE)  # fmt: skip
    label = str(ws["B6"].value)
    assert label.startswith("=")
    assert pick in label
    assert total in label  # today's total in the base, which the card shows
    assert rates.split("!")[0] in label  # the rate is the currency sheet's, as the totals use
    assert end in label
    assert "GOOGLEFINANCE" not in label


@pytest.mark.parametrize("lang", LANGS)
def test_cost_and_profit_are_not_converted(builds: Builds, lang: str) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        pick = layout.VIEW_CURRENCY.ref()
    for at in ("F6", "F7", "F8", "H6", "H7", "H8"):  # money in, and what was made
        assert pick not in str(ws[at].value)
