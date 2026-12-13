"""The check sheet ("검증") equals the old builder's; it exists in the sample build only."""

from __future__ import annotations

from pathlib import Path

from old_build import built_digest, stored_digest
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import check


def test_the_check_sheet_compares_the_20_quantities_the_trades_alone_decide() -> None:
    """What should happen: once imported, the check sheet says every item matches. The six
    that Google's past rates move are left out (#50, decided 2026-12-13)."""
    ctx = new_build(sample=True)
    check.build(ctx)
    ws = ctx[Sheet.CHECK]
    summary = str(ws["A2"].value)
    assert ',"모두 일치 (20개)",' in summary
    assert 'COUNTIF(D5:D24,"일치")=20' in summary
    assert ws["A25"].value is None
    compared = {ws[f"A{r}"].value for r in range(5, 25)}
    left_out = {"실현손익 합계 (원)", "배당·이자 합계 (원)", "뗀 세금 합계 (원)",
                "실현 환차손익 합계 (원)", "외화 현금 원가 USD (원)",
                "NASDAQ:AAPL 원가 (원)"}  # fmt: skip
    assert not compared & left_out
    assert {"넣은 돈 (원)", "NASDAQ:AAPL 원가", "NASDAQ:QQQ 원가 (원)"} <= compared


def test_the_blank_build_has_no_check_sheet() -> None:
    ctx = new_build()
    check.build(ctx)
    assert Sheet.CHECK not in ctx.sheets


def test_check_sheet_equals_the_old_build(tmp_path: Path) -> None:
    built = built_digest(check.build, Sheet.CHECK, "sample", tmp_path)
    assert built == stored_digest(Sheet.CHECK, "sample")
