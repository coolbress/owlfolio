"""The guide sheet ("사용법"): the old builder's guide without its Apps Script sections.

Decided for #5: the three sections that depend on the old Apps Script (turning
on automatic recording, opening the phone app, the code to paste) are not
ported, because copying an Apps Script into the sheet leaves the product; the
app creates the sheet and reads and writes it itself. Everything above them is
ported unchanged. `data/old_guide_prefix.json` holds the old guide's digest of
the rows above the first of those sections, made once from the prototype's
blank and sample output and replaced when #33 reworded two sentences, when #34
moved per-ticker settings to their own table, when #40 added the trade
history's line, which moved the first left-out row down by one, and when #35
took the US defaults (docs/builder/port.md lists such changes).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from old_build import KINDS
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.digest import digest
from owlfolio.sheet.labels import Sheet, sheet_name
from owlfolio.sheet.sheets import guide

PREFIX = json.loads(Path(__file__).with_name("data").joinpath("old_guide_prefix.json").read_text())
CUT = int(PREFIX["before_row"])


def built(kind: str, tmp_path: Path) -> Worksheet:
    ctx = new_build(sample=kind == "sample")
    guide.build(ctx)
    path = tmp_path / f"{kind}.xlsx"
    ctx.wb.save(path)
    ws = load_workbook(path)[sheet_name(Sheet.GUIDE)]
    assert isinstance(ws, Worksheet)
    return ws


@pytest.mark.parametrize("kind", KINDS)
def test_the_guide_above_the_apps_script_sections_equals_the_old_build(
    kind: str, tmp_path: Path
) -> None:
    ws = built(kind, tmp_path)
    assert digest(ws, CUT) == PREFIX[kind]


def test_the_last_line_is_where_layout_says(tmp_path: Path) -> None:
    """The finalize step trims below layout.GD_LAST_ROW."""
    ws = built("blank", tmp_path)
    rows = [c.row for row in ws.iter_rows() for c in row if c.value is not None]
    assert max(rows) == layout.GD_LAST_ROW


def test_per_ticker_settings_are_taught_in_the_settings_table(tmp_path: Path) -> None:
    """#34: name and asset class are no longer typed on trade rows; settings go in ②."""
    ws = built("blank", tmp_path)
    text = [str(c.value) for row in ws.iter_rows() for c in row if c.value is not None]
    assert not any("종목명" in t and "처음 한 번" in t for t in text)
    assert "종목명·자산군" not in text  # the per-type table's column
    assert not any(t.startswith("그 종목의 거래 줄") for t in text)
    for topic in ("종목의 현재가가 0 이다", "종목명이 영어로 나온다", "자산군이 틀리게 나온다"):
        answer = text[text.index(topic) + 1]
        assert "입력 시트 ② 종목 설정" in answer, topic


def test_the_guide_teaches_the_us_defaults(tmp_path: Path) -> None:
    """#35: codes are written the US way, and a rise is green."""
    ws = built("blank", tmp_path)
    text = [str(c.value) for row in ws.iter_rows() for c in row if c.value is not None]
    assert "005930" not in text  # no example types a bare six-digit code
    assert text.count("KRX:005930") == 2
    assert not any("여섯 자리 숫자는 알아서" in t or "국내는 여섯 자리" in t for t in text)
    assert any("KRX:005930" in t and "KOSDAQ:" in t and "AAPL" in t for t in text)
    assert "오르면 초록, 내리면 빨강입니다. 파란 글씨 칸은 입력 시트에만 있습니다." in text
    no_price = text[text.index("종목의 현재가가 0 이다") + 1]
    assert "거래소" in no_price
    assert "KOSDAQ:" in no_price


def test_the_sheet_questions_include_the_trade_history_after_the_input_sheet(
    tmp_path: Path,
) -> None:
    """#40."""
    ws = built("blank", tmp_path)
    rows = {ws[f"B{r}"].value: r for r in range(1, ws.max_row + 1)}
    assert rows["거래 내역"] == rows["입력"] + 1
    assert ws[f"C{rows['거래 내역']}"].value == (
        "거래를 날짜순으로 보면? 최신순과 오래된순을 맨 위에서 고릅니다 "
        "(보기 전용, 적고 고치는 곳은 입력 시트)."
    )


@pytest.mark.parametrize("kind", KINDS)
def test_the_apps_script_sections_are_left_out(kind: str, tmp_path: Path) -> None:
    ws = built(kind, tmp_path)
    below = [c.coordinate for row in ws.iter_rows(min_row=CUT) for c in row if c.value is not None]
    assert below == []
