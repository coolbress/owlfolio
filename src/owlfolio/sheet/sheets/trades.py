"""The hidden trades calculation sheet ("거래 계산"): the input sheet's rows, one for one.

Every column is one array formula in row 5 that fills down as far as trades
are written. "Earlier" means earlier in one of two order keys (`order_key`): each
currency's running values follow the cash order, each code's the holdings order, so
trades may be written in any order. Running values
that depend on earlier trades (moving-average cost,
the foreign cash's won cost) are computed as arrays: each sale multiplies the
cost by the share kept, so the cost at a row is the sum of earlier buys times
the product of the shares kept since; a product is the exponential of a sum of
logarithms, which per-code running sums compute. Selling everything starts a
new epoch, and only buys of the same epoch are summed. docs/builder/
calculation-rules.md says the same in full.
"""

from __future__ import annotations

from dataclasses import replace

from ...reference import CASH_ORDER, DUST, HOLDINGS_ORDER, SHARES_PLACE
from ...trades import CORPORATE_KINDS, SHEET_KINDS, Kind
from .. import layout, short
from ..context import Build
from ..labels import TRADES_CALC, TRADES_CALC_HEADS, Sheet
from ..layout import Cell, Check, Cur, Hold, In, Tx
from ..refs import any_of, down, normal_code, run, run_in
from ..style import F_FX, F_KRW, F_LOCAL, heads, paint, put_arr, title

#: The two orders as far as the sheet calculates them (#75: a type joins when its formulas do).
SHEET_CASH_ORDER = tuple(x for x in CASH_ORDER if x in SHEET_KINDS)
SHEET_HOLDINGS_ORDER = tuple(x for x in HOLDINGS_ORDER if x in SHEET_KINDS)

FIRST = layout.TRADE_FIRST_ROW
Column = tuple[str, str, str | None]
#: The type column's code for an exchange between two foreign currencies (#49), whichever
#: word it was typed with: no type word has it, so no other sheet reads it as another type.
BETWEEN = "fx_between"
#: A corporate action's types (#75), in a fixed order for the formulas.
CORPORATE = (Kind.MERGER, Kind.SPIN_OFF, Kind.DEMERGER)


def _exchange_parts() -> tuple[str, str, str]:
    """For a row's typed type `kc`, code `cd` and money `m` (trimmed, upper case), as
    formula text: 1 on an exchange (Buy or Sell currency), 1 on one whose money is the base
    or blank, and 1 on one between two foreign currencies that counts (`reference.between`:
    the money three letters and not the code, and a Sell currency receiving more than
    nothing)."""
    fx = any_of("kc", k(Kind.FX_BUY), k(Kind.FX_SELL))
    with_base = f'((m="")+(m={base()})>0)'
    received = f'IF(kc="{k(Kind.FX_SELL)}",{src(In.AMOUNT)}-{src(In.FEE)},1)'
    between = f'(1-{with_base})*REGEXMATCH(m,"^[A-Z]{{3}}$")*(m<>cd)*({received}>0)'
    return fx, with_base, between


def _let() -> str:
    """The opening of a LET naming the typed type `kc`, the code `cd` and the money `m`."""
    return (f"LET(kc,{layout.kind_code(src(In.KIND))},cd,{normal_code(src(In.CODE))},"
            f"m,UPPER(TRIM({src(In.CUR)})),")  # fmt: skip


def base() -> str:
    """The base currency's cell, in the language built: every other currency is foreign."""
    return layout.BASE.ref()


def c(col: str) -> str:
    """One of this sheet's columns, from the first trade row on."""
    return down(col, FIRST)


def src(col: str) -> str:
    """One of the input sheet's trade columns, from the first trade row on."""
    return layout.column(Sheet.INPUT, col, FIRST)


def k(kind: Kind) -> str:
    """The code the type column holds for `kind`."""
    return kind.value


def ty(*kinds: Kind) -> str:
    """1 where the row's type is any of `kinds`."""
    return any_of(c(Tx.KIND), *(k(x) for x in kinds))


def _dated() -> str:
    """Whether the past rates have one for the row's currency and day (#50)."""
    return f"ISNUMBER({c(Tx.DAY_RATE)})"


def _spot() -> str:
    """The row's currency's rate into the base on the row's day; today's when the past rates
    have none, 1 when the currency sheet has none either."""
    rates = layout.column(Sheet.CURRENCIES, Cur.CODE, layout.CURRENCY_FIRST_ROW, Cur.RATE)
    today = f"IFERROR(VLOOKUP({c(Tx.CUR)},{rates},{layout.nth(Cur.CODE, Cur.RATE)},FALSE),1)"
    return f"IF({_dated()},{c(Tx.DAY_RATE)},{today})"


def _day_rate() -> Column:
    """The past rate of the row's currency: the last one on or before its day, from that
    currency's two columns of the past-rates sheet; "" when there is none. INT reads a date
    typed as text as the order keys do."""
    cur, day = c(Tx.CUR), c(Tx.DAY)
    found = '""'
    for slot in range(layout.CURRENCY_SLOTS - 1, 0, -1):
        days, rates = layout.past_rate_cols(slot)
        code = Cell(Sheet.PAST_RATES, days, layout.PAST_RATE_CODE_ROW).ref()
        table = replace(layout.PAST_RATES, first_col=days, last_col=rates).ref()
        found = f"IF({cur}={code},VLOOKUP(INT({day}),{table},2,TRUE),{found})"
    return Tx.DAY_RATE, f'IF({cur}="","",IFERROR({found},""))', F_FX


def _run(what: str, key: str, op: str = "<=", order: str = Tx.ORDER) -> str:
    """A running sum per currency in the cash order, or per code with `order` Tx.HOLD_ORDER."""
    return run(what, key, c(order), op)


def _run_in(what: str, key: str, epoch: str, op: str = "<=", back: str | None = None) -> str:
    """A running sum per code in the holdings order, within its epoch."""
    return run_in(what, key, epoch, c(Tx.HOLD_ORDER), op, back)


def _pulled() -> list[Column]:
    """The input columns, for rows with both a type and a date."""
    active = f'(({src(In.KIND)}<>"")*({src(In.DAY)}<>"")>0)'
    # The type becomes its code, whatever language it was typed in; "" if none has it.
    # It is "" too while the row's currency is unknown, so every total leaves the row out
    # (#38): a code no currency is known for. An exchange (#47) holds the currency bought
    # or sold in its code, three letters other than the base, and its money's currency
    # in Currency: the base or blank, or another foreign currency (#49).
    curs = layout.column(Sheet.HOLDINGS, Hold.CODE, layout.HOLDING_FIRST_ROW, Hold.CUR)
    known = f'IFERROR(VLOOKUP(cd,{curs},{layout.nth(Hold.CODE, Hold.CUR)},FALSE),"")'
    fx, with_base, between = _exchange_parts()
    let, money = _let(), src(In.CUR)
    qty, amount, fee = src(In.QTY), src(In.AMOUNT), src(In.FEE)
    # Left out too while its foreign amount is not a number above zero: the money alone would
    # move, and text would reach every sum of the currency (#428).
    fx_off = (f'(1-REGEXMATCH(cd&"","^[A-Z]{{3}}$"))+(cd={base()})'
              f"+(1-{with_base})*(1-{between})+{short.not_above_zero(qty)}")  # fmt: skip
    # A corporate action (#75) reads like an exchange: its code the new stock, its Currency
    # the old one. It moves no money, so no currency leaves it out, and it writes none.
    corp = any_of("kc", *(k(x) for x in CORPORATE))
    # And a buy or a sale with a wrong quantity, its money with it (#224).
    off = (f'((1-{fx})*(1-{corp})*(cd<>"")*({known}="")+{fx}*({fx_off})'
           f'+{short.wrong_quantity("kc", qty)}>0)')  # fmt: skip
    # An exchange between two foreign currencies (#49) takes its own code, and is read as
    # money given (its CUR_IN, QTY) and money received (CUR2, AMOUNT): a Buy currency
    # gives its money, the amount and the fee, and receives its code; a Sell currency
    # gives its code and receives its money, the amount less the fee. Its fee is in them.
    bw = f"({fx}*(1-{with_base})>0)"
    buy = f'(kc="{k(Kind.FX_BUY)}")'
    kind = f'{let}IF({off},"",IF({bw},"{BETWEEN}",kc)))'
    # No code for an exchange, whose code is a currency, nor for a type no word has
    # (#107): its row is left out, so nothing is looked up for its code. The rule is on
    # the typed type: a row left out for its unknown currency keeps the code it is
    # looked up by.
    # Account names lose their outer and doubled spaces, so `ISA ` is `ISA` (#75).
    account, to = (f"TRIM({src(x)})" for x in (In.ACCOUNT, In.TO_ACCOUNT))
    no_amount = short.missing_amount("kc", c(Tx.KIND), amount, src(Check.MESSAGE))
    pulls = [(Tx.DAY, src(In.DAY)), (Tx.ACCOUNT, account), (Tx.KIND, kind),
             (Tx.CODE, f'{let}IF(({fx})+(kc="")>0,"",cd))'),
             (Tx.CUR_IN, f'{let}IF({fx},IF({bw}*{buy}>0,m,cd),IF({corp},"",{money})))'),
             (Tx.CODE2, f'{let}IF({corp},{normal_code(src(In.CUR))},""))'),
             (Tx.QTY, f"{let}IF({bw},IF({buy},{amount}+{fee},{qty}),{qty}))"),
             (Tx.AMOUNT, f"{let}IF({bw},IF({buy},{qty},{amount}-{fee}),{amount}))"),
             (Tx.FEE, f"{let}IF({bw},0,{fee}))"),
             (Tx.TO_ACCOUNT, to), (Tx.MEMO, src(In.MEMO)),
             (Tx.CUR2, f'{let}IF({off},"",IF({bw},IF({buy},cd,m),"")))'),
             # The dashboard counts these: the rows left out for their quantity (#224).
             (Tx.WRONG_QTY, f'{let}IF({short.wrong_quantity("kc", qty)}>0,1,0))'),
             # And the money rows taken in with no amount that their check does not mark
             # for it (#372). It reads the check column; the check reads other columns
             # of this sheet but never this one, so there is no circular reference.
             (Tx.NO_AMOUNT, f"{let}IF({no_amount}>0,1,0))")]  # fmt: skip
    out: list[Column] = [
        (col, f"IF({active},{value},)", "yyyy-mm-dd" if col == Tx.DAY else None)
        for col, value in pulls
    ]
    return [*out, (Tx.ORDER, order_key(SHEET_CASH_ORDER), "0"),
            (Tx.HOLD_ORDER, order_key(SHEET_HOLDINGS_ORDER), "0")]  # fmt: skip


def order_key(ranks: tuple[Kind, ...]) -> str:
    """One of the two orders the running values follow (#47 piece 11a, `reference.order_key`):
    the date, then a row numbered in the Order column before the others by its number, then
    the type's place in `ranks`, then the row. Each part is a group of digits: the place in
    a day is the number (1 to 99, else 100) times 10 plus the type's place (0 to 9), and
    100,000 rows fit. The key stays at fourteen digits, exact as a number and as the text a
    running sum's criterion makes of it. INT drops a time of day, which would otherwise
    outweigh the rest. An Order cell holding anything but a whole number from 1 to 99 counts
    as empty (11a-3 marks it).

    The type is the typed one's code (`kc`), not the type column: that column reads the
    holdings sheet's codes, which are sorted by the holdings key, so reading it here would
    make the key read itself (a circular reference, review of 11a-2). A row the type column
    leaves out adds to no sum, so its place does not matter."""
    day = c(Tx.DAY)
    number = "IFERROR(IF(ISNUMBER(b),IF((b>=1)*(b<=99)*(b=INT(b))>0,b,100),100),100)"
    rest = f"{len(ranks)}*(1-{any_of('kc', *(k(x) for x in ranks))})"
    if ranks != SHEET_CASH_ORDER:
        # The corporate actions share one place: their rows decide (#75, as the reference).
        first = next((i for i, x in enumerate(ranks) if x in CORPORATE_KINDS), 0)
        at = [(first if x in CORPORATE_KINDS else i, x) for i, x in enumerate(ranks)]
        place = "+".join(f'{i}*(kc="{k(x)}")' for i, x in at if i)
        return (f'IF({day}="",,LET(kc,{layout.kind_code(src(In.KIND))},b,{src(In.ORDER)},'
                f"INT({day})*1000000000+({number}*10+{place}+{rest})*100000"
                f"+ROW({day})))")  # fmt: skip
    # In the cash order an exchange between two foreign currencies comes right after Buy
    # currency, whichever word it was typed with (#49, `reference.BETWEEN_PLACE`), and
    # every type after it one place on: ten places, 0 to 9. A type in no order (a corporate
    # action, which moves no money, or a row the type column leaves out) takes 10, and its
    # place matters to no cash sum.
    fx_buy = ranks.index(Kind.FX_BUY)
    # A type that takes another's place (`reference.SHARES_PLACE`, #75) is in its place.
    places = {x: i + (i > fx_buy) for i, x in enumerate(ranks)}
    places |= {x: places[to] for x, to in SHARES_PLACE.items() if x in SHEET_KINDS}
    place = "+".join(f'{p}*(kc="{k(x)}")' for x, p in places.items() if p)
    rest = f"{len(ranks) + 1}*(1-{any_of('kc', *(k(x) for x in places))})"
    fx, with_base, _ = _exchange_parts()
    return (f'IF({day}="",,{_let()}b,{src(In.ORDER)},bw,{fx}*(1-{with_base})>0,'
            f"INT({day})*1000000000+({number}*10+IF(bw,{fx_buy + 1},{place}+{rest}))*100000"
            f"+ROW({day})))")  # fmt: skip


def _settled() -> list[Column]:
    """Per-row amounts: name, currency, gross, net, cash moved."""
    kind, code, cur_in, qty, amount, fee = (c(x) for x in (Tx.KIND, Tx.CODE, Tx.CUR_IN, Tx.QTY,
                                                           Tx.AMOUNT, Tx.FEE))  # fmt: skip
    gross, net = c(Tx.GROSS), c(Tx.NET)
    unknown = TRADES_CALC["unknown_code"]
    names = layout.column(Sheet.HOLDINGS, Hold.CODE, layout.HOLDING_FIRST_ROW, Hold.NAME)
    curs = layout.column(Sheet.HOLDINGS, Hold.CODE, layout.HOLDING_FIRST_ROW, Hold.CUR)
    # An exchange between two foreign currencies gives its quantity (`_pulled`) like an
    # exchange, and that money leaves its currency like a withdrawal's (#49).
    is_fx = any_of(kind, k(Kind.FX_BUY), k(Kind.FX_SELL), BETWEEN)
    out = any_of(kind, k(Kind.WITHDRAWAL), k(Kind.BUY), k(Kind.FX_SELL), k(Kind.FEE), BETWEEN)
    name_at, cur_at = layout.nth(Hold.CODE, Hold.NAME), layout.nth(Hold.CODE, Hold.CUR)
    return [
        (Tx.NAME, f'IF({code}="",,IFERROR(VLOOKUP({code},{names},{name_at},FALSE),'
                  f'"{unknown}"))', None),
        (Tx.CUR, f'IF({kind}="",,IF({code}<>"",IFERROR(VLOOKUP({code},{curs},{cur_at},FALSE),""),'
                 f'IF({cur_in}<>"",{cur_in},{base()})))', None),
        # A buy's or a sale's amount is its total before fees (#47), like every other row's.
        # A corporate action's amount is shares or a ratio, not money (#75).
        (Tx.GROSS, f'IF({kind}="",,IF({ty(Kind.SPLIT, *CORPORATE)},0,'
                   f"IF({is_fx},{qty},{amount})))",
         F_LOCAL),
        (Tx.NET, f'IF({kind}="",,IF({kind}="{k(Kind.BUY)}",{gross}+{fee},'
                 f"IF({ty(Kind.SELL, Kind.DIVIDEND, Kind.INTEREST)},{gross}-{fee},{gross})))",
         F_LOCAL),
        (Tx.CASH, f'IF({kind}="",,IF({ty(Kind.DEPOSIT, Kind.SELL, Kind.DIVIDEND, Kind.INTEREST,
                                         Kind.RETURN_OF_CAPITAL, Kind.FX_BUY)},{net},'
                  f"IF({out},-{net},0)))", F_LOCAL),
        # The money an exchange between two foreign currencies receives, in CUR2 (#49).
        (Tx.CASH2, f'IF({kind}="{BETWEEN}",{amount},0)', F_LOCAL),
        # An exchange's amount is the money paid or received, in the base (#47), and a
        # buy's shortfall is bought with the base at its day's rate.
        (Tx.KRW_FX, f'IF({kind}="",,IF({kind}="{k(Kind.FX_BUY)}",-({amount}+{fee}),'
                    f'IF({kind}="{k(Kind.FX_SELL)}",{amount}-{fee},'
                    f"-{c(Tx.FX_SHORT)}*{_spot()})))", F_KRW),
        _day_rate(),
    ]  # fmt: skip


def _both(what: str, what2: str, op: str = "<=") -> str:
    """A running sum per currency in the cash order of `what` on its rows and `what2` on
    the rows that receive it (CUR2, #49). With no such row the second SUMIFS is not reached,
    so a sheet without one does no more work (decided 2026-12-06)."""
    cur, c2, order = c(Tx.CUR), c(Tx.CUR2), c(Tx.ORDER)
    return (f'LET(nb,COUNTIF({c2},"?*"),MAP({cur},{order},LAMBDA(q,r,IF(q="",0,'
            f'SUMIFS({what},{cur},q,{order},"{op}"&r)'
            f'+IF(nb=0,0,SUMIFS({what2},{c2},q,{order},"{op}"&r))))))')  # fmt: skip


def _cost_in(op: str = "<=", back: str | None = None) -> str:
    """A running sum per currency in the cash order, within its epoch, of the weighted
    costs, those a currency received by an exchange between two foreign currencies included
    (FX2_WEIGHTED, at the round it arrived in)."""
    cur, c2, order, epoch = c(Tx.CUR), c(Tx.CUR2), c(Tx.ORDER), c(Tx.FX_EPOCH)
    weighted, weighted2, epoch2 = c(Tx.FX_WEIGHTED), c(Tx.FX2_WEIGHTED), c(Tx.FX2_EPOCH)
    want = "e-b" if back else "e"
    return (f'LET(nb,COUNTIF({c2},"?*"),MAP({cur},{epoch},{back or epoch},{order},'
            f'LAMBDA(q,e,b,r,IF(q="",0,'
            f'SUMIFS({weighted},{cur},q,{epoch},{want},{order},"{op}"&r)'
            f"+IF(nb=0,0,SUMIFS({weighted2},{c2},q,{epoch2},{want},"
            f'{order},"{op}"&r))))))')  # fmt: skip


def _received() -> list[Column]:
    """The currency an exchange between two foreign currencies receives (#49): its state
    when the money arrives, and the cost carried into it.

    The cost carried is the money given at the average of the currency given, which may
    itself hold costs carried in by earlier such exchanges (a cost may come back into the
    currency it left). Read one by one, the cost columns would read themselves; so every
    such row's cost is solved at once. With K the cost of the currency given before the row
    from everything but those exchanges (FX_KNOWN), x_j = c_j (K_j + sum over earlier rows i
    that received it, in its round, of x_i B_i): c_j is the share given times the factor
    the cost columns scale by, B_i the weight a cost arriving at i takes (FX2_WEIGHTED's).
    So x = (I - M)^-1 v, with v_j = c_j K_j and M[j,i] = c_j B_i; given from a currency none
    of which is held, x_j is the money at the day's rate, as RATE takes it. The matrix is as
    large as the number of such rows (decided 2026-12-06), and with none there is none."""
    kind, cur, c2, order = c(Tx.KIND), c(Tx.CUR), c(Tx.CUR2), c(Tx.ORDER)
    log, gone, flip = c(Tx.FX_LOG), c(Tx.FX_GONE), c(Tx.FX_FLIP)
    logsum, epoch, sign = c(Tx.FX_LOGSUM), c(Tx.FX_EPOCH), c(Tx.FX_SIGN)
    logsum2, epoch2, sign2 = c(Tx.FX2_LOGSUM), c(Tx.FX2_EPOCH), c(Tx.FX2_SIGN)
    before, net, weighted = c(Tx.FX_BEFORE), c(Tx.NET), c(Tx.FX_WEIGHTED)

    def state(what: str, none: str = "0", sign: bool = False) -> str:
        total = f'SUMIFS({what},{cur},q,{order},"<"&r)'
        value = f"1-2*MOD({total},2)" if sign else total
        return f'MAP({c2},{order},LAMBDA(q,r,IF(q="",{none},{value})))'

    known = (f'MAP({kind},{cur},{epoch},{gone},{order},LAMBDA(t,q,e,g,r,IF(t<>"{BETWEEN}",0,'
             f'SUMIFS({weighted},{cur},q,{epoch},e-g,{order},"<"&r))))')  # fmt: skip

    def only(x: str) -> str:
        return f"FILTER({x},bw)"

    solve = (f'IFERROR(LET(bw,{kind}="{BETWEEN}",o,{only(order)},gc,{only(cur)},rc,{only(c2)},'
             f"ej,{only(f'{epoch}-{gone}')},ex,{only(epoch2)},bf,{only(before)},nt,{only(net)},"
             f"cj,IF(bf>0,nt/bf*EXP({only(f'{logsum}-{log}')})*{only(f'{sign}*(1-2*{flip})')},0),"
             f"vj,IF(bf>0,cj*{only(c(Tx.FX_KNOWN))},nt*{only(_spot())}),"
             f"bi,EXP(-{only(logsum2)})*{only(sign2)},n,ROWS(o),"
             f"mm,IF((gc=TRANSPOSE(rc))*(TRANSPOSE(o)<o)*(ej=TRANSPOSE(ex)),cj*TRANSPOSE(bi),0),"
             f"eye,IF(SEQUENCE(n)=TRANSPOSE(SEQUENCE(n)),1,0),x,MMULT(MINVERSE(eye-mm),vj),"
             f"IF(bw,XLOOKUP({order},o,x,0),0)),0)")  # fmt: skip
    return [
        (Tx.FX2_LOGSUM, state(log), None),
        (Tx.FX2_EPOCH, state(gone), "0"),
        (Tx.FX2_SIGN, state(flip, "1", sign=True), "0"),
        (Tx.FX_KNOWN, known, F_KRW),
        (Tx.FX2_ADD, solve, F_KRW),
        (Tx.FX2_WEIGHTED, f'IF({c2}<>"",{c(Tx.FX2_ADD)}*EXP(-{logsum2})*{sign2},0)', None),
    ]


def _foreign_cash() -> list[Column]:
    """Each foreign currency as one balance carrying a won cost."""
    kind, cur, cash, net = (c(x) for x in (Tx.KIND, Tx.CUR, Tx.CASH, Tx.NET))
    before, after, add, log, gone = (c(x) for x in (Tx.FX_BEFORE, Tx.FX_AFTER, Tx.FX_ADD,
                                                    Tx.FX_LOG, Tx.FX_GONE))  # fmt: skip
    logsum = c(Tx.FX_LOGSUM)
    cost, cost_before, krw_fx = (c(x) for x in (Tx.FX_COST, Tx.FX_COST_BEFORE, Tx.KRW_FX))
    spot, dated = _spot(), _dated()
    foreign = f'(({kind}<>"")*({cur}<>"")*({cur}<>{base()})>0)'
    fx_buy, fx_sell = k(Kind.FX_BUY), k(Kind.FX_SELL)
    # A buy spending more than is held converts the rest from the base at its day's rate
    # first (#47), so after it the currency is at zero, one below zero included. Its own
    # balance cannot be read here (the balances would read themselves), so the shortfall
    # comes from the running sum without conversions (FX_RAW): the conversions up to a buy
    # are the largest amount any buy of the currency left it below zero (FX_COVER, before
    # the row), and a buy's shortfall is what it adds to them (FX_SHORT).
    raw, cover, short, order = (c(x) for x in (Tx.FX_RAW, Tx.FX_COVER, Tx.FX_SHORT, Tx.ORDER))
    buy = k(Kind.BUY)
    # Only buys that spend: one of 0 converts nothing, so it covers nothing either.
    lowest = f'MINIFS({raw},{cur},q,{kind},"{buy}",{net},">0",{order},"<"&r)'
    covered = f'MAP({cur},{order},LAMBDA(q,r,IF(q="",0,LET(m,{lowest},IF(m<0,-m,0)))))'
    shortfall = f"LET(s,-{raw}-{cover},IF(s<{DUST},0,s))"
    # Money coming in whose base value is known by itself: a currency bought, money with a
    # past rate on its day (#50), or money arriving with none of its currency held, at
    # today's. Other money coming in is valued at the average cost held, and money going out
    # leaves at it (#47). A fee above the amount, or interest charged, takes money out.
    # None left (all of a dividend was tax) comes in: its tax is at the day's rate.
    comes_in = (f"{ty(Kind.DEPOSIT, Kind.SELL, Kind.DIVIDEND, Kind.INTEREST,
                      Kind.RETURN_OF_CAPITAL)}*({net}>=0)")  # fmt: skip
    explicit = (f'({foreign}*(({kind}="{fx_buy}")+({cash}>0)*({before}<=0)'
                f"+{comes_in}*{dated})>0)")  # fmt: skip
    # Money going out beyond what is held carries a cost equal to its value (#47), so it
    # books no FX gain and the pool's cost goes below zero with its balance. A sale's
    # excess is valued at its own rate and starts a new epoch at that cost; any other's
    # leaves at the average, which scales the cost by after/before, a negative factor:
    # its sign is kept apart (FX_FLIP, FX_SIGN), as a logarithm takes none. Reading the
    # average here instead would make the cost columns read themselves.
    sell, flip, sign, excess = (f'({kind}="{fx_sell}")', c(Tx.FX_FLIP), c(Tx.FX_SIGN),
                                c(Tx.FX_EXCESS))  # fmt: skip
    # Money going out beyond what is held: a buy's shortfall is converted, not beyond.
    spent = f"{foreign}*({cash}<0)*({short}=0)"
    out_add = (f"IF({sell},-IFERROR({krw_fx}*{excess}/-{cash},0),"
               f"IF({before}<=0,{cash}*{spot},0))")  # fmt: skip
    return [
        (Tx.FX_RAW, f"IF({foreign},{_both(cash, c(Tx.CASH2))},)", F_LOCAL),
        (Tx.FX_COVER, f"IF({foreign},{covered},0)", F_LOCAL),
        (Tx.FX_SHORT, f'IF({foreign}*({kind}="{buy}")*({net}>0)>0,{shortfall},0)', F_LOCAL),
        # Zero within `reference.DUST` of zero, else the sum itself: amounts with cents
        # spent to the last cent leave zero, not a remainder read as money beyond the pool.
        (Tx.FX_BEFORE, f"IF({foreign},LET(s,{raw}-{cash}+{cover},IF(ABS(s)<{DUST},0,s)),)",
         F_LOCAL),
        (Tx.FX_AFTER, f"IF({foreign},LET(s,{before}+{cash}+{short},IF(ABS(s)<{DUST},0,s)),)",
         F_LOCAL),
        # Row by row: MAX inside an array formula would take the whole column's largest.
        (Tx.FX_EXCESS, f"IF({spent}>0,IF({after}<0,-{after},0)-IF({before}<0,-{before},0),0)",
         F_LOCAL),
        (Tx.FX_ADD, f'IF({explicit},IF({kind}="{fx_buy}",-{krw_fx},{net}*{spot}),'
                    f"IF({spent}>0,{out_add},0))", F_KRW),
        # A buy's shortfall spends all the currency, its cost carried into the stock.
        (Tx.FX_GONE, f"IF({spent}*({before}>0)*(({after}=0)+({after}<0)*{sell})+({short}>0)>0,"
                     f"1,0)", "0"),
        (Tx.FX_FLIP, f"IF({spent}*({before}>0)*({after}<0)*(1-{sell})>0,1,0)", "0"),
        (Tx.FX_LOG, f"IF({foreign}*(1-{explicit})*({before}>0)*({after}<>0)*(1-{gone})>0,"
                    f"LN(ABS({after}/{before})),0)", None),
        (Tx.FX_SIGN, f"IF({foreign},1-2*MOD({_run(flip, cur)},2),1)", "0"),
        (Tx.FX_LOGSUM, f"IF({foreign},{_run(log, cur)},0)", None),
        (Tx.FX_EPOCH, f"IF({foreign},{_run(gone, cur)},0)", "0"),
        (Tx.FX_WEIGHTED, f"{add}*EXP(-{logsum})*{sign}", None),
        (Tx.FX_COST, f"IF({foreign},EXP({logsum})*{sign}*{_cost_in()},)", F_KRW),
        (Tx.FX_COST_BEFORE, f"IF({foreign},EXP({logsum}-{log})*{sign}*(1-2*{flip})*"
                            f'{_cost_in("<", gone)},0)', F_KRW),
        # The base rate: the exchange's own; the day's for money coming in; the average held;
        # the day's, or today's, with none held. A buy with a shortfall pays the cost held
        # plus the shortfall at the day's rate, or today's.
        (Tx.RATE, f'IF({kind}="",,IF({ty(Kind.FX_BUY, Kind.FX_SELL)},'
                  f"IFERROR({c(Tx.AMOUNT)}/{c(Tx.QTY)},0),IF({cur}={base()},1,"
                  f"IF({short}>0,({cost_before}+{short}*{spot})/{net},"
                  f"IF({comes_in}*{dated}+({before}<=0)>0,{spot},"
                  f"{cost_before}/{before})))))", F_FX),
        # 1 where that rate is today's and money moves: the input sheet notes it in grey.
        (Tx.AT_TODAY, f'IF({kind}="",,IF({foreign}*(1-{ty(Kind.FX_BUY, Kind.FX_SELL)})*'
                      f"({before}<=0)*(1-{dated})*({net}<>0)>0,1,0))", "0"),
        (Tx.NET_KRW, f'IF({kind}="",,{net}*{c(Tx.RATE)})', F_KRW),
        # Money spent leaves at the average held, its cost with it, and any part beyond
        # the pool at a cost equal to its value, so neither books an FX gain (#47). Money
        # sold for the base books what it got for the part held less that part's cost.
        # A shortfall bought at the day's rate is no part of what the currency held was worth.
        # Zero within `DUST` of zero: money spent at its cost left 2.3e-10 of the floating
        # point's own (Google Sheets, #129's case 4), not ROUNDed for the reason above.
        # What is spent is the cash out, not the net: interest charged is typed below zero.
        (Tx.FX_GAIN, f"IF({foreign}*({cash}<0)>0,IF({before}<=0,0,"
                     f'LET(g,IF({kind}="{fx_sell}",{krw_fx},-{cash}*{c(Tx.RATE)}-{short}*{spot})'
                     f"-({cost_before}-{cost}),IF(ABS(g)<{DUST},0,g))),)", F_KRW),
        (Tx.FX_COST_CHANGE, f"IF({foreign},{cost}-{cost_before},0)", F_KRW),
    ]  # fmt: skip


def _positions() -> list[Column]:
    """Moving-average cost and realised gain per code."""
    kind, code, qty, net, net_krw = (c(x) for x in (Tx.KIND, Tx.CODE, Tx.QTY, Tx.NET,
                                                    Tx.NET_KRW))  # fmt: skip
    change, held, held_before, keep, keep_log = (c(x) for x in (
        Tx.QTY_CHANGE, Tx.HELD, Tx.HELD_BEFORE, Tx.KEEP, Tx.KEEP_LOG))  # fmt: skip
    sold_all, logsum, epoch, weighted, weighted_krw = (c(x) for x in (
        Tx.SOLD_ALL, Tx.LOGSUM, Tx.EPOCH, Tx.WEIGHTED, Tx.WEIGHTED_KRW))  # fmt: skip
    cost, cost_krw, before, before_krw = (c(x) for x in (Tx.COST, Tx.COST_KRW, Tx.COST_BEFORE,
                                                         Tx.COST_KRW_BEFORE))  # fmt: skip
    buy, sell, hold = k(Kind.BUY), k(Kind.SELL), Tx.HOLD_ORDER
    hold_col = c(hold)
    raw, cover, cover_before = (c(x) for x in (Tx.COST_RAW, Tx.COVER, Tx.COVER_BEFORE))
    keep_k, keep_k_log, sold_k, logsum_k, epoch_k = (c(x) for x in (
        Tx.KEEP_K, Tx.KEEP_K_LOG, Tx.SOLD_K, Tx.LOGSUM_K, Tx.EPOCH_K))  # fmt: skip
    # A return of capital that takes cost off: money back (a positive amount) for a code.
    back = f"({ty(Kind.RETURN_OF_CAPITAL)}*({net}>0)>0)"
    trade_qty, gone, code2, change2 = (c(x) for x in (Tx.TRADE_QTY, Tx.CORP_GONE, Tx.CODE2,
                                                      Tx.CHANGE2))  # fmt: skip
    keep2, keep2_log, sold2, weighted_t, weighted_t_krw = (c(x) for x in (
        Tx.KEEP2, Tx.KEEP2_LOG, Tx.SOLD2, Tx.WEIGHTED_T, Tx.WEIGHTED_T_KRW))  # fmt: skip

    # What corporate actions took from the code up to the row (#75); with no such row the
    # sums are not reached.
    def taken(what: str) -> str:
        return (f'LET(nb,COUNTIF({code2},"?*"),MAP({code},{hold_col},LAMBDA(q,r,IF(nb=0,0,'
                f'SUMIFS({what},{code2},q,{hold_col},"<="&r)))))')  # fmt: skip

    # The cost an action moves (#75), in the units of the code it arrives in, worked out
    # after what the trades alone add; then the same in the base.
    local = _arrived(weighted_t, logsum, epoch, keep_log, sold_all, cover=True)
    in_base = _arrived(weighted_t_krw, logsum_k, epoch_k, keep_k_log, sold_k, cover=False)
    return [
        (Tx.TRADE_QTY, f'IF({code}="",0,IF({ty(Kind.BUY, Kind.SPLIT)},{qty},'
                       f'IF({kind}="{sell}",-{qty},0)))', None),
        # The trades' change, and the new shares of a corporate action that applies.
        # Chosen, not added: a quantity typed as text stays text, which the sums skip.
        (Tx.QTY_CHANGE, f"IF(ISNUMBER({gone}),{qty},{trade_qty})", None),
        (Tx.CHANGE2, f"IF(ISNUMBER({gone}),-{gone},0)", None),
        (Tx.HELD, f'IF({code}="",,{_run(change, code, order=hold)}+{taken(change2)})', None),
        # The part of the old code's cost an action leaves it, from the quantities alone.
        _keep2(),
        (Tx.KEEP2_LOG, f"IF({keep2}>0,LN({keep2}),0)", None),
        (Tx.SOLD2, f"IF({keep2}<=0,1,0)", "0"),
        (Tx.HELD_BEFORE, f'IF({code}="",0,{held}-{change})', None),
        (Tx.KEEP, f'IF({kind}="{sell}",IF({held_before}<=0,0,IF({qty}>={held_before},0,'
                  f"1-{qty}/{held_before})),1)", None),
        (Tx.KEEP_LOG, f'IF(({kind}="{sell}")*({keep}>0)>0,LN({keep}),0)', None),
        (Tx.SOLD_ALL, f'IF(({kind}="{sell}")*({keep}<=0)>0,1,0)', "0"),
        (Tx.LOGSUM, f'IF({code}="",0,{_run(keep_log, code, order=hold)}+{taken(keep2_log)})',
         None),
        (Tx.EPOCH, f'IF({code}="",0,{_run(sold_all, code, order=hold)}+{taken(sold2)})', "0"),
        # A buy adds its cost and a return of capital takes its money off, in units that
        # the sales' keep ratios have not scaled yet (#75).
        (Tx.WEIGHTED_T, f'IF({kind}="{buy}",{net}*EXP(-{logsum}),'
                        f"IF({back},-{net}*EXP(-{logsum}),0))", None),
        (Tx.WEIGHTED, f"{weighted_t}+{local}", None),
        (Tx.WEIGHTED_T_KRW, f'IF({kind}="{buy}",{net_krw}*EXP(-{logsum_k}),0)', None),
        (Tx.WEIGHTED_KRW, f"{weighted_t_krw}+{in_base}", None),
        (Tx.COST_RAW, f'IF({code}="",0,{_run_in(weighted, code, epoch)})', None),
        (Tx.COVER, f'MAP({code},{epoch},{hold_col},LAMBDA(q,e,r,IF(q="",0,LET('
                   f'm,MINIFS({raw},{code},q,{epoch},e,{hold_col},"<="&r),IF(m<0,-m,0)))))',
         None),
        (Tx.COVER_BEFORE, f'MAP({code},{epoch},{sold_all},{hold_col},LAMBDA(q,e,b,r,IF(q="",0,'
                          f'LET(m,MINIFS({raw},{code},q,{epoch},e-b,{hold_col},"<"&r),'
                          f"IF(m<0,-m,0)))))", None),
        (Tx.COST, f'IF({code}="",,ROUND(EXP({logsum})*({raw}+{cover}),6))', F_LOCAL),
        (Tx.COST_KRW, f'IF({code}="",,ROUND(EXP({logsum_k})*'
                      f"{_run_in(weighted_krw, code, epoch_k)},4))", F_KRW),
        (Tx.COST_BEFORE, f'IF({code}="",0,EXP({logsum}-{keep_log})*('
                         f'{_run_in(weighted, code, epoch, "<", sold_all)}+{cover_before}))',
         None),
        (Tx.COST_KRW_BEFORE, f'IF({code}="",0,EXP({logsum_k}-{keep_k_log})*'
                             f'{_run_in(weighted_krw, code, epoch_k, "<", sold_k)})', None),
        # The cost of a return of capital shrinks by the part it took (#75).
        (Tx.KEEP_K, f"IF({back},IF({before}>0,{cost}/{before},1),{keep})", None),
        (Tx.KEEP_K_LOG, f"IF({keep_k}>0,LN({keep_k}),0)", None),
        (Tx.SOLD_K, f"IF({keep_k}<=0,1,0)", "0"),
        (Tx.LOGSUM_K, f'IF({code}="",0,{_run(keep_k_log, code, order=hold)}'
                      f"+{taken(keep2_log)})", None),
        (Tx.EPOCH_K, f'IF({code}="",0,{_run(sold_k, code, order=hold)}+{taken(sold2)})', "0"),
        # What a sale or a return of capital gets beyond the cost it takes off, in the base
        # the difference between the two's rates included (#50, decided 2026-12-13).
        (Tx.REALIZED, f'IF(({kind}="{sell}")+{back}>0,{net}-({before}-{cost}),)', F_LOCAL),
        (Tx.REALIZED_KRW, f'IF(({kind}="{sell}")+{back}>0,'
                          f"{net_krw}-({before_krw}-{cost_krw}),)", F_KRW),
        (Tx.COST_CHANGE, f'IF({code}="",0,{cost}-{before})', None),
        (Tx.COST_KRW_CHANGE, f'IF({code}="",0,{cost_krw}-{before_krw})', None),
        # What an action takes off the old code's cost: what arrived with the new one.
        (Tx.COST2_CHANGE, f"IF(ISNUMBER({gone}),-{weighted}*EXP({logsum}),0)", None),
        (Tx.COST2_KRW_CHANGE, f"IF(ISNUMBER({gone}),-{weighted_krw}*EXP({logsum_k}),0)", None),
    ]  # fmt: skip


def _keep2() -> Column:
    """On an action that applies, the part of the old code's cost it leaves there (#75, as
    `reference._corporate`): a merger and a demerger move the shares given up over all held, a
    spin-off the ratio of its account's shares over all held. 1 on every other row, 0 when
    nothing of the cost is left."""
    code, code2, account, gone = (c(x) for x in (Tx.CODE, Tx.CODE2, Tx.ACCOUNT, Tx.CORP_GONE))
    amount, kind, hold = (c(x) for x in (Tx.AMOUNT, Tx.KIND, Tx.HOLD_ORDER))
    change, change2 = c(Tx.QTY_CHANGE), c(Tx.CHANGE2)
    moved, to = c(Tx.MOVED_QTY), c(Tx.MOVED_TO)
    earlier = f'{hold},"<"&r'
    held = f"SUMIFS({change},{code},x,{earlier})+SUMIFS({change2},{code2},x,{earlier})"
    mine = (f"SUMIFS({change},{code},x,{account},a,{earlier})"
            f"+SUMIFS({moved},{code},x,{to},a,{earlier})"
            f"-SUMIFS({moved},{code},x,{account},a,{earlier})"
            f"+SUMIFS({change2},{code2},x,{account},a,{earlier})")  # fmt: skip
    body = (
        f"MAP({code2},{account},{gone},{amount},{kind},{hold},LAMBDA(x,a,y,v,t,r,"
        f"IF(ISNUMBER(y),LET(h,{held},"
        f'part,IF(t="{k(Kind.SPIN_OFF)}",IF(v>1,v/100,v)*({mine}),y)/h,'
        # What is left of a whole is not left as a trace of the division.
        f"IF(1-part<0.000000001,0,1-part)),1)))"
    )
    return Tx.KEEP2, body, None


def _arrived(trades_add: str, logsum: str, epoch: str, keep_log: str, sold: str,
             *, cover: bool) -> str:  # fmt: skip
    """What each action brings the new code, as a weighted cost, beside what the trades alone
    add (`trades_add`): 0 on other rows (#75). An action moves a part of the old code's cost,
    which an earlier action may have brought, so they are worked out one by one in the
    holdings order (REDUCE). `cover` keeps the old cost from going below nothing at a return
    of capital beyond it, as the cost column does."""
    code, code2, gone, hold = (c(x) for x in (Tx.CODE, Tx.CODE2, Tx.CORP_GONE, Tx.HOLD_ORDER))
    keep2, keep2_log, sold2 = (c(x) for x in (Tx.KEEP2, Tx.KEEP2_LOG, Tx.SOLD2))

    def sorted_of(x: str) -> str:
        return f"SORT(FILTER({x},co),FILTER({hold},co),TRUE)"

    def before(own: str, taken: str) -> str:
        return (f'MAP(ox,o,LAMBDA(x,r,SUMIFS({own},{code},x,{hold},"<"&r)'
                f'+SUMIFS({taken},{code2},x,{hold},"<"&r)))')  # fmt: skip

    # The old code's rows of its round before the action, and what arrived there before.
    same = f"({code}=x)*({epoch}=e)*({hold}<r)"
    # What they add up to. After a return of capital they are added one by one in their
    # order, never below nothing: each row's own, and what an action brought there.
    total = "SUM(tr)+SUM(got)"
    if cover:
        total = (
            f"IF(SUM((tr<0)*1)=0,{total},LET(kk,FILTER({hold},{same}),"
            "REDUCE(0,SORT(tr+XLOOKUP(kk,o,got,0),kk,TRUE),"
            "LAMBDA(s,v,IF(s+v<0,0,s+v)))))"
        )
    step = (
        "LAMBDA(g,j,LET(x,INDEX(ox,j),e,INDEX(ex,j),r,INDEX(o,j),"
        # Chosen, not multiplied: another code's error stays its own.
        "got,IF((nw=x)*(ep=e)*(o<r),g,0),"
        f'old,IF(COUNTIFS({code},x,{epoch},e,{hold},"<"&r)=0,0,'
        f"LET(tr,FILTER({trades_add},{same}),"
        # The whole sum is scaled: what an earlier action brought shrinks with the rest.
        f"EXP(INDEX(lx,j))*({total}))),"
        "IF(SEQUENCE(ROWS(g))=j,old*(1-INDEX(kp,j))*EXP(-INDEX(lw,j)),g)))"
    )
    return (
        f"LET(co,ISNUMBER({gone}),IF(COUNT({gone})=0,0,LET("
        f"o,{sorted_of(hold)},ox,{sorted_of(code2)},nw,{sorted_of(code)},"
        f"kp,{sorted_of(keep2)},lw,{sorted_of(logsum)},ep,{sorted_of(epoch)},"
        f"lx,{before(keep_log, keep2_log)},ex,{before(sold, sold2)},"
        f"res,REDUCE(SEQUENCE(ROWS(o),1,0,0),SEQUENCE(ROWS(o)),{step}),"
        f"IF(co,XLOOKUP({hold},o,res,0),0))))"
    )


def _same_day() -> Column:
    """1 on a sale whose code was also bought that day, or a Sell currency (or an exchange
    between two foreign currencies, for the currency it gives, #49) whose currency was also
    bought that day, while none of that day's rows of the code or the currency has
    an Order number and some was held before the day: the buy was counted first, which the
    input sheet notes in grey (#47 piece 11a, decided 2026-12-05). Held none before, the buy
    certainly came first, so there is no note.

    A day is read from the keys, not the date: a day's rows have keys from INT(day)*10^9,
    the numbered ones below 10^8 past it (`order_key`)."""
    kind, code, cur, day = (c(x) for x in (Tx.KIND, Tx.CODE, Tx.CUR, Tx.DAY))
    hold, order, change, cash, short = (c(x) for x in (Tx.HOLD_ORDER, Tx.ORDER, Tx.QTY_CHANGE,
                                                       Tx.CASH, Tx.FX_SHORT))  # fmt: skip

    def on_day(key: str) -> str:
        return f'{key},">="&s,{key},"<"&s+1000000000'

    def numbered(key: str) -> str:
        return f'{key},">="&s,{key},"<"&s+100000000'

    stock = (f'(COUNTIFS({kind},"{k(Kind.BUY)}",{code},a,{on_day(hold)})>0)*'
             f"(COUNTIFS({code},a,{numbered(hold)})=0)*"
             f'(SUMIFS({change},{code},a,{hold},"<"&s)'
             f'+SUMIFS({c(Tx.CHANGE2)},{c(Tx.CODE2)},a,{hold},"<"&s)>0)')  # fmt: skip
    # Money received by an exchange between two foreign currencies before the day is held
    # too (#49).
    held = (f'SUMIFS({cash},{cur},q,{order},"<"&s)+SUMIFS({short},{cur},q,{order},"<"&s)'
            f'+SUMIFS({c(Tx.CASH2)},{c(Tx.CUR2)},q,{order},"<"&s)')  # fmt: skip
    fx = (f'(COUNTIFS({kind},"{k(Kind.FX_BUY)}",{cur},q,{on_day(order)})>0)*'
          f"(COUNTIFS({cur},q,{numbered(order)})=0)*(({held})>{DUST})")  # fmt: skip
    body = (f'MAP({kind},{code},{cur},{day},LAMBDA(t,a,q,d,IF(t="",0,LET(s,INT(d)*1000000000,'
            f'IF(t="{k(Kind.SELL)}",IF({stock}>0,1,0),'
            f'IF((t="{k(Kind.FX_SELL)}")+(t="{BETWEEN}")>0,IF({fx}>0,1,0),0))))))')  # fmt: skip
    return Tx.SAME_DAY, body, "0"


def _transfers() -> list[Column]:
    """What a transfer moves between two accounts (#75, decided 2026-12-07). No total or pool
    reads these: the per-account figures and the account list do, and a corporate action,
    which reads what its own account holds (so a spin-off's cost follows them)."""
    code, account, to, qty = (c(x) for x in (Tx.CODE, Tx.ACCOUNT, Tx.TO_ACCOUNT, Tx.QTY))
    # One with no other account moves nothing, as in the reference; nor does one with no
    # account to send from. Both names are text (TRIM), and `<>` ignores case. Nor does a
    # quantity (shares) or an amount (money) that is no number above zero.
    size = f'IF({code}<>"",{qty},{c(Tx.AMOUNT)})'
    moves = (f'({ty(Kind.TRANSFER)}*({account}<>"")*({to}<>"")*({to}<>{account})'
             f"*ISNUMBER({size})*({size}>0)>0)")  # fmt: skip
    # A code is held in both accounts at its average cost: the cost held over the shares,
    # and nothing when none is held.
    held = c(Tx.HELD)
    shares = f"IF({held}>0,{qty}*{c(Tx.COST_KRW)}/{held},0)"
    return [
        (Tx.MOVED_QTY, f'IF({moves}*({code}<>"")>0,{qty},0)', None),
        (Tx.MOVED_KRW, f'IF({moves},IF({code}<>"",{shares},{c(Tx.NET_KRW)}),0)', F_KRW),
        (Tx.MOVED_TO, f'IF({moves},{to},"")', None),
        _moved_short(),
    ]


def _moved_short() -> Column:
    """1 on a share transfer or a sale that leaves its account below zero shares of the code,
    counting the rows up to it in the holdings order (#75, decided 2026-12-07): the row still
    counts as written, and the check column warns of it. Against that account's shares, not
    all held."""
    kind, code, account, moved = (c(x) for x in (Tx.KIND, Tx.CODE, Tx.ACCOUNT, Tx.MOVED_QTY))
    change, hold, to = (c(x) for x in (Tx.QTY_CHANGE, Tx.HOLD_ORDER, Tx.MOVED_TO))
    upto = f'{code},a,{hold},"<="&h'
    taken = f'SUMIFS({c(Tx.CHANGE2)},{account},s,{c(Tx.CODE2)},a,{hold},"<="&h)'
    held = (f"SUMIFS({change},{account},s,{upto})+SUMIFS({moved},{to},s,{upto})"
            f"-SUMIFS({moved},{account},s,{upto})+{taken}")  # fmt: skip
    # MAP with an IF: only a row that sells or moves shares pays for the sums.
    body = (f"MAP({kind},{code},{account},{moved},{hold},LAMBDA(t,a,s,q,h,"
            f'IF((q>0)+(t="{k(Kind.SELL)}")*(a<>"")>0,IF(ROUND({held},8)<0,1,0),0)))')  # fmt: skip
    return Tx.MOVED_SHORT, body, "0"


def _corporate() -> Column:
    """Which corporate actions apply, and the old shares each gives up (#75, decided
    2026-12-07, as `reference._corporate`): those shares where one applies (0 for a
    spin-off), else "". Kept as they are, so giving up all that is held leaves exactly none.

    An action reads the shares its account holds of the old code, which an earlier action
    may have given or taken. So the actions are worked out one by one in the holdings order
    (REDUCE), each adding to the trades' and transfers' own shares what the ones before it
    gave and took. Nothing here reads a column that reads this one. With no action there is
    nothing to work out."""
    code, old, account, qty, amount, kind = (c(x) for x in (
        Tx.CODE, Tx.CODE2, Tx.ACCOUNT, Tx.QTY, Tx.AMOUNT, Tx.KIND))  # fmt: skip
    trade, moved, to, hold = (c(x) for x in (Tx.TRADE_QTY, Tx.MOVED_QTY, Tx.MOVED_TO,
                                             Tx.HOLD_ORDER))  # fmt: skip
    # One with no old code, or the new one itself, or nothing received, does nothing.
    acts = (f'({ty(*CORPORATE)}*({code}<>"")*({old}<>"")*({code}<>{old})'
            f"*ISNUMBER({qty})*({qty}>0)*ISNUMBER({amount})*({amount}>0)"
            # A date typed as text has no place in the order: its error stays its own.
            f"*ISNUMBER({c(Tx.HOLD_ORDER)})>0)")  # fmt: skip

    def sorted_of(x: str) -> str:
        return f"SORT(FILTER({x},co),FILTER({hold},co),TRUE)"

    before = f'{code},x,{hold},"<"&r'
    mine = (f'SUMIFS({trade},{account},a,{before})+SUMIFS({moved},{to},a,{before})'
            f"-SUMIFS({moved},{account},a,{before})")  # fmt: skip
    # The account's shares of the old code, then all accounts', as the actions before left
    # them: `gi` what each gave of its new code, `go` what it took of its old.
    step = (
        "LAMBDA(g,j,LET(x,INDEX(ox,j),a,INDEX(ac,j),v,INDEX(am,j),t,INDEX(kd,j),"
        "gi,IF(ISNUMBER(g),gt,0),go,IF(ISNUMBER(g),g,0),"
        "m,INDEX(ba,j)+SUM((nw=x)*(ac=a)*gi)-SUM((ox=x)*(ac=a)*go),"
        "h,INDEX(bt,j)+SUM((nw=x)*gi)-SUM((ox=x)*go),"
        # A ratio above 1 is a percentage; above a whole it is no action.
        "p,IF(v>1,v/100,v),"
        # Less than DUST held is none held, as in the reference.
        f'ok,(m>={DUST})*(h>={DUST})*IF(t="{k(Kind.MERGER)}",1,p<=1),'
        # A merger gives up what Amount says, at most what is held; a demerger that share.
        f'w,IF(t="{k(Kind.MERGER)}",IF(v<m,v,m),IF(t="{k(Kind.DEMERGER)}",p*m,0)),'
        # What would leave less than DUST of the code gives up all of it.
        f"y,IF(h-w<{DUST},h,w),"
        'IF(SEQUENCE(ROWS(g))=j,IF(ok>0,y,""),g)))'
    )
    body = (
        f'LET(co,{acts},IF(SUM(co*1)=0,"",LET('
        f"o,{sorted_of(hold)},ox,{sorted_of(old)},nw,{sorted_of(code)},"
        f"ac,{sorted_of(account)},gt,{sorted_of(qty)},am,{sorted_of(amount)},"
        f"kd,{sorted_of(kind)},"
        f"ba,MAP(ox,ac,o,LAMBDA(x,a,r,{mine})),"
        f"bt,MAP(ox,o,LAMBDA(x,r,SUMIFS({trade},{before}))),"
        f'res,REDUCE(IF(SEQUENCE(ROWS(o))>0,""),SEQUENCE(ROWS(o)),{step}),'
        f'IF(co,XLOOKUP({hold},o,res,""),""))))'
    )
    return Tx.CORP_GONE, body, None


def _summaries() -> list[Column]:
    """Columns the views group by: income, money in and out, month, year, tax."""
    kind, day, net_krw = c(Tx.KIND), c(Tx.DAY), c(Tx.NET_KRW)
    income = ty(Kind.DIVIDEND, Kind.INTEREST)
    track = layout.TRACK_CASH.ref()
    dep, wd, buy = k(Kind.DEPOSIT), k(Kind.WITHDRAWAL), k(Kind.BUY)
    fee = k(Kind.FEE)

    # Money from outside, negative when it goes in. Without cash tracking, buys and
    # sales stand in for deposits and withdrawals. In the base, then in the row's currency.
    def flow(net: str) -> str:
        return (f'IF({kind}="",0,IF({track}="{layout.TRACKED}",IF({kind}="{dep}",-{net},'
                f'IF({kind}="{wd}",{net},0)),IF({any_of(kind, buy, fee)},-{net},'
                f"IF({ty(Kind.SELL, Kind.DIVIDEND, Kind.INTEREST, Kind.RETURN_OF_CAPITAL)},"
                f"{net},0))))")  # fmt: skip

    return [
        (Tx.INCOME_KRW, f"IF({income},{net_krw},)", F_KRW),
        (Tx.FLOW, flow(net_krw), F_KRW),
        (Tx.FLOW_OWN, flow(c(Tx.NET)), F_LOCAL),
        (Tx.MONTH, f'IF({day}="",,TEXT({day},"yyyy-mm"))', None),
        (Tx.TAX, f"IF({income},({c(Tx.GROSS)}-{c(Tx.NET)})*{c(Tx.RATE)},)", F_KRW),
        (Tx.MONTH_NUM, f'IF({day}="",,MONTH({day}))', "0"),
        (Tx.FLOW_DAY, f'IF({day}="",TODAY(),{day})', "yyyy-mm-dd"),
        (Tx.YEAR, f'IF({day}="",,YEAR({day}))', "0"),
    ]


def build(ctx: Build) -> None:
    ws = ctx[Sheet.TRADES]
    paint(ws, 8, 100)
    title(ws, TRADES_CALC["title"], TRADES_CALC["sub"])
    for col, body, fmt in [*_pulled(), *_settled(), *_foreign_cash(), *_received(),
                           *_positions(), *_transfers(), _corporate(), *_summaries(),
                           _same_day()]:  # fmt: skip
        put_arr(ws, f"{col}{FIRST}", body, fmt)
    heads(ws, TRADES_CALC_HEADS)
