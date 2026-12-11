"""The names the app reads each trade row's check by: the message, and its code (#153).

Seams: the built workbook, saved and read back, and `owlfolio layout --json` run as a
process. Nothing here calculates a formula: the values read by name are checked in
Google Sheets by a person.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys

import pytest
from openpyxl.utils import column_index_from_string, get_column_letter

from owlfolio.sheet import layout
from owlfolio.sheet.layout import Check
from owlfolio.sheet.refs import down
from owlfolio.sheet.sheets import inputs
from shared_builds import Builds

NAMES = {"owl_trade_checks": Check.MESSAGE, "owl_trade_check_levels": Check.CODE}
HEADS = {"ko": "확인 코드", "en": "Check code"}
CONTRACT_SHEETS = {"ko": "앱 계약", "en": "App contract"}
HEAD_ROW, FIRST, LAST = layout.TRADE_FIRST_ROW - 1, layout.TRADE_FIRST_ROW, layout.TRADE_LAST_ROW


def after(col: str) -> str:
    return get_column_letter(column_index_from_string(col) + 1)


def test_the_layout_command_lists_both_names_as_reads_of_one_column() -> None:
    out = subprocess.run([sys.executable, "-m", "owlfolio", "layout", "--json"],
                         capture_output=True, check=True, text=True).stdout  # fmt: skip
    names = json.loads(out)["names"]
    for name in NAMES:
        shape = (names[name]["app"], names[name]["rows"], names[name]["cols"])
        assert shape == ("read", names["owl_trades"]["rows"], 1)
    messages, codes = (names[name]["about"] for name in NAMES)
    for words in ("one message per trade row", "owl_trades", "empty", "language"):
        assert words in messages
    for words in ("1 problem", "2 note", "empty"):
        assert words in codes


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_names_lie_on_the_input_sheet_over_the_trade_rows(builds: Builds, lang: str) -> None:
    wb = builds.read(lang, sample=True)
    refs = {name: str(wb.defined_names[name].attr_text) for name in (*NAMES, "owl_trades")}
    on = refs["owl_trades"].rsplit("!", 1)[0]
    for name, col in NAMES.items():
        assert refs[name] == f"{on}!${col}${FIRST}:${col}${LAST}"
    mirrored = {c.value for c in wb[CONTRACT_SHEETS[lang]][1]}
    assert mirrored.isdisjoint(NAMES)


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_code_is_the_last_automatic_column_hidden_and_the_anchor_after_it(
    builds: Builds, lang: str
) -> None:
    """After the realized gain, the last of the automatic columns since the message and the
    guide moved next to the note column (#303)."""
    ws = builds.read(lang, sample=True)["입력" if lang == "ko" else "Input"]
    assert (after(Check.REALIZED_KRW), after(Check.CODE)) == (Check.CODE, inputs.ANCHOR)
    assert ws.column_dimensions[Check.CODE].hidden
    assert ws[f"{inputs.ANCHOR}{LAST}"].value == "."
    formula = str(ws[f"{Check.CODE}{HEAD_ROW}"].value)
    assert formula.startswith(f'=VSTACK("{HEADS[lang]}",ARRAYFORMULA(')
    assert down(Check.MESSAGE, FIRST) in formula
    assert str(LAST) not in formula
    assert {ws[f"{Check.CODE}{r}"].value for r in range(FIRST, LAST + 1)} == {None}


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_code_is_2_exactly_where_the_message_is_coloured_grey(
    builds: Builds, lang: str
) -> None:
    ws = builds.read(lang, sample=True)["입력" if lang == "ko" else "Input"]
    first = f"{Check.MESSAGE}{FIRST}"
    (grey,) = [r.formula[0] for cf in ws.conditional_formatting
               if str(cf.sqref).startswith(first) for r in cf.rules]  # fmt: skip
    code = str(ws[f"{Check.CODE}{HEAD_ROW}"].value)
    # The same whole words and the same endings, as the rule that colours the message has.
    words = re.findall(rf'\${first}="([^"]*)"', grey)
    ends = re.findall(rf'RIGHT\(\${first},(\d+)\)="([^"]*)"', grey)
    assert words
    assert ends
    assert re.findall(r'\(m="([^"]+)"\)', code) == words
    assert re.findall(r'RIGHT\(m,(\d+)\)="([^"]*)"', code) == ends
    # An error shown as the message is red, so 1; then no message, no code; a note 2; every
    # other message 1.
    assert 'IF(ISERROR(m),1,IF(m="",,IF(' in code
    assert ">0,2,1)))" in code
