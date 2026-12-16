"""The stored baseline agrees with the sheet table, and the helper compares for real."""

from __future__ import annotations

import hashlib
from pathlib import Path

from old_build import STORED, built_digest, stored_digest
from owlfolio.sheet.context import Build
from owlfolio.sheet.labels import Sheet, sheet_name

HIDDEN = {Sheet.TRADES, Sheet.HOLDINGS, Sheet.CURRENCIES, Sheet.PAST_RATES,
          Sheet.PAST_CLOSES, Sheet.DAILY_ASSETS, Sheet.WEEKLY_ASSETS, Sheet.WEEKLY_BENCH,
          Sheet.LISTS,
          Sheet.CONTRACT}  # fmt: skip


def expected_sheets(*, sample: bool) -> list[str]:
    return [
        f"{sheet_name(s)} {'hidden' if s in HIDDEN else 'visible'}"
        for s in Sheet
        if sample or s is not Sheet.CHECK
    ]


def test_stored_sheet_names_order_and_visibility() -> None:
    assert STORED["blank"]["sheets"] == expected_sheets(sample=False)
    assert STORED["sample"]["sheets"] == expected_sheets(sample=True)


def test_every_stored_sheet_has_a_digest() -> None:
    for kind in ("blank", "sample"):
        names = [line.rsplit(" ", 1)[0] for line in STORED[kind]["sheets"]]
        assert list(STORED[kind]["digests"]) == names


def test_an_unbuilt_sheet_does_not_match(tmp_path: Path) -> None:
    def nothing(ctx: Build) -> None:
        pass

    empty = built_digest(nothing, Sheet.LISTS, "blank", tmp_path)
    assert empty == hashlib.sha256(b"").hexdigest()
    assert empty != stored_digest(Sheet.LISTS, "blank")
