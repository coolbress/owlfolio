"""The command's entry point: `python -m <package>`.

`main()` reads the command line with argparse: `--help`, `--version` and the
`build` command,
`owlfolio build --lang {ko,en} --base {KRW,USD,JPY,EUR} --out PATH
[--sample [--shuffle SEED] | --edge-sample]`,
which writes the template in that language and base currency (blank, or with
example trades and the check sheet) to PATH; neither `--lang` (#36) nor
`--base` (#38) has a default; `--sample` has an example in the won and in the
dollar (#47), `--edge-sample` in the won only; `--shuffle` writes
`--sample`'s trades in a shuffled order;
`--edge-sample` writes the second sample, the cases to check in Google Sheets.
`owlfolio layout --json` prints the app's contract (#37): its version and, for
each name, what it holds, whether the app reads or writes it, and its size.
`tests/test_entry_point.py` runs this module and compares what it logs with
`tests/entry_point.expected`: change them with it.

The path written goes to stdout, where a pipe or a script takes it; logs are
one JSON object per line on stderr, so they never mix into that output
(clig.dev).
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path
from typing import Any

from openpyxl import Workbook

from .money import BASES
from .sample import example_for
from .sheet.labels import LANGS
from .sheet.sheets import contract
from .sheet.workbook import build_workbook

# The fields every LogRecord carries. Anything else came in through
# `logger.info("...", extra={...})` and is kept: context in fields is the
# point of structured logs.
_RESERVED = set(logging.LogRecord("", 0, "", 0, "", None, None).__dict__) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    """One JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        payload.update({k: v for k, v in record.__dict__.items() if k not in _RESERVED})
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure(level: int = logging.INFO) -> None:
    """Point the root logger at stderr in JSON. Safe to call more than once."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)


def main(argv: list[str] | None = None) -> None:
    # The name alone on its line: ruff's line length does not count a line
    # that has nothing to break, so a package name of any length fits.
    parser = argparse.ArgumentParser(
        prog="owlfolio",
        description="Build the portfolio spreadsheet: an xlsx to import into Google Sheets.",
    )
    # prog is the distribution's name as well.
    parser.add_argument("--version", action="version", version=f"%(prog)s {version(parser.prog)}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    build = commands.add_parser(
        "build",
        help="write the template to an xlsx file",
        description="Write the template to an xlsx file: blank, or with --sample or "
        "--edge-sample invented example trades and the check sheet.",
    )
    build.add_argument(
        "--lang", required=True, choices=LANGS, help="the language of the template: ko or en"
    )
    build.add_argument(
        "--base",
        required=True,
        choices=BASES,
        help="the currency every total, cost and profit is in; it cannot be changed later",
    )
    build.add_argument("--out", required=True, type=Path, help="the xlsx file to write")
    examples = build.add_mutually_exclusive_group()
    examples.add_argument(
        "--sample", action="store_true", help="add the example trades and the check sheet"
    )
    examples.add_argument(
        "--edge-sample",
        action="store_true",
        help="add a second set of example trades, rare cases to check in Google Sheets, "
        "and the check sheet",
    )
    build.add_argument(
        "--shuffle",
        type=int,
        metavar="SEED",
        help="with --sample, write the example trades in an order shuffled with SEED",
    )
    shown = commands.add_parser(
        "layout",
        help="print the names the app reads and writes",
        description="Print the app's contract: its version and every name in the workbook.",
    )
    shown.add_argument("--json", required=True, action="store_true", help="as JSON")
    args = parser.parse_args(argv)
    if args.command == "layout":
        print(json.dumps(contract.describe(), indent=2))
        return
    if args.shuffle is not None and not args.sample:
        build.error("--shuffle needs --sample")
    example = args.sample or args.edge_sample
    if example:
        # No yen example: Google gives Tokyo stocks no quote (#136, decided 2026-12-05).
        try:
            example_for(args.base, edge=args.edge_sample)
        except ValueError as error:
            build.error(str(error))
    configure()
    log = logging.getLogger(__package__)
    wb = build_workbook(
        lang=args.lang,
        sample=args.sample,
        shuffle=args.shuffle,
        edge=args.edge_sample,
        base=args.base,
    )
    try:
        save(wb, args.out)
    except OSError as error:
        log.error("could not write", extra={"out": str(args.out), "error": str(error)})
        raise SystemExit(1) from None
    built = {"lang": args.lang, "base": args.base, "sample": example, "sheets": len(wb.worksheets)}
    log.info("built", extra={"out": str(args.out), **built})
    print(args.out)


def save(wb: Workbook, out: Path) -> None:
    """Write beside `out`, then move into place: a failed write leaves `out` as it was."""
    with tempfile.NamedTemporaryFile(dir=out.parent, suffix=".xlsx", delete=False) as tmp:
        partial = Path(tmp.name)
    try:
        wb.save(partial)
        partial.replace(out)
    finally:
        partial.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
