"""The trades calculation sheet ("거래 계산"): its stored digest and its two order keys."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.reference import DUST
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.digest import cells
from owlfolio.sheet.labels import Sheet, sheet_name
from owlfolio.sheet.layout import Check, Cur, Found, Hold, In, Tx
from owlfolio.sheet.refs import down
from owlfolio.sheet.sheets import currencies, inputs, trades
from owlfolio.trades import CORPORATE_KINDS, Kind
from shared_builds import Builds

#: The two orders as far as the sheet calculates them (#75), the reference's orders less
#: the types the sheet does not offer yet.
CASH_ORDER, HOLDINGS_ORDER = trades.SHEET_CASH_ORDER, trades.SHEET_HOLDINGS_ORDER


@pytest.mark.parametrize("kind", KINDS)
def test_trades_sheet_equals_its_stored_digest(kind: str, tmp_path: Path) -> None:
    built = built_digest(trades.build, Sheet.TRADES, kind, tmp_path)
    assert built == stored_digest(Sheet.TRADES, kind)


def _formulas() -> dict[str, str]:
    ctx = new_build(sample=False)
    trades.build(ctx)
    ws = ctx[Sheet.TRADES]
    return {
        c.coordinate: c.value
        for row in ws.iter_rows()
        for c in row
        if isinstance(c.value, str) and c.value.startswith("=")
    }


ORDER, HOLD_ORDER = down(Tx.ORDER, trades.FIRST), down(Tx.HOLD_ORDER, trades.FIRST)


@pytest.mark.parametrize(
    ("col", "ranks"), [(Tx.ORDER, CASH_ORDER), (Tx.HOLD_ORDER, HOLDINGS_ORDER)]
)
def test_the_two_order_keys_are_the_date_the_number_the_type_then_the_row(
    col: str, ranks: tuple[Kind, ...]
) -> None:
    """#47 piece 11a, as `reference.order_key`: the date, then a row numbered 1 to 99 in
    the Order column by its number (an unnumbered one as 100), then the type's place in
    the reference model's order (a type not in it after them all), then the row. The
    type is the typed word's code, not the type column (see the loop test below)."""
    day = down(Tx.DAY, trades.FIRST)
    typed_kind = layout.column(Sheet.INPUT, In.KIND, trades.FIRST)
    typed = layout.column(Sheet.INPUT, In.ORDER, trades.FIRST)
    key = _formulas()[f"{col}{trades.FIRST}"]
    assert key.startswith(f'=ARRAYFORMULA(IF({day}="",,LET(kc,{layout.kind_code(typed_kind)},')
    assert f"b,{typed}," in key
    assert (f"INT({day})*1000000000+(IFERROR(IF(ISNUMBER(b),"
            f"IF((b>=1)*(b<=99)*(b=INT(b))>0,b,100),100),100)*10+") in key  # fmt: skip
    if col == Tx.ORDER:  # an exchange between foreign currencies after Buy currency (#49)
        assert f"b,{typed},bw," in key
        fx_buy = ranks.index(Kind.FX_BUY)
        places = [f'{i + (i > fx_buy)}*(kc="{x.value}")' for i, x in enumerate(ranks) if i]
        rest = len(ranks) + 1
    else:  # the corporate actions share one place, the merger's (#75)
        shared = ranks.index(Kind.MERGER)
        places = [f'{shared if x in CORPORATE_KINDS else i}*(kc="{x.value}")'
                  for i, x in enumerate(ranks) if i]  # fmt: skip
        rest = len(ranks)
    assert key.endswith(f")*100000+ROW({day}))))")
    assert "+".join(places) in key
    assert f"+{rest}*(1-((" in key
    assert down(Tx.KIND, trades.FIRST) not in key


def test_a_currency_bought_comes_before_one_sold_in_the_cash_key() -> None:
    """Decided 2026-12-05 (the second decision), read from the formula itself."""
    key = _formulas()[f"{Tx.ORDER}{trades.FIRST}"]
    assert key.index('="fx_buy")') < key.index('="fx_sell")')
    places = {k: int(i) for i, k in re.findall(r'(\d)\*\(kc="(\w+)"\)', key)}
    assert places[Kind.FX_BUY.value] < places[Kind.FX_SELL.value]


def test_each_codes_running_values_follow_the_holdings_key() -> None:
    """A code's quantity, cost and epochs count in the holdings order; a currency's
    balance and cost in the cash order (#47 piece 11a)."""
    f = _formulas()
    # The cost reads the running sum and its fill-up, which count in the holdings order (#75).
    assert trades.c(Tx.COST_RAW) in f[f"{Tx.COST}{trades.FIRST}"]
    assert trades.c(Tx.COVER) in f[f"{Tx.COST}{trades.FIRST}"]
    for col in (Tx.HELD, Tx.LOGSUM, Tx.EPOCH, Tx.COST_RAW, Tx.COVER, Tx.COVER_BEFORE,
                Tx.LOGSUM_K, Tx.EPOCH_K, Tx.COST_KRW, Tx.COST_BEFORE,
                Tx.COST_KRW_BEFORE):  # fmt: skip
        assert HOLD_ORDER in f[f"{col}{trades.FIRST}"], col
        assert f"{ORDER}," not in f[f"{col}{trades.FIRST}"], col
    for col in (Tx.FX_RAW, Tx.FX_COVER, Tx.FX_SIGN, Tx.FX_LOGSUM, Tx.FX_EPOCH, Tx.FX_COST,
                Tx.FX_COST_BEFORE):  # fmt: skip
        assert f"{ORDER}," in f[f"{col}{trades.FIRST}"], col
        assert HOLD_ORDER not in f[f"{col}{trades.FIRST}"], col


def test_the_rate_today_flag_is_the_rates_last_branch_where_money_moves() -> None:
    """#47 and #50: the rate is the exchange's own; the day's for money coming in; the average
    held; with none held the day's, else today's. The flag the input sheet notes in grey is
    1 on that last branch, for a row that moves money: no past rate for its day."""
    f = _formulas()
    before, net, dated = (down(c, trades.FIRST) for c in (Tx.FX_BEFORE, Tx.NET, Tx.DAY_RATE))
    rate, flag = f[f"{Tx.RATE}{trades.FIRST}"], f[f"{Tx.AT_TODAY}{trades.FIRST}"]
    spot = f"IF(ISNUMBER({dated}),{dated},IFERROR(VLOOKUP("
    assert f"*({net}>=0)*ISNUMBER({dated})+({before}<=0)>0,{spot}" in rate
    assert "(1-((" in flag
    assert '="fx_buy")+(' in flag
    assert flag.endswith(f"*({before}<=0)*(1-ISNUMBER({dated}))*({net}<>0)>0,1,0)))")


def test_the_days_rate_comes_from_the_currencys_own_two_columns() -> None:
    """#50: the last rate on or before the day (a sorted VLOOKUP), from the slot whose code is
    the row's currency; "" with no rate, so that the row is valued as before."""
    rate = _formulas()[f"{Tx.DAY_RATE}{trades.FIRST}"]
    cur, day = (down(x, trades.FIRST) for x in (Tx.CUR, Tx.DAY))
    past = f"'{sheet_name(Sheet.PAST_RATES)}'!"
    last = layout.PAST_RATES.last_row
    for a, b in (layout.past_rate_cols(n) for n in range(1, layout.CURRENCY_SLOTS)):
        table = f"{past}${a}$5:${b}${last}"
        assert f"IF({cur}={past}${a}$3,VLOOKUP(INT({day}),{table},2,TRUE)," in rate
    assert rate.startswith(f'=ARRAYFORMULA(IF({cur}="","",IFERROR(')
    assert rate.endswith(',""' + ")" * (layout.CURRENCY_SLOTS - 1) + ',"")))')


def test_money_coming_in_adds_its_worth_at_the_days_rate_to_the_currencys_cost() -> None:
    """#50: with a past rate the row's own worth is added, and the cost held is not scaled
    (FX_LOG); interest charged and a fee above the amount (a net below 0) go out instead."""
    f = _formulas()
    kind, net, dated = (down(x, trades.FIRST) for x in (Tx.KIND, Tx.NET, Tx.DAY_RATE))
    kinds = (Kind.DEPOSIT, Kind.SELL, Kind.DIVIDEND, Kind.INTEREST, Kind.RETURN_OF_CAPITAL)
    comes_in = f"({'+'.join(f'({kind}="{x.value}")' for x in kinds)}>0)*({net}>=0)"
    for col in (Tx.FX_ADD, Tx.FX_LOG, Tx.RATE):
        assert f"{comes_in}*ISNUMBER({dated})" in f[f"{col}{trades.FIRST}"], col


def test_the_fx_gain_weighs_the_cash_out_not_the_net() -> None:
    """Interest of -50 USD charged with 1,000 held at 1,300 booked a loss of 130,000 won: its
    net is below 0, so the cost that left was taken off twice."""
    gain = _formulas()[f"{Tx.FX_GAIN}{trades.FIRST}"]
    cash, rate, net_krw = (down(x, trades.FIRST) for x in (Tx.CASH, Tx.RATE, Tx.NET_KRW))
    assert f",-{cash}*{rate}-" in gain
    assert net_krw not in gain


def test_a_return_of_capital_books_the_rates_difference_as_a_sale_does() -> None:
    """Decided 2026-12-13 (#50): its worth less the base cost removed, not the share of its
    worth beyond the cost."""
    gain = _formulas()[f"{Tx.REALIZED_KRW}{trades.FIRST}"]
    net_krw, before, after = (down(x, trades.FIRST) for x in (
        Tx.NET_KRW, Tx.COST_KRW_BEFORE, Tx.COST_KRW))  # fmt: skip
    assert '="return_of_capital")' in gain
    assert gain.endswith(f">0)>0,{net_krw}-({before}-{after}),))")


def test_a_row_of_an_unknown_type_hands_on_no_code() -> None:
    """#107: `외화사기` or `매 수` with `USD` or `KRX:005930` in Code gives no code, as it
    gives no type; an exchange gives none either. A row left out for its unknown currency
    (#38) keeps its code: the rule is on the typed type `kc`, not on the type column."""
    code = _formulas()[f"{Tx.CODE}{trades.FIRST}"]
    assert code.endswith(',IF((((kc="fx_buy")+(kc="fx_sell")>0))+(kc="")>0,"",cd)),))')
    assert down(Tx.KIND, trades.FIRST) not in code


def test_every_list_of_codes_reads_the_trade_codes_alone(builds: Builds) -> None:
    """#107: the holdings' codes, the input sheet's codes found and a row's name all come
    from the trade calculation's code, so a code it does not hand on is in none of them."""
    wb = builds.read("ko", sample=True)
    d = layout.column(Sheet.TRADES, Tx.CODE, trades.FIRST)
    first, last = layout.HOLDING_FIRST_ROW, layout.HOLDING_LAST_ROW
    held = f"'{sheet_name(Sheet.HOLDINGS)}'!${Hold.CODE}${first}:${Hold.CODE}${last}"
    codes = wb[sheet_name(Sheet.HOLDINGS)][f"{Hold.CODE}{first}"].value
    # In the order of each code's earliest trade by the holdings key (#47 piece 11a).
    when = layout.column(Sheet.TRADES, Tx.HOLD_ORDER, trades.FIRST)
    assert codes == f'=IFERROR(UNIQUE(SORT(FILTER({d},{d}<>""),FILTER({when},{d}<>""),TRUE)),)'
    found = str(wb[sheet_name(Sheet.SETTINGS)][f"{Found.CODE}{inputs.FIRST - 1}"].value)
    assert f'ARRAYFORMULA(IF({held}="",,{held}))' in found
    name = str(wb[sheet_name(Sheet.INPUT)][f"{Check.NAME}{inputs.FIRST - 1}"].value)
    assert f'ARRAYFORMULA(IF({d}="",,' in name


def test_no_column_takes_a_max_or_a_min_of_a_whole_column() -> None:
    """Inside an array formula MAX and MIN take one value for the whole column, not one per
    row: the money beyond a pool was every row's same number once (#47's review)."""
    found = {cell: f for cell, f in _formulas().items() if re.search(r"\b(MAX|MIN)\(", f)}
    assert found == {}


def test_a_foreign_balance_is_not_rounded_by_round_but_snapped_to_zero() -> None:
    """Google Sheets' ROUND(1300000, 8) gives 1300000.00000001 (read in its formula bar,
    #109), so 2,000,000 won sold with 1,300,000 held in a USD base left 699,999.99999999
    beyond the pool. A balance keeps its sum and is zero only when it is within `DUST`
    of zero. Python cannot reproduce Google's ROUND, so the formula itself is checked."""
    f = _formulas()
    for col in (Tx.FX_BEFORE, Tx.FX_AFTER):
        balance = f[f"{col}{trades.FIRST}"]
        assert "ROUND(" not in balance, col
        assert f"<{DUST},0," in balance, col


def test_a_realised_fx_gain_within_dust_of_zero_is_zero() -> None:
    """#129's case 4 showed 2.3e-10 where money was spent at its cost (#47 piece 11a)."""
    gain = _formulas()[f"{Tx.FX_GAIN}{trades.FIRST}"]
    assert f"IF(ABS(g)<{DUST},0,g)" in gain


def test_the_same_day_note_reads_the_day_and_its_numbers_from_the_order_keys() -> None:
    """#47 piece 11a: a day's rows have keys in [s, s+10^9), its numbered ones in
    [s, s+10^8) (`order_key`: at most (99*10+9)*10^5 plus the row). A code is read on the
    holdings key and a currency on the cash key, each held before the day."""
    note = _formulas()[f"{Tx.SAME_DAY}{trades.FIRST}"]
    assert "LET(s,INT(d)*1000000000," in note
    change, code, cash, cur = (down(x, trades.FIRST) for x in (Tx.QTY_CHANGE, Tx.CODE,
                                                                Tx.CASH, Tx.CUR))  # fmt: skip
    for key, held in ((HOLD_ORDER, f'{change},{code},a,{HOLD_ORDER},"<"&s'),
                      (ORDER, f'{cash},{cur},q,{ORDER},"<"&s')):  # fmt: skip
        assert f'{key},">="&s,{key},"<"&s+1000000000)>0' in note, key  # bought that day
        assert f'{key},">="&s,{key},"<"&s+100000000)=0' in note, key  # none numbered
        assert held in note, key
    assert f'IF(t="{trades.k(Kind.SELL)}",' in note
    # #49 (decided 2026-12-06): the currency given by an exchange between two foreign
    # currencies, by the same rule as a Sell currency; and money received that way before
    # the day is held too.
    assert f'IF((t="{trades.k(Kind.FX_SELL)}")+(t="{trades.BETWEEN}")>0,' in note
    cash2, cur2 = (down(x, trades.FIRST) for x in (Tx.CASH2, Tx.CUR2))
    assert f'+SUMIFS({cash2},{cur2},q,{ORDER},"<"&s)' in note
    assert note.count("IF(t=") == 2  # left-out rows and a sale; the currency rows above


def test_a_buys_shortfall_is_read_without_the_balance_reading_itself() -> None:
    """#47: a buy spending more than is held converts the rest from the base at its day's
    rate, so the currency is at zero after it. The balances add up the conversions, so
    the shortfall comes from the running sum without them (FX_RAW), less what earlier
    buys converted: the most any of them left that sum below zero (FX_COVER)."""
    formulas = _formulas()

    def f(col: str) -> str:
        return formulas[f"{col}{trades.FIRST}"]

    kind, cur, cash, raw, cover, short, before = (down(x, trades.FIRST) for x in (
        Tx.KIND, Tx.CUR, Tx.CASH, Tx.FX_RAW, Tx.FX_COVER, Tx.FX_SHORT, Tx.FX_BEFORE))  # fmt: skip
    net = down(Tx.NET, trades.FIRST)  # a buy of 0 converts nothing, so covers nothing
    lowest = f'MINIFS({raw},{cur},q,{kind},"buy",{net},">0",{ORDER},"<"&r),IF(m<0,-m,0)'
    assert lowest in f(Tx.FX_COVER)
    assert '="buy")*(' in f(Tx.FX_SHORT)
    assert f"LET(s,-{raw}-{cover},IF(s<{DUST},0,s))" in f(Tx.FX_SHORT)
    assert f"LET(s,{raw}-{cash}+{cover},IF(ABS(s)<{DUST},0,s))" in f(Tx.FX_BEFORE)
    assert f"LET(s,{before}+{cash}+{short},IF(ABS(s)<{DUST},0,s))" in f(Tx.FX_AFTER)
    dated = down(Tx.DAY_RATE, trades.FIRST)
    spot = f"IF(ISNUMBER({dated}),{dated},IFERROR(VLOOKUP({cur},"
    assert f"-{short}*{spot}" in f(Tx.KRW_FX)  # the base pays it


def test_a_shortfall_carries_the_cost_held_into_the_stock_with_no_gain() -> None:
    """#47's worked example: the 1,000 USD held leave with their cost, 1,300,000, and the
    850 short at the day's rate (#50); the currency's cost starts again at zero."""
    f = _formulas()
    short, net, cost_before = (down(x, trades.FIRST) for x in (Tx.FX_SHORT, Tx.NET,
                                                                Tx.FX_COST_BEFORE))  # fmt: skip
    at = trades.FIRST
    assert f"IF({short}>0,({cost_before}+{short}*IF(ISNUMBER(" in f[f"{Tx.RATE}{at}"]
    assert f"/{net},IF(" in f[f"{Tx.RATE}{at}"]
    assert f"+({short}>0)>0,1,0)" in f[f"{Tx.FX_GONE}{at}"]
    assert f"-{short}*IF(ISNUMBER(" in f[f"{Tx.FX_GAIN}{at}"]
    assert f"*({short}=0)" in f[f"{Tx.FX_EXCESS}{at}"]  # converted, so not beyond the pool


def test_a_currencys_cash_takes_in_the_shortfalls_converted() -> None:
    ctx = new_build(sample=False)
    currencies.build(ctx)
    first = layout.CURRENCY_FIRST_ROW
    cash = str(ctx[Sheet.CURRENCIES][f"{Cur.CASH}{first}"].value)
    code, tc = down(Cur.CODE, first), layout.trades
    assert f"+SUMIF({tc(Tx.CUR)},{code},{tc(Tx.FX_SHORT)})+" in cash


def _columns_read(formula: str) -> set[tuple[str | None, str]]:
    """The (sheet, column) pairs a formula refers to; None is its own sheet."""
    text = re.sub(r'"[^"]*"', '""', formula)  # words in quotes are no references
    # A cell or a range, with its sheet if any; the builder writes every reference with `$`.
    part = r"\$[A-Z]{1,3}(?:\$\d+)?"
    ref = rf"(?<![\w$'])(?:'([^']+)'!)?({part})(?::({part}))?(?![\w(])"
    found: set[tuple[str | None, str]] = set()
    for sheet, a, b in re.findall(ref, text):
        for one in (a, b):
            if one:
                found.add((sheet or None, re.sub(r"[$\d]", "", one)))
    return found


def test_the_two_calculation_sheets_read_no_column_of_theirs_in_a_loop(builds: Builds) -> None:
    """In Google Sheets an array formula that reads, through other columns, the column it
    fills is a circular reference, and the sheet stops calculating. 11a-2's first commit
    had one: the holdings' codes sorted by the holdings key, the key read the type column,
    and the type column read the holdings' codes (review of 11a-2). The two calculation
    sheets fill whole columns, so their column-to-column references must have no loop. A
    column reading its own other rows is not one. The trades read the past rates (#50), which
    list the currency sheet's codes and start at the first trade day, so those two sheets and
    that cell are in it too. Other sheets fill cells one by one, where a column-level loop
    need not be a real one, so they are left out."""
    wb = builds.read("ko")
    lists = sheet_name(Sheet.LISTS)
    calc = {lists, *(sheet_name(x) for x in (Sheet.TRADES, Sheet.HOLDINGS, Sheet.PAST_RATES,
                                             Sheet.CURRENCIES))}  # fmt: skip
    edges: dict[tuple[str, str], set[tuple[str, str]]] = {}
    for ws in (wb[name] for name in calc):
        for cell in [ws[layout.FIRST_DAY.a1]] if ws.title == lists else cells(ws):
            if isinstance(cell.value, str) and cell.value.startswith("="):
                node = (ws.title, cell.column_letter)
                reads = {(s or ws.title, c) for s, c in _columns_read(cell.value)}
                edges.setdefault(node, set()).update(r for r in reads - {node} if r[0] in calc)
    done: set[tuple[str, str]] = set()

    def visit(node: tuple[str, str], path: list[tuple[str, str]]) -> None:
        if node in path:
            loop = [*path[path.index(node) :], node]
            raise AssertionError(f"a loop: {' -> '.join(f'{s}!{c}' for s, c in loop)}")
        if node in done:
            return
        for nxt in edges.get(node, ()):
            visit(nxt, [*path, node])
        done.add(node)

    for node in list(edges):
        visit(node, [])


def test_every_earlier_or_later_test_compares_an_order_key() -> None:
    """A criterion `"<"&r` or `"<="&r` decides what came first; its range is one of the
    two keys (#47 piece 11a)."""
    found = 0
    for cell, formula in _formulas().items():
        for match in re.finditer(r',"<=?"&', formula):
            found += 1
            assert formula[: match.start()].endswith((ORDER, HOLD_ORDER)), cell
    assert found >= 10  # every running sum: quantities, costs, epochs, foreign cash


BETWEEN = trades.BETWEEN


def test_the_cost_carried_is_solved_over_the_exchanges_between_foreign_currencies_alone() -> None:
    """#49 (decided 2026-12-06): the costs carried by every exchange between two foreign
    currencies are solved at once, (I - M)^-1 v, with a matrix only as large as the number of
    such rows, taken out of the column by FILTER; with none, the column is 0 and builds no
    matrix (IFERROR on an empty FILTER)."""
    solve = _formulas()[f"{Tx.FX2_ADD}{trades.FIRST}"]
    kind = down(Tx.KIND, trades.FIRST)
    assert solve.startswith(f'=ARRAYFORMULA(IFERROR(LET(bw,{kind}="{BETWEEN}",o,FILTER(')
    assert "MMULT(MINVERSE(" in solve
    assert solve.count("SEQUENCE(n)") == 2
    # Every array the matrix is made of is one of FILTER(..., bw): no column-long table.
    for name, body in re.findall(r"(\w+),(FILTER\([^;]*?,bw\))", solve):
        assert body.endswith(",bw)"), name
    assert solve.endswith("),0))")


@pytest.mark.parametrize("col", [Tx.FX_RAW, Tx.FX_COST, Tx.FX_COST_BEFORE])
def test_the_currency_received_adds_to_a_running_sum_only_when_there_is_one(col: str) -> None:
    """With no exchange between two foreign currencies, the second leg's SUMIFS is not
    reached (`nb`, counted once per column), so a sheet without one does no more work than
    before #49."""
    f = _formulas()[f"{col}{trades.FIRST}"]
    received = down(Tx.CUR2, trades.FIRST)
    assert f'LET(nb,COUNTIF({received},"?*"),MAP(' in f
    assert "IF(nb=0,0,SUMIFS(" in f


@pytest.mark.parametrize("col", [Tx.FX2_LOGSUM, Tx.FX2_EPOCH, Tx.FX2_SIGN, Tx.FX_KNOWN])
def test_the_second_legs_state_is_read_on_its_rows_alone(col: str) -> None:
    """The received currency's state, and the given currency's known cost, are summed on
    the rows of exchanges between foreign currencies only: elsewhere the lambda returns at
    once."""
    f = _formulas()[f"{col}{trades.FIRST}"]
    assert re.search(r'LAMBDA\(\w(,\w)*,IF\(\w(="",|<>"' + BETWEEN + '",)', f), f[:200]


def test_an_exchange_between_foreign_currencies_comes_between_the_two_in_the_cash_key() -> None:
    """Decided 2026-12-06 (#49): buy currency from the base, then an exchange
    between foreign currencies whichever word, then sell currency, as `reference.BETWEEN_PLACE`
    puts it; every type after Buy currency moves one place on."""
    key = _formulas()[f"{Tx.ORDER}{trades.FIRST}"]
    fx_buy = CASH_ORDER.index(Kind.FX_BUY)
    places = {k: int(i) for i, k in re.findall(r'(\d+)\*\(kc="(\w+)"\)', key)}
    expected = {x.value: i + (i > fx_buy) for i, x in enumerate(CASH_ORDER) if i}
    # #75: a fee takes a withdrawal's place (`reference.SHARES_PLACE`).
    expected[Kind.FEE.value] = expected[Kind.WITHDRAWAL.value]
    expected[Kind.RETURN_OF_CAPITAL.value] = expected[Kind.INTEREST.value]
    expected[Kind.TRANSFER.value] = expected[Kind.WITHDRAWAL.value]
    assert places == expected
    assert f"IF(bw,{fx_buy + 1}," in key
    assert f"+{len(CASH_ORDER) + 1}*(1-((" in key
