"""Every user-visible string the sheets share, keyed by an internal id.

The Korean words; `labels_en` holds the English ones with the same keys, and a
build reads the language it was asked for (`language`). The sheet modules look
words up here instead of writing them inline, so a language changes these
tables, not the sheets. The guide sheet's Korean words are in `labels_guide`
(#135), the English ones in `labels_guide_en`, and the dashboard's Korean words are in
`labels_dashboard`, the input and lists sheets' in `labels_input` and the calculation
sheets' in `labels_calc` (#561); they are read from here all the same. A new word goes
where `docs/builder/port.md` ("Where a new word goes") says.

`BASE_MARK` in a word stands for the base currency's name (#38): 원, 달러, 엔 or 유로
in Korean, with 으로/로 and 을/를 after it chosen by its last sound, and the code in
English. The trade types and asset classes, words a person types, keep their names.
"""

from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from enum import StrEnum
from typing import overload

from ..money import base
from ..trades import Kind
from . import labels_calc, labels_dashboard, labels_input
from . import labels_en as en
from . import labels_guide as guide

BASE_MARK = "¤"
#: Each base's Korean name; in English a base is named by its code.
BASE_NAMES = {"KRW": "원", "USD": "달러", "JPY": "엔", "EUR": "유로"}


def in_base[T](word: T) -> T:
    """`word`, or each word in a row of them, with `BASE_MARK` naming the base."""
    if isinstance(word, tuple):
        return tuple(in_base(w) for w in word)  # type: ignore[return-value]
    if not isinstance(word, str) or BASE_MARK not in word:
        return word
    if english():
        return word.replace(BASE_MARK, base())  # type: ignore[return-value]
    name = BASE_NAMES[base()]
    final = (ord(name[-1]) - 0xAC00) % 28  # the last syllable's final consonant, 0 for none
    for after, open_, closed in (("으로", "로", final not in (0, 8)), ("을", "를", final != 0)):
        word = word.replace(BASE_MARK + after, name + (after if closed else open_))  # type: ignore[assignment]
    return word.replace(BASE_MARK, name)  # type: ignore[return-value]


#: The languages a template is built in. A build names one; there is no default (#36).
LANGS = ("ko", "en")
#: The language being built; Korean for a sheet module run alone, as the tests do.
_lang: ContextVar[str] = ContextVar("lang", default="ko")


@contextmanager
def language(lang: str) -> Iterator[None]:
    """Build in `lang` inside this block, after checking that its tables are whole."""
    if lang not in LANGS:
        msg = f"unknown language {lang!r}: use {' or '.join(LANGS)}"
        raise ValueError(msg)
    for name in (n for n in vars(en) if n.isupper()):
        if keys_of(getattr(en, name)) != keys_of(globals().get(name, ())):
            msg = f"labels_en.{name} has not the same keys as labels.{name}"
            raise ValueError(msg)
    token = _lang.set(lang)
    try:
        yield
    finally:
        _lang.reset(token)


def english() -> bool:
    return _lang.get() == "en"


class Words(Mapping[str, str]):
    """A table of words by id, in the language being built: the Korean given here, the
    English from `labels_en`'s table of the same name."""

    def __init__(self, name: str, korean: dict[str, str]) -> None:
        self.name, self.korean = name, korean

    def table(self) -> Mapping[str, str]:
        translated: Mapping[str, str] = getattr(en, self.name)
        return translated if english() else self.korean

    def __getitem__(self, key: str) -> str:
        return in_base(self.table()[key])

    def __iter__(self) -> Iterator[str]:
        return iter(self.table())

    def __len__(self) -> int:
        return len(self.table())


class Heads[T](Sequence[T]):
    """A row of headings, or of lines, in the language being built: the Korean given
    here, the English from `labels_en`'s tuple of the same name."""

    def __init__(self, name: str, korean: tuple[T, ...]) -> None:
        self.name, self.korean = name, korean

    def table(self) -> tuple[T, ...]:
        translated: tuple[T, ...] = getattr(en, self.name)
        return translated if english() else self.korean

    @overload
    def __getitem__(self, i: int) -> T: ...
    @overload
    def __getitem__(self, i: slice) -> tuple[T, ...]: ...
    def __getitem__(self, i: int | slice) -> T | tuple[T, ...]:
        return in_base(self.table()[i])

    def __len__(self) -> int:
        return len(self.table())


def keys_of(table: Collection[object]) -> set[object]:
    """A table's keys, its Korean words' for one that follows the language: a row is
    keyed by position, and a row that is itself a tuple by its shape too (the lengths of
    its tuples, at every depth), so the two languages must lay out the same cells."""
    if isinstance(table, Words | Heads):
        table = table.korean
    if isinstance(table, Mapping):
        return set(table)
    return {(i, _shape(row)) if isinstance(row, tuple) else i for i, row in enumerate(table)}


def _shape(row: object) -> object:
    """A tuple's lengths at every depth, its other values left out."""
    return tuple(_shape(cell) for cell in row) if isinstance(row, tuple) else None


class Sheet(StrEnum):
    """The sheets, by internal id, in the order the workbook shows them."""

    DASHBOARD = "dashboard"
    INPUT = "input"
    SETTINGS = "settings"  # ② and ③, off the input sheet so a filter there hides only trades
    HOLDINGS_VIEW = "holdings_view"
    CURRENCY_VIEW = "currency_view"
    DIVIDENDS = "dividends"
    REBALANCE = "rebalance"
    PERFORMANCE = "performance"
    GUIDE = "guide"
    CHECK = "check"  # the example builds only
    TRADES = "trades"  # hidden calculation sheets from here on
    HOLDINGS = "holdings"
    CURRENCIES = "currencies"
    PAST_RATES = "past_rates"
    PAST_CLOSES = "past_closes"
    DAILY_ASSETS = "daily_assets"
    WEEKLY_ASSETS = "weekly_assets"
    WEEKLY_BENCH = "weekly_bench"
    LISTS = "lists"
    CONTRACT = "contract"  # what the app reads and writes, by name (#37)


SHEET_NAMES: dict[Sheet, str] = {
    Sheet.DASHBOARD: "대시보드",
    Sheet.INPUT: "입력",
    Sheet.SETTINGS: "설정",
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
    Sheet.PAST_RATES: "지난 환율",
    Sheet.PAST_CLOSES: "지난 시세",
    Sheet.DAILY_ASSETS: "날짜별 자산",
    Sheet.WEEKLY_ASSETS: "주별 자산",
    Sheet.WEEKLY_BENCH: "주별 벤치마크",
    Sheet.LISTS: "환율과 목록",
    Sheet.CONTRACT: "앱 계약",
}

KIND_NAMES: dict[Kind, str] = {
    Kind.DEPOSIT: "입금",
    Kind.WITHDRAWAL: "출금",
    Kind.BUY: "매수",
    Kind.SELL: "매도",
    Kind.DIVIDEND: "배당",
    Kind.INTEREST: "이자",
    # Named for the currency, not the won, so they read right in every base (#47). The
    # old names are no aliases: a row typed under them is in the old form (#47).
    Kind.FX_BUY: "외화 사기",
    Kind.FX_SELL: "외화 팔기",
    Kind.SPLIT: "분할",
    Kind.FEE: "수수료",
    Kind.RETURN_OF_CAPITAL: "자본 반환",
    Kind.TRANSFER: "옮기기",
    Kind.MERGER: "합병·종목 변경",
    Kind.SPIN_OFF: "스핀오프",
    Kind.DEMERGER: "인적분할",
}
#: What each type's coloured cells take, field by field (#47, decided 2026-12-05): the input
#: sheet's guide column joins them into one line, and the app's entry form takes each as
#: its field's help. Only what is easy to get wrong is said.
FIELD_NAMES: dict[str, str] = {
    "code": "종목·외화", "currency": "통화", "quantity": "수량", "amount": "금액",
    "fee": "수수료·세금",
}  # fmt: skip
FIELD_HELP: dict[Kind, tuple[tuple[str, str], ...]] = {
    Kind.DEPOSIT: (("amount", "들어온 돈"), ("currency", "비우면 기준 통화")),
    Kind.WITHDRAWAL: (("amount", "나간 돈"), ("currency", "비우면 기준 통화")),
    Kind.BUY: (("quantity", "주식 수"), ("amount", "수수료·세금 빼기 전 총액")),
    Kind.SELL: (("quantity", "주식 수"), ("amount", "수수료·세금 빼기 전 총액")),
    Kind.DIVIDEND: (("amount", "세전"), ("fee", "원천징수된 세금")),
    Kind.INTEREST: (("amount", "세전"), ("fee", "원천징수된 세금")),
    Kind.FX_BUY: (("code", "산 외화"), ("quantity", "산 양"), ("amount", "낸 돈")),
    Kind.FX_SELL: (("code", "판 외화"), ("quantity", "판 양"), ("amount", "받은 돈")),
    Kind.SPLIT: (("quantity", "늘어난 주식 수 (병합은 음수)"),),
    Kind.FEE: (("amount", "나간 돈"), ("currency", "비우면 기준 통화")),
    Kind.RETURN_OF_CAPITAL: (("code", "받은 종목"), ("amount", "받은 돈")),
    Kind.TRANSFER: (("code", "주식 옮길 때"), ("amount", "돈 옮길 때")),
    # A corporate action (#75): its Currency is the old stock. Only that and the amount fit
    # the column (decided 2026-12-08).
    Kind.MERGER: (("currency", "옛 종목"), ("amount", "내준 옛 주식 수")),
    Kind.SPIN_OFF: (("currency", "옛 종목"), ("amount", "옮길 원가 비율 (20.26%)")),
    Kind.DEMERGER: (("currency", "옛 종목"), ("amount", "분할 비율 (0.088)")),
}
#: Korean words a person may still type for a type besides its name: a renamed type's
#: old Korean name goes here, and a word read as another type (#75: a stock dividend and a
#: bonus issue are a split); `labels_en.KIND_OLD_NAMES` holds the English ones.
KIND_OLD_NAMES: dict[Kind, tuple[str, ...]] = {Kind.SPLIT: ("주식배당", "무상증자")}


def kind_words(kind: Kind) -> tuple[str, ...]:
    """The words a trade row may hold for `kind` in the language being built: its name,
    then its old names. A build holds one language, so another language's word is an
    unknown type there (#36, revised 2026-12-03); the lists sheet's alias table holds
    these, and the formulas turn a typed word into its code."""
    old = en.KIND_OLD_NAMES if english() else KIND_OLD_NAMES
    return (kind_name(kind), *old.get(kind, ()))


#: The currencies the lists sheet holds for the app's form. Codes, not translated.
CURRENCIES: tuple[str, ...] = ("KRW", "USD", "JPY", "EUR", "HKD", "CNY")


def currencies(base: str) -> tuple[str, ...]:
    """`CURRENCIES` with the base first and the others in their order, as the lists sheet
    and the currency sheet list them."""
    return (base, *(cur for cur in CURRENCIES if cur != base))


class AssetClass(StrEnum):
    """The asset classes the input sheet suggests; any other name may be written. The
    codes name no country, so the names can follow the base currency (#38)."""

    HOME_STOCKS = "home_stocks"
    FOREIGN_STOCKS = "foreign_stocks"
    ETF = "etf"
    BONDS = "bonds"
    OPTIONS = "options"
    OTHER = "other"


ASSET_CLASSES: dict[AssetClass, str] = {
    AssetClass.HOME_STOCKS: "국내주식",
    AssetClass.FOREIGN_STOCKS: "해외주식",
    AssetClass.ETF: "ETF",
    AssetClass.BONDS: "채권",
    AssetClass.OPTIONS: "옵션",
    AssetClass.OTHER: "기타",
}

HOLDINGS_CALC = Words("HOLDINGS_CALC", labels_calc.HOLDINGS_CALC)
TRADES_CALC = Words("TRADES_CALC", labels_calc.TRADES_CALC)
TRADES_CALC_HEADS = Words("TRADES_CALC_HEADS", labels_calc.TRADES_CALC_HEADS)
HOLDINGS_CALC_HEADS = Words("HOLDINGS_CALC_HEADS", labels_calc.HOLDINGS_CALC_HEADS)

CURRENCY_CALC = Words("CURRENCY_CALC", labels_calc.CURRENCY_CALC)
CURRENCY_CALC_HEADS = Words("CURRENCY_CALC_HEADS", labels_calc.CURRENCY_CALC_HEADS)
PAST_RATES = Words("PAST_RATES", labels_calc.PAST_RATES)
PAST_CLOSES = Words("PAST_CLOSES", labels_calc.PAST_CLOSES)
DAILY_ASSETS = Words("DAILY_ASSETS", labels_calc.DAILY_ASSETS)
WEEKLY_ASSETS = Words("WEEKLY_ASSETS", labels_calc.WEEKLY_ASSETS)
WEEKLY_BENCH = Words("WEEKLY_BENCH", labels_calc.WEEKLY_BENCH)


INPUT = Words("INPUT", labels_input.INPUT)
INPUT_TRADE_HEADS = Heads("INPUT_TRADE_HEADS", labels_input.INPUT_TRADE_HEADS)
INPUT_TICKER_HEADS = Heads("INPUT_TICKER_HEADS", labels_input.INPUT_TICKER_HEADS)
INPUT_FOUND_HEADS = Heads("INPUT_FOUND_HEADS", labels_input.INPUT_FOUND_HEADS)
INPUT_SETTINGS_HEADS = Heads("INPUT_SETTINGS_HEADS", labels_input.INPUT_SETTINGS_HEADS)


DASHBOARD = Words("DASHBOARD", labels_dashboard.DASHBOARD)


#: The dividends sheet's own words.
DIVIDENDS = Words("DIVIDENDS", {
    "bar": "DIVIDEND  배당·이자",
    "bar_right": "세금 뺀 금액, ¤화 환산  ",
    "ytd": "올해 받은 돈",
    "ytd_sub": "1월 1일부터 오늘까지",
    "ttm": "최근 12개월",
    "ttm_sub": "앞으로 1년 예상치",
    "monthly": "한 달 평균",
    "monthly_sub": "최근 12개월 ÷ 12",
    "vs_last": "작년 같은 기간 대비",
    "last_year": "작년 ",
    "won": "¤",
    "yield": "배당수익률",
    "yield_sub": "12개월 ÷ 평가금액",
    "yield_cost": "원가 대비 배당률",
    "yield_cost_sub": "12개월 ÷ 매입원가",
    "all": "지금까지 받은 돈",
    "times": "번 받음",
    "tax": "낸 세금 (누적)",
    "tax_fmt": '"세전 금액의 "0.0%',
    "by_month": "월별로 받은 돈  ·  칸이 진할수록 많이 받은 달",
    "year": "연도",
    "month_fmt": '0"월"',
    "sum": "합계",
    "yoy": "전년 대비",
    "trend": "열두 달 흐름",
    "by_code": "종목별 배당  ·  달 칸은 최근 12개월에 그 달에 받은 금액",
    "code": "종목",
    "all_short": "지금까지",
    "on_cost": "원가 대비",
    "on_value": "평가금액\n대비",
    "count": "받은\n횟수",
    "last": "마지막\n받은 날",
    "share": "12개월 비중",
    "helper_row": "보유종목\n줄",
    "helper_code": "종목코드",
    "interest": "이자 (종목 없음)",
    "footer": "누적 배당이 큰 순서로 {n}종목까지 보여 줍니다. 배당은 입력 시트 ① 에 구분을 "
    "배당으로 적은 줄에서 자동으로 모입니다 (금액 칸에 받은 금액, 수수료·세금 칸에 뗀 세금).",
})  # fmt: skip


#: The performance sheet's own words.
PERFORMANCE = Words("PERFORMANCE", {
    "bar": "PERFORMANCE  성과",
    "bar_right": "넣은 돈과 지금 자산을 견줍니다  ",
    "net_in": "넣은 돈",
    "since": " 부터 ",
    "days": "일",
    "now": "지금 자산",
    "base_is": "기준 통화 ",
    "made": "번 돈",
    "made_fmt": '"수익률 "+0.0%;"수익률 "-0.0%;"수익률 0.0%"',
    "xirr": "연환산 수익률",
    "xirr_sub": "입출금 시점 반영",
    "xirr_short": "1년 미만: 연환산하지 않음",
    "twr": "시간가중 수익률",
    "twr_sub": "최근 5년, 날마다 계산",
    "bench": "같은 기간 지수",
    "from_peak": "고점 대비",
    "mdd_wait": "거래를 적으면 표시",
    "mdd": "최대 낙폭 ",
    "parts": "번 돈은 어디서 왔나",
    "charts": "자산 추이 그림  ·  첫 거래 다음 날부터 표시",
    "item": "항목",
    "amount": "금액 (¤)",
    "share": "비중",
    "loss": "손실",
    "gain": "이익",
    "unrealized": "평가손익 (들고 있는 종목)",
    "realized": "실현손익 (판 종목)",
    "income": "배당·이자",
    "fx_gain": "환차손익 (실현 + 현금)",  # as the currency view's card: fits B (#146)
    "sum": "합계",
    "total_chart": "총자산",
    "drawdown_chart": "낙폭 (고점에서 얼마나 내려왔나)",
    "by_year": "연도별  ·  거래에서 계산 (¤)",
    "year": "연도",
    "all_time": "전체 기간",
    "by_account": "계좌별  ·  거래에 적은 계좌가 자동으로 올라옵니다 (¤)",
    "account": "계좌",
    "best": "많이 번 종목  ·  평가 + 실현 + 배당",
    "worst": "덜 번 종목, 잃은 종목",
    "code": "종목",
    "total_pl": "총손익 (¤)",
    "history": "자산 추이  ·  하루 한 줄, 거래와 지난 시세·환율로 계산",
    "history_note": "직접 매긴 비중은 적은 가격이나 원가로 친 몫입니다. 수동 현재가는 설정 시트에 "
    "가격 날짜를 적어야 그날부터 들어갑니다. 맨 윗줄은 오늘이고, 카드의 지금 자산과 다를 수 "
    "있습니다. 총자산이 0보다 작게 나온 날은 빠진 거래가 있다는 뜻이라, 그날과 다음 날의 하루 "
    "수익률을 0으로 둡니다.",
})  # fmt: skip
#: The by-year and by-account tables' columns: net deposits, buys, sells, realised, income, FX.
PERFORMANCE_FLOWS = Heads("PERFORMANCE_FLOWS", (
    "넣은 돈 (입금 - 출금)", "매수", "매도", "실현손익", "배당·이자", "실현 환차손익",
))  # fmt: skip
#: The history table's headings, by column.
PERFORMANCE_HISTORY_HEADS = Words("PERFORMANCE_HISTORY_HEADS", {
    "B": "날짜", "C": "총자산 (¤)", "D": "넣은 돈 (¤)", "E": "번 돈 (¤)", "F": "하루 수익률",
    "G": "누적 지수", "H": "지수 고점", "I": "낙폭", "J": "직접 매긴 비중",
})  # fmt: skip


#: What the dashboard and the holdings view say of a code sold beyond what was bought (its
#: quantity is below zero, usually a forgotten buy row); sentence pieces joined by formulas.
SHORT = Words("SHORT", {
    "dash": "판 수량이 산 수량보다 많은 종목이 있습니다: ",
    "dash_end": ". 입력 시트에서 그 종목의 매수 줄이 빠졌는지 확인하세요.  ",
    "more": " 외 ",
    "more_end": "개",
    "view": "수량이 0보다 작아 아래 표와 보유 종목 수에 없는 종목: ",
    "view_end": ". 입력 시트에서 그 종목의 매수 줄이 빠졌는지 확인하세요.",
    "unknown": "통화를 몰라 합계에서 뺀 종목: ",
    "unknown_end": " (그 종목의 현금 이동도 뺐습니다). 입력 시트에서 그 종목의 한 줄에 통화를 "
    "적으세요.  ",
    # "자산 추이에서 시세 없이 원가로 친 종목 (100개까지 계산합니다): AAA, BBB 외 3개." (#50)
    "at_cost": "자산 추이에서 시세 없이 원가로 친 종목 (100개까지 계산합니다): ",
    "at_cost_end": ".  ",
})  # fmt: skip

#: The holdings view's own words.
HOLDINGS_VIEW = Words("HOLDINGS_VIEW", {
    "bar": "HOLDINGS  보유종목",
    "bar_right": "평가금액 큰 순서  ",
    # The totals row's label: `합계 · 12종목` (#347).
    "total": "합계 · ",
    "total_end": "종목",
    "total_end_one": "종목",
    "helper": "계산 줄",
    # In the "today" column for a price that is not a live quote, the app's words (#301, #173).
    "manual": "수동 현재가",
    "saved": "저장 시세",
    "held_note": "{n}종목까지 보여 줍니다. 평균단가와 현재가는 그 종목의 통화 기준, 평가금액과 "
    "손익은 ¤화 기준(환율 변동 포함)입니다.",
    # The sold-out table's title; what it means is in the note under the block (#347).
    "closed": "다 판 종목",
    "closed_note": " 다 판 종목은 지금은 없지만 거래가 있었던 종목입니다.",
})  # fmt: skip
HOLDINGS_VIEW_HEADS = Words("HOLDINGS_VIEW_HEADS", {
    "B": "종목", "C": "평가금액 (¤)", "D": "수익률", "E": "평가손익 (¤)", "F": "오늘",
    "G": "비중", "H": "손익", "I": "52주 위치\n(저점 ← → 고점)", "J": "최근 3개월",
    "K": "자산군 · 통화", "L": "수량", "M": "평균단가", "N": "매입원가 (¤)", "O": "현재가",
    "P": "계좌별 수량",
})  # fmt: skip
#: Over the sold-out codes, in the held table's columns (#347).
HOLDINGS_VIEW_CLOSED_HEADS = Words("HOLDINGS_VIEW_CLOSED_HEADS", {
    "B": "종목", "C": "합계", "E": "실현손익", "F": "받은 배당",
})  # fmt: skip


#: The currency view's own words.
CURRENCY_VIEW = Words("CURRENCY_VIEW", {
    "bar": "CURRENCY  통화와 환전",
    "bar_right": "통화마다 기준 통화로 바꿔 봅니다  ",
    "total": "총자산 (¤)",
    "total_sub": "주식 + 현금",
    "base": "기준 통화",
    "base_sub": "양식을 만들 때 정했습니다",
    "krw": "¤화 자산",
    "foreign": "외화 자산",
    "won": "¤",
    "rate_now": "지금 환율",
    "rate_sub": "구글 금융 환율",
    "avg": "평균 환전 환율",
    # A card's label once a currency is held (#47): "지금 · 1 USD당 KRW".
    "rate_now_at": "지금 · ",
    "avg_at": "평균 · ",
    "pair": "{n} {a}당 {b}",
    "no_fx": "환전 기록이 없습니다",
    "avg_fmt": '"지금 환율이 "+0.0%;"지금 환율이 "-0.0%;"지금 환율과 같음"',
    "fx_gain": "환차손익 (실현 + 현금)",
    "fx_gain_sub": "환율이 움직여 번 돈",
    "negative": "현금이 음수인 통화가 있습니다. 입금이나 환전 기록이 빠졌는지 입력 시트를 "
    "확인하세요.",
    "by_currency": "통화별 자산  ·  주식 + 현금",
    "sum": "합계",
    # A table's last row when it stands for several currencies (#150).
    "other": "그 밖 · {codes}",
    "other_many": "그 밖 · {n}개 통화",
    "exchanges": "환전 성적  ·  외화를 얼마에 사서 얼마에 팔았나",
    "exchanges_note": "실현 환차손익은 외화를 ¤화로 되팔 때만 그때까지의 평균 원가와 견주어 "
    "잡습니다. 외화로 산 주식은 그 원가를 그대로 가져갑니다. 현금 평가손익은 남은 외화 현금을 "
    "오늘 환율로 본 것입니다.",
    "trend": "환율 흐름  ·  최근 3개월  ·  환율은 1 이상이 되는 쪽으로",
    "trend_per_100": ", 원과 엔은 100 JPY 당",  # only in a won or a yen build (#47)
    "trade_rate": " 환전의 환율",  # after the date of the exchange whose rate is used (#47)
})  # fmt: skip
CURRENCY_VIEW_HEADS = Words("CURRENCY_VIEW_HEADS", {
    "B": "통화", "C:D": "주식 (그 통화)", "E:F": "현금 (그 통화)", "G": "환율 (≥ 1)",
    "H:I": "¤화 평가", "J": "비중", "K:N": "",
})  # fmt: skip
CURRENCY_VIEW_FX_HEADS = Words("CURRENCY_VIEW_FX_HEADS", {
    "B": "통화", "C": "산 외화", "D": "쓴 ¤화", "E": "평균 산\n환율 (≥ 1)", "F": "판 외화",
    "G": "받은 ¤화", "H": "평균 판\n환율 (≥ 1)", "I": "지금 환율\n(≥ 1)",
    "J": "지금 환율이\n산 환율보다", "K": "실현 환차손익\n(¤)", "L": "남은 외화\n현금",
    "M": "현금\n평가손익 (¤)", "N": "",
})  # fmt: skip
CURRENCY_VIEW_TREND_HEADS = Words("CURRENCY_VIEW_TREND_HEADS", {
    "B": "통화", "C:D": "지금", "E": "3개월 전보다", "F:N": "흐름",
})  # fmt: skip


#: The check sheet's own words.
CHECK = Words("CHECK", {
    "title": "검증",
    "sub": "예시 거래를 파이썬으로 따로 계산한 값과 시트 수식의 값을 견줍니다. 모두 '일치' 여야 "
    "합니다. 예시 거래를 고치면 맞지 않게 됩니다.",
    "match": "일치",
    "differ": "다름",
    "missing": "없음",
    "all_match": "모두 일치 ({n}개)",
    "some_differ": "다른 항목 ",
    "count": "개",
    "net_in": "넣은 돈 (¤)",
    "realized": "실현손익 합계 (¤)",
    "income": "배당·이자 합계 (¤)",
    "tax": "뗀 세금 합계 (¤)",
    "fx_gain": "실현 환차손익 합계 (¤)",
    "cash": "현금 {cur}",
    "fx_cost": "외화 현금 원가 {cur} (¤)",
    "qty": "{code} 수량",
    "cost": "{code} 원가",
    "cost_krw": "{code} 원가 (¤)",
    "account_qty": "{account} {code} 수량",
    "moved_cost": "옮긴 원가 합계 (¤)",
})  # fmt: skip
CHECK_HEADS = Heads("CHECK_HEADS", ("항목", "따로 계산한 값", "시트의 값", "판정"))


GUIDE = Words("GUIDE", guide.GUIDE)
GUIDE_GLANCE = Heads("GUIDE_GLANCE", guide.GUIDE_GLANCE)
GUIDE_START = Heads("GUIDE_START", guide.GUIDE_START)
GUIDE_EXAMPLE_HEADS = Heads("GUIDE_EXAMPLE_HEADS", guide.GUIDE_EXAMPLE_HEADS)
GUIDE_FX_STEP = Words("GUIDE_FX_STEP", guide.GUIDE_FX_STEP)
GUIDE_EXAMPLE_EXTRA = Words("GUIDE_EXAMPLE_EXTRA", guide.GUIDE_EXAMPLE_EXTRA)
GUIDE_EXAMPLES = Heads("GUIDE_EXAMPLES", guide.GUIDE_EXAMPLES)
GUIDE_FIELD_HEADS = Heads("GUIDE_FIELD_HEADS", guide.GUIDE_FIELD_HEADS)
GUIDE_FIELD_ROWS = Heads("GUIDE_FIELD_ROWS", guide.GUIDE_FIELD_ROWS)
GUIDE_SHEETS = Heads("GUIDE_SHEETS", guide.GUIDE_SHEETS)
GUIDE_STUCK_HEADS = Heads("GUIDE_STUCK_HEADS", guide.GUIDE_STUCK_HEADS)
GUIDE_STUCK_ROWS = Heads("GUIDE_STUCK_ROWS", guide.GUIDE_STUCK_ROWS)
GUIDE_HOW = Heads("GUIDE_HOW", guide.GUIDE_HOW)


#: The rebalance sheet's own words.
REBALANCE = Words("REBALANCE", {
    "bar": "REBALANCE  리밸런싱",
    "bar_right": "목표 비중은 설정 시트 ② , 넣을 금액은 ③ 에 적습니다  ",
    "target_sum": "목표 비중 합계",
    "over_100": "100% 를 넘었습니다",
    "left": "남는 몫 (현금 목표)",
    "left_sub": "목표를 안 적은 만큼은 현금",
    "cash_now": "지금 현금 비중",
    "cash_now_sub": "총자산 가운데 현금",
    "furthest": "가장 벗어난 종목",
    "furthest_fmt": '"목표보다 "+0.0%;"목표보다 "-0.0%',
    "to_buy": "맞추려면 살 금액",
    "to_sell": "팔 금액 ",
    "new_money": "이번에 넣을 금액",
    "new_money_none": "설정 시트 ③ 에 적으면 계산",
    "new_money_use": "새 돈으로만 맞추기에 씀",
    "tolerance": "허용 오차",
    "tolerance_sub": "차이가 이 안이면 유지",
    "by_class": "자산군별  ·  지금과 목표",
    "cash": "현금",
    "keep": "유지",
    "short": "부족",
    "over": "넘침",
    "by_code": "종목별  ·  팔고 사서 맞추기와 새 돈으로만 맞추기",
    "buy": "매수",
    "sell": "매도",
    "left_out": "종목은 표에 없지만 위의 합계와 카드에는 들어 있습니다. ",
    "footer": "지금 보유하거나 목표 비중을 정한 종목을 거래에 처음 나온 순서로 {n}종목까지 "
    "보여 줍니다. 팔고 사서 맞추기는 지금 "
    "총자산 기준, 새 돈으로만 맞추기는 넣을 금액을 모자란 종목에 비례해 나눕니다.",
})  # fmt: skip
REBALANCE_CLASS_HEADS = Words("REBALANCE_CLASS_HEADS", {
    "B": "자산군", "C": "지금 비중", "D": "목표 비중", "E": "차이", "F:I": "지금",
    "J:M": "목표", "N": "판단",
})  # fmt: skip
REBALANCE_CODE_HEADS = Words("REBALANCE_CODE_HEADS", {
    "B": "종목", "C": "자산군", "D": "평가금액\n(¤)", "E": "지금 비중",
    "F": "목표 비중", "G": "지금", "H": "목표", "I": "차이", "J": "판단",
    "K": "팔고 사서\n조정 금액", "L": "조정 수량", "M": "새 돈으로\n살 금액",
    "N": "살 수량",
})  # fmt: skip


LISTS = Words("LISTS", labels_input.LISTS)


def sheet_name(sheet: Sheet) -> str:
    return en.SHEET_NAMES[sheet] if english() else SHEET_NAMES[sheet]


def kind_name(kind: Kind) -> str:
    return en.KIND_NAMES[kind] if english() else KIND_NAMES[kind]


def guide_start() -> tuple[tuple[str, str, bool], ...]:
    """The guide's start steps, the exchange step in the base being built."""
    return tuple((n, GUIDE_FX_STEP[base()] if n == "3" else text, muted)
                 for n, text, muted in GUIDE_START)  # fmt: skip


def guide_examples() -> tuple[tuple[str, ...], ...]:
    """The guide's example rows for the base being built."""
    return dict(GUIDE_EXAMPLES)[base()]


def guide_example_note() -> str:
    """The line under the examples, with the base's own sentence after it if it has one."""
    extra = GUIDE_EXAMPLE_EXTRA.get(base())
    return f"{GUIDE['example_note']} {extra}" if extra else GUIDE["example_note"]


def field_help(kind: Kind) -> tuple[tuple[str, str], ...]:
    """`kind`'s coloured cells and what each takes, as (field name, words) in this language."""
    names, table = (en.FIELD_NAMES, en.FIELD_HELP) if english() else (FIELD_NAMES, FIELD_HELP)
    return tuple((names[field], words) for field, words in table[kind])


def guide_line(kind: Kind) -> str:
    """The input sheet's guide line for `kind`: "금액: 세전 · 수수료·세금: 원천징수된 세금"."""
    return " · ".join(f"{name}: {words}" for name, words in field_help(kind))


def class_name(cls: AssetClass) -> str:
    return en.ASSET_CLASSES[cls] if english() else ASSET_CLASSES[cls]
