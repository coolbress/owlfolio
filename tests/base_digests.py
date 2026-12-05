"""The stored digests of builds in other bases, `data/base_build_digests.json` (#38).

The won's builds are stored in `old_build_digests.json` (Korean) and
`english_build_digests.json` (English). These hold, for blank builds in the
dollar and the yen and the dollar's example build (#47) in both languages, each
sheet's digest (`owlfolio.sheet.digest`), made from this package; their sheet names,
order and visibility are the won's build of the same kind in the same language
(`won_sheets`). A change that alters one of these sheets on
purpose writes them again and names the sheets that moved in its pull request:

    uv run python tests/base_digests.py
"""

from __future__ import annotations

import json
from pathlib import Path

from openpyxl import Workbook, load_workbook

import english_digests
from english_digests import record
from owlfolio.sheet.workbook import build_workbook

PATH = Path(__file__).with_name("data") / "base_build_digests.json"
#: The builds stored, as `<base>-<lang>`, and `-sample` for an example build.
BUILDS = ("USD-ko", "USD-en", "JPY-ko", "JPY-en", "USD-ko-sample", "USD-en-sample")


def parts(which: str) -> tuple[str, str, bool]:
    """The base, the language and whether it is the example build, of `which`."""
    base, lang, *kind = which.split("-")
    return base, lang, kind == ["sample"]


def built(which: str, folder: Path) -> Workbook:
    """The build `which`, saved and read back as a person's file is."""
    base, lang, sample = parts(which)
    path = folder / f"{which}.xlsx"
    build_workbook(lang=lang, base=base, sample=sample).save(path)
    return load_workbook(path)


def stored() -> dict[str, dict[str, str]]:
    return dict(json.loads(PATH.read_text()))


def won_sheets(lang: str, sample: bool = False) -> object:
    """The stored sheet names, order and visibility of the won's build of that kind in
    `lang`."""
    won = english_digests.PATH if lang == "en" else PATH.with_name("old_build_digests.json")
    return json.loads(won.read_text())["sample" if sample else "blank"]["sheets"]


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        data = {which: record(built(which, Path(tmp)))["digests"] for which in BUILDS}
    PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(f"wrote {PATH.name}")
