"""The English build's stored digests, `data/english_build_digests.json`, and how they are made.

Unlike the Korean digests, which were made once from the old builder, these are
made from this package (#36): there was no English builder before it. They hold,
for the blank and the sample build, the sheet names, order and visibility and each
sheet's digest (`owlfolio.sheet.digest`). A change that alters an English sheet on
purpose writes them again and names the sheets that moved in its pull request:

    uv run python tests/english_digests.py
"""

from __future__ import annotations

import json
from pathlib import Path

from openpyxl import Workbook, load_workbook

from owlfolio.sheet.digest import digest, sheets
from owlfolio.sheet.workbook import build_workbook

PATH = Path(__file__).with_name("data") / "english_build_digests.json"
KINDS = ("blank", "sample")


def built(kind: str, folder: Path) -> Workbook:
    """The English build of `kind`, saved and read back as a person's file is."""
    path = folder / f"en-{kind}.xlsx"
    build_workbook(lang="en", sample=kind == "sample").save(path)
    return load_workbook(path)


def record(wb: Workbook) -> dict[str, object]:
    return {"sheets": sheets(wb), "digests": {ws.title: digest(ws) for ws in wb.worksheets}}


def stored() -> dict[str, dict[str, object]]:
    return dict(json.loads(PATH.read_text()))


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        data = {kind: record(built(kind, Path(tmp))) for kind in KINDS}
    PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(f"wrote {PATH.name}")
