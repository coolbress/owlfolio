"""Write the blank templates Pages serves beside the app, and their index (#159).

    uv run python scripts/build_templates.py --out app/dist/templates --commit <sha>

One workbook per language and supported base, each by `owlfolio build`, and `index.json`:
per file its language, base, contract version and commit. The app picks its file from the
index (app/src/templates.ts). Nothing is built when app/contract.json, the contract the app
is written for, is not what `owlfolio layout --json` prints: another version, or a list of
names that is older (#164). The app takes every name it reads and writes from that file,
written by:

    uv run owlfolio layout --json > app/contract.json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

LANGS = ("ko", "en")
#: The supported bases, the README's table. EUR and JPY build but are not offered.
BASES = ("KRW", "USD")
APP_CONTRACT = Path(__file__).resolve().parents[1] / "app" / "contract.json"
#: What release.yml puts above GitHub's list of changes. Unwrapped: a release page
#: shows a line break as one.
NOTES = """\
Blank owlfolio templates. Pick the file by language (ko, en) and base currency (KRW, USD), \
then in Google Sheets: File > Import > Upload.

- Contract version of these workbooks: {workbooks}
- Contract version the app reads: {app}
"""


def owlfolio(args: Sequence[str]) -> str:
    """Run the `owlfolio` of this Python and return what it printed."""
    command = [sys.executable, "-m", "owlfolio", *args]
    done = subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True)  # noqa: S603
    return done.stdout


def main(argv: Sequence[str] | None = None, run: Callable[[Sequence[str]], str] = owlfolio) -> None:
    parser = argparse.ArgumentParser(description="Build the templates and their index.")
    parser.add_argument("--out", required=True, type=Path, help="the folder to write into")
    parser.add_argument("--commit", required=True, help="the commit being built")
    parser.add_argument(
        "--app-contract", type=Path, default=APP_CONTRACT, help="the app's contract.json"
    )
    parser.add_argument("--notes", type=Path, help="also write the release notes to this file")
    args = parser.parse_args(argv)

    layout = json.loads(run(["layout", "--json"]))
    app = json.loads(args.app_contract.read_text(encoding="utf-8"))
    version, app_version = layout["version"], app["version"]
    if version != app_version:
        raise SystemExit(
            f"The template is contract version {version}, the app is built for "
            f"version {app_version} ({args.app_contract}). Change the app with the template."
        )
    if app != layout:
        raise SystemExit(
            f"{args.app_contract} is older than `owlfolio layout --json`: write it again "
            "with `uv run owlfolio layout --json > app/contract.json`."
        )

    args.out.mkdir(parents=True, exist_ok=True)
    templates = []
    for lang in LANGS:
        for base in BASES:
            name = f"owlfolio-{lang}-{base}.xlsx"
            run(["build", "--lang", lang, "--base", base, "--out", str(args.out / name)])
            entry = {"lang": lang, "base": base, "file": name}
            templates.append({**entry, "contractVersion": version, "commit": args.commit})
    index = json.dumps({"templates": templates}, indent=2)
    (args.out / "index.json").write_text(index + "\n", encoding="utf-8")
    if args.notes:
        notes = NOTES.format(workbooks=version, app=app_version)
        args.notes.write_text(notes, encoding="utf-8")


if __name__ == "__main__":
    main()
