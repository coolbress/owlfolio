"""The shared label table is complete and keeps the old builder's words."""

from __future__ import annotations

from owlfolio.sheet import labels, labels_en
from owlfolio.sheet.labels import Sheet
from owlfolio.trades import SHEET_KINDS

ENGLISH = [name for name in vars(labels_en) if name.isupper()]


def test_every_sheet_and_kind_has_one_distinct_name() -> None:
    assert set(labels.SHEET_NAMES) == set(Sheet)
    assert len(set(labels.SHEET_NAMES.values())) == len(Sheet)
    assert set(labels.KIND_NAMES) == set(SHEET_KINDS)
    assert len(set(labels.KIND_NAMES.values())) == len(SHEET_KINDS)


def test_sheet_order_is_the_workbook_order() -> None:
    assert [labels.sheet_name(s) for s in Sheet] == [
        "대시보드", "입력", "설정", "보유종목", "통화·환전", "배당", "리밸런싱", "성과",
        "사용법", "검증", "거래 계산", "보유 계산", "통화 계산", "지난 환율", "지난 시세",
        "날짜별 자산", "주별 자산", "주별 벤치마크", "환율과 목록", "앱 계약",
    ]  # fmt: skip


def test_kind_order_is_the_drop_down_order() -> None:
    assert [labels.kind_name(k) for k in SHEET_KINDS] == [
        "입금", "출금", "매수", "매도", "배당", "이자", "외화 사기", "외화 팔기", "분할",
        "수수료", "옮기기", "자본 반환", "합병·종목 변경", "스핀오프", "인적분할",
    ]  # fmt: skip


def english_words(table: dict[object, str] | tuple[str, ...]) -> list[str]:
    """A table's words: a dict's values, or a row of headings. A number format (`*_fmt`)
    quotes its text by rule and never enters a formula, so it is left out."""
    if isinstance(table, dict):
        return [w for k, w in table.items() if not str(k).endswith("_fmt")]
    return list(table)


def test_no_label_contains_a_quote() -> None:
    """A quote would need escaping inside formulas and sheet prefixes, except a single quote
    inside a formula's double-quoted string."""
    words = [
        *labels.SHEET_NAMES.values(),
        *labels.KIND_NAMES.values(),
        *labels.ASSET_CLASSES.values(),
        *(w for name in ENGLISH for w in english_words(getattr(labels_en, name))),
    ]
    # #366: the no-rate warning names a Guide row between single quotes. It enters a
    # formula only inside a double-quoted string, where a single quote needs no escaping.
    quoted = labels_en.DASHBOARD["no_rate"]
    assert not [w for w in words if ("'" in w and w != quoted) or '"' in w]
