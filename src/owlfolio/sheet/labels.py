"""Every user-visible string the sheets share, keyed by an internal id.

Still Korean only. The sheet modules look words up here instead of writing
them inline, so a language later changes this table, not the sheets. Strings
that only one sheet writes (its notes and headings) join this table with that
sheet's module.
"""

from __future__ import annotations

from enum import StrEnum

from ..trades import Kind


class Sheet(StrEnum):
    """The sheets, by internal id, in the order the workbook shows them."""

    DASHBOARD = "dashboard"
    INPUT = "input"
    HOLDINGS_VIEW = "holdings_view"
    CURRENCY_VIEW = "currency_view"
    DIVIDENDS = "dividends"
    REBALANCE = "rebalance"
    PERFORMANCE = "performance"
    GUIDE = "guide"
    CHECK = "check"  # the --sample build only
    TRADES = "trades"  # hidden calculation sheets from here on
    HOLDINGS = "holdings"
    CURRENCIES = "currencies"
    LISTS = "lists"


SHEET_NAMES: dict[Sheet, str] = {
    Sheet.DASHBOARD: "대시보드",
    Sheet.INPUT: "입력",
    Sheet.HOLDINGS_VIEW: "보유종목",
    Sheet.CURRENCY_VIEW: "통화·환전",
    Sheet.DIVIDENDS: "배당",
    Sheet.REBALANCE: "리밸런싱",
    Sheet.PERFORMANCE: "성과",
    Sheet.GUIDE: "사용법",
    Sheet.CHECK: "검증",
    Sheet.TRADES: "거래 계산",
    Sheet.HOLDINGS: "보유 계산",
    Sheet.CURRENCIES: "통화 계산",
    Sheet.LISTS: "환율과 목록",
}

KIND_NAMES: dict[Kind, str] = {
    Kind.DEPOSIT: "입금",
    Kind.WITHDRAWAL: "출금",
    Kind.BUY: "매수",
    Kind.SELL: "매도",
    Kind.DIVIDEND: "배당",
    Kind.INTEREST: "이자",
    Kind.FX_BUY: "환전(원→외화)",
    Kind.FX_SELL: "환전(외화→원)",
    Kind.SPLIT: "분할",
}

#: The currencies the input sheet's drop-down offers. Codes, not translated.
CURRENCIES: tuple[str, ...] = ("KRW", "USD", "JPY", "EUR", "HKD", "CNY")

#: The asset classes the input sheet suggests; any other name may be written.
ASSET_CLASSES: tuple[str, ...] = ("국내주식", "해외주식", "ETF", "채권", "옵션", "기타")

#: The two values of the "track cash" switch (환율과 목록 B14).
YES, NO = "예", "아니오"


def sheet_name(sheet: Sheet) -> str:
    return SHEET_NAMES[sheet]


def kind_name(kind: Kind) -> str:
    return KIND_NAMES[kind]
