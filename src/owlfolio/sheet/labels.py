"""Every user-visible string the sheets share, keyed by an internal id.

The Korean words; `labels_en` holds the English ones with the same keys, and a
build reads the language it was asked for (`language`). The sheet modules look
words up here instead of writing them inline, so a language changes these
tables, not the sheets.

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
from . import labels_en as en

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
}
#: What each type's coloured cells take, field by field (#47, owner 2026-12-05): the input
#: sheet's guide column joins them into one line, and the app's entry form takes each as
#: its field's help. Only what is easy to get wrong is said.
FIELD_NAMES: dict[str, str] = {
    "code": "종목·외화", "currency": "통화", "quantity": "수량", "amount": "금액",
    "fee": "수수료·세금",
}  # fmt: skip
FIELD_HELP: dict[Kind, tuple[tuple[str, str], ...]] = {
    Kind.DEPOSIT: (("amount", "들어온 돈"), ("currency", "비우면 기준 통화")),
    Kind.WITHDRAWAL: (("amount", "나간 돈"), ("currency", "비우면 기준 통화")),
    Kind.BUY: (("quantity", "주식 수"), ("amount", "수수료 빼기 전 총액")),
    Kind.SELL: (("quantity", "주식 수"), ("amount", "수수료·세금 빼기 전 총액")),
    Kind.DIVIDEND: (("amount", "세전"), ("fee", "원천징수된 세금")),
    Kind.INTEREST: (("amount", "세전"), ("fee", "원천징수된 세금")),
    Kind.FX_BUY: (("code", "산 외화"), ("quantity", "산 양"), ("amount", "낸 돈")),
    Kind.FX_SELL: (("code", "판 외화"), ("quantity", "판 양"), ("amount", "받은 돈")),
    Kind.SPLIT: (("quantity", "늘어난 주식 수 (병합은 음수)"),),
}
#: Korean words a person may still type for a type besides its name: a renamed type's
#: old Korean name goes here; `labels_en.KIND_OLD_NAMES` holds the English ones.
KIND_OLD_NAMES: dict[Kind, tuple[str, ...]] = {}


def kind_words(kind: Kind) -> tuple[str, ...]:
    """The words a trade row may hold for `kind` in the language being built: its name,
    then its old names. A build holds one language, so another language's word is an
    unknown type there (#36, revised 2026-12-03); the lists sheet's alias table holds
    these, and the formulas turn a typed word into its code."""
    old = en.KIND_OLD_NAMES if english() else KIND_OLD_NAMES
    return (kind_name(kind), *old.get(kind, ()))


#: The currencies the input sheet's drop-down offers. Codes, not translated.
CURRENCIES: tuple[str, ...] = ("KRW", "USD", "JPY", "EUR", "HKD", "CNY")


def currencies(base: str) -> tuple[str, ...]:
    """`CURRENCIES` with the base first and the others in their order, as the drop-down,
    the lists sheet and the currency sheet list them."""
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

#: The holdings calculation sheet's own words.
HOLDINGS_CALC = Words("HOLDINGS_CALC", {
    "title": "보유 계산",
    "sub": "종목마다 수량, 원가, 평가금액을 계산하는 곳입니다. 여기는 고치지 않습니다.",
})  # fmt: skip
#: The trades calculation sheet's own words.
TRADES_CALC = Words("TRADES_CALC", {
    "title": "거래 계산",
    "sub": "입력 시트의 거래를 받아 와 계산하는 곳입니다. 여기는 고치지 않습니다. "
    "5행의 수식 하나가 열 전체를 채웁니다.",
    "unknown_code": "미등록 종목",
})  # fmt: skip
TRADES_CALC_HEADS = Words("TRADES_CALC_HEADS", {
    "A": "날짜", "B": "계좌", "C": "구분", "D": "종목코드", "E": "통화\n(입력)", "F": "수량",
    "G": "금액", "H": "수수료·세금", "I": "받는 계좌\n(입력)", "J": "메모", "K": "종목명",
    "L": "통화", "M": "적용 환율", "N": "거래금액", "O": "정산금액", "P": "정산금액\n(¤)",
    "Q": "현금 변동", "R": "¤화 현금 변동\n(환전)", "S": "실현손익", "T": "실현손익\n(¤)",
    "U": "배당·이자\n(¤)", "V": "실현 환차익\n(¤)", "W": "밖에서 오간 돈\n(¤)",
    "X": "보유수량\n(거래 뒤)", "Y": "원가\n(거래 뒤)", "Z": "원가\n(¤, 거래 뒤)", "AA": "월",
    "AB": "현금 순서\n(날짜, 번호, 구분, 줄)",
    "AC": "외화 잔고\n(거래 전)", "AD": "외화 잔고\n(거래 뒤)",
    "AE": "외화 원가\n(¤, 거래 뒤)", "AF": "오늘 환율로\n계산",
    "AG": "외화 잔고\n부호 바뀜", "AH": "외화 원가\n부호", "AI": "가진 것보다\n더 나감",
    "AJ": "외화 잔고 누적\n(환전 전)", "AK": "앞 매수가\n환전한 양", "AL": "오늘 환율로\n환전한 양",
    "AM": "뗀 세금\n(¤)",
    "AN": "월 (숫자)",
    "AO": "수익률용\n날짜", "AP": "종목 순서\n(날짜, 번호, 구분, 줄)", "AQ": "연도",
    "AR": "얹는 외화 원가", "AS": "외화 비율 로그", "AT": "외화 다 씀", "AU": "외화 로그 누적",
    "AV": "외화 회차", "AW": "외화 가중 원가", "AX": "외화 원가\n(¤, 거래 전)", "AY": "수량 변화",
    "AZ": "보유수량\n(거래 전)", "BA": "남는 비율", "BB": "비율 로그", "BC": "전부 팖",
    "BD": "로그 누적", "BE": "회차", "BF": "가중 원가", "BG": "가중 원가\n(¤)",
    "BH": "원가\n(거래 전)", "BI": "원가\n(¤, 거래 전)", "BJ": "원가 변화",
    "BK": "원가 변화\n(¤)", "BL": "외화 원가 변화\n(¤)",
    "BM": "같은 날\n사고팖 안내",
})  # fmt: skip
HOLDINGS_CALC_HEADS = Words("HOLDINGS_CALC_HEADS", {
    "A": "종목코드", "B": "종목명", "C": "통화", "D": "자산군", "E": "수동 현재가",
    "F": "보유수량", "G": "평균단가", "H": "현재가", "I": "오늘 등락", "J": "52주 위치",
    "K": "매입원가", "L": "평가금액", "M": "평가손익", "N": "수익률", "O": "환율",
    "P": "매입원가\n(¤)", "Q": "평가금액\n(¤)", "R": "평가손익\n(¤)", "S": "수익률\n(¤)",
    "U": "비중", "W": "오늘 변동\n(¤)", "X": "실현손익\n(¤)",
    "Y": "배당\n(¤)", "Z": "총손익\n(¤)", "AB": "평가금액\n순위", "AC": "52주 저가",
    "AD": "52주 고가", "AE": "시세 코드", "AF": "실시간 시세", "AG": "저장된 시세\n(스크립트)",
    "AH": "저장한 날\n(스크립트)", "AI": "저장 종목코드\n(스크립트)", "AJ": "저장 시세\n사용 중",
    "AL": "최근 12개월\n배당", "AM": "배당 순위", "AN": "총손익 순위", "AO": "보유 순번",
    "AP": "다 판 순번", "AQ": "구글 금융\n이름", "AR": "구글 금융\n통화", "AS": "적은 이름",
    "AT": "적은 자산군", "AU": "적은 통화", "AV": "종목 설정\n줄", "AW": "목표 비중",
    "BA": "줄 번호",
})  # fmt: skip

#: The currency calculation sheet's own words; `heads` maps its column headings.
CURRENCY_CALC = Words("CURRENCY_CALC", {
    "title": "통화 계산",
    "sub": "통화마다 주식과 현금을 모으고 기준 통화로 평가하는 곳입니다. 여기는 고치지 않습니다.",
    "total": "합계",
    "top_foreign": "가장 큰 외화",
})  # fmt: skip
CURRENCY_CALC_HEADS = Words("CURRENCY_CALC_HEADS", {
    "A": "통화", "B": "주식", "C": "현금", "D": "합계", "E": "환율 (¤)", "F": "¤화 평가",
    "H": "비중", "J": "현금\n환평가손익", "L": "¤화 자산", "M": "외화 자산",
    "N": "산 외화", "O": "쓴 ¤화", "P": "평균 산 환율", "Q": "판 외화", "R": "받은 ¤화",
    "S": "평균 판 환율", "T": "실현 환차익", "U": "지금 환율", "V": "지금이\n산 환율보다",
    "W": "실시간 환율", "X": "저장된 환율\n(스크립트)", "Y": "저장 통화\n(스크립트)",
    "Z": "달러 거친\n환율", "AA": "마지막 환전의\n환율", "AB": "쓴 환전의\n날짜",
})  # fmt: skip


#: The input sheet's own words.
INPUT = Words("INPUT", {
    "title": "입력",
    "sub": "거래는 이 시트에 적습니다. 구분을 고르면 적을 칸에만 색이 칠해집니다. 제목의 "
    "단추로 정렬하거나 값으로 거를 수 있습니다. ② 종목 설정과 ③ 목표 자산·넣을 금액은 설정 "
    "시트에 있습니다.",
    "trades": "① 거래 (한 줄씩, 순서는 상관없습니다)",
    "check": "자동 확인",
    "rows_note": "줄이 더 필요하면 {last}행을 오른쪽 클릭 → '아래에 행 1개 삽입' "
    "(꾸밈·검사 따라옴)",
    "unknown_kind": "모르는 구분: 목록에서 고르기",
    "kind_warning": "목록에 없는 구분입니다. 목록에서 고르세요. 모르는 낱말이면 확인 칸에 안내가 "
    "나옵니다.",
    "currency_warning": "목록에 없는 통화입니다. 다른 통화도 적을 수 있습니다.",
    "need_date": "날짜 필요",
    # Around "KRX:" and the six digits typed.
    "bare_code_start": "",
    "bare_code_end": " 처럼 (코스닥 KOSDAQ:)",
    "need_code": "종목코드 필요",
    # What to do, and that the row is left out of the totals until then, is a row of the
    # guide's "막힐 때" table (#110, owner 2026-12-05), here and for the exchange rows.
    "need_currency": "통화 모름: 통화 칸에 적기",
    "fx_currency": "외화 코드: 종목 칸에 적기",
    "fx_base": "는 외화 아님: 산·판 외화 적기",  # after the base's code
    "fx_between": "외화끼리 환전: 아직 안 됨",
    "guessed": "통화 추정: ",
    "need_qty": "수량 필요",
    # A value in a cell the row's type does not use (#47), one per column.
    "no_code": "종목·외화 칸은 비웁니다",
    "no_cur": "통화 칸은 비웁니다",
    "no_qty": "수량 칸은 비웁니다",
    "no_amount": "금액 칸은 비웁니다",
    "no_fee": "수수료·세금 칸은 비웁니다",
    "no_to": "받는 계좌 칸은 비웁니다",
    "need_amount": "금액 필요",
    "short": "보유수량 부족",
    "at_today": "오늘 환율로 계산 (그 외화가 없음)",
    # A sale of a code, or a Sell currency, bought the same day with no Order numbers: the
    # buy was counted first (#47 piece 11a, owner 2026-12-05). A note, in grey.
    "same_day": "같은 날 사고팖: 산 것 먼저 계산",
    "bad_order": "순서는 1~99 정수",  # the hidden Order column (B), red
    "order_error": "같은 날 순서: 1~99 정수",
    # "가진 것보다 480 USD 더 팖: …": the amount and currency come between.
    "over_start": "보유보다 ",
    "over_withdrawn": " 더 뺌",
    "over_sold": " 더 팖",
    # "850 USD 오늘 환율로 환전": a buy's shortfall, after its amount and currency (#47).
    "converted_end": " 오늘 환율로 환전",
    "retry": "다시 적어 주세요",
    "date_error": "날짜를 2026-01-05 처럼 적습니다.",
    "number_error": "0 이상의 숫자를 적습니다.",
    "tickers": "② 종목 설정 (원할 때만. 종목코드를 적고 필요한 칸만 채웁니다)",
    "found": "거래에 나온 종목 (자동)",
    "no_quote": "시세 없음: 수동 현재가 적기",
    "not_traded": "거래에 없는 종목코드",
    "twice": "같은 종목코드가 두 번",
    "settings": "③ 목표 자산과 넣을 금액 (원할 때만)",
    "goal": "목표 자산 (¤)",
    "contribution": "이번에 넣을 금액 (¤)",
    # The settings sheet's title and the line under it (#47).
    "settings_title": "설정",
    "settings_sub": "② 종목 설정과 ③ 목표 자산·넣을 금액을 적는 곳입니다. 원할 때만 적습니다. "
    "거래는 입력 시트에 적습니다.",
})  # fmt: skip
INPUT_TRADE_HEADS = Heads("INPUT_TRADE_HEADS", (
    "날짜", "순서", "계좌", "ID", "구분", "종목·외화\n(환전은 외화)", "통화\n(돈의 통화)",
    "수량\n(환전은 외화 금액)", "금액\n(매매: 수수료 전)", "수수료·세금",
    "받는 계좌\n(이체, 준비 중)", "메모", "종목명", "단가\n(자동)", "정산금액\n(¤)",
    "실현손익\n(¤)", "확인", "입력 안내",
))  # fmt: skip
INPUT_TICKER_HEADS = Heads("INPUT_TICKER_HEADS", (
    "종목코드", "종목명\n(바꿀 때만)", "자산군\n(바꿀 때만)", "목표 비중\n(선택)",
    "수동 현재가\n(시세 없을 때)", "확인",
))  # fmt: skip
INPUT_FOUND_HEADS = Heads("INPUT_FOUND_HEADS", ("종목코드", "확인"))
INPUT_SETTINGS_HEADS = Heads("INPUT_SETTINGS_HEADS", ("항목", "값"))


#: The dashboard's own words; sentence pieces are joined by its formulas.
DASHBOARD = Words("DASHBOARD", {
    "bar": "PORTFOLIO  내 포트폴리오",
    "no_price": "시세를 못 가져온 종목이 ",
    "no_price_end": "개 있어 합계가 실제보다 작습니다. 설정 시트 ② 의 확인 칸을 보세요.  ",
    "no_rate": "환율을 못 가져온 통화가 있습니다. 사용법의 환율이 0 으로 나온다 를 보세요.  ",
    # "GBP 환율을 못 가져와 2023-05-02 환전의 환율로 계산합니다." (#47)
    "trade_rate": "",
    "trade_rate_mid": " 환율을 못 가져와 ",
    "trade_rate_end": " 환전의 환율로 계산합니다.  ",
    "saved": "실시간 시세 대신 저장해 둔 시세를 쓰는 종목이 ",
    "saved_end": "개 있습니다.",
    "market": "시장, 최근 3개월",
    "total": "총자산 (¤)",
    "base_is": "기준 통화 ",
    "net_in": "넣은 돈",
    "net_in_cash": "입금 - 출금",
    "net_in_stock": "매수 - 매도 - 배당",
    "made": "번 돈",
    "made_fmt": '"수익률 "+0.0%;"수익률 "-0.0%;"수익률 0.0%"',
    "today": "오늘 변동",
    "today_fmt": '"주식 "+0.00%;"주식 "-0.00%;"주식 0.00%"',
    "xirr": "연환산 수익률",
    "xirr_sub": "입출금 시점 반영",
    "sp500": "같은 기간 S&P 500",
    "kospi": "KOSPI ",
    "now": "지금 자산",
    "goal": "목표 자산",
    "goal_unset": "목표 자산 (설정 시트 ③ 에 적기)",
    "reached": "달성 ",
    "trend": "자산 추이",
    "trend_wait": "자산 추이 (기록이 2줄 쌓이면 표시)",
    "watch": "지금 눈여겨볼 것  ·  각 시트의 결론을 한 줄로",
    "warn": "주의",
    "note": "참고",
    "good": "양호",
    "focus": "집중",
    "focus_top": "가장 큰 종목은 ",
    "focus_share": " 이고 총자산의 ",
    "is": " 입니다.",
    "focus_over": "  한 종목이 20%를 넘습니다.",
    "focus_none": "아직 보유 종목이 없습니다. 입력 시트에 거래를 적으면 채워집니다.",
    "targets": "목표 비중",
    "targets_unset": "목표 비중을 적으면 벗어난 종목을 알려 줍니다 (설정 시트 ②).",
    "targets_ok": "모든 종목이 목표 범위 안에 있습니다.",
    "targets_off": "종목이 목표에서 벗어났습니다. 가장 먼 종목은 ",
    "targets_end": "p) 입니다.  → 리밸런싱 시트",
    "cash": "현금",
    "cash_untracked": "입금이나 환전을 적지 않아 주식만 보고 있습니다.",
    "cash_negative": " 현금이 음수입니다. 입금이나 환전 기록이 빠졌는지 확인하세요.",
    "cash_is": "현금은 ",
    "cash_share": "¤으로 총자산의 ",
    "fx": "환율",
    "fx_share": "외화 자산은 총자산의 ",
    # The rate the way that is 1 or more, both codes named (#47).
    "fx_rate": "  {n} {a}당 평균 {avg} {b}에 샀고 지금은 {now} {b}입니다 (",
    "fx_end": ").  → 통화·환전 시트",
    "div": "배당",
    "div_year": "올해 배당·이자로 ",
    "div_12": "¤, 최근 12개월 ",
    "div_end": "¤을 받았습니다.  → 배당 시트",
    "drawdown": "낙폭",
    "dd_wait": "자산 기록이 쌓이면 고점 대비 얼마나 내려와 있는지 알려 줍니다 "
    "(사용법 시트의 자동 기록).",
    "dd_peak": "지금이 기록상 가장 높은 자산입니다.",
    "dd_below": "지금 자산은 기록상 고점보다 ",
    "dd_end": " 낮습니다.",
    "dd_link": "  → 성과 시트",
    "classes": "자산군",
    "currencies": "통화",
    "largest": "큰 종목  ·  총자산 대비",
    "map": "오늘의 지도  ·  칸 색은 오늘 등락",
    "movers": "오늘 등락  ·  위 3, 아래 3",
    "share": "비중 ",
    "parts": "번 돈은 어디서 왔나",
    "flow": "흐름  ·  최근 12개월",
    "unrealized": "평가손익",
    "realized": "실현손익",
    "income": "배당·이자",
    "fx_gain": "환차익",
    "sum": "합계",
})  # fmt: skip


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
    "twr": "시간가중 수익률",
    "twr_sub": "자산 기록 기준",
    "sp500": "같은 기간 S&P 500",
    "kospi": "KOSPI ",
    "from_peak": "고점 대비",
    "mdd_wait": "기록이 쌓이면 표시",
    "mdd": "최대 낙폭 ",
    "parts": "번 돈은 어디서 왔나",
    "charts": "자산 기록 그림  ·  기록이 2줄 이상 쌓이면 표시",
    "item": "항목",
    "amount": "금액 (¤)",
    "share": "비중",
    "loss": "손실",
    "gain": "이익",
    "unrealized": "평가손익 (들고 있는 종목)",
    "realized": "실현손익 (판 종목)",
    "income": "배당·이자",
    "fx_gain": "환차익 (실현 + 외화 현금)",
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
    "record": "자산 기록  ·  하루 한 줄. 사용법 시트의 자동 기록을 켜면 알아서 쌓입니다",
})  # fmt: skip
#: The by-year and by-account tables' columns: net deposits, buys, sells, realised, income, FX.
PERFORMANCE_FLOWS = Heads("PERFORMANCE_FLOWS", (
    "넣은 돈 (입금 - 출금)", "매수", "매도", "실현손익", "배당·이자", "실현 환차익",
))  # fmt: skip
#: The asset record's headings, by column.
PERFORMANCE_RECORD_HEADS = Words("PERFORMANCE_RECORD_HEADS", {
    "B": "날짜", "C": "총자산 (¤)", "D": "넣은 돈 (¤)", "E": "번 돈 (¤)", "F": "기간 수익률",
    "G": "누적 지수", "H": "지수 고점", "I": "낙폭", "J:N": "메모",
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
})  # fmt: skip

#: The holdings view's own words.
HOLDINGS_VIEW = Words("HOLDINGS_VIEW", {
    "bar": "HOLDINGS  보유종목",
    "bar_right": "평가금액 큰 순서  ",
    "count": "보유 종목 수",
    "count_sub": "지금 들고 있는 종목",
    "value": "주식 평가금액",
    "base_is": "기준 통화 ",
    "cost": "매입원가",
    "cost_sub": "들고 있는 종목 원가",
    "pl": "평가손익",
    "pl_fmt": '"수익률 "+0.0%;"수익률 "-0.0%;"수익률 0.0%"',
    "today": "오늘 변동",
    "today_sub": "오늘 주가 변동",
    "largest": "가장 큰 종목",
    "largest_fmt": '"주식의 "0.0%',
    "locked": "확정한 돈 (누적)",
    "locked_sub": "실현손익 + 배당·이자",
    "held": "지금 들고 있는 종목",
    "helper": "계산 줄",
    "held_note": "{n}종목까지 보여 줍니다. 평균단가와 현재가는 그 종목의 통화 기준, 평가금액과 "
    "손익은 ¤화 기준(환율 변동 포함)입니다.",
    "closed": "다 판 종목  ·  지금은 없지만 거래가 있었던 종목",
})  # fmt: skip
HOLDINGS_VIEW_HEADS = Words("HOLDINGS_VIEW_HEADS", {
    "B": "종목", "C": "자산군 · 통화", "D": "수량", "E": "평균단가", "F": "현재가",
    "G": "오늘", "H": "52주 위치\n(저점 ← → 고점)", "I": "평가금액 (¤)", "J": "비중",
    "K": "평가손익 (¤)", "L": "수익률", "M": "손익", "N": "최근 3개월",
})  # fmt: skip
HOLDINGS_VIEW_CLOSED_HEADS = Words("HOLDINGS_VIEW_CLOSED_HEADS", {
    "B": "종목", "C:D": "실현손익 (¤)", "E:F": "받은 배당 (¤)", "G:H": "합계 (¤)", "I:N": "",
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
    "fx_gain": "환차익 (실현 + 현금)",
    "fx_gain_sub": "환율이 움직여 번 돈",
    "negative": "현금이 음수인 통화가 있습니다. 입금이나 환전 기록이 빠졌는지 입력 시트를 "
    "확인하세요.",
    "by_currency": "통화별 자산  ·  주식 + 현금",
    "sum": "합계",
    "exchanges": "환전 성적  ·  외화를 얼마에 사서 얼마에 팔았나",
    "exchanges_note": "실현 환차익은 외화를 ¤화로 되팔 때만 그때까지의 평균 원가와 견주어 "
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
    "J": "지금 환율이\n산 환율보다", "K": "실현 환차익\n(¤)", "L": "남은 외화\n현금",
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
    "fx_gain": "실현 환차익 합계 (¤)",
    "cash": "현금 {cur}",
    "fx_cost": "외화 현금 원가 {cur} (¤)",
    "qty": "{code} 수량",
    "cost": "{code} 원가",
    "cost_krw": "{code} 원가 (¤)",
})  # fmt: skip
CHECK_HEADS = Heads("CHECK_HEADS", ("항목", "따로 계산한 값", "시트의 값", "판정"))


#: The guide sheet's words. A line is (label, text, muted); a table is (headers, rows).
GUIDE = Words("GUIDE", {
    "bar": "GUIDE  사용법",
    "bar_right": "거래는 입력 시트에, 설정은 설정 시트에 적습니다  ",
    "start": "처음 시작하기",
    "example": "이렇게 적습니다  ·  입력 시트 ① 의 예",
    "fields": "구분마다 적는 칸",
    "sheets": "시트마다 답해 주는 질문",
    "stuck": "막힐 때",
    "how": "계산 방식",
    "empty": "비움",  # a cell the type leaves empty, shown muted
    "example_note": "종목코드: 미국은 티커만 (AAPL), 다른 시장은 거래소를 붙입니다 (KRX:005930, "
    "코스닥은 KOSDAQ:). 종목명은 구글 금융에서 가져오며, 바꾸려면 설정 시트 ② 종목 설정에 "
    "적습니다.",
    "field_note": "구분을 고르면 적을 칸에만 색이 칠해집니다. 빠진 것이 있으면 확인 칸에 빨간 "
    "글씨로 나옵니다.",
    # Under the field table (#47 piece 12): the settled amount, and a dividend after tax.
    "amount_note": "금액은 주문 화면이 아니라 거래 내역에 찍힌 금액을 적습니다. 주문 때 환율은 "
    "다음 영업일 정산 때 바뀔 수 있습니다.",
    "dividend_note": "증권사가 세후 금액만 보여 주면, 받은 금액에 뗀 세금을 더해 금액에, 뗀 "
    "세금은 수수료·세금에 적습니다. 세금을 모르면 받은 금액만 적고 세금은 비워도 합계는 "
    "맞습니다.",
})  # fmt: skip
GUIDE_GLANCE = Heads[tuple[str, str, bool]]("GUIDE_GLANCE", (
    ("이 파일은", "증권 계좌에서 한 거래를 한 줄씩 적으면, 지금 얼마를 들고 있고 얼마를 "
     "벌었는지 알아서 계산해 보여 줍니다.", False),
    ("적는 곳", "입력 시트와 설정 시트뿐입니다. 파란 글씨 칸만 적습니다. 다른 시트는 보기만 "
     "합니다.", False),
    ("자동인 것", "주가, 환율, 종목명, 통화, 자산군, 계좌 목록, 평균단가, 손익, 배당 합계, "
     "리밸런싱 계산.", False),
))  # fmt: skip
GUIDE_START = Heads[tuple[str, str, bool]]("GUIDE_START", (
    ("1", "입력 시트 ① 의 첫 줄에 증권 계좌에 넣은 돈을 적습니다. 구분은 입금, 금액 칸에 금액.",
     False),
    ("2", "산 주식을 한 줄씩 적습니다. 구분은 매수, 종목코드, 수량, 금액(수수료 전 합계). "
     "순서는 상관없습니다. 예전 거래를 맨 아래에 적어도 날짜대로 계산합니다.", False),
    ("3", "", False),  # the base's own line, `GUIDE_FX_STEP` (`guide_start`)
    ("4", "대시보드 시트를 엽니다. 숫자가 나오면 끝입니다. 주가와 환율은 구글 금융 값이라 최대 "
     "20분쯤 늦습니다.", False),
    # The person's own time zone in every build, Seoul only as Korea's (#132, owner 2026-12-05).
    ("", "처음 한 번: 파일 > 설정 > 시간대를 사는 곳의 시간대로 바꿉니다 (한국이면 (GMT+09:00) "
     "서울). 안 바꾸면 오늘 날짜가 하루 어긋날 수 있습니다.", True),
    ("5", "원하면 설정 시트 ② 종목 설정에 종목코드와 목표 비중을, ③ 에 목표 자산과 넣을 금액을 "
     "적습니다. 안 적어도 됩니다.", False),
))  # fmt: skip
GUIDE_EXAMPLE_HEADS = Heads("GUIDE_EXAMPLE_HEADS", (
    "무엇을 했나", "날짜", "계좌", "구분", "종목·외화", "통화", "수량", "금액", "수수료·세금",
))  # fmt: skip
#: The start step's exchange line and the example rows follow the base (#47 piece 12b,
#: owner 2026-12-05): each base explains with its own money and a foreign one, the dollar,
#: or the euro in a dollar build (Google gives no quote for `TYO:7203`, owner 2026-12-05),
#: so that only the won's build names the won.
GUIDE_FX_STEP = Words("GUIDE_FX_STEP", {
    "KRW": "달러로 바꿨다면 구분을 외화 사기로 고르고, 종목 칸에 USD, 수량 칸에 달러 금액, "
    "금액 칸에 낸 원화를 적습니다.",
    "USD": "유로로 바꿨다면 구분을 외화 사기로 고르고, 종목 칸에 EUR, 수량 칸에 유로 금액, "
    "금액 칸에 낸 달러를 적습니다.",
    "JPY": "달러로 바꿨다면 구분을 외화 사기로 고르고, 종목 칸에 USD, 수량 칸에 달러 금액, "
    "금액 칸에 낸 엔을 적습니다.",
    "EUR": "달러로 바꿨다면 구분을 외화 사기로 고르고, 종목 칸에 USD, 수량 칸에 달러 금액, "
    "금액 칸에 낸 유로를 적습니다.",
})  # fmt: skip
#: Said after the line under the examples, in the bases named only (#136, owner
#: 2026-12-05): the yen build's examples buy a Tokyo stock, which Google gives no quote.
GUIDE_EXAMPLE_EXTRA = Words("GUIDE_EXAMPLE_EXTRA", {
    "JPY": "도쿄 종목(TYO:)은 구글 시세가 오지 않습니다. 설정 시트 ② 종목 설정의 수동 현재가 "
    "칸에 현재가를 손으로 적습니다.",
})  # fmt: skip
#: The example's days and account, the same in every base. Lower case: `language` reads
#: every upper-case name as a table both languages hold.
_day, _acct = ("2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-04-15",
               "2026-05-20"), "일반"  # fmt: skip
_apple = (
    ("애플 3주를 228.5달러에 삼", _day[3], _acct, "매수", "AAPL", "", "3", "685.5", "0.1"),
    ("애플 배당 0.78달러, 세금 0.12", _day[4], _acct, "배당", "AAPL", "", "", "0.78", "0.12"),
)  # fmt: skip
#: Per base, the example's rows: (base, rows). A SAP buy names its currency, which Google
#: cannot be relied on to give for `ETR:` (`money.GUESSES`).
GUIDE_EXAMPLES = Heads[tuple[str, tuple[tuple[str, ...], ...]]]("GUIDE_EXAMPLES", (
    ("KRW", (
        ("계좌에 1,000만 원 입금", _day[0], _acct, "입금", "", "", "", "10,000,000", ""),
        ("삼성전자 10주를 71,000원에 삼", _day[1], _acct, "매수", "KRX:005930", "", "10", "710,000",
         "150"),
        ("1,000달러를 1,450원에 환전", _day[2], _acct, "외화 사기", "USD", "KRW", "1,000",
         "1,450,000", ""),
        *_apple,
        ("삼성전자 5주를 80,000원에 팖", _day[5], _acct, "매도", "KRX:005930", "", "5", "400,000",
         "920"),
    )),
    ("USD", (
        ("계좌에 1만 달러 입금", _day[0], _acct, "입금", "", "", "", "10,000", ""),
        ("애플 10주를 228.5달러에 삼", _day[1], _acct, "매수", "AAPL", "", "10", "2,285", "1"),
        ("1,000유로를 1,150달러에 환전", _day[2], _acct, "외화 사기", "EUR", "USD", "1,000",
         "1,150", ""),
        ("SAP 4주를 220유로에 삼", _day[3], _acct, "매수", "ETR:SAP", "EUR", "4", "880", "2"),
        ("SAP 배당 8유로, 세금 2", _day[4], _acct, "배당", "ETR:SAP", "", "", "8", "2"),
        ("애플 5주를 250달러에 팖", _day[5], _acct, "매도", "AAPL", "", "5", "1,250", "1"),
    )),
    ("JPY", (
        ("계좌에 100만 엔 입금", _day[0], _acct, "입금", "", "", "", "1,000,000", ""),
        ("도요타 200주를 2,800엔에 삼", _day[1], _acct, "매수", "TYO:7203", "", "200", "560,000",
         "500"),
        ("1,000달러를 150엔에 환전", _day[2], _acct, "외화 사기", "USD", "JPY", "1,000", "150,000",
         ""),
        *_apple,
        ("도요타 100주를 3,000엔에 팖", _day[5], _acct, "매도", "TYO:7203", "", "100", "300,000",
         "500"),
    )),
    ("EUR", (
        ("계좌에 1만 유로 입금", _day[0], _acct, "입금", "", "", "", "10,000", ""),
        ("SAP 10주를 220유로에 삼", _day[1], _acct, "매수", "ETR:SAP", "EUR", "10", "2,200", "5"),
        ("1,000달러를 0.87유로에 환전", _day[2], _acct, "외화 사기", "USD", "EUR", "1,000", "870",
         ""),
        *_apple,
        ("SAP 5주를 240유로에 팖", _day[5], _acct, "매도", "ETR:SAP", "", "5", "1,200", "5"),
    )),
))  # fmt: skip
GUIDE_FIELD_HEADS = Heads("GUIDE_FIELD_HEADS", (
    "구분", "종목·외화", "통화", "수량", "금액", "수수료·세금", "받는 계좌",
))  # fmt: skip
#: Per type (or pair of types, joined with ", "), what each input column takes.
GUIDE_FIELD_ROWS = Heads[tuple[tuple[Kind, ...], tuple[str, ...]]]("GUIDE_FIELD_ROWS", (
    ((Kind.DEPOSIT, Kind.WITHDRAWAL),
     ("비움", "외화일 때만", "비움", "금액", "비움", "비움")),
    ((Kind.BUY, Kind.SELL),
     ("적음", "선택", "주식 수", "수수료 전 합계", "수수료와 세금", "비움")),
    ((Kind.DIVIDEND,), ("적음", "비움", "비움", "받은 금액 (세전)", "뗀 세금", "비움")),
    ((Kind.INTEREST,), ("비움", "외화일 때만", "비움", "받은 금액", "뗀 세금", "비움")),
    ((Kind.FX_BUY,),
     ("산 외화", "¤ (비워도 됨)", "산 외화 금액", "낸 돈 (¤)", "환전 수수료 (¤)", "비움")),
    ((Kind.FX_SELL,),
     ("판 외화", "¤ (비워도 됨)", "판 외화 금액", "받은 돈 (¤)", "환전 수수료 (¤)", "비움")),
    ((Kind.SPLIT,), ("적음", "비움", "늘어난 주식 수", "비움", "비움", "비움")),
))  # fmt: skip
GUIDE_SHEETS = Heads[tuple[str, str]](
    "GUIDE_SHEETS",
    (
        ("대시보드", "지금 내 자산은 얼마이고, 넣은 돈보다 얼마나 불었나? 오늘은 어땠나?"),
        ("입력", "(적는 곳) ① 거래."),
        (
            "설정",
            "(적는 곳) ② 종목 설정 (목표 비중, 수동 현재가, 종목명, 자산군), ③ 목표 자산과 "
            "넣을 금액.",
        ),
        ("보유종목", "무엇을 얼마나 들고 있고, 종목마다 얼마나 벌고 있나?"),
        ("통화·환전", "¤화 자산과 외화 자산은 각각 얼마인가? 환전은 잘했나?"),
        ("배당", "배당을 한 해에 얼마 받고, 어느 종목이 몇 월에 주나?"),
        ("리밸런싱", "목표 비중에 맞추려면 무엇을 얼마나 사고팔아야 하나?"),
        ("성과", "번 돈은 어디서 왔고, 시장보다 잘했나? 해마다 어땠나?"),
    ),
)
GUIDE_STUCK_HEADS = Heads("GUIDE_STUCK_HEADS", ("이런 일이 생기면", "이렇게 합니다"))
GUIDE_STUCK_ROWS = Heads[tuple[str, str]]("GUIDE_STUCK_ROWS", (
    ("확인: 빨간 글씨", "글씨가 빠진 것을 알려 줍니다. 예: 수량 필요, 금액 필요, "
     "보유수량 부족."),
    # The markets Google gives no quote for, named (#136, owner 2026-12-05).
    ("종목의 현재가가 0 이다", "먼저 거래소를 확인합니다 (KRX:, 코스닥은 KOSDAQ:). 도쿄(TYO:), "
     "상하이(SHA:), 싱가포르(SGX:) 종목은 구글 시세가 오지 않습니다. 이런 종목이나 구글 금융에 "
     "없는 종목은 설정 시트 ② 종목 설정에 종목코드와 수동 현재가를 적습니다."),
    ("종목명이 영어로 나온다", "설정 시트 ② 종목 설정에 종목코드를 적고 종목명 칸에 한글 이름을 "
     "적습니다."),
    ("자산군이 틀리게 나온다", "설정 시트 ② 종목 설정에 종목코드를 적고 자산군을 고릅니다. "
     "비우면 이름과 통화로 짐작합니다."),
    ("현금이 음수로 나온다", "입금이나 환전 기록이 빠졌습니다. 주식만 볼 생각이면 입금과 환전을 "
     "아예 적지 않으면 됩니다."),
    ("확인: 보유보다 … 더 뺌·팖", "가진 외화보다 더 빼거나 팔았습니다. 빠진 "
     "외화 사기나 입금이 있는지 확인합니다."),
    ("확인: … 오늘 환율로 환전", "가진 외화보다 더 산 만큼을 기준 통화에서 오늘 "
     "환율로 바꾼 것으로 칩니다 (통합증거금). 원가가 날마다 바뀌니, 실제로 환전했다면 그 외화 "
     "사기 줄을 넣습니다."),
    # The hidden Order column (#47 piece 11a, owner 2026-12-05).
    ("확인: 같은 날 사고팖", "그날 산 것을 먼저 계산했습니다. 판 것이 먼저였다면 "
     "A~C 열 머리를 오른쪽 클릭 → 열 표시로 순서 열을 열고, 그날 줄에 실제 순서대로 "
     "1, 2, 3 … 을 적습니다."),
    # The check column's short message, and what to do (#110, owner 2026-12-05).
    ("확인: 통화 모름", "구글 금융이 이 종목의 통화를 모릅니다. 그 종목의 거래 한 줄의 통화 "
     "칸에 적습니다 (예: USD). 그때까지 합계에서 뺍니다."),
    # The exchange rows' short messages, and what to do (#110, owner 2026-12-05).
    ("확인: 외화 코드, … 외화 아님", "외화 사기·팔기 줄의 종목 칸에는 산 외화나 판 외화를 세 "
     "글자로 적습니다. 기준 통화는 외화가 아니니 적지 않습니다. 그때까지 합계에서 뺍니다."),
    ("확인: 외화끼리 환전", "두 외화를 서로 바꾼 줄은 아직 계산하지 못해 합계에서 뺍니다 "
     "(#49)."),
    ("환율이 0 으로 나온다", "구글 금융이 그 통화의 환율을 주지 않고, 금액을 적은 그 통화의 "
     "외화 사기나 외화 팔기 줄도 없습니다. 실제로 환전한 줄을 넣으면 그 환율로 계산합니다."),
    ("예전 거래를 중간에 넣었다", "날짜대로 다시 계산합니다. 목표 비중 같은 종목 설정은 "
     "종목코드에 붙어 있어 그대로입니다."),
    ("거래를 날짜순으로 보고 싶다", "입력 시트 날짜 제목의 단추에서 정렬을 고릅니다. 줄이 통째로 "
     "움직입니다. 값으로 걸러도 거래 줄만 숨습니다."),
    ("숫자가 한참 안 바뀐다", "주가와 환율은 최대 20분쯤 늦습니다. 구글 금융이 잠시 값을 못 줄 "
     "때도 있습니다."),
    ("오늘 날짜가 하루 어긋난다", "시간대가 사는 곳과 다릅니다. 파일 > 설정 > 시간대를 사는 "
     "곳의 시간대로 바꿉니다 (한국이면 서울)."),
    ("같은 종목이 두 줄로 나온다", "종목코드를 다르게 적은 것입니다 (AAPL 과 NASDAQ:AAPL). 한 "
     "종목은 늘 같은 모양으로 적습니다. 005930 과 KRX:005930 도 서로 다른 종목입니다."),
    # The template is not released, so rows in the old form are moved by hand (#47).
    ("예전 형식으로 적은 줄", "새 파일에 거래를 옮겨 적습니다. 매수·매도는 금액 칸에 수량에 "
     "단가를 곱한 값을 적고 환율은 버립니다. 환전 줄은 외화 사기·팔기로 바꿔 종목에 외화, "
     "수량에 외화 금액, 금액에 수량에 환율을 곱한 값을 적습니다."),
))  # fmt: skip
GUIDE_HOW = Heads[tuple[str, str]]("GUIDE_HOW", (
    ("평균단가", "이동평균법이고 종목코드별로 계산합니다 (계좌를 나누지 않습니다). 매수 수수료는 "
     "원가에 더합니다."),
    ("실현손익", "판 금액에서 수수료·세금과 평균 원가를 뺀 값입니다."),
    ("¤화와 외화","평균단가와 현재가는 그 종목의 통화로, 평가금액과 손익은 ¤화로 (환율 변동 "
     "포함) 보여 줍니다."),
    ("외화의 ¤화 값", "외화 거래는 그때 들고 있던 외화의 평균 원가로 계산합니다. 그 외화가 "
     "없을 때만 오늘 환율을 쓰고, 확인 칸에 회색으로 적습니다."),
    ("환차익", "외화를 ¤화로 되팔 때만 평균 원가와 견주어 잡습니다. 외화로 주식을 사면 원가가 "
     "그대로 옮겨 갑니다. 남은 외화 현금은 오늘 환율로 평가합니다."),
    ("현금", "입금이나 환전이 한 줄이라도 있으면 현금까지 계산하고, 없으면 주식만 봅니다."),
    ("색", "오르면 초록, 내리면 빨강입니다. 파란 글씨 칸은 입력 시트와 설정 시트에만 있습니다."),
    ("한도", "거래 줄 수는 한도가 없습니다 (입력 시트는 2,000줄까지 꾸며 두었고, 아래에 줄을 더 "
     "붙이면 됩니다). 시세는 종목 200개까지, 자산 기록은 500줄까지입니다."),
    ("숨긴 시트", "거래 계산, 보유 계산, 통화 계산, 환율과 목록은 계산용입니다. 보기 > 숨겨진 시트 "
     "표시에서 열 수 있습니다."),
    ("시간대", "파일을 가져온 직후에는 시간대가 사는 곳과 다를 수 있습니다. 파일 > 설정 > "
     "시간대를 사는 곳의 시간대로 바꿉니다 (한국이면 서울. 자동 기록을 켜면 알아서 바뀝니다)."),
))  # fmt: skip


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
    "footer": "거래에 처음 나온 순서로 {n}종목까지 보여 줍니다. 팔고 사서 맞추기는 지금 "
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


#: The lists sheet's own words.
LISTS = Words("LISTS", {
    "title": "환율과 목록",
    "sub": "다른 시트가 같이 쓰는 값을 모아 둔 곳입니다. 여기는 고치지 않습니다.",
    "h_currency": "통화\n(선택 목록)",
    "h_account": "계좌\n(거래에서)",
    "h_kind": "구분\n(적는 낱말)",
    "h_code": "코드",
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
    "total": "총자산 (¤)",
    "net_in": "넣은 돈 (순입금, ¤)",
    "xirr": "연환산 수익률 (XIRR)",
    "sp500": "같은 기간 S&P 500",
    "kospi": "같은 기간 KOSPI",
    "from_peak": "고점 대비 (기록 기준)",
    "first_day": "첫 거래일",
    "twr": "시간가중 수익률 (기록 기준)",
    "max_drawdown": "최대 낙폭 (기록 기준)",
})  # fmt: skip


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
