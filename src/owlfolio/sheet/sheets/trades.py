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

from ...reference import CASH_ORDER, DUST, HOLDINGS_ORDER
from ...trades import Kind
from .. import layout
from ..context import Build
from ..labels import TRADES_CALC, TRADES_CALC_HEADS, Sheet
from ..layout import Cur, Hold, In, Tx
from ..refs import any_of, down, normal_code, run, run_in
from ..style import F_FX, F_KRW, F_LOCAL, heads, paint, put_arr, title

FIRST = layout.TRADE_FIRST_ROW
Column = tuple[str, str, str | None]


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


def _today() -> str:
    """The row's currency's rate into the base today, 1 when the currency sheet has none."""
    rates = layout.column(Sheet.CURRENCIES, Cur.CODE, layout.CURRENCY_FIRST_ROW, Cur.RATE)
    return f"IFERROR(VLOOKUP({c(Tx.CUR)},{rates},{layout.nth(Cur.CODE, Cur.RATE)},FALSE),1)"


def _run(what: str, key: str, op: str = "<=", order: str = Tx.ORDER) -> str:
    """A running sum per currency in the cash order, or per code with `order` Tx.HOLD_ORDER."""
    return run(what, key, c(order), op)


def _run_in(what: str, key: str, epoch: str, op: str = "<=", back: str | None = None) -> str:
    """A running sum per code in the holdings order, within its epoch."""
    return run_in(what, key, epoch, c(Tx.HOLD_ORDER), op, back)


def _fx_run_in(what: str, key: str, epoch: str, op: str = "<=", back: str | None = None) -> str:
    """A running sum per currency in the cash order, within its epoch."""
    return run_in(what, key, epoch, c(Tx.ORDER), op, back)


def _pulled() -> list[Column]:
    """The input columns, for rows with both a type and a date."""
    active = f'(({src(In.KIND)}<>"")*({src(In.DAY)}<>"")>0)'
    # The type becomes its code, whatever language it was typed in; "" if none has it.
    # It is "" too while the row's currency is unknown, so every total leaves the row out
    # (#38): a code no currency is known for. An exchange (#47) holds the currency bought
    # or sold in its code, three letters other than the base, and its money's currency
    # in Currency: the base, or blank for it. One between two foreign currencies is
    # #49's, and is left out until then.
    curs = layout.column(Sheet.HOLDINGS, Hold.CODE, layout.HOLDING_FIRST_ROW, Hold.CUR)
    known = f'IFERROR(VLOOKUP(cd,{curs},{layout.nth(Hold.CODE, Hold.CUR)},FALSE),"")'
    fx = any_of("kc", k(Kind.FX_BUY), k(Kind.FX_SELL))
    let = f"LET(kc,{layout.kind_code(src(In.KIND))},cd,{normal_code(src(In.CODE))},"
    money, paid = src(In.CUR), f"TRIM({src(In.CUR)})"
    # Left out too while its foreign amount is not above zero: the money alone would move.
    fx_off = (f'(1-REGEXMATCH(cd&"","^[A-Z]{{3}}$"))+(cd={base()})'
              f'+({paid}<>"")*({paid}<>{base()})+({src(In.QTY)}<=0)')  # fmt: skip
    kind = f'{let}IF(((1-{fx})*(cd<>"")*({known}="")+{fx}*({fx_off}))>0,"",kc))'
    # No code for an exchange, whose code is a currency, nor for a type no word has
    # (#107): its row is left out, so nothing is looked up for its code. The rule is on
    # the typed type: a row left out for its unknown currency keeps the code it is
    # looked up by.
    pulls = [(Tx.DAY, src(In.DAY)), (Tx.ACCOUNT, src(In.ACCOUNT)), (Tx.KIND, kind),
             (Tx.CODE, f'{let}IF(({fx})+(kc="")>0,"",cd))'),
             (Tx.CUR_IN, f"{let}IF({fx},cd,{money}))"),
             (Tx.QTY, src(In.QTY)), (Tx.AMOUNT, src(In.AMOUNT)), (Tx.FEE, src(In.FEE)),
             (Tx.TO_ACCOUNT, src(In.TO_ACCOUNT)), (Tx.MEMO, src(In.MEMO))]  # fmt: skip
    out: list[Column] = [
        (col, f"IF({active},{value},)", "yyyy-mm-dd" if col == Tx.DAY else None)
        for col, value in pulls
    ]
    return [*out, (Tx.ORDER, order_key(CASH_ORDER), "0"),
            (Tx.HOLD_ORDER, order_key(HOLDINGS_ORDER), "0")]  # fmt: skip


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
    place = "+".join(f'{i}*(kc="{k(x)}")' for i, x in enumerate(ranks) if i)
    rest = f"{len(ranks)}*(1-{any_of('kc', *(k(x) for x in ranks))})"
    return (f'IF({day}="",,LET(kc,{layout.kind_code(src(In.KIND))},b,{src(In.ORDER)},'
            f"INT({day})*1000000000+({number}*10+{place}+{rest})*100000+ROW({day})))")  # fmt: skip


def _settled() -> list[Column]:
    """Per-row amounts: name, currency, gross, net, cash moved."""
    kind, code, cur_in, qty, amount, fee = (c(x) for x in (Tx.KIND, Tx.CODE, Tx.CUR_IN, Tx.QTY,
                                                           Tx.AMOUNT, Tx.FEE))  # fmt: skip
    gross, net = c(Tx.GROSS), c(Tx.NET)
    unknown = TRADES_CALC["unknown_code"]
    names = layout.column(Sheet.HOLDINGS, Hold.CODE, layout.HOLDING_FIRST_ROW, Hold.NAME)
    curs = layout.column(Sheet.HOLDINGS, Hold.CODE, layout.HOLDING_FIRST_ROW, Hold.CUR)
    is_fx = ty(Kind.FX_BUY, Kind.FX_SELL)
    name_at, cur_at = layout.nth(Hold.CODE, Hold.NAME), layout.nth(Hold.CODE, Hold.CUR)
    return [
        (Tx.NAME, f'IF({code}="",,IFERROR(VLOOKUP({code},{names},{name_at},FALSE),'
                  f'"{unknown}"))', None),
        (Tx.CUR, f'IF({kind}="",,IF({code}<>"",IFERROR(VLOOKUP({code},{curs},{cur_at},FALSE),""),'
                 f'IF({cur_in}<>"",{cur_in},{base()})))', None),
        # A buy's or a sale's amount is its total before fees (#47), like every other row's.
        (Tx.GROSS, f'IF({kind}="",,IF({kind}="{k(Kind.SPLIT)}",0,IF({is_fx},{qty},{amount})))',
         F_LOCAL),
        (Tx.NET, f'IF({kind}="",,IF({kind}="{k(Kind.BUY)}",{gross}+{fee},'
                 f"IF({ty(Kind.SELL, Kind.DIVIDEND, Kind.INTEREST)},{gross}-{fee},{gross})))",
         F_LOCAL),
        (Tx.CASH, f'IF({kind}="",,IF({ty(Kind.DEPOSIT, Kind.SELL, Kind.DIVIDEND, Kind.INTEREST,
                                         Kind.FX_BUY)},{net},'
                  f"IF({ty(Kind.WITHDRAWAL, Kind.BUY, Kind.FX_SELL)},-{net},0)))", F_LOCAL),
        # An exchange's amount is the money paid or received, in the base (#47), and a
        # buy's shortfall is bought with the base at today's rate.
        (Tx.KRW_FX, f'IF({kind}="",,IF({kind}="{k(Kind.FX_BUY)}",-({amount}+{fee}),'
                    f'IF({kind}="{k(Kind.FX_SELL)}",{amount}-{fee},'
                    f"-{c(Tx.FX_SHORT)}*{_today()})))", F_KRW),
    ]  # fmt: skip


def _foreign_cash() -> list[Column]:
    """Each foreign currency as one balance carrying a won cost."""
    kind, cur, cash, net = (c(x) for x in (Tx.KIND, Tx.CUR, Tx.CASH, Tx.NET))
    before, after, add, log, gone = (c(x) for x in (Tx.FX_BEFORE, Tx.FX_AFTER, Tx.FX_ADD,
                                                    Tx.FX_LOG, Tx.FX_GONE))  # fmt: skip
    logsum, epoch, weighted = c(Tx.FX_LOGSUM), c(Tx.FX_EPOCH), c(Tx.FX_WEIGHTED)
    cost, cost_before, krw_fx, net_krw = (c(x) for x in (Tx.FX_COST, Tx.FX_COST_BEFORE,
                                                          Tx.KRW_FX, Tx.NET_KRW))  # fmt: skip
    today = _today()
    foreign = f'(({kind}<>"")*({cur}<>"")*({cur}<>{base()})>0)'
    fx_buy, fx_sell = k(Kind.FX_BUY), k(Kind.FX_SELL)
    # A buy spending more than is held converts the rest from the base at today's rate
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
    # Money coming in whose base value is known by itself: a currency bought, or money
    # arriving with none of its currency held, at today's rate. Other money coming in is
    # valued at the average cost held, and money going out leaves at it (#47).
    explicit = f'({foreign}*(({kind}="{fx_buy}")+({cash}>0)*({before}<=0))>0)'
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
               f"IF({before}<=0,{cash}*{today},0))")  # fmt: skip
    return [
        (Tx.FX_RAW, f"IF({foreign},{_run(cash, cur)},)", F_LOCAL),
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
        (Tx.FX_ADD, f'IF({explicit},IF({kind}="{fx_buy}",-{krw_fx},{net}*{today}),'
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
        (Tx.FX_COST, f"IF({foreign},EXP({logsum})*{sign}*{_fx_run_in(weighted, cur, epoch)},)",
         F_KRW),
        (Tx.FX_COST_BEFORE, f"IF({foreign},EXP({logsum}-{log})*{sign}*(1-2*{flip})*"
                            f'{_fx_run_in(weighted, cur, epoch, "<", gone)},0)', F_KRW),
        # The base rate: the exchange's own, the average held, today's; a buy with a
        # shortfall pays the cost held plus the shortfall at today's rate.
        (Tx.RATE, f'IF({kind}="",,IF({ty(Kind.FX_BUY, Kind.FX_SELL)},'
                  f"IFERROR({c(Tx.AMOUNT)}/{c(Tx.QTY)},0),IF({cur}={base()},1,"
                  f"IF({short}>0,({cost_before}+{short}*{today})/{net},"
                  f"IF({before}>0,{cost_before}/{before},{today})))))", F_FX),
        # 1 where that rate is today's and money moves: the input sheet notes it in grey.
        (Tx.AT_TODAY, f'IF({kind}="",,IF({foreign}*(1-{ty(Kind.FX_BUY, Kind.FX_SELL)})*'
                      f"({before}<=0)*({net}<>0)>0,1,0))", "0"),
        (Tx.NET_KRW, f'IF({kind}="",,{net}*{c(Tx.RATE)})', F_KRW),
        # Money spent leaves at the average held, its cost with it, and any part beyond
        # the pool at a cost equal to its value, so neither books an FX gain (#47). Money
        # sold for the base books what it got for the part held less that part's cost.
        # A shortfall bought at today's rate is no part of what the currency held was worth.
        # Zero within `DUST` of zero: money spent at its cost left 2.3e-10 of the floating
        # point's own (Google Sheets, #129's case 4), not ROUNDed for the reason above.
        (Tx.FX_GAIN, f"IF({foreign}*({cash}<0)>0,IF({before}<=0,0,"
                     f'LET(g,IF({kind}="{fx_sell}",{krw_fx},{net_krw}-{short}*{today})'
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
    return [
        (Tx.QTY_CHANGE, f'IF({code}="",0,IF({ty(Kind.BUY, Kind.SPLIT)},{qty},'
                        f'IF({kind}="{sell}",-{qty},0)))', None),
        (Tx.HELD, f'IF({code}="",,{_run(change, code, order=hold)})', None),
        (Tx.HELD_BEFORE, f'IF({code}="",0,{held}-{change})', None),
        (Tx.KEEP, f'IF({kind}="{sell}",IF({held_before}<=0,0,IF({qty}>={held_before},0,'
                  f"1-{qty}/{held_before})),1)", None),
        (Tx.KEEP_LOG, f'IF(({kind}="{sell}")*({keep}>0)>0,LN({keep}),0)', None),
        (Tx.SOLD_ALL, f'IF(({kind}="{sell}")*({keep}<=0)>0,1,0)', "0"),
        (Tx.LOGSUM, f'IF({code}="",0,{_run(keep_log, code, order=hold)})', None),
        (Tx.EPOCH, f'IF({code}="",0,{_run(sold_all, code, order=hold)})', "0"),
        (Tx.WEIGHTED, f'IF({kind}="{buy}",{net}*EXP(-{logsum}),0)', None),
        (Tx.WEIGHTED_KRW, f'IF({kind}="{buy}",{net_krw}*EXP(-{logsum}),0)', None),
        (Tx.COST, f'IF({code}="",,ROUND(EXP({logsum})*{_run_in(weighted, code, epoch)},6))',
         F_LOCAL),
        (Tx.COST_KRW, f'IF({code}="",,ROUND(EXP({logsum})*'
                      f"{_run_in(weighted_krw, code, epoch)},4))", F_KRW),
        (Tx.COST_BEFORE, f'IF({code}="",0,EXP({logsum}-{keep_log})*'
                         f'{_run_in(weighted, code, epoch, "<", sold_all)})', None),
        (Tx.COST_KRW_BEFORE, f'IF({code}="",0,EXP({logsum}-{keep_log})*'
                             f'{_run_in(weighted_krw, code, epoch, "<", sold_all)})', None),
        (Tx.REALIZED, f'IF({kind}="{sell}",{net}-({before}-{cost}),)', F_LOCAL),
        (Tx.REALIZED_KRW, f'IF({kind}="{sell}",{net_krw}-({before_krw}-{cost_krw}),)', F_KRW),
        (Tx.COST_CHANGE, f'IF({code}="",0,{cost}-{before})', None),
        (Tx.COST_KRW_CHANGE, f'IF({code}="",0,{cost_krw}-{before_krw})', None),
    ]  # fmt: skip


def _same_day() -> Column:
    """1 on a sale whose code was also bought that day, or a Sell currency whose currency
    was also bought that day, while none of that day's rows of the code or the currency has
    an Order number and some was held before the day: the buy was counted first, which the
    input sheet notes in grey (#47 piece 11a, owner 2026-12-05). Held none before, the buy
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
             f'(SUMIFS({change},{code},a,{hold},"<"&s)>0)')  # fmt: skip
    held = f'SUMIFS({cash},{cur},q,{order},"<"&s)+SUMIFS({short},{cur},q,{order},"<"&s)'
    fx = (f'(COUNTIFS({kind},"{k(Kind.FX_BUY)}",{cur},q,{on_day(order)})>0)*'
          f"(COUNTIFS({cur},q,{numbered(order)})=0)*(({held})>{DUST})")  # fmt: skip
    body = (f'MAP({kind},{code},{cur},{day},LAMBDA(t,a,q,d,IF(t="",0,LET(s,INT(d)*1000000000,'
            f'IF(t="{k(Kind.SELL)}",IF({stock}>0,1,0),'
            f'IF(t="{k(Kind.FX_SELL)}",IF({fx}>0,1,0),0))))))')  # fmt: skip
    return Tx.SAME_DAY, body, "0"


def _summaries() -> list[Column]:
    """Columns the views group by: income, money in and out, month, year, tax."""
    kind, day, net_krw = c(Tx.KIND), c(Tx.DAY), c(Tx.NET_KRW)
    income = ty(Kind.DIVIDEND, Kind.INTEREST)
    track = layout.TRACK_CASH.ref()
    dep, wd, buy = k(Kind.DEPOSIT), k(Kind.WITHDRAWAL), k(Kind.BUY)
    # Money from outside, negative when it goes in. Without cash tracking, buys and
    # sales stand in for deposits and withdrawals.
    flow = (f'IF({kind}="",0,IF({track}="{layout.TRACKED}",IF({kind}="{dep}",-{net_krw},'
            f'IF({kind}="{wd}",{net_krw},0)),IF({kind}="{buy}",-{net_krw},'
            f"IF({ty(Kind.SELL, Kind.DIVIDEND, Kind.INTEREST)},{net_krw},0))))")  # fmt: skip
    return [
        (Tx.INCOME_KRW, f"IF({income},{net_krw},)", F_KRW),
        (Tx.FLOW, flow, F_KRW),
        (Tx.MONTH, f'IF({day}="",,TEXT({day},"yyyy-mm"))', None),
        (Tx.TAX, f"IF({income},({c(Tx.GROSS)}-{c(Tx.NET)})*{c(Tx.RATE)},)", F_KRW),
        (Tx.MONTH_NUM, f'IF({day}="",,MONTH({day}))', "0"),
        (Tx.FLOW_DAY, f'IF({day}="",TODAY(),{day})', "yyyy-mm-dd"),
        (Tx.YEAR, f'IF({day}="",,YEAR({day}))', "0"),
    ]


def build(ctx: Build) -> None:
    ws = ctx[Sheet.TRADES]
    paint(ws, 8, 70)
    title(ws, TRADES_CALC["title"], TRADES_CALC["sub"])
    for col, body, fmt in [*_pulled(), *_settled(), *_foreign_cash(), *_positions(),
                           *_summaries(), _same_day()]:  # fmt: skip
        put_arr(ws, f"{col}{FIRST}", body, fmt)
    heads(ws, TRADES_CALC_HEADS)
