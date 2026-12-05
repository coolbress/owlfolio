"""The guard on workbook builds in tests (#98): one build of each kind per session.

Seams: `shared_builds._build`, replaced by a stand-in that counts its calls, so these
tests cost no real build; and the text of the test files, for the static check.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from openpyxl import Workbook

import shared_builds
from owlfolio.sheet.workbook import build_workbook
from shared_builds import Builds, SharedBuildError, own_build

#: The test files that may call `build_workbook` or `load_workbook` themselves: how many
#: calls, and why. A call added there changes its count here, in the same pull request.
#: Any other test file takes its workbook from the `builds` fixture.
DIRECT = {
    "test_entry_point.py": (10, "reads the files the command writes, which are what it tests"),
    "test_language.py": (4, "builds inside own_build(): one it changes, or one that fails"),
    "test_base_currency.py": (1, "builds inside own_build() a base the build refuses"),
    "test_shared_builds.py": (3, "tests the guard itself"),
}
CALL = re.compile(r"\b(build_workbook|load_workbook)\(")


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Every build the stand-in was asked for, in order."""
    made: list[dict[str, Any]] = []

    def stand_in(**options: Any) -> Workbook:
        made.append(options)
        return Workbook()

    monkeypatch.setattr(shared_builds, "_build", stand_in)
    return made


def test_a_test_that_builds_a_workbook_itself_fails_saying_what_to_use(
    calls: list[dict[str, Any]],
) -> None:
    with pytest.raises(SharedBuildError, match=r"`builds` fixture.*own_build\(\)"):
        build_workbook(lang="en", base="USD")
    assert calls == []  # refused before any time was spent


def test_inside_own_build_a_test_may_build_its_own(calls: list[dict[str, Any]]) -> None:
    with own_build():
        build_workbook(lang="en")
    assert calls == [{"lang": "en"}]
    with pytest.raises(SharedBuildError):  # and only inside it
        build_workbook(lang="en")


def test_each_kind_is_built_saved_and_read_once(
    calls: list[dict[str, Any]], tmp_path: Path
) -> None:
    builds = Builds(tmp_path)
    first = builds.read("en", base="USD")
    assert builds.read("en", base="USD") is first
    assert builds.book("ko", edge=True) is builds.book("ko", sample=True, edge=True)
    assert calls == [
        {"lang": "en", "base": "USD", "sample": False, "edge": False},
        {"lang": "ko", "base": "KRW", "sample": False, "edge": True},
    ]
    assert [p.name for p in tmp_path.iterdir()] == ["en-USD-blank.xlsx"]


def test_a_kind_not_written_in_kinds_is_refused_naming_where_to_add_it(
    calls: list[dict[str, Any]], tmp_path: Path
) -> None:
    with pytest.raises(SharedBuildError, match=r"add it to KINDS in tests/shared_builds.py"):
        Builds(tmp_path).book("en", base="EUR", sample=True)
    assert calls == []


def test_no_test_file_builds_or_reads_a_workbook_past_the_fixture() -> None:
    """The text of each test file: a direct call outside `DIRECT` fails, naming the
    fixture, even when no test in that file has run yet."""
    folder = Path(__file__).parent
    found: dict[str, list[str]] = {}
    for path in sorted(folder.glob("test_*.py")):
        for n, line in enumerate(path.read_text().splitlines(), 1):
            if CALL.search(line):
                found.setdefault(path.name, []).append(f"{path.name}:{n}: {line.strip()}")
    allowed = {name: count for name, (count, _) in DIRECT.items()}
    differ = {name: calls for name, calls in found.items() if len(calls) != allowed.get(name)}
    differ |= {name: [] for name in allowed if name not in found}
    assert differ == {}, (
        "take the workbook from the `builds` fixture (tests/shared_builds.py) instead of "
        "calling build_workbook or load_workbook; a file that must call them itself is "
        f"listed in DIRECT with its count and reason: {differ}"
    )
