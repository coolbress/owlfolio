"""The guard on workbook builds in tests (#98): one build of each kind per session.

Seams: `shared_builds._build`, replaced by a stand-in that counts its calls, so these
tests cost no real build; and the text of the test files, for the static check.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from openpyxl import Workbook

import shared_builds
from owlfolio.sheet.context import Build, new_build
from owlfolio.sheet.labels import Sheet, language
from owlfolio.sheet.workbook import build_workbook
from shared_builds import Builds, SharedBuildError, own_build

#: The test files that may call `build_workbook` or `load_workbook` themselves: how many
#: calls, and why. A call added there changes its count here, in the same pull request.
#: Any other test file takes its workbook from the `builds` fixture.
DIRECT = {
    "test_entry_point.py": (3, "the command's files: opened() read-only, and two full reads"),
    "test_language.py": (4, "builds inside own_build(): one it changes, or one that fails"),
    "test_base_currency.py": (1, "builds inside own_build() a base the build refuses"),
    "test_shared_builds.py": (3, "tests the guard itself"),
}
CALL = re.compile(r"\b(build_workbook|load_workbook)\(")
#: The test files that may build the input sheet themselves: how many calls, and why. A
#: call added there changes its count here, in the same pull request.
DIRECT_SHEET: dict[str, tuple[int, str]] = {
    "test_sheet_input.py": (1, "the stored digest: the input and settings sheets, round-tripped"),
    "test_sheet_currencies.py": (1, "the currency, input and settings sheets, in one workbook"),
    "test_ticker_settings.py": (1, "the sample shuffled with a seed, with the settings sheet"),
}
SHEET_CALL = re.compile(r"\binputs\.build\(")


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


def _maker(made: list[bool]) -> Callable[[Build], None]:
    """A sheet builder that writes one cell on the input sheet and counts its calls."""

    def make(ctx: Build) -> None:
        made.append(ctx.sample)
        ctx[Sheet.INPUT]["A1"] = "built alone"

    return make


def test_a_sheet_built_alone_is_built_once_for_the_session(tmp_path: Path) -> None:
    made: list[bool] = []
    make = _maker(made)
    builds = Builds(tmp_path)
    first = builds.alone(make)
    assert builds.alone(make) is first  # the same build, not a second one
    assert builds.alone(make, sample=True) is not first  # the example is part of the kind
    assert builds.alone(make, sample=True) is builds.alone(make, sample=True)
    assert made == [False, True]


def test_a_sheet_built_alone_is_built_in_the_language_the_test_is_in(tmp_path: Path) -> None:
    made: list[bool] = []
    make = _maker(made)
    builds = Builds(tmp_path)
    korean = builds.alone(make)
    with language("en"):
        english = builds.alone(make)
        assert builds.alone(make) is english  # once for the language, too
    assert english is not korean
    assert builds.alone(make) is korean
    assert made == [False, False]


def test_a_test_that_changes_a_shared_sheet_is_named_at_the_end_of_the_session(
    tmp_path: Path,
) -> None:
    builds = Builds(tmp_path)
    ctx = builds.alone(_maker([]))
    builds.check_unchanged()  # nothing changed yet
    ctx[Sheet.INPUT]["B2"] = "a test wrote here"
    with pytest.raises(SharedBuildError, match=r"changed a sheet.*own_build\(\)"):
        builds.check_unchanged()


def test_a_sheet_a_test_changes_is_built_in_its_own_build(tmp_path: Path) -> None:
    """The way out for a test that writes to its sheet: build it itself, which the shared
    one is not touched by."""
    builds = Builds(tmp_path)
    shared = builds.alone(_maker([]))
    ctx = new_build()
    _maker([])(ctx)
    ctx[Sheet.INPUT]["B2"] = "changed in its own build"
    assert shared[Sheet.INPUT]["B2"].value is None
    builds.check_unchanged()


def test_a_kind_not_written_in_kinds_is_refused_naming_where_to_add_it(
    calls: list[dict[str, Any]], tmp_path: Path
) -> None:
    with pytest.raises(SharedBuildError, match=r"add it to KINDS in tests/shared_builds.py"):
        Builds(tmp_path).book("en", base="EUR", sample=True)
    assert calls == []


def test_no_test_file_builds_the_input_sheet_alone_past_the_fixture() -> None:
    """The input sheet is the costliest sheet to build (about a fifth of the suite's time when
    each test built its own, #98): a test that only reads it takes the shared one."""
    folder = Path(__file__).parent
    found: dict[str, list[str]] = {}
    for path in sorted(folder.glob("test_*.py")):
        for n, line in enumerate(path.read_text().splitlines(), 1):
            if SHEET_CALL.search(line):
                found.setdefault(path.name, []).append(f"{path.name}:{n}: {line.strip()}")
    allowed = {name: count for name, (count, _) in DIRECT_SHEET.items()}
    differ = {name: calls for name, calls in found.items() if len(calls) != allowed.get(name)}
    differ |= {name: [] for name in allowed if name not in found}
    assert differ == {}, (
        "take the input sheet from `builds.alone(inputs.build)` (tests/shared_builds.py) when "
        "the test only reads it; a test that changes it, or builds it with other sheets, "
        f"is listed in DIRECT_SHEET with its count and reason: {differ}"
    )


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
