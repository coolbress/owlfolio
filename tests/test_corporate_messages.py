"""What the check column and the guide say of a merger, a spin-off and a demerger (#75).
Google Sheets is not run: the tests read the built formulas."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from owlfolio.sheet import layout
from owlfolio.sheet.context import Build, new_build
from owlfolio.sheet.labels import GUIDE, INPUT, Sheet, language
from owlfolio.sheet.layout import Check, In, Tx
from owlfolio.sheet.sheets import guide, inputs, trades
from shared_builds import Builds

CORPORATE = '((kc="merger")+(kc="spin_off")+(kc="demerger")>0)'
NOTES = ("corp_numbers_note", "corp_account_note", "corp_cost_note")


@pytest.fixture(params=["ko", "en"])
def sheet(request: pytest.FixtureRequest, builds: Builds) -> Iterator[Build]:
    with language(request.param):
        yield builds.alone(inputs.build)  # shared, read only


def test_the_check_names_what_a_corporate_action_lacks_in_order(sheet: Build) -> None:
    formula = str(sheet[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    keys = ("need_code", "need_old", "same_old", "need_qty", "need_given", "need_ratio",
            "bad_ratio", "old_not_held", "at_today", "fraction_end", "new_to")  # fmt: skip
    at = [formula.rindex(f'{INPUT[key]}"') for key in keys]
    assert at == sorted(at)
    # Each fits the check column.
    assert all(len(INPUT[key]) <= 31 for key in keys)
    # A corporate action's Currency is its old stock: no "unknown currency" for such a row.
    assert f'*(1-{CORPORATE})>0,"{INPUT["need_currency"]}",' in formula


def test_the_demerger_fraction_is_a_grey_note(sheet: Build) -> None:
    end = INPUT["fraction_end"]
    rules = [
        rule.formula[0]
        for entry in sheet[Sheet.INPUT].conditional_formatting
        for rule in entry.rules
        if rule.formula
    ]
    assert any(f'="{end}"' in rule and INPUT["at_today"] in rule for rule in rules)


def test_the_fraction_is_exact_and_a_bare_old_code_is_named(sheet: Build) -> None:
    formula = str(sheet[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    # A Sell of the part shown must leave a whole number: not rounded to fewer places.
    assert "ROUND(l-INT(l),8)" in formula
    # A number in Currency lost its zeros: the hint the Code column gets, with them back.
    old = f"TRIM({inputs.box(In.CUR)})"
    hint = f'"{INPUT["bare_code_start"]}KRX:"&IFERROR(TEXT(VALUE({old}),"000000"),"")'
    assert f'IF({CORPORATE}*REGEXMATCH({old}&"","^[0-9]{{1,6}}$")>0,{hint}' in formula
    # Held or not is said for any date the holdings order can read (`trades.order_key`).
    assert f"IFERROR(ISNUMBER(INT({inputs.box(In.DAY)}))*1,0)" in formula


def test_a_row_with_no_date_number_is_no_action() -> None:
    # A date typed as text has no holdings order, and its error would reach later actions.
    _, body, _ = trades._corporate()
    assert f"*ISNUMBER({trades.c(Tx.HOLD_ORDER)})" in body


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_guide_explains_the_corporate_actions_after_the_return_of_capital(lang: str) -> None:
    with language(lang):
        ctx = new_build()
        guide.build(ctx)
        ws = ctx[Sheet.GUIDE]
        texts = [ws[f"C{r}"].value for r in range(1, layout.GD_LAST_ROW + 1)]
        first = texts.index(GUIDE["roc_note"]) + 1
        assert texts[first : first + 3] == [GUIDE[key] for key in NOTES]
