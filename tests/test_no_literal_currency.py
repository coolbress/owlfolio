"""No formula, validation list, conditional format or number format names a currency
outright (#38): a currency comes in through the base value or the currency a row names.

Seam: the built workbook saved and read back, searched as text. The strings inside
formulas are searched, without references, so `$A$5` is no dollar. Words
that look like money but are not: 원가 (cost), 원천 (withholding, as in 원천징수).

Allowed, each once and checked to be only that: the guess table in the holdings
calculation's currency column (`money.GUESSES`), the same table in the lists sheet's cell for
a typed benchmark ticker's currency (#48), and the currency drop-down's list
(`labels.currencies`). Allowed in named cells only: the dollar in today's rate and in the
past rates (#50) through it, and the other of the won and the yen where a rate is shown per
100 JPY (#47). A text pattern (a string starting with `^`) is searched without its closing
`$`, which ends the text.

The base's own code and Korean name are not searched: the words that name the base
come from `labels.in_base`, and text alone cannot tell them from a base written in by
hand. Building every base and finding no other currency is the evidence instead.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pytest
from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from owlfolio import markets
from owlfolio.money import BRIDGE, DECIMALS, GUESSES, PER_100
from owlfolio.sheet import layout
from owlfolio.sheet.labels import BASE_NAMES, DASHBOARD, Sheet, currencies, language, sheet_name
from shared_builds import Builds

MONEY = re.compile(r"KRW|USD|JPY|EUR|원|달러|유로|엔(?![가-힣])|엔화|[$₩¥€]")
STRING = re.compile(r'"((?:[^"]|"")*)"')
#: Not money: 원가, 원천, and a cell reference written as text (INDIRECT).
NOT_MONEY = re.compile(r"원가|원천|\$?[A-Z]{1,3}\$\d+|\$[A-Z]{1,3}\$?\d+")


@dataclass
class Built:
    wb: Workbook
    lang: str
    base: str

    def named(self, text: str) -> list[str]:
        """The currency words `text` holds that are not the base's own."""
        text = NOT_MONEY.sub("", text).replace(self.base, "")
        if self.lang == "ko":
            text = text.replace(BASE_NAMES[self.base], "")
        return MONEY.findall(text)

    def in_strings(self, formula: str) -> list[str]:
        # A text pattern's closing `$` ends the text; what the pattern names is searched.
        strings = (s.removesuffix("$") if s.startswith("^") else s
                   for s in STRING.findall(formula))  # fmt: skip
        return [word for s in strings for word in self.named(s)]


BUILDS = [("ko", "KRW"), ("en", "KRW"), ("ko", "USD"), ("en", "USD"), ("ko", "JPY"),
          ("en", "JPY"), ("ko", "EUR")]  # fmt: skip


@pytest.fixture(scope="module", params=BUILDS, ids=lambda b: "-".join(b))
def built(request: pytest.FixtureRequest, builds: Builds) -> Built:
    lang, base = request.param
    return Built(builds.read(lang, base=base), lang, base)


def guess_cell(built: Built) -> tuple[str, str]:
    with language(built.lang):
        return sheet_name(Sheet.HOLDINGS), f"{layout.Hold.CUR_OWN}{layout.HOLDING_FIRST_ROW}"


def test_no_formula_names_a_currency_but_the_guess_table(built: Built) -> None:
    found, guessed = {}, guess_cell(built)
    for ws in built.wb.worksheets:
        for c in (c for row in ws.iter_rows() for c in row):
            text = str(getattr(c.value, "text", c.value) or "")
            if text.startswith("=") and (words := built.in_strings(text)):
                found[(ws.title, c.coordinate)] = sorted(set(words))
    guesses = sorted({cur for _, cur in GUESSES} - {built.base})
    assert found.pop(guessed) == guesses
    with language(built.lang):  # a typed ticker's currency (#48): the same table, once more
        typed = (sheet_name(Sheet.LISTS), layout.BENCH_CUR.a1)
    assert found.pop(typed) == guesses
    with language(built.lang):  # the total in another currency (#48): its whole-amount places
        label = (sheet_name(Sheet.DASHBOARD), "B6")
    assert found.pop(label) == sorted(
        c for c, places in DECIMALS.items() if places == 0 and c != built.base
    )
    with language(built.lang):  # today's rate through the dollar (#47), in its own cells
        rates = sheet_name(Sheet.CURRENCIES)
    bridge = [] if built.base == BRIDGE else [BRIDGE]
    for r in range(layout.CURRENCY_FIRST_ROW, layout.CURRENCY_LAST_ROW + 1):
        assert found.pop((rates, f"{layout.Cur.VIA_USD}{r}"), []) == bridge
    with language(built.lang):  # past rates through the dollar (#50), one cell a currency
        past = sheet_name(Sheet.PAST_RATES)
    for slot in range(1, layout.CURRENCY_SLOTS):
        first = f"{layout.past_rate_cols(slot)[0]}{layout.PAST_RATES.first_row}"
        assert found.pop((past, first), []) == bridge
    # The won and the yen are shown per 100 JPY (#47): the other of the pair, where a rate
    # is shown, and only in a won or a yen build.
    pair = sorted(set(PER_100) - {built.base}) if built.base in PER_100 else []
    for cell in _shown_rates(built):
        assert found.pop(cell, []) == pair
    assert found == {}


def _shown_rates(built: Built) -> list[tuple[str, str]]:
    """The cells that show a rate the way that is 1 or more (#47)."""
    with language(built.lang):
        view, board = sheet_name(Sheet.CURRENCY_VIEW), sheet_name(Sheet.DASHBOARD)
    listed = layout.CURRENCY_LIST.rows
    cells = ["I3", "I4", "K3", "K4", *(f"G{9 + i}" for i in range(listed))]
    cells += [f"{c}{19 + i}" for i in range(listed - 1) for c in "EHI"]
    cells += [f"C{r}" for r in range(layout.CV_TREND_FIRST, layout.CV_LAST_ROW + 1)]
    # The market strip's rate (#48): its name, its price and its change.
    first = 2 + 3 * len(markets.strip(built.base))
    strip = [f"{get_column_letter(first)}3", f"{get_column_letter(first)}4",
             f"{get_column_letter(first + 1)}4"]  # fmt: skip
    return [(view, at) for at in cells] + [(board, "D18")] + [(board, at) for at in strip]


def test_no_list_rule_or_format_names_a_currency_but_the_currency_list(built: Built) -> None:
    listed = '"' + ",".join(currencies(built.base)) + '"'
    with language(built.lang):  # the rate line's drop-down (#48): Auto, then the others
        picked = '"' + ",".join([DASHBOARD["fx_auto"], *currencies(built.base)[1:]]) + '"'
    with language(built.lang):  # the total's drop-down (#48): the placeholder, then the others
        viewed = '"' + ",".join([DASHBOARD["view_off"], *currencies(built.base)[1:]]) + '"'
    found = []
    for ws in built.wb.worksheets:
        lists = [str(dv.formula1) for dv in ws.data_validations.dataValidation]
        rules = [f for cf in ws.conditional_formatting for r in cf.rules for f in r.formula or []]
        formats = {c.number_format for row in ws.iter_rows() for c in row}  # empty cells too
        found += [
            (ws.title, "list", f)
            for f in lists
            if f not in (listed, picked, viewed) and built.in_strings(f)
        ]
        found += [(ws.title, "rule", f) for f in rules if built.in_strings(f)]
        found += [(ws.title, "format", f) for f in formats if built.named(f)]
    assert found == []
