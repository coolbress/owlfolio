"""What each column of `owl_holdings` holds (#155): one list in the code, which the document
and `owlfolio layout --json` both carry."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from openpyxl.utils import column_index_from_string, get_column_letter

from owlfolio.sheet import layout
from owlfolio.sheet.sheets.holding_columns import COLUMNS, UNITS, described, table

ROOT = Path(__file__).parent.parent
BLOCK = [
    get_column_letter(i)
    for i in range(
        column_index_from_string(layout.HOLDING_READ.first_col),
        column_index_from_string(layout.HOLDING_READ.last_col) + 1,
    )
]


def test_every_column_of_the_block_has_one_entry_in_order_and_none_lies_outside_it() -> None:
    assert [c.col for c in COLUMNS] == BLOCK
    assert len(COLUMNS) == layout.HOLDING_READ.cols == 38


def test_every_hold_column_inside_the_block_has_an_entry() -> None:
    """A column added to `layout.Hold` inside A to AL without an entry fails here; a column
    left without a name there is listed as reserved and empty."""
    named = {v for k, v in vars(layout.Hold).items() if k.isupper() and isinstance(v, str)}
    entries = {c.col: c for c in COLUMNS}
    assert [col for col in BLOCK if col in named and col not in entries] == []
    reserved = [col for col in BLOCK if col not in named]
    assert reserved == ["T", "V", "AA", "AK"]
    for col in reserved:
        assert (entries[col].unit, entries[col].empty) == ("none", True)


def test_every_unit_is_one_the_document_names() -> None:
    assert {c.unit for c in COLUMNS} <= set(UNITS)


def test_layout_json_carries_the_same_list() -> None:
    done = subprocess.run(
        [sys.executable, "-m", "owlfolio", "layout", "--json"],
        capture_output=True, text=True, check=False, cwd=ROOT,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    holdings = json.loads(done.stdout)["names"]["owl_holdings"]
    assert holdings["cols"] == 38
    assert list(holdings["columns"]) == BLOCK
    assert holdings["columns"] == described()
    assert holdings["columns"]["E"] == {
        "about": COLUMNS[4].about, "unit": COLUMNS[4].unit, "empty": True,
    }  # fmt: skip


def test_the_document_tables_the_same_list() -> None:
    text = (ROOT / "docs" / "builder" / "app-contract.md").read_text(encoding="utf-8")
    assert "\n".join(table()) in text
    assert "\n".join(f"- `{unit}`: {means}" for unit, means in UNITS.items()) in text
