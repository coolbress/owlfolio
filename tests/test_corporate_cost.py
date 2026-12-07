"""The corporate actions' cost in the workbook, before the types are offered (#75, piece D, third
part). Google Sheets is not run: the tests read the built formulas."""

from __future__ import annotations

from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import Hold, Tx
from owlfolio.sheet.sheets import holdings, trades
from shared_builds import Builds


def built(builds: Builds, col: str) -> str:
    return str(builds.sheet(Sheet.TRADES, trades.build)[f"{col}{trades.FIRST}"].value)


def c(col: str) -> str:
    return trades.c(col)


def test_the_part_left_on_the_old_code_comes_from_the_quantities_alone(builds: Builds) -> None:
    formula = built(builds, Tx.KEEP2)
    # A spin-off moves its account's ratio of all held; the others the shares given up.
    assert 'part,IF(t="spin_off",IF(v>1,v/100,v)*(' in formula
    assert "IF(1-part<0.000000001,0,1-part)),1)))" in formula
    for col in (Tx.WEIGHTED, Tx.COST, Tx.COST_KRW, Tx.LOGSUM, Tx.EPOCH, Tx.HELD):
        assert c(col) not in formula


def test_the_old_codes_running_values_follow_the_part_it_keeps(builds: Builds) -> None:
    for col, own in ((Tx.LOGSUM, Tx.KEEP2_LOG), (Tx.LOGSUM_K, Tx.KEEP2_LOG),
                     (Tx.EPOCH, Tx.SOLD2), (Tx.EPOCH_K, Tx.SOLD2)):  # fmt: skip
        assert f"SUMIFS({c(own)},{c(Tx.CODE2)},q," in built(builds, col)


def test_what_arrives_is_worked_out_one_by_one_beside_what_the_trades_add(builds: Builds) -> None:
    for col, own in ((Tx.WEIGHTED, Tx.WEIGHTED_T), (Tx.WEIGHTED_KRW, Tx.WEIGHTED_T_KRW)):
        formula = built(builds, col)
        assert formula.startswith(f"=ARRAYFORMULA({c(own)}+LET(co,ISNUMBER({c(Tx.CORP_GONE)}),")
        assert f"IF(COUNT({c(Tx.CORP_GONE)})=0,0," in formula
        # What an earlier action brought the old code counts, in the same round only.
        assert "got,IF((nw=x)*(ep=e)*(o<r),g,0)," in formula
        assert "old*(1-INDEX(kp,j))*EXP(-INDEX(lw,j))" in formula
        # Nothing it reads reads it: no cost column, and not the column itself.
        for read in (col, Tx.COST, Tx.COST_BEFORE, Tx.COST_RAW, Tx.COVER):
            assert f"!${read}$" not in formula


def test_the_whole_sum_before_an_action_is_scaled_by_what_the_old_code_has_kept(
    builds: Builds,
) -> None:
    # Without the brackets only the trades' part is scaled, and what an earlier action brought
    # moves on whole: Google Sheets showed it in both try files.
    assert "EXP(INDEX(lx,j))*(SUM(tr)+SUM(got))" in built(builds, Tx.WEIGHTED_KRW)
    assert "EXP(INDEX(lx,j))*(IF(SUM((tr<0)*1)=0,SUM(tr)+SUM(got)," in built(builds, Tx.WEIGHTED)


def test_the_cost_in_the_codes_currency_never_goes_below_nothing_on_the_way(
    builds: Builds,
) -> None:
    assert "LAMBDA(s,v,IF(s+v<0,0,s+v))" in built(builds, Tx.WEIGHTED)
    assert "LAMBDA(s,v," not in built(builds, Tx.WEIGHTED_KRW)


def test_the_old_codes_cost_falls_by_what_arrived(builds: Builds) -> None:
    gone = c(Tx.CORP_GONE)
    for col, weighted, logsum in ((Tx.COST2_CHANGE, Tx.WEIGHTED, Tx.LOGSUM),
                                  (Tx.COST2_KRW_CHANGE, Tx.WEIGHTED_KRW, Tx.LOGSUM_K)):  # fmt: skip
        expected = f"IF(ISNUMBER({gone}),-{c(weighted)}*EXP({c(logsum)}),0)"
        assert expected in built(builds, col)
    ws = builds.sheet(Sheet.HOLDINGS, holdings.build)
    for hold, own in ((Hold.COST, Tx.COST2_CHANGE), (Hold.COST_KRW, Tx.COST2_KRW_CHANGE)):
        formula = str(ws[f"{hold}{layout.HOLDING_FIRST_ROW}"].value)
        assert layout.trades(own) in formula
        assert layout.trades(Tx.CODE2) in formula
