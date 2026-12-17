"""A small calculator for the functions some sheet formulas use (#496, #497).

It reads the formula text of a built workbook and works it out on given values, so that the
sheet and the Python model can be compared on the same input. It is not Google Sheets: that
Google accepts the text, and computes it so, is looked at there. A block is one column (a
list); a date is its ordinal number, so that days subtract; "" is an empty cell.
"""

from __future__ import annotations

import operator
import re
from collections.abc import Callable
from datetime import date
from statistics import stdev
from typing import Any

TOKEN = re.compile(
    r"\s*((?:'[^']*'!)?\$[A-Z]+\$\d+(?::\$[A-Z]+\$\d+)?"  # a cell or a block
    r"|[A-Z]+\d+:[A-Z]+\d+|\$[A-Z]+\d+"
    r'|"[^"]*"|\d+(?:\.\d+)?|[A-Za-z_]+|<>|<=|[-+*/^=<>(),&])'
)
#: Binary operators by how tightly they bind.
LEVELS = [("=", "<>", "<", ">", "<="), ("&",), ("+", "-"), ("*", "/"), ("^",)]
OPERATORS: dict[str, Callable[[Any, Any], Any]] = {
    "<=": operator.le,
    "&": lambda a, b: _text(a) + _text(b),
    "=": operator.eq, "<>": operator.ne, "<": operator.lt, ">": operator.gt,
    "+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv,
    "^": operator.pow,
}  # fmt: skip
Node = Any
Env = dict[str, Any]


def parse(formula: str) -> Node:
    tokens: list[str] = []
    at, text = 0, formula.removeprefix("=")
    while at < len(text):
        found = TOKEN.match(text, at)
        assert found, f"unknown text: {text[at : at + 30]!r}"
        tokens.append(found.group(1))
        at = found.end()
    tree = _binary(tokens, 0)
    assert not tokens, f"left over: {tokens[:5]}"
    return tree


def _binary(tokens: list[str], level: int) -> Node:
    if level == len(LEVELS):
        return _unary(tokens)
    left = _binary(tokens, level + 1)
    while tokens and tokens[0] in LEVELS[level]:
        sign = tokens.pop(0)
        left = ("op", sign, left, _binary(tokens, level + 1))
    return left


def _unary(tokens: list[str]) -> Node:
    word = tokens.pop(0)
    if word == "-":
        return ("op", "-", ("value", 0), _unary(tokens))
    if word == "(":
        inside = _binary(tokens, 0)
        assert tokens.pop(0) == ")"
        return inside
    if word.startswith('"'):
        return ("value", word[1:-1])
    if word[0].isdigit():
        return ("value", float(word))
    if word == "TRUE":
        return ("value", True)
    if tokens and tokens[0] == "(" and "$" not in word:
        tokens.pop(0)
        args = []
        while tokens[0] != ")":
            args.append(_binary(tokens, 0))
            if tokens[0] == ",":
                tokens.pop(0)
        tokens.pop(0)
        return ("call", word, args)
    return ("name", word)


def _each(function: Callable[..., Any], *values: Any) -> Any:
    """`function` over blocks cell by cell; a single value goes with every cell."""
    sizes = {len(v) for v in values if isinstance(v, list)}
    if not sizes:
        return function(*values)
    [size] = sizes
    return [function(*(v[n] if isinstance(v, list) else v for v in values)) for n in range(size)]


def _cell(sign: Callable[[Any, Any], Any], a: Any, b: Any) -> Any:
    """Text in arithmetic is an error in its cell alone: `IF` may still not choose it."""
    try:
        return sign(a, b)
    except TypeError:
        return "#VALUE!"


def _text(value: Any) -> str:
    """A number as `&` writes it: a whole one without its ".0"."""
    return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)


def _date(year: float, month: float, day: float) -> int:
    """`DATE`, a month past December counting into the next year."""
    later, index = divmod(int(month) - 1, 12)
    return date(int(year) + later, index + 1, int(day)).toordinal()


def _flat(values: tuple[Any, ...]) -> list[Any]:
    return [x for v in values for x in (v if isinstance(v, list) else [v])]


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def evaluate(node: Node, env: Env) -> Any:
    kind = node[0]
    if kind == "value":
        return node[1]
    if kind == "name":
        return env[node[1]]
    if kind == "op":
        sign = OPERATORS[node[1]]
        return _each(lambda a, b: _cell(sign, a, b), evaluate(node[2], env), evaluate(node[3], env))
    name, args = node[1], node[2]
    if name == "TODAY":
        return env["TODAY"]
    # The functions that do not work out every argument first.
    if name == "IF":
        test = evaluate(args[0], env)
        if isinstance(test, list):
            return _each(lambda c, a, b: a if c else b, test, *(evaluate(x, env) for x in args[1:]))
        return evaluate(args[1] if test else args[2], env)
    if name == "IFERROR":
        try:
            return evaluate(args[0], env)
        except (ArithmeticError, ValueError):
            return evaluate(args[1], env)
    if name == "LET":
        inner = dict(env)
        for n in range(0, len(args) - 1, 2):
            inner[args[n][1]] = evaluate(args[n + 1], inner)
        return evaluate(args[-1], inner)
    if name == "LAMBDA":
        params, body = [a[1] for a in args[:-1]], args[-1]
        return lambda *given: evaluate(body, env | dict(zip(params, given, strict=True)))
    return FUNCTIONS[name](*(evaluate(a, env) for a in args))


def _filter(block: list[Any], keep: list[Any]) -> list[Any]:
    kept = [x for x, k in zip(block, keep, strict=True) if k]
    if not kept:
        raise ValueError("#N/A")  # as FILTER says when nothing matches
    return kept


def _scan(start: Any, block: list[Any], step: Callable[..., Any]) -> list[Any]:
    out: list[Any] = []
    for x in block:
        start = step(start, x)
        out.append(start)
    return out


def _countifs(*pairs: Any) -> int:
    """`COUNTIFS` over blocks of numbers with criteria like ">=46023" and "<46030": text
    cells never match, as in Google Sheets."""
    tests = {">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt}
    blocks, criteria = pairs[0::2], pairs[1::2]
    count = 0
    for cells in zip(*blocks, strict=True):
        ok = True
        for cell, criterion in zip(cells, criteria, strict=True):
            sign = next(s for s in (">=", "<=", ">", "<") if str(criterion).startswith(s))
            ok = ok and _number(cell) and tests[sign](cell, float(str(criterion)[len(sign) :]))
        count += ok
    return count


def _format_month(day: Any, shape: str) -> str:
    """`TEXT` for the one shape the labels use."""
    assert shape == "yyyy-mm"
    shown = date.fromordinal(int(day))
    return f"{shown.year:04d}-{shown.month:02d}"


FUNCTIONS: dict[str, Callable[..., Any]] = {
    "COUNTIFS": _countifs,
    "TEXT": _format_month,
    "ARRAYFORMULA": lambda x: x,
    "N": lambda x: x if _number(x) else 0,
    "ISNUMBER": lambda x: _each(_number, x),
    "FILTER": _filter,
    "ROWS": len,
    "MAX": lambda *v: max(_flat(v)),
    "MIN": lambda *v: min(x for x in _flat(v) if _number(x)),  # text cells are left out
    "AND": lambda *v: all(_flat(v)),
    "INDEX": lambda block, n: block[int(n) - 1],
    "ARRAY_CONSTRAIN": lambda block, rows, cols: block[: int(rows)],
    "VSTACK": lambda *v: _flat(v),
    "SCAN": _scan,
    "MAP": lambda block, step: [step(x) for x in block],
    "SEQUENCE": lambda n: [float(i) for i in range(1, int(n) + 1)],
    "STDEV": stdev,
    "SQRT": lambda x: x**0.5,
    "YEAR": lambda d: _each(lambda x: date.fromordinal(int(x)).year, d),
    "MONTH": lambda d: _each(lambda x: date.fromordinal(int(x)).month, d),
    "SUMPRODUCT": lambda block: sum(block),
    "OR": lambda *v: any(_flat(v)),
    "DATE": _date,
    "SUMIFS": lambda add, where, what: sum(
        a for a, w in zip(add, where, strict=True) if w == what and _number(a)
    ),
}
