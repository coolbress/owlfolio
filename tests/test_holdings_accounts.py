"""The holdings view's column of where each held code's shares are, account by account (#75,
piece C3, first part). Google Sheets is not run: the tests read the built sheet's words and
formulas."""

from __future__ import annotations

import pytest

from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet, language
from owlfolio.sheet.layout import Tx
from owlfolio.sheet.sheets import holdings_view

FIRST, LAST = layout.HV_HELD.first_row, layout.HV_HELD.last_row


@pytest.mark.parametrize(("lang", "head"), [("ko", "계좌별 수량"), ("en", "By account")])
def test_the_column_has_its_heading_and_a_line_for_every_held_row(lang: str, head: str) -> None:
    with language(lang):
        ctx = new_build()
        holdings_view.build(ctx)
        ws = ctx[Sheet.HOLDINGS_VIEW]
        assert ws[f"P{holdings_view.HEAD}"].value == head
        for r in (FIRST, LAST):
            assert str(ws[f"P{r}"].value).startswith(f'=IF($S{r}<>1,"",')  # held rows (#347)


def test_a_line_sums_each_accounts_quantity_changes_of_the_rows_code() -> None:
    ctx = new_build()
    holdings_view.build(ctx)
    formula = str(ctx[Sheet.HOLDINGS_VIEW][f"P{FIRST}"].value)
    assert f"SUMIFS({layout.trades(Tx.QTY_CHANGE)},{layout.trades(Tx.CODE)}," in formula
    assert f",{layout.trades(Tx.ACCOUNT)},a)" in formula
    assert 'IF(q=0,"",a&" "&q)' in formula  # an account holding none is left out
    assert 'TEXTJOIN(" · ",TRUE,' in formula


def test_it_stays_empty_while_the_file_names_one_account() -> None:
    ctx = new_build()
    holdings_view.build(ctx)
    # Every name counts, a number too: COUNTIF with "?*" would count words only.
    formula = str(ctx[Sheet.HOLDINGS_VIEW][f"P{FIRST}"].value)
    assert '<>"")*1)<2,"",' in formula
    assert "?*" not in formula
