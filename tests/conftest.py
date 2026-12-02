"""Workbooks built once for the whole test run and saved, so a module loads a file.

Building a workbook takes seconds, and three modules each built the same Korean
blank and sample forms. A build is saved once here; a module that needs it loads
its own copy from the file, so what one test does to the workbook it loaded
cannot reach another module's.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from owlfolio.sheet.workbook import build_workbook


@pytest.fixture(scope="session")
def saved_korean_workbook(tmp_path_factory: pytest.TempPathFactory) -> Callable[[str], Path]:
    """The path of the Korean build of `kind` ("blank" or "sample"), built on first use."""
    saved: dict[str, Path] = {}

    def path_of(kind: str) -> Path:
        if kind not in saved:
            path = tmp_path_factory.mktemp(f"korean-{kind}") / f"{kind}.xlsx"
            build_workbook(lang="ko", sample=kind == "sample").save(path)
            saved[kind] = path
        return saved[kind]

    return path_of
