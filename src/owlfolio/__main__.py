"""The command's entry point: `python -m <package>`.

`main()` reads the command line with argparse: `--help`, `--version` and the
`build` command, `owlfolio build --out PATH [--sample]`, which writes the
template (blank, or with the example trades and the check sheet) to PATH.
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
from importlib.metadata import version
from pathlib import Path
from typing import Any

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
        description="Write the template to an xlsx file: blank, or with --sample the "
        "invented example trades and the check sheet.",
    )
    build.add_argument("--out", required=True, type=Path, help="the xlsx file to write")
    build.add_argument(
        "--sample", action="store_true", help="add the example trades and the check sheet"
    )
    args = parser.parse_args(argv)
    configure()
    wb = build_workbook(sample=args.sample)
    wb.save(args.out)
    logging.getLogger(__package__).info(
        "built", extra={"out": str(args.out), "sample": args.sample, "sheets": len(wb.worksheets)}
    )
    print(args.out)


if __name__ == "__main__":
    main()
