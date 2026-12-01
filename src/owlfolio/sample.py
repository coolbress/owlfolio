"""The invented example trades the `--sample` build writes, and their settings.

The values are the old prototype's, unchanged: the check sheet compares the
sheet's formulas against `owlfolio.reference` run over these rows.
"""

from __future__ import annotations

import hashlib
from datetime import date
from typing import NamedTuple

from .trades import Kind, Trade

GENERAL, ISA, PENSION = "일반계좌", "ISA", "연금저축"

TRADES: tuple[Trade, ...] = (
    Trade(date(2026, 1, 5), GENERAL, Kind.DEPOSIT, None, "KRW", None, 20000000, None, None,
          "예시 (파란 칸을 지우고 씁니다)"),
    Trade(date(2026, 1, 12), GENERAL, Kind.BUY, "KRX:005930", None, 50, 71000, 530, None, "예시"),
    Trade(date(2026, 1, 20), GENERAL, Kind.FX_BUY, None, "USD", 5000, 1450, None, None,
          "예시: 5,000달러를 1,450원에 삼"),
    Trade(date(2026, 2, 3), GENERAL, Kind.BUY, "NASDAQ:AAPL", None, 10, 228.5, 0.5, 1450, "예시"),
    Trade(date(2026, 3, 9), GENERAL, Kind.BUY, "NASDAQ:NVDA", None, 15, 121.3, 0.4, 1450, "예시"),
    Trade(date(2026, 4, 14), ISA, Kind.BUY, "KRX:000660", None, 8, 198000, 240, None, "예시"),
    Trade(date(2026, 5, 15), GENERAL, Kind.FX_BUY, None, "USD", 4000, 1438, None, None, "예시"),
    Trade(date(2026, 5, 20), PENSION, Kind.BUY, "NYSEARCA:SCHD", None, 40, 27.4, 0.3, 1438,
          "예시"),
    Trade(date(2026, 6, 10), GENERAL, Kind.DEPOSIT, None, "KRW", None, 5000000, None, None,
          "예시"),
    Trade(date(2026, 6, 18), GENERAL, Kind.BUY, "KRX:005930", None, 30, 68500, 310, None, "예시"),
    Trade(date(2026, 7, 22), GENERAL, Kind.BUY, "NASDAQ:QQQ", None, 5, 512, 0.6, 1438, "예시"),
    Trade(date(2026, 8, 27), GENERAL, Kind.SELL, "NASDAQ:NVDA", None, 5, 142.8, 0.3, 1440, "예시"),
    Trade(date(2026, 9, 15), PENSION, Kind.DIVIDEND, "NYSEARCA:SCHD", None, None, 10.2, 1.53, 1431,
          "예시: 뗀 세금은 수수료·세금 칸"),
    Trade(date(2026, 10, 21), GENERAL, Kind.SELL, "KRX:005930", None, 20, 74200, 3100, None,
          "예시"),
    Trade(date(2026, 10, 28), GENERAL, Kind.FX_SELL, None, "USD", 500, 1462, None, None,
          "예시: 500달러를 1,462원에 팖"),
    Trade(date(2026, 11, 10), GENERAL, Kind.BUY, "NASDAQ:AAPL", None, 5, 236.1, 0.4, 1447, "예시"),
    Trade(date(2026, 11, 20), GENERAL, Kind.INTEREST, None, "KRW", None, 12400, None, None,
          "예시: 예탁금 이자"),
)  # fmt: skip


def rows(shuffle: int | None = None) -> tuple[Trade, ...]:
    """`TRADES` in their written order, or shuffled with the seed `shuffle`.

    A shuffled sample shows that the sheet calculates in date order: the
    check sheet must still read the same numbers.
    """
    if shuffle is None:
        return TRADES

    def key(row: tuple[int, Trade]) -> bytes:  # the same seed, the same order
        return hashlib.sha256(f"{shuffle}:{row[0]}".encode()).digest()

    return tuple(trade for _, trade in sorted(enumerate(TRADES), key=key))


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
