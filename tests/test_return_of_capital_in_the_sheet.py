"""The workbook's Return of capital type (#75, piece C2): offered, worded, and calculated as
money in that lowers the code's cost, never below zero. Google Sheets is not run: the tests
read the built workbook's words and formulas, and a Python model of the new columns' formulas
(the running sum, its fill-up and the ratio kept) is held to the reference."""

from __future__ import annotations

import math
import random
from datetime import date, timedelta

import pytest

from owlfolio.reference import calculate
from owlfolio.sheet import labels, labels_en
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet, language
from owlfolio.sheet.layout import In, Tx
from owlfolio.sheet.sheets import inputs, trades
from owlfolio.trades import SHEET_KINDS, Kind, Trade

ROC = Kind.RETURN_OF_CAPITAL


def _column(col: str) -> str:
    ctx = new_build()
    trades.build(ctx)
    return str(ctx[Sheet.TRADES][f"{col}{trades.FIRST}"].value)


def test_return_of_capital_comes_last_in_the_drop_down() -> None:
    assert SHEET_KINDS[-1] is ROC


@pytest.mark.parametrize(("lang", "name"), [("ko", "자본 반환"), ("en", "Return of capital")])
def test_it_has_a_name_and_a_help_line_in_each_language(lang: str, name: str) -> None:
    with language(lang):
        assert labels.kind_name(ROC) == name
        fields = labels.FIELD_NAMES if lang == "ko" else labels_en.FIELD_NAMES
        assert [f for f, _ in labels.field_help(ROC)] == [
            fields["code"], fields["amount"]]  # fmt: skip


def test_it_needs_a_code_and_an_amount_and_leaves_the_rest_unused() -> None:
    assert ROC in inputs.ROLES[In.CODE][0]
    assert ROC in inputs.ROLES[In.AMOUNT][0]
    assert ROC in inputs.unused(In.QTY)
    assert ROC in inputs.unused(In.FEE)


def test_money_back_is_money_in_the_cash_column() -> None:
    money_in = _column(Tx.CASH).split(f",{trades.c(Tx.NET)},IF(")[0]
    assert f'"{ROC.value}"' in money_in


def test_the_cost_in_the_base_reads_its_own_running_product() -> None:
    """Neither base column reads the local ratio's own columns back: no cycle."""
    assert trades.c(Tx.LOGSUM_K) in _column(Tx.COST_KRW)
    assert trades.c(Tx.LOGSUM) not in _column(Tx.COST_KRW)
    assert trades.c(Tx.COST) not in _column(Tx.COST)  # the cost is not read by itself
    assert trades.c(Tx.COST_KRW) not in _column(Tx.KEEP_K)


# ---- A model of the new columns, held to the reference

Row = tuple[str, float, float]  # "buy" | "sell" | "roc", quantity, amount


def _sheet_model(rows: list[Row], rate: float) -> tuple[float, float, float]:
    """The cost, the cost in the base and the realised gain in the base after `rows` of one
    code, by the formulas of the columns: the keep ratios, the running sums per epoch, the
    fill-up (COVER) and the ratio kept for the base."""
    n = len(rows)
    held, keep = 0.0, []
    for kind, qty, _ in rows:
        sold_out = held <= 0 or qty >= held
        keep.append((0.0 if sold_out else 1 - qty / held) if kind == "sell" else 1.0)
        held += qty if kind == "buy" else -qty if kind == "sell" else 0
    log = [math.log(k) if k > 0 else 0.0 for k in keep]
    logsum = [sum(log[: i + 1]) for i in range(n)]
    sold = [1 if r[0] == "sell" and keep[i] <= 0 else 0 for i, r in enumerate(rows)]
    epoch = [sum(sold[: i + 1]) for i in range(n)]
    net = [r[2] for r in rows]
    roc = [r[0] == "roc" and net[i] > 0 for i, r in enumerate(rows)]
    weighted = [net[i] * math.exp(-logsum[i]) if r[0] == "buy"
                else -net[i] * math.exp(-logsum[i]) if roc[i] else 0.0
                for i, r in enumerate(rows)]  # fmt: skip
    raw = [sum(weighted[j] for j in range(i + 1) if epoch[j] == epoch[i]) for i in range(n)]

    def cover(i: int, upto: int, want: int) -> float:
        seen = [raw[j] for j in range(upto) if epoch[j] == want]
        return -min([0.0, *seen])

    cost = [math.exp(logsum[i]) * (raw[i] + cover(i, i + 1, epoch[i])) for i in range(n)]
    before = []
    for i in range(n):
        want = epoch[i] - sold[i]
        s = sum(weighted[j] for j in range(i) if epoch[j] == want)
        before.append(math.exp(logsum[i] - log[i]) * (s + cover(i, i, want)))
    keep_k = [(cost[i] / before[i] if before[i] > 0 else 1.0) if roc[i] else keep[i]
              for i in range(n)]  # fmt: skip
    log_k = [math.log(k) if k > 0 else 0.0 for k in keep_k]
    sold_k = [1 if k <= 0 else 0 for k in keep_k]
    logsum_k = [sum(log_k[: i + 1]) for i in range(n)]
    epoch_k = [sum(sold_k[: i + 1]) for i in range(n)]
    weighted_k = [net[i] * rate * math.exp(-logsum_k[i]) if r[0] == "buy" else 0.0
                  for i, r in enumerate(rows)]  # fmt: skip
    cost_krw = [
        math.exp(logsum_k[i]) * sum(weighted_k[j] for j in range(i + 1) if epoch_k[j] == epoch_k[i])
        for i in range(n)
    ]
    gain = 0.0
    for i, (kind, _, amount) in enumerate(rows):
        if kind == "sell":
            before_krw = math.exp(logsum_k[i] - log_k[i]) * sum(
                weighted_k[j] for j in range(i) if epoch_k[j] == epoch_k[i] - sold_k[i]
            )
            gain += amount * rate - (before_krw - cost_krw[i])
        elif roc[i]:
            gain += amount * rate * (1 - (before[i] - cost[i]) / amount)
    return cost[-1], cost_krw[-1], gain


def _reference(rows: list[Row], rate: float) -> tuple[float, float, float]:
    """The reference, with dollars bought first at `rate` so that every row is worth that."""
    day, kinds = date(2026, 1, 1), {"buy": Kind.BUY, "sell": Kind.SELL, "roc": ROC}
    listed = [Trade(day, "A", Kind.FX_BUY, "USD", None, 1e6, 1e6 * rate)]
    for i, (kind, qty, amount) in enumerate(rows):
        listed.append(Trade(day + timedelta(days=i + 1), "A", kinds[kind], "XYZ", "USD",
                            qty if kind != "roc" else None, amount))  # fmt: skip
    out = calculate(listed)
    held = out.positions["XYZ"]
    return held.cost, held.cost_krw, out.totals.realized


def _sequence(seed: int) -> list[Row]:
    rng, held = random.Random(seed), 0  # noqa: S311 (a test's own numbers)
    rows: list[Row] = []
    for _ in range(rng.randint(2, 9)):
        pick = rng.choice(["buy", "buy", "roc", "roc", "sell"])
        if pick == "sell" and held > 0:
            qty = rng.randint(1, held)
            rows.append(("sell", qty, qty * rng.randint(5, 30)))
            held -= qty
        elif pick == "roc":
            rows.append(("roc", 0, rng.choice([1, 10, 50, 120, 400, 900])))
        else:
            qty = rng.randint(1, 10)
            rows.append(("buy", qty, qty * rng.randint(5, 30)))
            held += qty
    return rows


@pytest.mark.parametrize("seed", range(60))
def test_the_columns_and_the_reference_agree(seed: int) -> None:
    rows = _sequence(seed)
    if rows[0][0] == "sell" or not any(r[0] == "buy" for r in rows):
        pytest.skip("a sequence needs a buy first")
    rate = 1300.0
    got, want = _sheet_model(rows, rate), _reference(rows, rate)
    assert got == pytest.approx(want, abs=1e-6, rel=1e-9), rows


def test_a_return_beyond_the_cost_leaves_zero_and_a_gain() -> None:
    rows: list[Row] = [("buy", 10, 100), ("roc", 0, 150)]
    cost, cost_krw, gain = _sheet_model(rows, 1.0)
    assert (cost, cost_krw, gain) == pytest.approx((0, 0, 50))
    assert _reference(rows, 1.0) == pytest.approx((0, 0, 50))


def test_a_return_before_any_buy_is_all_gain_and_changes_no_later_cost() -> None:
    rows: list[Row] = [("roc", 0, 40), ("buy", 5, 100)]
    assert _sheet_model(rows, 1.0) == pytest.approx((100, 100, 40))
    assert _reference(rows, 1.0) == pytest.approx((100, 100, 40))
