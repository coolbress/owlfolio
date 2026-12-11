"""The sold-out table follows the last held code (#347): one block of rows under the totals,
each row's role worked out from how many codes are held and sold out. Google Sheets is not
run: the role formulas are evaluated here for given counts, and the rest is read as built."""

from __future__ import annotations

import re

import pytest

from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, language, sheet_name
from owlfolio.sheet.layout import Hold
from owlfolio.sheet.sheets import holdings_view as hv
from owlfolio.sheet.style import ACCENT, DOWN, PANEL, UP
from shared_builds import Builds

BLOCK = layout.HV_BLOCK
HELD, TITLE, HEAD, SOLD = 1, 2, 3, 4


def _sheet(builds: Builds, lang: str = "ko"):  # type: ignore[no-untyped-def]
    with language(lang):
        return builds.book(lang, sample=True)[sheet_name(Sheet.HOLDINGS_VIEW)]


def _args(s: str) -> list[str]:
    """The top-level arguments of a call's inside."""
    out, depth, start = [], 0, 0
    for i, ch in enumerate(s):
        depth += {"(": 1, ")": -1}.get(ch, 0)
        if ch == "," and depth == 0:
            out.append(s[start:i])
            start = i + 1
    return [*out, s[start:]]


def _eval(formula: str, held: int, sold: int) -> int:
    """A role formula, nested IFs over whole numbers, with the two counts put in."""
    s = formula.lstrip("=").replace(f"${hv.KIND}${hv.N_HELD}", str(held))
    s = s.replace(f"${hv.KIND}${hv.N_SOLD}", str(sold))
    if s.startswith("IF("):
        cond, yes, no = _args(s[3:-1])
        cond = re.sub(r"(?<![<>!=])=", "==", cond.replace("<>", "!="))
        return _eval(yes if eval(cond) else no, held, sold)  # noqa: S307 - digits and operators
    return int(eval(s))  # noqa: S307


def _roles(builds: Builds, held: int, sold: int) -> list[int]:
    ws = _sheet(builds)
    rows = range(BLOCK.first_row, BLOCK.last_row + 1)
    return [_eval(str(ws[f"{hv.KIND}{r}"].value), held, sold) for r in rows]


@pytest.mark.parametrize(("held", "sold"), [(5, 3), (0, 3), (3, 0), (0, 0), (40, 10), (39, 1)])
def test_the_sold_out_title_is_two_rows_under_the_last_held_code(
    builds: Builds, held: int, sold: int
) -> None:
    roles = _roles(builds, held, sold)
    want = [HELD] * held + [0]
    if sold:
        want += [TITLE, HEAD] + [SOLD] * sold
    assert roles == want + [0] * (len(roles) - len(want))


def test_the_counts_are_the_held_and_sold_out_ranks_capped_at_the_rows(builds: Builds) -> None:
    ws = _sheet(builds)
    with language("ko"):
        held, sold = layout.holdings(Hold.HELD_ORDER), layout.holdings(Hold.CLOSED_ORDER)
    assert ws[f"{hv.KIND}{hv.N_HELD}"].value == f'=MIN(40,COUNTIF({held},">0"))'
    assert ws[f"{hv.KIND}{hv.N_SOLD}"].value == f'=MIN(10,COUNTIF({sold},">0"))'
    assert BLOCK.last_row - BLOCK.first_row + 1 == 40 + 3 + 10
    # The block's k-th row shows the (k - held - 3)-th sold-out code: the first at held + 4.
    r = BLOCK.first_row + 6
    assert f"IF($S{r}=4,IFERROR(MATCH(7-$S$2-3,{sold},0),0),0)" in str(ws[f"R{r}"].value)


@pytest.mark.parametrize(
    ("lang", "words"),
    [("ko", ("다 판 종목", "종목", "합계", "실현손익", "받은 배당")),
     ("en", ("Sold out", "Code", "Total", "Realized", "Dividends"))],
)  # fmt: skip
def test_a_row_shows_the_title_headings_or_a_sold_out_codes_amounts(
    builds: Builds, lang: str, words: tuple[str, ...]
) -> None:
    ws = _sheet(builds, lang)
    r, k = BLOCK.first_row, f"${hv.KIND}{BLOCK.first_row}"
    with language(lang):
        realized, div = (f"INDEX({layout.holdings(c)},$R{r})" for c in (Hold.REALIZED, Hold.DIV))
    title, code, total, real, divs = words
    assert ws[f"B{r}"].value.startswith(f'=IF({k}=2,"{title}",IF({k}=3,"{code}",')
    assert f'IF({k}=4,N({realized})+N({div}),IF({k}=3,"{total}",""))' in ws[f"C{r}"].value
    assert ws[f"D{r}"].value.startswith(f'=IF({k}<>1,"",')
    assert f'IF({k}=4,{realized},IF({k}=3,"{real}",""))' in ws[f"E{r}"].value
    assert f'IF({k}=4,IF(N({div})=0,"-",TEXT({div},"#,##0")),IF({k}=3,"{divs}",""))' in str(
        ws[f"F{r}"].value
    )
    for c in "CEF":
        assert ws[f"{c}{r}"].alignment.horizontal == "right"


def test_held_only_columns_and_bars_skip_the_sold_out_rows(builds: Builds) -> None:
    ws, r = _sheet(builds), BLOCK.last_row
    for c in "DGHIJKLMNOP":
        assert str(ws[f"{c}{r}"].value).startswith(f'=IF(${hv.KIND}{r}<>1,"",'), c
    first, last = BLOCK.first_row, BLOCK.last_row
    assert f"MAXIFS($C${first}:$C${last},${hv.KIND}${first}:${hv.KIND}${last},1)" in str(
        ws[f"G{r}"].value
    )
    assert f"MAXIFS($E${first}:$E${last},${hv.KIND}${first}:${hv.KIND}${last},1)" in str(
        ws[f"H{r}"].value
    )


def test_the_title_headings_and_sold_out_signs_are_coloured_by_the_rows_role(
    builds: Builds,
) -> None:
    ws = _sheet(builds)
    first, last = BLOCK.first_row, BLOCK.last_row
    rules = [
        (str(cf.sqref), r.formula, r.dxf) for cf in ws.conditional_formatting for r in cf.rules
    ]
    k = f"${hv.KIND}{first}"
    by = {(rng, f[0] if f else None): dxf for rng, f, dxf in rules}
    title = by[(f"B{first}:P{last}", f"{k}=2")]
    assert title.font.b
    assert title.font.color.rgb[-6:] == ACCENT
    head = by[(f"B{first}:P{last}", f"{k}=3")]
    assert head.font.b
    assert head.fill.fgColor.rgb[-6:] == PANEL
    assert by[(f"C{first}:C{last}", f"AND({k}=4,C{first}>0)")].font.color.rgb[-6:] == UP
    assert by[(f"C{first}:C{last}", f"AND({k}=4,C{first}<0)")].font.color.rgb[-6:] == DOWN
    assert f"D{first}:E{last}" in {rng for rng, _, _ in rules}
    # The role rules come before the sign rules, so a heading is never red or blue.
    order = [rng for rng, _, _ in rules]
    assert order.index(f"B{first}:P{last}") < order.index(f"D{first}:E{last}")


@pytest.mark.parametrize(("lang", "word"), [("ko", "다 판 종목은"), ("en", "Sold out:")])
def test_the_note_closes_the_block_and_says_what_sold_out_means(
    builds: Builds, lang: str, word: str
) -> None:
    ws, r = _sheet(builds, lang), layout.HV_LAST_ROW
    assert r == BLOCK.last_row + 1
    assert word in str(ws[f"B{r}"].value)
    assert f"B{r}:P{r}" in {str(m) for m in ws.merged_cells.ranges}
