"""#496: the statistics of the weekly series, their names and the risk-free cell.

The sheet is read as formula text; its values are looked at in Google Sheets.
"""

from __future__ import annotations

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import labels, layout
from owlfolio.sheet.labels import Sheet, language
from owlfolio.sheet.sheets import contract
from shared_builds import Builds

FIRST = layout.STATS_PORTFOLIO.first_row


def title(lang: str, sheet: Sheet) -> str:
    with language(lang):
        return labels.sheet_name(sheet)


def bench(builds: Builds) -> Worksheet:
    return builds.read("ko", sample=True)[title("ko", Sheet.WEEKLY_BENCH)]


def text(ws: Worksheet, cell: str) -> str:
    value = ws[cell].value
    return str(getattr(value, "text", value))


def test_the_names_are_read_and_the_version_is_unchanged() -> None:
    entries = {e.name: e for e in contract.ENTRIES}
    for name in ("owl_stats_portfolio", "owl_stats_benchmark", "owl_stats_difference"):
        assert (entries[name].app, entries[name].shape) == ("read", (7, 1))
    assert entries["owl_return_difference"].shape == (1, 1)
    assert contract.CONTRACT_VERSION == 8


def test_the_sheet_works_out_the_seven_on_both_series_from_the_same_rows(builds: Builds) -> None:
    ws = bench(builds)
    assert [ws[f"J{r}"].value for r in range(FIRST, FIRST + 7)] == [
        "연환산 수익률 (CAGR)", "최대 낙폭", "현재 낙폭", "변동성", "샤프", "가장 나쁜 달",
        "오른 달 비율",
    ]  # fmt: skip
    mine, theirs = text(ws, f"K{FIRST}"), text(ws, f"L{FIRST}")
    assert mine == theirs.replace("$C$", "$D$")  # one formula, on the two return columns
    for part in (
        'IF(span<35,""',
        'IF(span<365,"",INDEX(lv,cnt)^(365/span)-1)',
        "STDEV(wr)*SQRT(52)",
        "ISNUMBER('설정'!$J$13),vol>0.000001",
    ):
        assert part in mine
    assert 'IF(ISNUMBER(K5:K11)*ISNUMBER(L5:L11),K5:K11-L5:L11,"")' in text(ws, f"M{FIRST}")
    assert text(ws, layout.RETURN_DIFFERENCE.a1) == '=IF(ISNUMBER(K12)*ISNUMBER(L12),K12-L12,"")'
    assert text(ws, "L12") == "=$A$3"


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_risk_free_cell_holds_3_percent_and_takes_only_a_number(
    lang: str, builds: Builds
) -> None:
    ws = builds.read(lang)[title(lang, Sheet.SETTINGS)]
    cell = layout.RISK_FREE.a1
    assert ws[cell].value == 0.03
    [rule] = [d for d in ws.data_validations.dataValidation if cell in d.sqref]
    assert (rule.type, rule.formula1, rule.formula2) == ("decimal", "-1", "1")
    assert rule.showErrorMessage
    assert rule.allow_blank
    label = str(ws[f"{layout.SETTINGS_LABEL_COL}{layout.RISK_FREE.row}"].value)
    assert ("dividends" if lang == "en" else "배당") in label
