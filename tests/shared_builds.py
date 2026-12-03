"""Workbooks built once for the whole test run, shared read-only (#98).

Building a workbook, saving it and reading it back cost seconds each, more under
coverage, and the test job's time limit is fixed. So every kind of workbook (its
language, base and example) is built at most once in a session, by the `builds`
fixture (`conftest.py`), and saved and read back at most once:

    def test_something(builds: Builds) -> None:
        wb = builds.read("en", base="USD")  # as a person's file reads back
        ws = builds.book("ko", sample=True)["입력"]  # as built, before any save

What a test gets is shared with every other test: it must not change it. A test
whose point is to change a workbook, or to see a build fail, builds its own.
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook, load_workbook

from owlfolio.sheet.workbook import build_workbook

Key = tuple[str, str, bool, bool]


class Builds:
    """One build of each kind for the session: as built, saved, and read back."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.built: dict[Key, Workbook] = {}
        self.saved: dict[Key, Path] = {}
        self.loaded: dict[Key, Workbook] = {}

    def book(
        self, lang: str, *, base: str = "KRW", sample: bool = False, edge: bool = False
    ) -> Workbook:
        """The workbook as `build_workbook` returns it, built on first use."""
        k = (lang, base, sample or edge, edge)  # an edge build is a sample build
        if k not in self.built:
            self.built[k] = build_workbook(lang=lang, base=base, sample=sample, edge=edge)
        return self.built[k]

    def path(
        self, lang: str, *, base: str = "KRW", sample: bool = False, edge: bool = False
    ) -> Path:
        """The file that build was saved to, saved on first use."""
        k = (lang, base, sample or edge, edge)  # an edge build is a sample build
        if k not in self.saved:
            name = "-".join([lang, base, "edge" if edge else "sample" if sample else "blank"])
            path = self.folder / f"{name}.xlsx"
            self.book(lang, base=base, sample=sample, edge=edge).save(path)
            self.saved[k] = path
        return self.saved[k]

    def read(
        self, lang: str, *, base: str = "KRW", sample: bool = False, edge: bool = False
    ) -> Workbook:
        """That file read back, as a person's file is: read on first use."""
        k = (lang, base, sample or edge, edge)  # an edge build is a sample build
        if k not in self.loaded:
            self.loaded[k] = load_workbook(self.path(lang, base=base, sample=sample, edge=edge))
        return self.loaded[k]
