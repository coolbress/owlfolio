"""Workbooks built once for the whole test run, shared read-only (#98).

Building a workbook, saving it and reading it back cost seconds each, more under
coverage, and the test job's time limit is fixed. So every kind of workbook (its
language, base and example) is built at most once in a session, by the `builds`
fixture (`conftest.py`), and saved and read back at most once:

    def test_something(builds: Builds) -> None:
        wb = builds.read("en", base="USD")  # as a person's file reads back
        ws = builds.book("ko", sample=True)["입력"]  # as built, before any save
        ws = builds.sheet(Sheet.GUIDE, guide.build)  # one sheet built alone, read back
        ctx = builds.alone(inputs.build)  # one sheet built alone, as built: read it only

What a test gets is shared with every other test: it must not change it. At the end of
the session `check_unchanged` fails, naming the build, when a test has changed what
`alone` shared (its cells, formulas, validations, conditional formats and merged ranges;
styles and widths are not compared). A test that reads every sheet walks it with
`owlfolio.sheet.digest.cells`, not `ws.iter_rows()`: the hidden sheets of past rates and
closes span hundreds of thousands of empty cells, which that makes and keeps (#50).

The guard: the kinds a session may build are written in `KINDS`, so a new kind is a
visible line in a pull request; a test that calls `build_workbook` itself fails,
naming the fixture; and `test_shared_builds.py` fails a test file that calls
`build_workbook` or `load_workbook` directly, unless `DIRECT` there says why it
may, and one that builds the input sheet itself (`inputs.build(`), unless `DIRECT_SHEET`
there says why. A test whose point is to change a workbook, or to see a build fail, builds
its own inside `own_build()`.

`conftest.py` imports this module first, so the guard is in place before any test
module imports `build_workbook`; tests import `Builds` and `own_build` from here.
"""

from __future__ import annotations

import contextlib
import hashlib
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.worksheet import Worksheet

import owlfolio.sheet.workbook as _workbook
from owlfolio.sheet.context import Build, new_build
from owlfolio.sheet.digest import cells
from owlfolio.sheet.labels import Sheet, english, sheet_name

#: Every kind of whole workbook the tests share: (language, base, example), the
#: example "blank", "sample" or "edge". One line per kind: a build of any other
#: kind is refused until it is added here.
KINDS: frozenset[tuple[str, str, str]] = frozenset({
    ("ko", "KRW", "blank"), ("ko", "KRW", "sample"), ("ko", "KRW", "edge"),
    ("en", "KRW", "blank"), ("en", "KRW", "sample"), ("en", "KRW", "edge"),
    ("ko", "USD", "blank"), ("en", "USD", "blank"),
    ("ko", "USD", "sample"), ("en", "USD", "sample"),  # the dollar's example (#47 piece 13b)
    ("ko", "JPY", "blank"), ("en", "JPY", "blank"),
    ("ko", "EUR", "blank"), ("en", "EUR", "blank"),
})  # fmt: skip

_build: Callable[..., Workbook] = _workbook.build_workbook
_allowed = {"depth": 0}


class SharedBuildError(AssertionError):
    """A test built a workbook itself, or asked for a kind not in `KINDS`."""


def _guarded(**options: Any) -> Workbook:
    """`build_workbook` as tests see it: the program's own calls (the command run in this
    process) and builds inside `own_build()` go through; a test's own call fails."""
    caller = sys._getframe(1).f_globals.get("__name__", "")
    if not caller.startswith("owlfolio") and not _allowed["depth"]:
        msg = (
            f"a test built a workbook itself ({options}). Take the shared one from the "
            "`builds` fixture (builds.book / builds.read / builds.path); a test that "
            "changes the workbook or expects the build to fail builds inside own_build()"
        )
        raise SharedBuildError(msg)
    return _build(**options)


# Installed before any test module imports the name, so each one gets the guarded one.
_workbook.build_workbook = _guarded


@contextlib.contextmanager
def own_build() -> Iterator[None]:
    """Let the test build its own workbook: one it changes, or one that should fail."""
    _allowed["depth"] += 1
    try:
        yield
    finally:
        _allowed["depth"] -= 1


Key = tuple[str, str, str]


def _key(lang: str, base: str, sample: bool, edge: bool) -> Key:
    k = (lang, base, "edge" if edge else "sample" if sample else "blank")
    if k not in KINDS:
        msg = f"{k} is not a kind the tests share: add it to KINDS in tests/shared_builds.py"
        raise SharedBuildError(msg)
    return k


def _snapshot(ctx: Build) -> str:
    """What a test could change in a shared sheet, as one hash: every cell's value or
    formula, the validations, the conditional formats and the merged ranges."""
    parts: list[str] = []
    for ws in ctx.wb.worksheets:
        parts.append(f"sheet {ws.title}")
        parts += [
            f"{c.coordinate}={getattr(c.value, 'text', c.value)!r}"
            for c in cells(ws)
            if c.value is not None
        ]
        parts += [f"dv {dv.sqref} {dv.formula1!r}" for dv in ws.data_validations.dataValidation]
        parts += [f"cf {cf.sqref} {len(cf.rules)}" for cf in ws.conditional_formatting]
        parts += [f"merged {r}" for r in ws.merged_cells.ranges]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


class Builds:
    """One build of each kind for the session: as built, saved, and read back."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.built: dict[Key, Workbook] = {}
        self.saved: dict[Key, Path] = {}
        self.loaded: dict[Key, Workbook] = {}
        self.sheets: dict[tuple[Sheet, bool], Worksheet] = {}
        self.alones: dict[tuple[Callable[[Build], None], bool, bool], tuple[Build, str]] = {}

    def alone(self, build: Callable[[Build], None], *, sample: bool = False) -> Build:
        """The workbook after `build` has run on its own, as built and not saved, in the
        language the test is in (`with language(...)`, Korean otherwise):
        shared, built on first use, for a test that only reads it."""
        k = (build, sample, english())
        if k not in self.alones:
            ctx = new_build(sample=sample)
            build(ctx)
            self.alones[k] = (ctx, _snapshot(ctx))
        return self.alones[k][0]

    def check_unchanged(self) -> None:
        """Fail, naming the build, when a test has changed a sheet built by `alone`."""
        changed = [
            f"{build.__module__}.{build.__name__}(sample={sample}, english={eng})"
            for (build, sample, eng), (ctx, before) in self.alones.items()
            if _snapshot(ctx) != before
        ]
        if changed:
            msg = (
                f"a test changed a sheet that tests share ({', '.join(changed)}). A test that "
                "changes its sheet builds its own with new_build() and the sheet's build, "
                "inside own_build() if it builds a whole workbook"
            )
            raise SharedBuildError(msg)

    def book(
        self, lang: str, *, base: str = "KRW", sample: bool = False, edge: bool = False
    ) -> Workbook:
        """The workbook as `build_workbook` returns it, built on first use."""
        k = _key(lang, base, sample, edge)
        if k not in self.built:
            self.built[k] = _build(lang=lang, base=base, sample=sample, edge=edge)
        return self.built[k]

    def path(
        self, lang: str, *, base: str = "KRW", sample: bool = False, edge: bool = False
    ) -> Path:
        """The file that build was saved to, saved on first use."""
        k = _key(lang, base, sample, edge)
        if k not in self.saved:
            path = self.folder / f"{'-'.join(k)}.xlsx"
            self.book(lang, base=base, sample=sample, edge=edge).save(path)
            self.saved[k] = path
        return self.saved[k]

    def read(
        self, lang: str, *, base: str = "KRW", sample: bool = False, edge: bool = False
    ) -> Workbook:
        """That file read back, as a person's file is: read on first use."""
        k = _key(lang, base, sample, edge)
        if k not in self.loaded:
            self.loaded[k] = load_workbook(self.path(lang, base=base, sample=sample, edge=edge))
        return self.loaded[k]

    def sheet(
        self, which: Sheet, build: Callable[[Build], None], *, sample: bool = False
    ) -> Worksheet:
        """Sheet `which`, built alone by `build` in Korean and the won, saved and read
        back: on first use for that sheet and example."""
        k = (which, sample)
        if k not in self.sheets:
            ctx = new_build(sample=sample)
            build(ctx)
            path = self.folder / f"sheet-{which.name.lower()}-{sample}.xlsx"
            ctx.wb.save(path)
            ws = load_workbook(path)[sheet_name(which)]
            assert isinstance(ws, Worksheet)
            self.sheets[k] = ws
        return self.sheets[k]
