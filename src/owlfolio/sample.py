"""The invented example trades the example builds write, and their settings.

`--sample` writes `TRADES`, the old prototype's values with each buy's and
sale's price per share written as its total (quantity times price, #47) and
each exchange's rate as the won paid or received (quantity times rate), and no
trade rate on any row: a foreign row is valued from the dollars held (#47);
`--edge-sample` writes `EDGE_TRADES`. In each build the check sheet compares
the sheet's formulas against `owlfolio.reference` run over its rows.
"""

from __future__ import annotations

import hashlib
from dataclasses import replace
from datetime import date
from typing import NamedTuple

from .trades import Kind, Trade

GENERAL, ISA, PENSION = "일반계좌", "ISA", "연금저축"

TRADES: tuple[Trade, ...] = (
    Trade(date(2026, 1, 5), GENERAL, Kind.DEPOSIT, None, "KRW", None, 20000000, None, None,
          "예시 (파란 칸을 지우고 씁니다)"),
    Trade(date(2026, 1, 12), GENERAL, Kind.BUY, "KRX:005930", None, 50, 3550000, 530, None,
          "예시"),
    Trade(date(2026, 1, 20), GENERAL, Kind.FX_BUY, "USD", "KRW", 5000, 7250000, None, None,
          "예시: 5,000달러를 1,450원에 삼"),
    Trade(date(2026, 2, 3), GENERAL, Kind.BUY, "NASDAQ:AAPL", None, 10, 2285, 0.5, None, "예시"),
    Trade(date(2026, 3, 9), GENERAL, Kind.BUY, "NASDAQ:NVDA", None, 15, 1819.5, 0.4, None, "예시"),
    Trade(date(2026, 4, 14), ISA, Kind.BUY, "KRX:000660", None, 8, 1584000, 240, None, "예시"),
    Trade(date(2026, 5, 15), GENERAL, Kind.FX_BUY, "USD", "KRW", 4000, 5752000, None, None,
          "예시"),
    Trade(date(2026, 5, 20), PENSION, Kind.BUY, "NYSEARCA:SCHD", None, 40, 1096, 0.3, None,
          "예시"),
    Trade(date(2026, 6, 10), GENERAL, Kind.DEPOSIT, None, "KRW", None, 5000000, None, None,
          "예시"),
    Trade(date(2026, 6, 18), GENERAL, Kind.BUY, "KRX:005930", None, 30, 2055000, 310, None,
          "예시"),
    Trade(date(2026, 7, 22), GENERAL, Kind.BUY, "NASDAQ:QQQ", None, 5, 2560, 0.6, None, "예시"),
    Trade(date(2026, 8, 27), GENERAL, Kind.SELL, "NASDAQ:NVDA", None, 5, 714, 0.3, None, "예시"),
    Trade(date(2026, 9, 15), PENSION, Kind.DIVIDEND, "NYSEARCA:SCHD", None, None, 10.2, 1.53, None,
          "예시: 뗀 세금은 수수료·세금 칸"),
    Trade(date(2026, 10, 21), GENERAL, Kind.SELL, "KRX:005930", None, 20, 1484000, 3100, None,
          "예시"),
    Trade(date(2026, 10, 28), GENERAL, Kind.FX_SELL, "USD", "KRW", 500, 731000, None, None,
          "예시: 500달러를 1,462원에 팖"),
    Trade(date(2026, 11, 10), GENERAL, Kind.BUY, "NASDAQ:AAPL", None, 5, 1180.5, 0.4, None, "예시"),
    Trade(date(2026, 11, 20), GENERAL, Kind.INTEREST, None, "KRW", None, 12400, None, None,
          "예시: 예탁금 이자"),
)  # fmt: skip


#: The second sample, `--edge-sample`: invented rows holding the cases no import has
#: shown (#46). No row's won value depends on today's rate, and no code's currency on
#: Google Finance's answer where the two could differ, so the check sheet's values hold
#: whenever it is opened. A row's memo says which case it is.
EDGE_TRADES: tuple[Trade, ...] = (
    Trade(date(2026, 2, 2), GENERAL, Kind.DEPOSIT, None, "KRW", None, 30000000, None, None,
          "확인용 예시"),
    Trade(date(2026, 2, 3), GENERAL, Kind.FX_BUY, "USD", "KRW", 3000, 4200000, None, None,
          "확인용 예시"),
    Trade(date(2026, 2, 10), GENERAL, Kind.BUY, "KRX:005930", None, 10, 700000, None, None,
          "확인용 예시"),
    Trade(date(2026, 3, 5), GENERAL, Kind.BUY, "KRX:005930", None, 10, 900000, None, None,
          "같은 날 두 거래 1: 먼저 삼"),
    Trade(date(2026, 3, 5), GENERAL, Kind.SELL, "KRX:005930", None, 5, 500000, None, None,
          "같은 날 두 거래 2: 그다음 팖"),
    # The won is written: a bare code no longer implies it, and what Google Finance
    # answers for it is not known.
    Trade(date(2026, 3, 12), GENERAL, Kind.BUY, "005930", "KRW", 2, 160000, None, None,
          "여섯 자리 종목코드: KRX:005930 과 다른 종목"),
    Trade(date(2026, 4, 1), GENERAL, Kind.FX_BUY, "EUR", "KRW", 1000, 1600000, None, None,
          "확인용 예시"),
    # An invented code: Google Finance knows no such ticker, so only the written
    # currency can make it euros.
    Trade(date(2026, 4, 6), GENERAL, Kind.BUY, "OWL:EUROFUND", None, 4, 400, None, None,
          "통화를 안 적은 줄"),
    Trade(date(2026, 5, 4), GENERAL, Kind.BUY, "OWL:EUROFUND", "EUR", 2, 220, None, None,
          "아래 줄에만 적은 통화: 위 줄도 EUR"),
    # #49 (decided 2026-12-06): euros into yen and half back, each row carrying its cost
    # (200 of 380 euros at 1,600: 320,000; half of it comes back into the euros); then
    # the rest of the yen to won, which books the FX gain or loss once: 140,000 - 160,000.
    Trade(date(2026, 5, 11), GENERAL, Kind.FX_BUY, "JPY", "EUR", 30000, 200, None, None,
          "외화끼리 환전: 유로로 엔 사기"),
    Trade(date(2026, 6, 1), GENERAL, Kind.SELL, "KRX:035720", None, 3, 150000, 100, None,
          "산 적 없는 종목 매도"),
    Trade(date(2026, 6, 8), GENERAL, Kind.FX_SELL, "JPY", "EUR", 15000, 90, None, None,
          "외화끼리 환전 (반대 방향): 원가가 유로로 돌아옴"),
    Trade(date(2026, 6, 15), GENERAL, Kind.BUY, "NASDAQ:NVDA", None, 4, 480, None, None,
          "확인용 예시"),
    Trade(date(2026, 7, 6), GENERAL, Kind.FX_SELL, "JPY", "KRW", 15000, 140000, None, None,
          "엔을 원화로: 환차손익 -20,000"),
    Trade(date(2026, 7, 13), GENERAL, Kind.FX_BUY, "EUR", "EUR", 100, 100, None, None,
          "종목과 통화가 같음: 빨간 확인, 합계에서 빠짐"),
    Trade(date(2026, 8, 3), GENERAL, Kind.WITHDRAWAL, None, "KRW", None, 2000000, None, None,
          "출금"),
    # 2,520 dollars are held. No later row moves dollars, so none starts from the
    # negative balance this leaves.
    Trade(date(2026, 9, 1), GENERAL, Kind.FX_SELL, "USD", "KRW", 3000, 4350000, None, None,
          "가진 달러(2,520)보다 큰 환전"),
    # After it, no dollars are held: a split that asked for a rate would find no average.
    Trade(date(2026, 10, 1), GENERAL, Kind.SPLIT, "NASDAQ:NVDA", None, 12, None, None, None,
          "환율 없는 외화 분할 (가진 달러 없음)"),
    # #72: two codes held, then one day each sold and bought back with the same numbers.
    # Unnumbered, the buy is counted first and the sale row takes the grey same-day note;
    # numbered, the sale comes first, as it happened, and no note shows.
    Trade(date(2026, 11, 2), GENERAL, Kind.BUY, "KRX:000660", None, 10, 1000000, None, None,
          "확인용 예시"),
    Trade(date(2026, 11, 2), GENERAL, Kind.BUY, "KRX:035420", None, 10, 1000000, None, None,
          "확인용 예시"),
    Trade(date(2026, 11, 16), GENERAL, Kind.SELL, "KRX:000660", None, 10, 1500000, None, None,
          "팔고 되삼: 번호 없음"),
    Trade(date(2026, 11, 16), GENERAL, Kind.BUY, "KRX:000660", None, 10, 1400000, None, None,
          "팔고 되삼: 번호 없음"),
    Trade(date(2026, 11, 16), GENERAL, Kind.SELL, "KRX:035420", None, 10, 1500000, None, None,
          "팔고 되삼: 순서 1 (판 것)", order=1),
    Trade(date(2026, 11, 16), GENERAL, Kind.BUY, "KRX:035420", None, 10, 1400000, None, None,
          "팔고 되삼: 순서 2", order=2),
    # #75: one row of each new type, and a reverse split. The corporate actions' amounts:
    # the demerger's and the spin-off's ratios, and the old shares the merger gives up.
    Trade(date(2026, 11, 23), GENERAL, Kind.FEE, None, "KRW", None, 3000, None, None,
          "수수료: 넣은 돈은 그대로"),
    Trade(date(2026, 11, 24), GENERAL, Kind.TRANSFER, "KRX:005930", None, 5, None, None, ISA,
          "ISA로 5주 옮김: 원가 400,000"),
    Trade(date(2026, 11, 25), GENERAL, Kind.RETURN_OF_CAPITAL, "KRX:035420", None, None,
          1500000, None, None, "원가보다 큰 자본 반환: 이익 100,000"),
    Trade(date(2026, 11, 26), GENERAL, Kind.SPLIT, "KRX:000660", None, -5, None, None, None,
          "역분할: 10주가 5주로"),
    Trade(date(2026, 11, 27), GENERAL, Kind.BUY, "KRX:003550", None, 100, 8000000, None, None,
          "확인용 예시"),
    Trade(date(2026, 11, 30), GENERAL, Kind.DEMERGER, "KRX:383800", "KRX:003550", 44, 0.088,
          None, None, "인적분할: 91.2주 남음"),
    # Invented codes: the NASDAQ prefix alone makes them dollars (`money.GUESSES`).
    Trade(date(2026, 12, 1), GENERAL, Kind.SPIN_OFF, "NASDAQ:OWLSPIN", "NASDAQ:NVDA", 4,
          0.2026, None, None, "스핀오프: 원가의 20.26%"),
    Trade(date(2026, 12, 2), GENERAL, Kind.MERGER, "NASDAQ:OWLCO", "NASDAQ:OWLSPIN", 2, 4,
          None, None, "합병: 방금 받은 종목을 다시"),
)  # fmt: skip


#: Crockford's base32 in upper case: no I, L, O or U, so an ID read aloud or typed is not
#: mistaken for another. The `t` before it stays lower case; a reader ignores case.
CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def trade_id(n: int) -> str:
    """The sample's ID for its n-th written trade, in #70's form: `t` and 8 base32 characters."""
    digest = hashlib.sha256(f"owlfolio-trade-id:{n}".encode()).digest()
    return "t" + "".join(CROCKFORD[b % 32] for b in digest[:8])


def rows(shuffle: int | None = None, trades: tuple[Trade, ...] = TRADES) -> tuple[Trade, ...]:
    """`trades` in their written order, or shuffled with the seed `shuffle`.

    A shuffled sample shows that the sheet calculates in date order: the
    check sheet must still read the same numbers. Only `TRADES` is offered
    shuffled: in the second sample, the order of one day's rows is a case.
    Each trade carries the ID of its written place, so a shuffle moves it with its row (#70).
    """
    trades = tuple(replace(t, id=trade_id(i)) for i, t in enumerate(trades))
    if shuffle is None:
        return trades

    def key(row: tuple[int, Trade]) -> bytes:  # the same seed, the same order
        return hashlib.sha256(f"{shuffle}:{row[0]}".encode()).digest()

    return tuple(trade for _, trade in sorted(enumerate(trades), key=key))


class Setting(NamedTuple):
    """One row of the ticker settings table: what is set for one code."""

    code: str
    name: str | None = None
    asset_class: str | None = None
    target: float | None = None
    manual_price: float | None = None


#: The ticker settings table's rows, keyed by code whatever order the trades are in.
SETTINGS: tuple[Setting, ...] = (
    Setting("KRX:005930", "삼성전자", target=0.25),
    Setting("NASDAQ:AAPL", target=0.15),
    Setting("NASDAQ:NVDA", "엔비디아", target=0.15),
    Setting("KRX:000660", "SK하이닉스", target=0.15),
    Setting("NYSEARCA:SCHD", "슈왑 미국 배당 ETF", target=0.15),
    Setting("NASDAQ:QQQ", target=0.10),
)

#: The settings table's two values: the goal and the next contribution, in won.
GOAL, NEXT_CONTRIBUTION = 50000000, 1000000


#: `--base USD --sample` (#47 piece 13b): the dollar's walkthrough, holding US stocks, won
#: stocks and yen cash. Only quoted codes (decided 2026-12-05): Google gives a Tokyo stock
#: no quote (#136), so the yen are held as cash. The last buy of a won stock spends more
#: won than are held, so its shortfall is converted from the dollars at its day's rate
#: (the integrated-margin case): the dollars held and that stock's cost in dollars depend
#: on Google's past rates, and the check sheet leaves them out.
DOLLAR_TRADES: tuple[Trade, ...] = (
    Trade(date(2026, 1, 5), GENERAL, Kind.DEPOSIT, None, "USD", None, 20000, None, None,
          "예시 (파란 칸을 지우고 씁니다)"),
    Trade(date(2026, 1, 12), GENERAL, Kind.BUY, "NASDAQ:AAPL", None, 20, 4600, 1, None, "예시"),
    Trade(date(2026, 1, 20), GENERAL, Kind.FX_BUY, "KRW", "USD", 7000000, 5000, None, None,
          "예시: 1달러 1,400원에 원화 삼"),
    Trade(date(2026, 2, 3), GENERAL, Kind.BUY, "KRX:005930", None, 50, 3500000, None, None,
          "예시"),
    Trade(date(2026, 3, 9), GENERAL, Kind.FX_BUY, "JPY", "USD", 300000, 2000, None, None,
          "예시: 1달러 150엔에 엔화 삼"),
    Trade(date(2026, 4, 14), GENERAL, Kind.BUY, "NYSEARCA:SCHD", None, 40, 1096, 0.3, None,
          "예시"),
    Trade(date(2026, 4, 20), GENERAL, Kind.DIVIDEND, "KRX:005930", None, None, 18000, 2772,
          None, "예시: 뗀 세금은 수수료·세금 칸"),
    Trade(date(2026, 6, 15), GENERAL, Kind.DIVIDEND, "NYSEARCA:SCHD", None, None, 10.2, 1.53,
          None, "예시"),
    Trade(date(2026, 8, 27), GENERAL, Kind.SELL, "NASDAQ:AAPL", None, 5, 1200, 0.3, None, "예시"),
    Trade(date(2026, 10, 21), GENERAL, Kind.FX_SELL, "JPY", "USD", 100000, 680, None, None,
          "예시: 10만 엔을 680달러에 팖"),
    Trade(date(2026, 11, 10), GENERAL, Kind.BUY, "KRX:000660", None, 20, 4000000, 500, None,
          "예시: 모자란 원화는 달러에서"),
    Trade(date(2026, 11, 20), GENERAL, Kind.INTEREST, None, "USD", None, 12.4, None, None,
          "예시: 예탁금 이자"),
)  # fmt: skip


class Example(NamedTuple):
    """What an example build writes on the input sheet and the settings table, in its
    base."""

    trades: tuple[Trade, ...]
    settings: tuple[Setting, ...]
    goal: float = GOAL
    contribution: float = NEXT_CONTRIBUTION


#: `--sample`, the walkthrough a user reads first, and `--edge-sample`.
WALKTHROUGH = Example(TRADES, SETTINGS)
EDGE_CASES = Example(EDGE_TRADES, (
    Setting("OWL:EUROFUND", "가상 유로 펀드", manual_price=105),
    Setting("NASDAQ:OWLCO", "가상 합병 회사", manual_price=60),
))  # fmt: skip
DOLLARS = Example(DOLLAR_TRADES, (
    Setting("NASDAQ:AAPL", target=0.25),
    Setting("KRX:005930", "삼성전자", target=0.25),
    Setting("KRX:000660", "SK하이닉스", target=0.25),
    Setting("NYSEARCA:SCHD", "슈왑 미국 배당 ETF", target=0.25),
), goal=40000, contribution=1000)  # fmt: skip
#: `--sample`'s example in each base that has one (decided 2026-12-05: no yen example, as
#: Google gives Tokyo stocks no quote, #136; no euro example either).
SAMPLES: dict[str, Example] = {"KRW": WALKTHROUGH, "USD": DOLLARS}


def example_for(base: str, *, edge: bool = False) -> Example:
    """The example a sample build in `base` writes: `--edge-sample`'s with `edge`, which is
    in won. Raises ValueError, saying which bases have one, where there is none."""
    if edge:
        if base == "KRW":
            return EDGE_CASES
        msg = "--edge-sample needs --base KRW: its trades are in won"
    elif base in SAMPLES:
        return SAMPLES[base]
    else:
        msg = f"--sample needs --base {' or '.join(SAMPLES)}: no example in {base}"
    raise ValueError(msg)


#: Every Korean word of the samples, as an English build writes it (#36): the accounts,
#: the memos and the names. No number changes, so both languages check the same values.
ENGLISH: dict[str, str] = {
    GENERAL: "General",
    PENSION: "Pension",
    "예시 (파란 칸을 지우고 씁니다)": "Example (clear the blue cells)",
    "예시": "Example",
    "예시: 5,000달러를 1,450원에 삼": "Example: 5,000 USD at 1,450",
    "예시: 뗀 세금은 수수료·세금 칸": "Example: tax withheld in Fees",
    "예시: 500달러를 1,462원에 팖": "Example: 500 USD at 1,462",
    "예시: 예탁금 이자": "Example: interest",
    "예시: 1달러 1,400원에 원화 삼": "Example: KRW at 1,400",
    "예시: 1달러 150엔에 엔화 삼": "Example: JPY at 150",
    "예시: 10만 엔을 680달러에 팖": "Example: 100,000 JPY sold",
    "예시: 모자란 원화는 달러에서": "Example: short KRW from USD",
    "확인용 예시": "Check row",
    "같은 날 두 거래 1: 먼저 삼": "Same day 1 of 2: buy first",
    "같은 날 두 거래 2: 그다음 팖": "Same day 2 of 2: then sell",
    "여섯 자리 종목코드: KRX:005930 과 다른 종목": "Six-digit code, not KRX:005930",
    "통화를 안 적은 줄": "No currency typed",
    "아래 줄에만 적은 통화: 위 줄도 EUR": "Currency on the row below: EUR",
    "산 적 없는 종목 매도": "Sold, never bought",
    "외화끼리 환전: 유로로 엔 사기": "EUR into JPY, one row",
    "외화끼리 환전 (반대 방향): 원가가 유로로 돌아옴": "Other side: cost back into EUR",
    "엔을 원화로: 환차손익 -20,000": "JPY to KRW: FX gain -20,000",
    "종목과 통화가 같음: 빨간 확인, 합계에서 빠짐": "Code = Currency: red, left out",
    "출금": "Withdrawal",
    "가진 달러(2,520)보다 큰 환전": "More than the 2,520 USD held",
    "환율 없는 외화 분할 (가진 달러 없음)": "Foreign split, no rate (no USD held)",
    "팔고 되삼: 번호 없음": "Rebought: no order",
    "팔고 되삼: 순서 1 (판 것)": "Rebought: order 1, sale",
    "팔고 되삼: 순서 2": "Rebought: order 2",
    "삼성전자": "Samsung",
    "엔비디아": "NVIDIA",
    "SK하이닉스": "SK hynix",
    "슈왑 미국 배당 ETF": "Schwab US Div ETF",
    "가상 유로 펀드": "Euro test fund",
    "가상 합병 회사": "Merged test co",
    "수수료: 넣은 돈은 그대로": "Fee: money in unchanged",
    "ISA로 5주 옮김: 원가 400,000": "5 to the ISA, cost 400,000",
    "원가보다 큰 자본 반환: 이익 100,000": "Beyond cost: gain 100,000",
    "역분할: 10주가 5주로": "Reverse: 10 to 5",
    "인적분할: 91.2주 남음": "Demerger: 91.2 left",
    "스핀오프: 원가의 20.26%": "Spin-off: 20.26%",
    "합병: 방금 받은 종목을 다시": "Merger of that stock",
}


def in_english(example: Example) -> Example:
    """`example` with its accounts, memos and names in English."""

    def word(text: str | None) -> str | None:
        return ENGLISH.get(text, text) if text else text

    trades = tuple(replace(t, account=word(t.account) or t.account,
                           to_account=word(t.to_account), memo=word(t.memo))
                   for t in example.trades)  # fmt: skip
    settings = tuple(s._replace(name=word(s.name)) for s in example.settings)
    return example._replace(trades=trades, settings=settings)
