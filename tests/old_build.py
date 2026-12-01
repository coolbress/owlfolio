"""Compare a sheet built by this package with the old builder's stored digest.

`data/old_build_digests.json` holds, for the old builder's blank and sample
templates, the sheet names, order and visibility and each sheet's digest
(`owlfolio.sheet.digest`). It was made once from the prototype's output and is
never regenerated wholesale from this package: it is the reference the port
must equal. A change that alters a sheet on purpose replaces that sheet's
digest alone and is listed in docs/builder/port.md.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from openpyxl import load_workbook

from owlfolio.sheet.context import Build, new_build
from owlfolio.sheet.digest import digest
from owlfolio.sheet.labels import Sheet, sheet_name

STORED = json.loads(Path(__file__).with_name("data").joinpath("old_build_digests.json").read_text())

#: The two builds the old builder made.
KINDS = ("blank", "sample")


def built_digest(build: Callable[[Build], None], which: Sheet, kind: str, tmp: Path) -> str:
    """Digest of `which` after `build` runs alone and the workbook round-trips a file."""
    ctx = new_build(sample=kind == "sample")
    build(ctx)
    path = tmp / f"{kind}.xlsx"
    ctx.wb.save(path)
    return digest(load_workbook(path)[sheet_name(which)])


def stored_digest(which: Sheet, kind: str) -> str:
    return str(STORED[kind]["digests"][sheet_name(which)])
