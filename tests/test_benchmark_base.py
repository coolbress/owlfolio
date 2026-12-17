"""The chosen index's change is shown in the base currency (#48, piece 3): the change of the
index's price, times the pair's rate today over the pair's rate on the first trade day. When
the pair gives no past rate, or the index's currency is unknown, the index's change is shown
as it is and its currency is the label.

Seams: the ticker table (`owlfolio.markets`), `owlfolio.money`, the built workbook saved and
read back (formula text, labels), and `contract.describe()`. Formulas give values in Google
Sheets only; the past rates and closes the formulas ask for were seen there (2026-12-12).
"""

from __future__ import annotations

import pytest

from owlfolio import markets, money
from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, language, sheet_name
from owlfolio.sheet.sheets import contract
from owlfolio.sheet.sheets.guide import PAD_PX, WIDTH_PX, _pixels
from shared_builds import Builds

#: The currency each listed index is quoted in.
CURRENCIES = {"S&P 500": "USD", "NASDAQ": "USD", "Dow": "USD", "VT": "USD", "KOSPI": "KRW",
              "Nikkei 225": "JPY", "TOPIX": "JPY", "Euro Stoxx 50": "EUR", "DAX": "EUR",
              "CAC 40": "EUR"}  # fmt: skip


def test_each_listed_index_has_the_currency_it_is_quoted_in() -> None:
    assert {name: cur for name, _, cur in markets.BENCHMARKS} == CURRENCIES
    assert set(CURRENCIES.values()) <= set(money.BASES)


def test_a_typed_ticker_s_currency_is_guessed_as_a_holding_s_is() -> None:
    text = money.guess_formula("x")
    assert text.count("REGEXMATCH") == len(money.GUESSES)
    positions = [text.index(f'"{pattern}"') for pattern, _ in money.GUESSES]
    assert positions == sorted(positions)  # the first pattern that matches wins
    assert text.endswith('""' + ")" * len(money.GUESSES))  # none: no currency


@pytest.fixture(scope="module", params=["ko", "en"])
def lang(request: pytest.FixtureRequest) -> str:
    return str(request.param)


def test_the_change_is_the_price_change_times_the_pair_s_rate_change(
    builds: Builds, lang: str
) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.LISTS)]
        change, cur, rate = layout.BENCH_CHANGE, layout.BENCH_CUR, layout.BENCH_FX
        base, day = layout.BASE.ref(), layout.FIRST_DAY
    ratio = str(ws[rate.a1].value)
    assert ratio.count("GOOGLEFINANCE") == 2  # today's rate, and the one on the first day
    assert '"CURRENCY:"' in ratio
    assert base in ratio
    assert f"${cur.col}${cur.row}" in ratio
    assert ratio.count('"close"') == 1
    assert f"${day.col}${day.row}" in ratio
    formula = str(ws[change.a1].value)
    assert formula.count("GOOGLEFINANCE") == 2  # the index's price now, and its close then
    assert f"${rate.col}${rate.row}" in formula  # a missing rate leaves the index's own change


def test_the_currency_comes_from_the_table_then_from_the_guess(builds: Builds, lang: str) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.LISTS)]
        formula = str(ws[layout.BENCH_CUR.a1].value)
        table_ref = layout.BENCHMARKS.ref()
    assert table_ref in formula
    assert ",3,FALSE)" in formula
    assert formula.count("REGEXMATCH") == len(money.GUESSES)


def test_the_card_names_how_the_number_is_shown(builds: Builds, lang: str) -> None:
    wb = builds.read(lang)
    with language(lang):
        dash, perf = wb[sheet_name(Sheet.DASHBOARD)], wb[sheet_name(Sheet.PERFORMANCE)]
        lists = wb[sheet_name(Sheet.LISTS)]
        note, base = layout.BENCH_NOTE.ref(), layout.BASE.ref()
        cell = layout.BENCH_NOTE.a1
    assert str(dash["M40"].value).startswith("=")
    assert note in str(dash["M40"].value)
    assert note in str(perf["K5"].value)
    text = str(lists[cell].value)
    cur, fx = layout.BENCH_CUR, layout.BENCH_FX
    assert f"${cur.col}${cur.row}" in text
    assert f"${fx.col}${fx.row}" in text
    assert base in text


REASONS = {"ko": ("지난 종가 없음", "지금 시세 없음"), "en": ("no past close", "no price now")}
#: The footnote's standing words, after a reason and before how a number is shown (#498).
ONLY = {"ko": "벤치마크는 배당을 뺀 값", "en": "Benchmark leaves dividends out"}


def test_with_a_trade_and_no_change_the_cards_say_why(builds: Builds, lang: str) -> None:
    """#408: no past close, or a past close and no price now; nothing without a trade. The
    dashboard's footnote puts the reason before its standing words (#498)."""
    (no_close, no_price), only = REASONS[lang], ONLY[lang]
    wb = builds.read(lang)
    with language(lang):
        dash, perf = wb[sheet_name(Sheet.DASHBOARD)], wb[sheet_name(Sheet.PERFORMANCE)]
        lists = wb[sheet_name(Sheet.LISTS)]
        note, change, name = (c.ref() for c in (layout.BENCH_NOTE, layout.BENCH_CHANGE,
                                                layout.BENCH_NAME))  # fmt: skip
        here, day = (f"${c.col}${c.row}" for c in (layout.BENCH_CHANGE, layout.FIRST_DAY))
    text = str(lists[layout.BENCH_NOTE.a1].value)
    assert text.startswith(f'=IF({here}="",IF({day}="","",IF(IFERROR(INDEX(GOOGLEFINANCE(')
    assert f'"close",{day},{day}+7),2,2),0)>0,"{no_price}","{no_close}")),IF(' in text
    assert dash["M40"].value == (f'=IF({note}="","{only}",IF({change}="",{note}&" · {only}",'
                                 f'"{only} · "&{note}))')  # fmt: skip
    assert perf["K5"].value == (f'=IF({note}="",{name},IF({change}="","",{name}&" · ")&{note})')


def test_the_reason_shows_whole_on_both_cards(builds: Builds, lang: str) -> None:
    wb = builds.read(lang)
    with language(lang):
        dash, perf = wb[sheet_name(Sheet.DASHBOARD)], wb[sheet_name(Sheet.PERFORMANCE)]
    for ws, at, cols, after in ((dash, "M40", "MNOPQRSTUVWXY", f" · {ONLY[lang]}"),
                                (perf, "K5", "KL", "")):  # fmt: skip
        room = sum(ws.column_dimensions[c].width for c in cols) * WIDTH_PX
        for reason in REASONS[lang]:
            assert _pixels(reason + after, ws[at].font.sz) + PAD_PX <= room


def test_the_guide_says_the_index_leaves_out_dividends(lang: str) -> None:
    from owlfolio.sheet import labels

    with language(lang):
        line = dict(labels.GUIDE_SHEETS)[sheet_name(Sheet.PERFORMANCE)]
    assert ("배당" in line) if lang == "ko" else ("dividend" in line)


def test_the_name_keeps_its_place_and_now_holds_the_number_the_card_shows() -> None:
    described = contract.describe()
    names = described["names"]
    assert isinstance(names, dict)
    assert described["version"] == contract.CONTRACT_VERSION == 8
    about = str(names["owl_benchmark_change"]["about"])
    assert "base currency" in about  # converted
    assert "own currency" in about  # or, with no past rate, the index's
    assert {"owl_benchmark_name"} <= set(names)
