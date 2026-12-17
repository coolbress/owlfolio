"""The currency view ("통화·환전") equals the old builder's, blank and sample."""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from old_build import KINDS, built_digest, stored_digest
from owlfolio.money import base_currency
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import CURRENCY_VIEW, DASHBOARD, Sheet, language, sheet_name
from owlfolio.sheet.layout import Cur
from owlfolio.sheet.refs import sheet
from owlfolio.sheet.sheets import currency_view, dashboard
from shared_builds import Builds


@pytest.mark.parametrize("kind", KINDS)
def test_currency_view_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(currency_view.build, Sheet.CURRENCY_VIEW, kind, tmp_path)
    assert built == stored_digest(Sheet.CURRENCY_VIEW, kind)


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_rate_card_names_the_exchange_its_rate_comes_from(lang: str) -> None:
    """#112's Google Sheets check: the rate card said "구글 금융 환율" under a rate taken
    from an exchange row. It says "2026-06-01 환전의 환율" then, as the rate trend does,
    and that fits the card (Hangul counted twice, a column's width less one each side)."""
    with language(lang):
        ctx = new_build()
        currency_view.build(ctx)
        ws, words = ctx[Sheet.CURRENCY_VIEW], dict(CURRENCY_VIEW)
    sub = str(ws["I5"].value)
    assert f'="","{words["rate_sub"]}",TEXT(' in sub
    assert sub.endswith(f'"yyyy-mm-dd")&"{words["trade_rate"]}")')
    shown = "2026-06-01" + words["trade_rate"]
    card = sum(ws.column_dimensions[c].width for c in "IJ")
    assert _width(shown) <= card - 2, shown


@pytest.mark.parametrize(("base", "per_100"), [("KRW", True), ("JPY", True), ("USD", False)])
def test_the_trend_title_names_100_jpy_only_where_it_applies(base: str, per_100: bool) -> None:
    """A dollar build holding yen shows "1 USD = 150.00 JPY": its title says no 100 JPY."""
    with base_currency(base):  # as `build_workbook` builds
        ctx = new_build(base=base)
        currency_view.build(ctx)
    title = str(ctx[Sheet.CURRENCY_VIEW]["B26"].value)
    assert title.startswith(CURRENCY_VIEW["trend"])
    assert ("100 JPY" in title) is per_100


def _col(col: str, calc: str = "통화 계산") -> str:
    """Column `col` of the currency sheet from its first currency row to the end."""
    return f"'{calc}'!${col}$5:INDEX('{calc}'!${col}:${col},ROWS('{calc}'!${col}:${col}))"


def _ranks(calc: str = "통화 계산") -> str:
    return _col(layout.Cur.RANK, calc)


def _nth(col: str, k: int, calc: str = "통화 계산") -> str:
    """`col` of the currency ranked `k` (#258): the base first, then by value; "" when none."""
    return f'IFERROR(INDEX({_col(col, calc)},MATCH({k},{_ranks(calc)},0)),"")'


#: Holding more currencies than the tables show (#150): those ranked sixth and after (#258).
REST = f'COUNTIF({_ranks()},">=6")>1'


def _other(summed: str, sixth: str) -> str:
    """A last-row cell: `summed` with more than six currencies, else the sixth's own."""
    return f"=IF({REST},{summed},{sixth})"


def _sum(col: str) -> str:
    return _other(f'SUMIF({_ranks()},">=6",{_col(col)})', _nth(col, 6))


def test_the_by_currency_table_s_last_row_sums_the_currencies_not_shown(builds: Builds) -> None:
    """#150: value and share are summed; stocks and cash, each in its own currency, and the
    rate are empty. With six currencies or fewer the row is the sixth currency's, as before.
    #258: the currencies not shown are the smallest, those ranked sixth and after."""
    ws = builds.read("ko")["통화·환전"]
    assert ws["H14"].value == _sum("F")
    assert ws["J14"].value == _sum("H")
    assert ws["C14"].value == _other('""', _nth("B", 6))
    assert ws["E14"].value == _other('""', _nth("C", 6))
    assert str(ws["G14"].value).startswith(f'=IF({REST},"",')
    assert ws["J15"].value == "=SUM(J9:J14)"
    # The rows above are one currency each, in rank order: the base first.
    assert [ws[f"B{9 + i}"].value for i in range(5)] == [f"={_nth('A', 1 + i)}" for i in range(5)]


def test_the_exchanges_table_s_last_row_sums_only_amounts_in_the_base(builds: Builds) -> None:
    """#150: spent, received and the two FX gains are summed; foreign amounts, rates and the
    comparison are empty. #258: the foreign currencies in rank order, from the second."""
    ws = builds.read("ko")["통화·환전"]
    for at, col in (("D23", "O"), ("G23", "R"), ("K23", "T"), ("M23", "J")):
        assert ws[at].value == _sum(col), at
    for at in ("C23", "E23", "F23", "H23", "I23", "J23", "L23"):
        assert str(ws[at].value).startswith(f'=IF({REST},"",'), at
    assert [ws[f"B{19 + i}"].value for i in range(4)] == [f"={_nth('A', 2 + i)}" for i in range(4)]
    assert ws["C19"].value == f"={_nth('N', 2)}"


def test_the_rate_trends_and_the_dashboard_follow_the_same_rank(builds: Builds) -> None:
    """#258: the rate trend table names the foreign currencies as the exchanges table does,
    and the dashboard's currency block the first five as the by-currency table does."""
    wb = builds.read("ko")
    view, dash = wb["통화·환전"], wb["대시보드"]
    first = layout.CV_TREND_FIRST
    assert [view[f"B{first + i}"].value for i in range(5)] == [
        f"={_nth('A', 2 + i)}" for i in range(5)
    ]
    assert _nth("E", 2) in str(view[f"E{first}"].value)  # the rate of the same currency
    assert _nth("AB", 2) in str(view[f"F{first}"].value)  # and its exchange's day
    # The dashboard's list is by share, from the currency sheet's codes and shares (#498).
    here = sheet(sheet_name(Sheet.CURRENCIES))
    first, last = layout.CURRENCY_FIRST_ROW, layout.CURRENCY_LAST_ROW
    codes, shares = (f"{here}${c}${first}:${c}${last}" for c in (Cur.CODE, Cur.SHARE))
    held = (f'SORT(FILTER(HSTACK({codes},{shares}),{codes}<>"",ISNUMBER({shares}),'
            f"ROUND({shares},6)<>0),2,FALSE)")  # fmt: skip
    for i in range(4):
        assert dash[f"W{55 + i}"].value == f'=IFERROR(INDEX({held},{i + 1},1),"")'
        assert f"INDEX({held},{i + 1},2)" in str(dash[f"X{55 + i}"].value)
    # The fifth row is the rest together when there are more than five.
    assert f'IF(IFERROR(ROWS({held}),0)>5,"' in str(dash["W59"].value)
    assert f"SUM({shares})-SUM(ARRAY_CONSTRAIN(" in str(dash["X59"].value)


def test_nothing_on_the_view_reads_a_currency_row_by_position(builds: Builds) -> None:
    """#258: every currency the view shows is found through the rank, so no cell names a
    currency sheet row directly; the cards read fixed cells (L5, M5) only."""
    ws = builds.read("ko")["통화·환전"]
    rows = range(layout.CURRENCY_FIRST_ROW, layout.CURRENCY_LAST_ROW + 1)
    direct = [f"'통화 계산'!{c}{r}" for c in ("A", "B", "C", "E", "F", "H", "N") for r in rows]
    found = [(c.coordinate, d) for row in ws.iter_rows() for c in row for d in direct
             if d in str(c.value)]  # fmt: skip
    assert found == []


@pytest.mark.parametrize(
    ("lang", "sheet", "calc", "few", "many"),
    [
        ("ko", "통화·환전", "통화 계산", '"그 밖 · "&', '"그 밖 · "&other_n&"개 통화"'),
        ("en", "Currencies", "Currency calc", '"Other · "&', '"Other · "&other_n&" currencies"'),
    ],
)
def test_the_last_row_names_up_to_three_codes_else_how_many(
    lang: str, sheet: str, calc: str, few: str, many: str, builds: Builds
) -> None:
    """#150: `그 밖 · GBP CHF SGD`, from four on `그 밖 · 4개 통화`; both tables alike, and
    the codes come from the currency sheet."""
    ws = builds.read(lang)[sheet]
    ranks, past = _ranks(calc), f"{_ranks(calc)}>=6"
    # The codes grouped, largest first (#258).
    codes = f"SORT(FILTER({_col('A', calc)},{past}),FILTER({ranks},{past}),TRUE)"
    expected = (
        f'=LET(other_n,COUNTIF({ranks},">=6"),IF(other_n>1,IF(other_n>3,{many},'
        f'{few}TEXTJOIN(" ",TRUE,{codes})),{_nth("A", 6, calc)}))'
    )
    assert ws["B14"].value == expected
    assert ws["B23"].value == expected
    # The longest of each fits column B (Hangul counted twice, one off each side).
    word = few.strip('&"')
    for shown in (f"{word} GBP CHF SGD", many.replace("&other_n&", "11").replace('"', "")):
        assert _width(shown) <= ws.column_dimensions["B"].width - 2, shown


def _width(text: str) -> int:
    """Characters, Hangul counted twice."""
    return sum(2 if unicodedata.east_asian_width(ch) == "W" else 1 for ch in text)


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_rates_with_both_codes_fit_where_they_are_shown(lang: str) -> None:
    """#47: "1 USD = 1,400.00 KRW", the won and the yen per 100 JPY. The longest pair
    (100 JPY, an amount up to 9,999.99) fits the cards' labels, the trend rows' C:D and the
    dashboard's FX sentence, a column's width less one each side."""
    with language(lang):
        ctx = new_build()
        currency_view.build(ctx)
        dashboard.build(ctx)
        view, board = ctx[Sheet.CURRENCY_VIEW], ctx[Sheet.DASHBOARD]
        words, said = dict(CURRENCY_VIEW), dict(DASHBOARD)

    def room(ws: Worksheet, cols: str) -> float:
        return sum(ws.column_dimensions[c].width for c in cols) - 2

    for at in ("G8", "E18", "H18", "I18"):  # the headings over a rate, each line in a column
        lines = str(view[at].value).split("\n")
        assert [w for w in lines if _width(w) > room(view, at[0])] == [], lines
    pair = words["pair"].format(n=100, a="JPY", b="KRW")
    for at in (words["rate_now_at"], words["avg_at"]):
        assert _width(at + pair) <= room(view, "IJ"), at + pair
    assert '&" = "&TEXT(' in str(view[f"C{layout.CV_TREND_FIRST}"].value)
    assert _width("100 JPY = 9,999.99 KRW") <= room(view, "CD")
    sentence = (said["fx_share"] + "100.0%" + said["is"]
                + said["fx_rate"].format(n=100, a="JPY", b="KRW", avg="9,999.99", now="9,999.99")
                + "+99.9%" + said["fx_end"])  # fmt: skip
    assert _width(sentence) <= room(board, "EFGHIJKLMNOPQRSTUVWXY"), sentence


@pytest.mark.parametrize(("lang", "width"), [("ko", 14), ("en", 12)])
def test_the_realised_fx_heading_fits_its_column(lang: str, width: float) -> None:
    """#146: `실현 환차손익` is a syllable longer than `실현 환차익` and was cut in K, 12
    wide. Each line of the Korean exchanges table's K heading fits the column, a Hangul
    syllable taken as 13 pixels (`test_language`); English, whose headings
    `test_every_english_heading_shows_whole` measures, keeps its 12."""
    from test_language import CHAR_PX, HANGUL_PX, PAD_PX, WIDTH_PX

    with language(lang):
        ctx = new_build()
        currency_view.build(ctx)
        ws = ctx[Sheet.CURRENCY_VIEW]
    assert ws.column_dimensions["K"].width == width
    for line in str(ws["K18"].value).split("\n") if lang == "ko" else []:
        px = sum(HANGUL_PX if unicodedata.east_asian_width(ch) == "W" else CHAR_PX
                 for ch in line) + PAD_PX  # fmt: skip
        assert px <= width * WIDTH_PX, line
