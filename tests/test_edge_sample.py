"""The second sample (`owlfolio build --edge-sample`): the cases no import has shown (#46).

Each expected value is worked out by hand from the sample's rows, with the
sum beside it, so a change in the model or in a row shows as a changed number.
"""

from __future__ import annotations

from datetime import date

import pytest
from openpyxl import Workbook

from owlfolio import sample
from owlfolio.reference import calculate
from owlfolio.sheet.digest import digest
from owlfolio.sheet.layout import In, Set
from owlfolio.sheet.lint import lint
from owlfolio.trades import Kind
from shared_builds import Builds

RESULT = calculate(sample.EDGE_TRADES)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("net_in", 28000000),  # 30,000,000 in, 2,000,000 withdrawn
        # 100,000 on the same-day sale, 149,900 on the sale of a code never bought, and
        # the day sold and bought back (#72): 300,000 unnumbered, 500,000 numbered; and
        # 100,000 of a return of capital beyond its cost (#75)
        ("realized", 1149900),
        ("income", 0),
        ("tax", 0),
        # None on the NVDA buy, whose dollars carry their cost (#47); then 3,000 dollars
        # sold at 1,450 with 2,520 held at 1,400: the 2,520 book 2,520 x (1,450 - 1,400),
        # and the 480 beyond the pool leave at their value, so they book none (#47). #49:
        # the yen back to won, 140,000 for a cost of 160,000 carried from the euros, -20,000.
        ("fx_gain", 106000),
    ],
)
def test_totals(name: str, expected: float) -> None:
    assert getattr(RESULT.totals, name) == pytest.approx(expected, abs=1e-6)


def test_cash() -> None:
    assert RESULT.cash == pytest.approx(
        {
            # less two buys of 1,000,000, and twice a day sold for 1,500,000 and bought
            # back for 1,400,000; and 140,000 for the yen (#49); then a fee of 3,000,
            # 1,500,000 of capital back and a buy of 8,000,000 (#75)
            "KRW": 17276900,
            "USD": -480,  # 3,000 bought, 480 spent, 3,000 sold
            "EUR": 270,  # 1,000 bought, 400 and 220 spent, 200 into yen, 90 back (#49)
            "JPY": 0,  # 30,000 bought with euros, 15,000 back to euros, 15,000 to won
        },
        abs=1e-6,
    )


def test_foreign_pool_won_costs() -> None:
    won_costs = {cur: p.basis_krw for cur, p in RESULT.pools.items() if cur != "KRW"}
    # EUR: 1,600,000 less 620 spent at 1,600 (608,000), less 200 into yen at 1,600
    # (320,000), plus the half of that cost the 90 back carry (160,000) (#49). JPY: none
    # left. USD: the 480 sold beyond the pool are owed at the sale's 1,450 (#47).
    assert won_costs == pytest.approx({"EUR": 448000, "JPY": 0, "USD": -480 * 1450}, abs=1e-6)


def test_an_exchange_between_foreign_currencies_carries_its_cost_and_books_no_gain() -> None:
    """#49: up to the row back to won no FX gain is booked; that row books -20,000."""
    before = calculate([t for t in sample.EDGE_TRADES if t.day < date(2026, 7, 6)])
    assert before.totals.fx_gain == 0
    assert before.pools["JPY"].basis_krw == pytest.approx(160000, abs=1e-6)
    assert before.pools["EUR"].basis_krw == pytest.approx(448000, abs=1e-6)


# (code, quantity, cost in its currency, cost in won)
POSITIONS = [
    # Same day: 20 held at a cost of 1,600,000, then 5 sold take a quarter of it.
    ("KRX:005930", 15, 1200000, 1200000),
    ("005930", 2, 160000, 160000),  # a holding of its own (#35)
    ("OWL:EUROFUND", 6, 620, 992000),  # in euros on both rows, written on the second
    ("KRX:035720", -3, 0, 0),  # sold, never bought
    # 4 bought at the dollars' average 1,400 (#47), 12 added by the split at no cost
    # (#75) The spin-off moves 20.26% of that cost out; its shares stay.
    ("NASDAQ:NVDA", 16, 382.752, 535852.8),
    # Sold and bought back on one day (#72). Unnumbered, the buy is counted first: 20 at
    # 2,400,000, so the sale takes 1,200,000 and books 300,000; 10 left at 1,200,000.
    # Then a reverse split takes 5 of the 10, at the same cost (#75).
    ("KRX:000660", 5, 1200000, 1200000),
    # Numbered, the sale comes first: it books 500,000, and the buy back is the cost left,
    # until a return of capital of 1,500,000 takes all of it (#75).
    ("KRX:035420", 10, 0, 0),
    # A demerger at 0.088 (#75): 91.2 of 100 shares and 91.2% of 8,000,000 stay.
    ("KRX:003550", 91.2, 7296000, 7296000),
    ("KRX:383800", 44, 704000, 704000),
    # The spun-off stock, then merged away whole into another.
    ("NASDAQ:OWLSPIN", 0, 0, 0),
    ("NASDAQ:OWLCO", 2, 97.248, 136147.2),
]


def test_positions() -> None:
    assert list(RESULT.positions) == [code for code, *_ in POSITIONS]
    for code, quantity, cost, cost_krw in POSITIONS:
        held = RESULT.positions[code]
        assert (held.quantity, held.cost, held.cost_krw) == pytest.approx(
            (quantity, cost, cost_krw), abs=1e-6
        ), code


def test_a_fee_and_a_transfer_leave_the_money_put_in_and_the_totals_alone() -> None:
    """#75: the transfer moves 5 of the 15 shares and their 400,000 of cost to the ISA."""
    assert RESULT.totals.fees == 3000
    assert RESULT.accounts["ISA"].quantity == {"KRX:005930": 5}
    assert RESULT.accounts[sample.GENERAL].quantity["KRX:005930"] == 10
    assert RESULT.moved_cost == pytest.approx(400000, abs=1e-6)


def test_no_dollars_are_held_when_the_split_comes() -> None:
    """With dollars held, a split that asked for a rate would find their average (#32)."""
    split = next(t for t in sample.EDGE_TRADES if t.kind is Kind.SPLIT)
    before = calculate([t for t in sample.EDGE_TRADES if t.day < split.day])
    assert split.code == "NASDAQ:NVDA"
    assert before.pools["USD"].units <= 0


@pytest.fixture(scope="module")
def built(builds: Builds) -> Workbook:
    return builds.book("ko", edge=True)


#: The check sheet's rows from row 5: (label, the value it compares the sheet against).
CHECKED = [
    ("넣은 돈 (원)", 28000000), ("실현손익 합계 (원)", 1149900), ("배당·이자 합계 (원)", 0),
    ("뗀 세금 합계 (원)", 0), ("실현 환차손익 합계 (원)", 106000),
    ("현금 EUR", 270), ("현금 JPY", 0), ("현금 KRW", 17276900), ("현금 USD", -480),
    ("외화 현금 원가 EUR (원)", 448000), ("외화 현금 원가 JPY (원)", 0),
    ("외화 현금 원가 USD (원)", -696000),
    ("KRX:005930 수량", 15), ("KRX:005930 원가", 1200000), ("KRX:005930 원가 (원)", 1200000),
    ("005930 수량", 2), ("005930 원가", 160000), ("005930 원가 (원)", 160000),
    ("OWL:EUROFUND 수량", 6), ("OWL:EUROFUND 원가", 620), ("OWL:EUROFUND 원가 (원)", 992000),
    ("KRX:035720 수량", -3), ("KRX:035720 원가", 0), ("KRX:035720 원가 (원)", 0),
    ("NASDAQ:NVDA 수량", 16), ("NASDAQ:NVDA 원가", 382.752),
    ("NASDAQ:NVDA 원가 (원)", 535852.8),
    ("KRX:000660 수량", 5), ("KRX:000660 원가", 1200000), ("KRX:000660 원가 (원)", 1200000),
    ("KRX:035420 수량", 10), ("KRX:035420 원가", 0), ("KRX:035420 원가 (원)", 0),
    ("KRX:003550 수량", 91.2), ("KRX:003550 원가", 7296000), ("KRX:003550 원가 (원)", 7296000),
    ("KRX:383800 수량", 44), ("KRX:383800 원가", 704000), ("KRX:383800 원가 (원)", 704000),
    ("NASDAQ:OWLSPIN 수량", 0), ("NASDAQ:OWLSPIN 원가", 0), ("NASDAQ:OWLSPIN 원가 (원)", 0),
    ("NASDAQ:OWLCO 수량", 2), ("NASDAQ:OWLCO 원가", 97.248),
    ("NASDAQ:OWLCO 원가 (원)", 136147.2),
    # The transfer's effects (#75): each account's quantity and the cost it carried.
    ("일반계좌 KRX:005930 수량", 10), ("ISA KRX:005930 수량", 5), ("옮긴 원가 합계 (원)", 400000),
]  # fmt: skip


def test_the_check_sheet_compares_against_these_values(built: Workbook) -> None:
    """What should happen: once imported, the check sheet says every item matches."""
    ws = built["검증"]
    last = 4 + len(CHECKED)
    assert [ws[f"A{r}"].value for r in range(5, last + 1)] == [label for label, _ in CHECKED]
    written = [ws[f"B{r}"].value for r in range(5, last + 1)]
    assert written == pytest.approx([value for _, value in CHECKED], abs=1e-4)
    assert ws[f"A{last + 1}"].value is None
    assert ',"모두 일치 (48개)",' in str(ws["A2"].value)
    assert f'COUNTIF(D5:D{last},"일치")=48' in str(ws["A2"].value)


#: The input sheet row of each case: (row, date, type, code, currency, quantity).
CASE_ROWS = {
    "two trades of one ticker on one day, the first": (
        8, date(2026, 3, 5), "매수", "KRX:005930", None, 10),
    "two trades of one ticker on one day, the second": (
        9, date(2026, 3, 5), "매도", "KRX:005930", None, 5),
    "a bare six-digit code": (10, date(2026, 3, 12), "매수", "005930", "KRW", 2),
    "a currency written on a lower row of the code": (
        13, date(2026, 5, 4), "매수", "OWL:EUROFUND", "EUR", 2),
    # #49: euros into yen, Buy currency with the euros in Currency.
    "an exchange between two foreign currencies": (
        14, date(2026, 5, 11), "외화 사기", "JPY", "EUR", 30000),
    "a sale of a code never bought": (15, date(2026, 6, 1), "매도", "KRX:035720", None, 3),
    "the same exchange from the other side": (
        16, date(2026, 6, 8), "외화 팔기", "JPY", "EUR", 15000),
    "the yen back to won": (18, date(2026, 7, 6), "외화 팔기", "JPY", "KRW", 15000),
    "a code that is its currency": (19, date(2026, 7, 13), "외화 사기", "EUR", "EUR", 100),
    "a withdrawal": (20, date(2026, 8, 3), "출금", None, "KRW", None),
    "a conversion larger than the dollars held": (
        21, date(2026, 9, 1), "외화 팔기", "USD", "KRW", 3000),
    "a foreign split with no rate": (22, date(2026, 10, 1), "분할", "NASDAQ:NVDA", None, 12),
    "a day sold and bought back, unnumbered: the sale": (
        25, date(2026, 11, 16), "매도", "KRX:000660", None, 10),
    "a day sold and bought back, unnumbered: the buy": (
        26, date(2026, 11, 16), "매수", "KRX:000660", None, 10),
    "a day sold and bought back, numbered: the sale": (
        27, date(2026, 11, 16), "매도", "KRX:035420", None, 10),
    "a day sold and bought back, numbered: the buy": (
        28, date(2026, 11, 16), "매수", "KRX:035420", None, 10),
    # #75: one row of each new type, and a reverse split.
    "a fee": (29, date(2026, 11, 23), "수수료", None, "KRW", None),
    "a transfer of shares": (30, date(2026, 11, 24), "옮기기", "KRX:005930", None, 5),
    "a return of capital beyond the cost": (
        31, date(2026, 11, 25), "자본 반환", "KRX:035420", None, None),
    "a reverse split": (32, date(2026, 11, 26), "분할", "KRX:000660", None, -5),
    "a demerger": (34, date(2026, 11, 30), "인적분할", "KRX:383800", "KRX:003550", 44),
    "a spin-off": (35, date(2026, 12, 1), "스핀오프", "NASDAQ:OWLSPIN", "NASDAQ:NVDA", 4),
    "a merger of the spun-off stock": (
        36, date(2026, 12, 2), "합병·종목 변경", "NASDAQ:OWLCO", "NASDAQ:OWLSPIN", 2),
}  # fmt: skip


@pytest.mark.parametrize("case", CASE_ROWS)
def test_each_case_is_on_its_input_row(built: Workbook, case: str) -> None:
    row, day, kind, code, currency, quantity = CASE_ROWS[case]
    ws = built["입력"]
    cols = (In.DAY, In.KIND, In.CODE, In.CUR, In.QTY)
    assert [ws[f"{col}{row}"].value for col in cols] == [day, kind, code, currency, quantity]


def test_the_rows_around_the_cases_leave_out_what_each_case_needs(built: Workbook) -> None:
    ws = built["입력"]
    assert ws[f"{In.CODE}10"].number_format == "@"  # the bare code keeps its zeros
    # The euro code's upper row writes no currency (no row writes a rate, #47).
    assert (ws[f"{In.CODE}12"].value, ws[f"{In.CUR}12"].value) == ("OWL:EUROFUND", None)
    assert ws["A37"].value is None  # 32 trades, rows 5 to 36
    assert ws[f"{In.TO_ACCOUNT}30"].value == "ISA"
    assert ws[f"{In.AMOUNT}35"].value == 0.2026  # the spin-off's ratio, as `20.26%` is stored


def test_only_the_second_day_sold_and_bought_back_is_numbered(built: Workbook) -> None:
    """#72: once without order numbers (the grey note shows on the sale) and once
    numbered, the sale first (no note; the gain of the sale first)."""
    ws = built["입력"]
    orders = [None] * 22 + [1, 2] + [None] * 8
    assert [ws[f"{In.ORDER}{r}"].value for r in range(5, 37)] == orders


def test_the_bare_codes_memo_says_it_is_another_holding(built: Workbook) -> None:
    """The message itself is a formula of the row, pinned in test_sheet_input.py."""
    assert "KRX:005930 과 다른 종목" in str(built["입력"][f"{In.MEMO}10"].value)


def test_its_settings_price_the_invented_code(built: Workbook) -> None:
    ws = built["설정"]
    cols = (Set.CODE, Set.NAME, Set.MANUAL)
    assert [ws[f"{col}5"].value for col in cols] == ["OWL:EUROFUND", "가상 유로 펀드", 105]
    assert [ws[f"{col}6"].value for col in cols] == ["NASDAQ:OWLCO", "가상 합병 회사", 60]


def test_only_the_input_settings_and_check_sheets_differ_from_the_first_sample(
    built: Workbook, builds: Builds
) -> None:
    """The same formulas read other rows: what the stored digests pin stays pinned."""
    first = builds.book("ko", sample=True)
    assert built.sheetnames == first.sheetnames
    differ = [t for t in built.sheetnames if digest(built[t]) != digest(first[t])]
    assert differ == ["입력", "설정", "검증"]


def test_a_code_below_zero_is_named_on_the_dashboard_alert_line(built: Workbook) -> None:
    """The sale of a code never bought leaves quantity -3 (#61): the alert line counts the
    holdings below zero, names the first three, and says where to look."""
    warning = str(built["환율과 목록"]["B34"].value)  # its kind's own cell (#300)
    holdings = "'보유 계산'!$F$5:INDEX('보유 계산'!$F:$F,ROWS('보유 계산'!$F:$F))"
    assert f'COUNTIF({holdings},"<0")>0' in warning
    assert "FILTER('보유 계산'!$A$5:" in warning
    assert "판 수량이 산 수량보다 많은 종목이 있습니다: " in warning
    assert "입력 시트에서 그 종목의 매수 줄이 빠졌는지 확인" in warning
    assert '" 외 "&(COUNTIF(' in warning  # more than three: the first three and a count


def test_the_holdings_sheet_says_which_codes_it_leaves_out(built: Workbook) -> None:
    ws = built["보유종목"]
    line = str(ws["B4"].value)  # under the totals row since #347
    assert "수량이 0보다 작아 아래 표와 보유 종목 수에 없는 종목: " in line
    assert line.startswith("=IF(COUNTIF(")
    assert '"<0")>0' in line
    assert "입력 시트에서 그 종목의 매수 줄이 빠졌는지 확인" in line
    assert "B4:P4" in {str(r) for r in ws.merged_cells.ranges}


def test_a_build_with_no_code_below_zero_says_nothing_either_way(builds: Builds) -> None:
    """The line is an empty string unless the count is above zero, so the first sample
    (no sale beyond a purchase) shows no new text."""
    ws = builds.book("ko", sample=True)["보유종목"]
    assert str(ws["B4"].value).startswith("=IF(COUNTIF(")
    assert str(ws["B4"].value).endswith(',"")')


def test_an_english_build_says_it_in_english(builds: Builds) -> None:
    wb = builds.book("en", edge=True)
    assert "More was sold than bought" in str(wb["Rates and lists"]["B34"].value)
    assert "Quantity below zero" in str(wb["Holdings"]["B4"].value)
    assert "입력 시트" not in str(wb["Holdings"]["B4"].value)


def test_the_first_samples_check_sheet_names_no_account(builds: Builds) -> None:
    """The transfer's lines come only with a transfer row (#75)."""
    labels = [str(c.value) for c in builds.book("ko", sample=True)["검증"]["A"]]
    assert "옮긴 원가 합계 (원)" not in labels
    assert not [x for x in labels if x.startswith(("일반계좌 ", "ISA "))]


def test_the_lint_finds_nothing_in_the_second_sample(built: Workbook) -> None:
    assert [str(p) for p in lint(built)] == []
