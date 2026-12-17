"""Every user-visible string the sheets share, keyed by an internal id.

The Korean words; `labels_en` holds the English ones with the same keys, and a
build reads the language it was asked for (`language`). The sheet modules look
words up here instead of writing them inline, so a language changes these
tables, not the sheets. The guide sheet's Korean words are in `labels_guide`
(#135), the English ones in `labels_guide_en`; they are read from here all the same.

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
    "U": "배당·이자\n(¤)", "V": "실현 환차손익\n(¤)", "W": "밖에서 오간 돈\n(¤)",
    "X": "보유수량\n(거래 뒤)", "Y": "원가\n(거래 뒤)", "Z": "원가\n(¤, 거래 뒤)", "AA": "월",
    "AB": "현금 순서\n(날짜, 번호, 구분, 줄)",
    "AC": "외화 잔고\n(거래 전)", "AD": "외화 잔고\n(거래 뒤)",
    "AE": "외화 원가\n(¤, 거래 뒤)", "AF": "오늘 환율로\n계산",
    "AG": "외화 잔고\n부호 바뀜", "AH": "외화 원가\n부호", "AI": "가진 것보다\n더 나감",
    "AJ": "외화 잔고 누적\n(환전 전)", "AK": "앞 매수가\n환전한 양", "AL": "모자라서\n환전한 양",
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
    # An exchange between two foreign currencies (#49): the currency received.
    "BN": "받은 외화", "BO": "받은 금액", "BP": "받은 외화\n로그 누적", "BQ": "받은 외화\n회차",
    "BR": "받은 외화\n부호", "BS": "준 외화 원가\n(받은 것 빼고)", "BT": "넘어간 원가\n(¤)",
    "BU": "넘어간 원가\n가중",
    # A return of capital lowers the cost (#75).
    "BV": "원가 누적\n(비율 반영 전)", "BW": "0 밑으로\n못 가게 채움",
    "BX": "0 밑으로\n못 가게 채움\n(거래 전)",
    "BY": "원가 남는 비율\n(¤)", "BZ": "원가 비율 로그\n(¤)", "CA": "원가 다 씀\n(¤)",
    "CB": "원가 로그 누적\n(¤)", "CC": "원가 회차\n(¤)",
    # A transfer between two accounts (#75).
    "CD": "옮긴 수량", "CE": "옮긴 금액\n(¤)", "CF": "옮겨 받은\n계좌",
    "CG": "계좌\n수량 부족",
    # A corporate action (#75).
    "CH": "옛 종목", "CI": "거래의\n수량 변화", "CJ": "내준 수량", "CK": "옛 종목\n수량 변화",
    "CL": "옛 종목에\n남는 비율", "CM": "남는 비율\n로그", "CN": "원가 모두\n옮김",
    "CO": "거래의\n가중 원가", "CP": "거래의\n가중 원가 (¤)",
    "CQ": "옛 종목\n원가 변화", "CR": "옛 종목\n원가 변화 (¤)", "CS": "수량 잘못돼\n뺀 줄",
    "CT": "금액 없는\n앞선 줄", "CU": "그날 환율",
    "CV": "밖에서 오간 돈\n(그 통화)",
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
    "AX": "통화\n(옛 종목 전)", "AY": "시세 없음\n(앱이 읽음)", "BA": "줄 번호",
})  # fmt: skip

#: The currency calculation sheet's own words; `heads` maps its column headings.
CURRENCY_CALC = Words("CURRENCY_CALC", {
    "title": "통화 계산",
    "sub": "통화마다 주식과 현금을 모으고 기준 통화로 평가하는 곳입니다. 여기는 고치지 않습니다.",
    "total": "합계",
    "top_foreign": "가장 큰 외화",
    "chosen_foreign": "고른 외화 (없으면 가장 큰 외화)",
    "view_rate": "다른 통화로 보기의 환율",
})  # fmt: skip
CURRENCY_CALC_HEADS = Words("CURRENCY_CALC_HEADS", {
    "A": "통화", "B": "주식", "C": "현금", "D": "합계", "E": "환율 (¤)", "F": "¤화 평가",
    "H": "비중", "J": "현금\n환평가손익", "L": "¤화 자산", "M": "외화 자산",
    "N": "산 외화", "O": "쓴 ¤화", "P": "평균 산 환율", "Q": "판 외화", "R": "받은 ¤화",
    "S": "평균 판 환율", "T": "실현 환차손익", "U": "지금 환율", "V": "지금이\n산 환율보다",
    "W": "실시간 환율", "X": "저장된 환율\n(스크립트)", "Y": "저장 통화\n(스크립트)",
    "Z": "달러 거친\n환율", "AA": "마지막 환전의\n환율", "AB": "쓴 환전의\n날짜",
    "AC": "저장된 환율의\n날짜 (스크립트)", "AD": "쓴 저장 환율의\n날짜",
    "AE": "날짜 모르는\n저장 환율", "AF": "보이는 순서\n(기준 다음 큰 순)",
})  # fmt: skip
PAST_RATES = Words("PAST_RATES", {
    "title": "지난 환율",
    "sub": "첫 거래 무렵부터 오늘까지 통화마다 하루 한 줄씩, 기준 통화로 친 환율입니다. 여기는 "
    "고치지 않습니다.",
    "h_day": "날짜",
    "h_rate": "환율 (¤)",
    "end": "환율은 이 줄 위까지 채워집니다.",
})  # fmt: skip
PAST_CLOSES = Words("PAST_CLOSES", {
    "title": "지난 시세",
    "sub": "A3 의 날짜부터 오늘까지 종목마다 하루 한 줄씩, 그날의 종가입니다. A열의 위에서부터 "
    "100개까지 받습니다. 여기는 고치지 않습니다.",
    "h_code": "종목코드\n(가진 것 먼저)",
    "h_start": "종가를 받는\n첫 날짜",
    "h_day": "날짜",
    "h_close": "종가\n(종목 통화)",
    "end": "종가는 이 줄 위까지 채워집니다.",
})  # fmt: skip
DAILY_ASSETS = Words("DAILY_ASSETS", {
    "title": "날짜별 자산",
    "sub": "하루 한 줄씩, 그날까지의 거래를 그날의 종가와 환율로 친 총자산입니다. 마지막 줄은 "
    "오늘이고 지금 시세와 환율로 칩니다. 대시보드의 총자산과 다를 수 있습니다: 지난 시세가 없는 "
    "종목은 원가로 치고(직접 매긴 값 열), 가격 날짜가 없는 수동 현재가는 쓰지 않습니다. A3 은 날 "
    "수입니다. 여기는 고치지 않습니다.",
    "h_day": "날짜",
    "h_total": "총자산 (¤)",
    "h_net_in": "넣은 돈 (¤)",
    "h_by_hand": "직접 매긴 값 (¤)",
    "h_beyond": "100개 밖의\n종목 (¤)",
    "h_rate": "환율 (¤)",
    "h_cash": "현금 (¤)",
    "h_quoted": "종가로 친 값 (¤)",
    "h_hand": "직접 적은 가격\n또는 원가 (¤)",
    "h_put_in": "그날 넣은 돈 (¤)",
    "h_taken_out": "그날 뺀 돈 (¤)",
    "h_return": "하루 수익률",
    "h_index": "누적 지수",
    "h_peak": "지수 고점",
    "h_drawdown": "낙폭",
    "end": "날짜는 이 줄 위까지 채워집니다.",
})  # fmt: skip
#: The weekly assets sheet's own words; its headings are the daily sheet's (#494).
WEEKLY_ASSETS = Words(
    "WEEKLY_ASSETS",
    {
        "title": "주별 자산",
        "sub": "날짜별 자산에서 한 주에 한 줄만 뽑았습니다: 일요일 줄과 마지막 줄(오늘)입니다. "
        "앱과 그래프가 읽습니다. 여기는 고치지 않습니다.",
        "end": "주는 이 줄 위까지 채워집니다.",
        "h_label": "그래프 날짜 글자",
    },
)
#: The weekly benchmark sheet's own words (#495).
WEEKLY_BENCH = Words(
    "WEEKLY_BENCH",
    {
        "title": "주별 벤치마크",
        "sub": "고른 벤치마크를 주별 자산과 같은 주에 놓고, 내 시간가중수익률과 나란히 둡니다. "
        "두 수익률은 같은 날(첫 거래일과 5년 전 중 늦은 날)부터 셉니다. 여기는 고치지 않습니다.",
        "h_close": "벤치마크 종가",
        "h_bench": "벤치마크 누적",
        "h_mine": "내 누적",
        "h_label": "그래프 날짜 글자",
        "h_day": "날짜",
        "h_price": "지수 값",
        "h_rate": "환율",
        "h_stat": "지표",
        "h_portfolio": "내 것",
        "h_benchmark": "벤치마크",
        "h_difference": "차이",
        "s_cagr": "연환산 수익률 (CAGR)",
        "s_max_drawdown": "최대 낙폭",
        "s_drawdown": "현재 낙폭",
        "s_volatility": "변동성",
        "s_sharpe": "샤프",
        "s_worst_month": "가장 나쁜 달",
        "s_up_months": "오른 달 비율",
        "s_return": "누적 수익률",
        "end": "지수와 환율의 기록은 이 줄 위까지 채워집니다.",
    },
)


#: The input sheet's own words.
INPUT = Words("INPUT", {
    "title": "입력",
    "sub": "거래는 이 시트에 적습니다. 구분을 고르면 적을 칸에만 색이 칠해집니다. 제목의 "
    "단추로 정렬하거나 값으로 거를 수 있습니다. ② 종목 설정과 ③ 목표 자산·넣을 금액은 설정 "
    "시트에 있습니다.",
    "trades": "① 거래 (한 줄씩, 순서는 상관없습니다)",
    "check": "자동 확인 · 입력·붙여넣기 금지",
    "blocked": "막힌 자동 열: ",
    "blocked_end": ". 그 열의 4행 아래 칸에 든 값을 지우세요.",
    "hidden_col": "(숨김)",
    "rows_note": "줄이 더 필요하면 {last}행을 오른쪽 클릭 → '위에 행 1개 삽입' "
    "(꾸밈·검사 따라옴)",
    "unknown_kind": "모르는 구분: 목록에서 고르기",
    "kind_warning": "목록에 없는 구분입니다. 목록에서 고르세요. 모르는 낱말이면 확인 칸에 안내가 "
    "나옵니다.",
    "unrated": "환율 없는 통화: 통화 칸 확인",
    # A minor unit in the Currency cell (#93), around the unit and its major currency:
    # `GBX: 통화 GBP, 금액도 GBP 로 적기`.
    "minor_a": ": 통화 ",
    "minor_b": ", 금액도 ",
    "minor_c": " 로 적기",
    "need_date": "날짜 필요",
    # Around "KRX:" and the six digits typed.
    "bare_code_start": "",
    "bare_code_end": " 처럼 (코스닥 KOSDAQ:)",
    "need_code": "종목코드 필요",
    # What to do, and that the row is left out of the totals until then, is a row of the
    # guide's "막힐 때" table (#110, decided 2026-12-05), here and for the exchange rows.
    "need_currency": "통화 모름: 통화 칸에 적기",
    "fx_currency": "외화 코드: 종목 칸에 적기",
    "fx_base": "는 외화 아님: 산·판 외화 적기",  # after the base's code
    "same_code": "종목과 통화가 같음: 하나 고치기",
    # A row whose currency another row of its code overrides (#293), around the one counted:
    # `통화 다름: 다른 줄의 GBP 로 계산`.
    "mixed_start": "통화 다름: 다른 줄의 ",
    "mixed_end": " 로 계산",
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
    # A transfer (#75, decided 2026-12-07): its red messages, and a grey note.
    "need_account": "계좌 필요",
    "need_to": "받는 계좌 필요",
    "same_to": "받는 계좌가 같음: 다른 계좌 적기",
    "moved_short": "보낸 계좌에 수량 부족",
    # A sale of more than its own account holds, while enough is held in all (#75).
    "sold_short": "계좌에 수량 부족",
    "new_to": "처음 보는 계좌",
    # A merger, a spin-off or a demerger (#75, decided 2026-12-07): red, then a grey note.
    "need_old": "옛 종목 필요 (통화 칸)",
    "same_old": "새 종목과 옛 종목이 같음",
    "need_given": "내준 주식 수 필요 (금액 칸)",
    "need_ratio": "비율 필요 (금액 칸)",
    "bad_ratio": "비율: 0보다 크고 100%까지",
    "old_not_held": "옛 종목이 이 계좌에 없음",
    "fraction_start": "단주 ",  # the part of a share comes between
    "fraction_end": "주: 돈 받으면 매도",
    "at_today": "오늘 환율로 계산 (그 외화가 없음)",
    # A sale of a code, or a Sell currency, bought the same day with no Order numbers: the
    # buy was counted first (#47 piece 11a, decided 2026-12-05). A note, in grey.
    "same_day": "같은 날 사고팖: 산 것 먼저 계산",
    # Two rows share a hidden ID (#70, decided 2026-12-06): a note, in grey, last.
    "dup_id": "ID 중복: 앱이 새 ID 줌",
    # The same, on a row below the trades block, where the app writes nothing (#385).
    "dup_id_below": "ID 중복: 거래 구역 안으로 옮기기",
    "bad_order": "순서는 1~99 정수",  # the hidden Order column (B), red
    "order_error": "같은 날 순서: 1~99 정수",
    # "가진 것보다 480 USD 더 팖: …": the amount and currency come between.
    "over_start": "보유보다 ",
    "over_withdrawn": " 더 뺌",
    "over_sold": " 더 팖",
    "over_changed": " 더 바꿈",  # given by an exchange between two foreign currencies (#49)
    # "850 USD 그날 환율로 환전": a buy's shortfall, after its amount and currency (#47); at
    # today's rate only when the past rates have none for the day (#50).
    "dated_end": " 그날 환율로 환전",
    "converted_end": " 오늘 환율로 환전",
    "retry": "다시 적어 주세요",
    "date_error": "날짜를 2026-01-05 처럼 적습니다.",
    "number_error": "0 이상의 숫자를 적습니다.",
    "tickers": "② 종목 설정 (원할 때만. 종목코드를 적고 필요한 칸만 채웁니다)",
    "found": "거래에 나온 종목 (자동)",
    "no_quote": "시세 없음: 수동 현재가 적기",
    "not_traded": "거래에 없는 종목코드",
    "twice": "같은 종목코드가 두 번",
    "price_date_typed": "수동 현재가가 날짜 같음",
    "settings": "③ 목표 자산과 넣을 금액 (원할 때만)",
    "goal": "목표 자산 (¤)",
    "contribution": "이번에 넣을 금액 (¤)",
    "save_rates": "환율 저장: 앱이 구글의 마지막 환율을 이 시트에 저장해 둡니다. "
    "false 면 저장하지 않습니다",
    "risk_free": "무위험 수익률 (연). 샤프 계산에 씁니다. 벤치마크에는 배당이 없습니다",
    "risk_free_wrong": "-100% 에서 100% 사이의 수를 넣어 주세요 (예: 3%)",
    # The settings sheet's title and the line under it (#47).
    "settings_title": "설정",
    "settings_sub": "② 종목 설정과 ③ 목표 자산·넣을 금액을 적는 곳입니다. 원할 때만 적습니다. "
    "거래는 입력 시트에 적습니다.",
})  # fmt: skip
INPUT_TRADE_HEADS = Heads("INPUT_TRADE_HEADS", (
    "날짜", "순서", "계좌", "ID", "구분", "종목·외화\n(환전은 외화)",
    "통화\n(돈의 통화;\n합병 등: 옛 종목)",
    "수량\n(환전은 외화 금액)", "금액\n(매매: 수수료·\n세금 전; 합병 등:\n주식 수·비율)",
    "수수료·세금",
    "받는 계좌\n(옮기기)", "메모", "확인", "입력 안내", "종목명", "단가\n(자동)",
    "정산금액\n(¤)", "실현손익\n(¤)", "확인 코드",
))  # fmt: skip
INPUT_TICKER_HEADS = Heads("INPUT_TICKER_HEADS", (
    "종목코드", "종목명\n(바꿀 때만)", "자산군\n(바꿀 때만)", "목표 비중\n(선택)",
    "수동 현재가\n(시세 없을 때)", "가격 날짜\n(수동 현재가)", "확인",
))  # fmt: skip
INPUT_FOUND_HEADS = Heads("INPUT_FOUND_HEADS", ("종목코드", "확인"))
INPUT_SETTINGS_HEADS = Heads("INPUT_SETTINGS_HEADS", ("항목", "값"))


#: The dashboard's own words; sentence pieces are joined by its formulas.
DASHBOARD = Words("DASHBOARD", {
    # "수량이 잘못돼 합계에서 뺀 매수·매도: 2줄 …" (#224)
    "wrong_qty": "수량이 잘못돼 합계에서 뺀 매수·매도: ",
    "wrong_qty_end": "줄 (그 줄의 현금 이동도 뺐습니다). 입력 시트에서 수량 필요 줄의 수량을 "
    "고치세요.  ",
    # "금액이 없어 합계가 모자란 거래: 2줄. …" (#360): such a row counts as 0
    "no_amount": "금액이 없어 합계가 모자란 거래: ",
    "no_amount_end": "줄. 입력 시트에서 금액 필요 줄의 금액을 적으세요.  ",
    "no_price": "시세를 못 가져온 종목이 ",
    "no_price_end": "개 있어 합계가 실제보다 작습니다. 설정 시트 ② 의 확인 칸을 보세요.  ",
    # #366: the Guide row's title between single quotes (no escaping inside the formula).
    "no_rate": "환율을 못 가져온 통화가 있습니다. 사용법 시트의 '환율이 0 으로 나온다' "
    "항목을 보세요.  ",
    # "총자산에 넣지 못한 통화 (통화는 12개까지 계산합니다): SEK, DKK.  " (#259)
    "uncounted": "총자산에 넣지 못한 통화 (통화는 12개까지 계산합니다): ",
    "uncounted_end": ".  ",
    # "GBP 환율을 못 가져와 2023-05-02 환전의 환율로 계산합니다." (#47)
    "trade_rate": "",
    "trade_rate_mid": " 환율을 못 가져와 ",
    "trade_rate_end": " 환전의 환율로 계산합니다.  ",
    # "GBP 환율을 못 가져와 2026-12-01 에 저장한 환율로 계산합니다." (#130)
    "saved_rate": "",
    "saved_rate_mid": " 환율을 못 가져와 ",
    "saved_rate_end": " 에 저장한 환율로 계산합니다.  ",
    "saved_rate_unknown": " 환율을 못 가져와 저장한 환율(날짜 모름)로 계산합니다.  ",
    "saved": "실시간 시세 대신 저장해 둔 시세를 쓰는 종목이 ",
    "saved_end": "개 있습니다.",
    # "경고 2건 (맨 아래) · 수량이 잘못돼 …": the count before the first warning (#342)
    "more_warnings": "경고 ",
    "more_warnings_end": "건 (맨 아래) · ",
    "all_warnings": "경고 전체",
    "band": "내 자산",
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
    "xirr_short": "1년 미만: 연환산하지 않음",
    "versus": "벤치마크 대비",
    "since_none": "오늘까지의 누적 수익률",
    "since_pre": "",
    "since_post": "부터 오늘까지의 누적 수익률",
    "mine": "내 포트폴리오",
    "bench": "벤치마크",
    "diff": "차이",
    "metric": "지표",
    "st_cagr": "CAGR",
    "st_cagr_sub": "입출금을 뺀 연환산",
    "st_mdd": "MDD",
    "st_mdd_sub": "고점에서 가장 깊이 빠진 폭",
    "st_dd": "지금 낙폭",
    "st_dd_sub": "고점보다 지금 낮은 폭",
    "st_vol": "변동성",
    "st_vol_sub": "한 해 동안 오르내리는 폭",
    "st_sharpe": "Sharpe",
    "st_sharpe_sub": "흔들림에 견준 초과 수익",
    "st_worst": "나빴던 달",
    "st_worst_sub": "가장 많이 잃은 한 달",
    "st_up": "오른 달",
    "st_up_sub": "수익이 난 달의 비율",
    "rf_pre": "Sharpe의 무위험 수익률 ",
    "rf_post": ", 설정 시트에서 정함",
    "rf_none": "Sharpe의 무위험 수익률은 설정 시트에서 정함",
    "price_only": "벤치마크는 배당을 뺀 값",
    "goal": "목표 자산",
    "goal_unset": "설정 시트 ③ 에 적기",
    "reached": "달성 ",
    "trend": "자산 추이",
    "trend_wait": "자산 추이 (첫 거래 다음 날부터 표시)",
    "watch": "지금 눈여겨볼 것",
    "view_off": "다른 통화로 보기",
    # "총자산 (USD)": the band's labels name the picked currency (#501); with no rate for it,
    # "총자산 (KRW)  ·  USD 환율이 없어 KRW로 표시".
    "total_name": "총자산",
    "view_none_pre": "  ·  ",
    "view_none_mid": " 환율이 없어 ",
    "view_none_end": "로 표시",
    "fx_choice": "환율 줄의 외화",
    "fx_auto": "자동 (가장 큰 외화)",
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
    "dd_wait": "거래를 적으면 고점 대비 얼마나 내려와 있는지 알려 줍니다.",
    "dd_peak": "지금이 최근 5년 중 고점입니다 (입금·출금은 빼고 봅니다).",
    "dd_below": "지금은 최근 5년 고점보다 ",
    "dd_end": " 낮습니다 (입금·출금은 빼고 봅니다).",
    "dd_link": "  → 성과 시트",
    # The signals' short lines for the phone app (#493): under 30 characters with the
    # name or number that goes in them (a name is cut to 12, an amount is under 20).
    "short_focus_none": "보유 종목 없음",
    "short_targets_unset": "목표 비중 없음",
    "short_targets_ok": "모두 목표 안",
    "short_targets_off": "종목 벗어남",
    "short_cash_untracked": "현금 계산 안 함",
    "short_cash_negative": "현금 음수",
    "short_cash": "현금 ",
    "short_fx": "외화 ",
    "short_div": "올해 ",
    "short_div_end": "¤",
    "short_dd_wait": "거래를 적으면 표시",
    "short_dd_peak": "지금이 고점",
    "short_dd_below": "고점보다 ",
    "mix": "자산군과 통화",
    "top_class": "가장 큰 자산군  ",
    "top_currency": "가장 큰 통화  ",
    "others": "그 밖",
    "largest": "큰 종목",
    "of_total": "총자산에서 차지하는 몫",
    "top_one": "가장 큰 1종목",
    "top_three": "큰 3종목의 합",
    "map": "오늘의 지도",
    "map_note": "색이 진할수록 많이 움직임",
    "realized_map": "달별 실현손익",
    "unit_man": "만 {base}",
    "unit_k": "{base}  ·  K = 1,000",
    "parts": "번 돈의 구성",
    "share_of_made": "%는 번 돈에서 차지하는 몫",
    "flow": "배당·이자 수입",
    "twelve": "최근 12개월 합",
    "monthly": "한 달 평균",
    "unrealized": "평가손익",
    "realized": "실현손익",
    "income": "배당·이자",
    "fx_gain": "환차손익",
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
    "h_year": "연도",
    "h_class_share": "자산군별 몫\n(큰 순서, 현금 포함)",
    "h_class_chart": "자산군 도넛\n(숫자로 옮김)",
    "h_signal_short": "눈여겨볼 것\n(짧은 문장)",
    "h_signals": "눈여겨볼 것",
    "h_parts": "번 돈의 구성",
    "h_part_share": "번 돈의 구성\n(몫)",
    "return_rate": "수익률 (번 돈 ÷ 넣은 돈)",
    "made": "번 돈 (총자산 - 넣은 돈, ¤)",
    "today_change": "오늘 변동 (¤)",
    "today_change_rate": "오늘 변동률 (주식만)",
    "track_cash": "현금까지 계산",
    "total": "총자산 (¤)",
    "net_in": "넣은 돈 (순입금, ¤)",
    "xirr": "연환산 수익률 (XIRR)",
    "sp500": "같은 기간 S&P 500",
    "kospi": "같은 기간 KOSPI",
    "bench": "고른 지수의 같은 기간 변화",
    "bench_name": "고른 지수의 이름",
    "bench_cur": "고른 지수의 통화",
    "bench_fx": "그 통화 환율의 변화 (오늘 / 첫 거래일)",
    "bench_note": "고른 지수 숫자의 표기",
    "note_own_pre": "",
    "note_own_post": " 기준",
    "note_conv_pre": "",
    "note_conv_post": " 환산",
    "note_unknown": "통화 모름",
    "note_no_close": "지난 종가 없음",
    "note_no_price": "지금 시세 없음",
    "from_peak": "고점 대비 (최근 5년)",
    "first_day": "첫 거래일",
    "twr": "시간가중 수익률 (최근 5년)",
    "max_drawdown": "최대 낙폭 (최근 5년)",
    "h_record": "옛 자산 기록",
    "warnings": "대시보드 경고 전체 (아래: 종류별)",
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
