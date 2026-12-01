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

#: What follows a currency code in the input sheet's manual-rate labels ("USD 수동 환율");
#: the currency sheet looks the rate up by this text.
MANUAL_FX_SUFFIX = " 수동 환율"

#: The currency calculation sheet's own words; `heads` maps its column headings.
CURRENCY_CALC: dict[str, str] = {
    "title": "통화 계산",
    "sub": "통화마다 주식과 현금을 모으고 원화·달러로 평가하는 곳입니다. 여기는 고치지 않습니다.",
    "total": "합계",
}
CURRENCY_CALC_HEADS: dict[str, str] = {
    "A": "통화", "B": "주식", "C": "현금", "D": "합계", "E": "환율 (원)", "F": "원화 평가",
    "G": "달러 평가", "H": "비중", "J": "현금\n환평가손익", "L": "원화 자산", "M": "외화 자산",
    "N": "산 외화", "O": "쓴 원화", "P": "평균 산 환율", "Q": "판 외화", "R": "받은 원화",
    "S": "평균 판 환율", "T": "실현 환차익", "U": "지금 환율", "V": "지금이\n산 환율보다",
    "W": "실시간 환율", "X": "저장된 환율\n(스크립트)", "Y": "저장 통화\n(스크립트)",
}  # fmt: skip


#: The lists sheet's own words.
LISTS: dict[str, str] = {
    "title": "환율과 목록",
    "sub": "다른 시트가 같이 쓰는 값을 모아 둔 곳입니다. 여기는 고치지 않습니다.",
    "h_currency": "통화\n(선택 목록)",
    "h_account": "계좌\n(거래에서)",
    "h_kind": "구분",
    "h_class": "자산군\n(보유에서)",
    "h_option": "그래프 옵션",
    "h_value": "값",
    "h_rank": "순위",
    "h_rank_row": "보유 계산\n몇 번째 줄",
    "h_month": "월",
    "h_in": "넣은 돈",
    "h_realized": "실현손익",
    "h_income": "배당·이자",
    "track_cash": "현금까지 계산",
    "total": "총자산 (원)",
    "net_in": "넣은 돈 (순입금, 원)",
    "xirr": "연환산 수익률 (XIRR)",
    "sp500": "같은 기간 S&P 500",
    "kospi": "같은 기간 KOSPI",
    "from_peak": "고점 대비 (기록 기준)",
    "first_day": "첫 거래일",
    "twr": "시간가중 수익률 (기록 기준)",
    "max_drawdown": "최대 낙폭 (기록 기준)",
}


def sheet_name(sheet: Sheet) -> str:
    return SHEET_NAMES[sheet]


def kind_name(kind: Kind) -> str:
    return KIND_NAMES[kind]
