"""The build command as a person runs it, in its own process (the third agreed seam):

    python -m owlfolio build --lang {ko,en} --base {KRW,USD,JPY,EUR} --out PATH
        [--sample | --edge-sample]

It writes the template to PATH, prints the path on stdout and logs one JSON
line on stderr; its log matches `tests/entry_point.expected` (the time left
out). `--help` and `--version` print and exit 0 without logging; a wrong
option or a missing `--out` exits 2 with the usage on stderr. What the
workbook holds is `tests/test_workbook.py`'s to check; here, only that the
command wrote the right one.

When you change the command, change this test and that file with it, in the
same pull request. A changed log fails here with a diff; when the change is
intended, copy the new lines into `tests/entry_point.expected`.
"""

from __future__ import annotations

import contextlib
import difflib
import json
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from openpyxl import Workbook, load_workbook

from owlfolio import sample
from owlfolio.__main__ import main
from owlfolio.sheet.layout import In

EXPECTED = Path(__file__).with_name("entry_point.expected")

#: What `python -m` runs, and the name argparse prints.
PACKAGE = "owlfolio"

#: The build command in Korean in won; the language (#36) and the base (#38) must be written.
KO = ("build", "--lang", "ko", "--base", "KRW")

#: Fields that change from run to run, left out of the comparison.
VARYING = ("time", "out")


def run(*args: str) -> subprocess.CompletedProcess[str]:
    # The interpreter running pytest, so the program sees the same environment.
    return subprocess.run(  # noqa: S603
        [sys.executable, "-m", PACKAGE, *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


@pytest.fixture(scope="module")
def run_once(
    tmp_path_factory: pytest.TempPathFactory,
) -> Callable[..., tuple[subprocess.CompletedProcess[str], Path]]:
    """`run` of a build, once per set of options, with the file it wrote.

    Tests that only read what a build wrote share it; a test whose point is the
    second run, or a file already in the way, calls `run` itself.
    """
    runs: dict[tuple[str, ...], tuple[subprocess.CompletedProcess[str], Path]] = {}

    def once(*extra: str) -> tuple[subprocess.CompletedProcess[str], Path]:
        if extra not in runs:
            out = tmp_path_factory.mktemp("build") / "template.xlsx"
            runs[extra] = (run(*KO, "--out", str(out), *extra), out)
        return runs[extra]

    return once


def records(done: subprocess.CompletedProcess[str]) -> list[dict[str, Any]]:
    """Each line of stderr as the JSON object the command logs."""
    return [json.loads(line) for line in done.stderr.splitlines() if line]


def steady(record: dict[str, Any]) -> str:
    """The record without the fields that vary, in the order it was logged."""
    return json.dumps({k: v for k, v in record.items() if k not in VARYING}, ensure_ascii=False)


@contextlib.contextmanager
def opened(path: Path) -> Iterator[Workbook]:
    """A file the command wrote, read-only: a sheet is parsed only when looked at.

    These tests ask for sheet names and a few cells, and a full read of every sheet
    costs seconds under coverage (#98). Styles, widths and validations are not there.
    """
    wb = load_workbook(path, read_only=True)
    try:
        yield wb
    finally:
        wb.close()


def test_build_writes_the_blank_template(run_once: Callable[..., Any]) -> None:
    done, out = run_once()
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}\n{done.stderr}"
    assert done.stdout == f"{out}\n"
    with opened(out) as wb:
        titles = wb.sheetnames
    assert len(titles) == 14
    assert "검증" not in titles


def test_build_with_sample_ends_the_visible_sheets_with_the_check_sheet(
    run_once: Callable[..., Any],
) -> None:
    """What should happen: with --sample, the last sheet is the check sheet."""
    done, out = run_once("--sample")
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}\n{done.stderr}"
    with opened(out) as wb:
        visible = [ws.title for ws in wb.worksheets if ws.sheet_state == "visible"]
        assert visible[-1] == "검증"
        assert wb["입력"][f"{In.KIND}5"].value == "입금"  # the first example trade


def _days(path: Path) -> list[object]:
    with opened(path) as wb:
        rows = wb["입력"].iter_rows(
            min_row=5, max_row=4 + len(sample.TRADES), max_col=1, values_only=True
        )
        days: list[object] = [day for (day,) in rows]
    assert len(days) == len(sample.TRADES)  # read-only gives no rows past the sheet's end
    return days


def test_build_with_shuffle_writes_the_sample_trades_in_another_order(
    tmp_path: Path, run_once: Callable[..., Any]
) -> None:
    """The same rows, shuffled with a fixed seed: the same seed, the same order."""
    # The unshuffled sample is the build the test above reads; the two shuffled
    # runs stay two runs, since the same seed giving the same order is the point.
    done, written = run_once("--sample")
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}\n{done.stderr}"
    first, again = (tmp_path / f"{n}.xlsx" for n in ("first", "again"))
    for out in (first, again):
        done = run(*KO, "--out", str(out), "--sample", "--shuffle", "3")
        assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}\n{done.stderr}"
    assert _days(first) != _days(written)
    assert sorted(_days(first)) == sorted(_days(written))  # type: ignore[type-var]
    assert _days(again) == _days(first)
    with opened(first) as wb:
        assert "검증" in wb.sheetnames


def test_shuffle_without_sample_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    done = run(*KO, "--out", str(tmp_path / "x.xlsx"), "--shuffle", "3")
    assert done.returncode == 2
    assert "--shuffle needs --sample" in done.stderr
    # The same in this process, so coverage sees the line that refuses it.
    with pytest.raises(SystemExit) as stopped:
        main([*KO, "--out", str(tmp_path / "x.xlsx"), "--shuffle", "3"])
    assert stopped.value.code == 2
    assert "--shuffle needs --sample" in capsys.readouterr().err
    assert not (tmp_path / "x.xlsx").exists()


def test_build_with_edge_sample_writes_the_second_sample_and_its_check_sheet(
    tmp_path: Path,
) -> None:
    """What should happen: the new option writes a build whose check sheet reads it."""
    out = tmp_path / "edge.xlsx"
    done = run(*KO, "--out", str(out), "--edge-sample")
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}\n{done.stderr}"
    assert done.stdout == f"{out}\n"
    assert [(r["message"], r["sample"], r["sheets"]) for r in records(done)] == [
        ("built", True, 15)
    ]
    # Read in full: no other test parses a saved edge sample whole.
    wb = load_workbook(out)
    assert wb["입력"][f"{In.CODE}10"].value == "005930"
    assert "모두 일치 (48개)" in str(wb["검증"]["A2"].value)
    # The same in this process, so coverage sees `__main__`'s lines.
    main([*KO, "--out", str(tmp_path / "again.xlsx"), "--edge-sample"])
    with opened(tmp_path / "again.xlsx") as wb:
        assert wb["입력"][f"{In.CODE}10"].value == "005930"


@pytest.mark.parametrize(
    ("extra", "why"),
    [
        (("--sample",), "not allowed with argument"),
        # Shuffled, the second sample would lose the order of its same-day pair.
        (("--shuffle", "3"), "--shuffle needs --sample"),
    ],
)
def test_edge_sample_takes_neither_sample_nor_shuffle(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], extra: tuple[str, ...], why: str
) -> None:
    out = tmp_path / "x.xlsx"
    with pytest.raises(SystemExit) as stopped:
        main([*KO, "--out", str(out), "--edge-sample", *extra])
    assert stopped.value.code == 2
    assert why in capsys.readouterr().err
    assert not out.exists()


def test_what_the_command_logs_matches_the_stored_output(run_once: Callable[..., Any]) -> None:
    done, _ = run_once()
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}\n{done.stderr}"
    actual = [steady(r) for r in records(done)]
    expected = EXPECTED.read_text(encoding="utf-8").splitlines()
    diff = "\n".join(
        difflib.unified_diff(expected, actual, str(EXPECTED.name), "logged now", lineterm="")
    )
    assert actual == expected, (
        f"the command's log changed ({', '.join(VARYING)} left out):\n{diff}\n"
        f"If the change is intended, put the new lines in tests/{EXPECTED.name}."
    )


def test_main_in_process_builds_and_reports_a_path_it_cannot_write(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same command run in this process, so coverage sees `__main__`'s lines."""
    out = tmp_path / "sample.xlsx"
    main([*KO, "--out", str(out), "--sample"])
    assert capsys.readouterr().out == f"{out}\n"
    with opened(out) as wb:
        assert len(wb.sheetnames) == 15
    with pytest.raises(SystemExit) as stopped:
        main([*KO, "--out", str(tmp_path / "missing" / "x.xlsx")])
    assert stopped.value.code == 1
    assert [p.name for p in tmp_path.iterdir()] == ["sample.xlsx"]


def test_help_prints_the_usage_and_logs_nothing() -> None:
    done = run("--help")
    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith(f"usage: {PACKAGE} "), done.stdout
    assert "build" in done.stdout
    assert done.stderr == ""


def test_version_prints_the_installed_version() -> None:
    from importlib.metadata import version

    done = run("--version")
    assert done.returncode == 0, done.stderr
    assert done.stdout == f"{PACKAGE} {version(PACKAGE)}\n"
    assert done.stderr == ""


def test_a_path_that_cannot_be_written_exits_1_with_one_logged_line(tmp_path: Path) -> None:
    out = tmp_path / "no-such-folder" / "x.xlsx"
    done = run(*KO, "--out", str(out))
    assert done.returncode == 1
    assert done.stdout == ""
    assert "Traceback" not in done.stderr
    logged = records(done)
    assert [(r["level"], r["message"]) for r in logged] == [("ERROR", "could not write")]
    assert "no-such-folder" in logged[0]["error"]


def test_rebuilding_over_an_existing_file_replaces_it_whole(tmp_path: Path) -> None:
    out = tmp_path / "template.xlsx"
    out.write_text("an older file")
    done = run(*KO, "--out", str(out))
    assert done.returncode == 0, done.stderr
    # Read in full: every sheet of the blank file the command wrote parses.
    assert len(load_workbook(out).sheetnames) == 14
    assert [p.name for p in tmp_path.iterdir()] == ["template.xlsx"]  # no temporary file left


def test_build_without_out_exits_2_with_the_usage_on_stderr() -> None:
    done = run(*KO)
    assert done.returncode == 2
    assert done.stdout == ""
    assert "--out" in done.stderr


def test_build_without_lang_exits_2_naming_both_languages(tmp_path: Path) -> None:
    """#36: no default language, so no template is built in a language nobody chose."""
    out = tmp_path / "x.xlsx"
    done = run("build", "--out", str(out))
    assert done.returncode == 2
    assert "--lang {ko,en}" in done.stderr
    assert not out.exists()


def test_build_without_base_exits_2_naming_the_four_bases(tmp_path: Path) -> None:
    """#38: no default base, since the base cannot be changed later."""
    out = tmp_path / "x.xlsx"
    done = run("build", "--lang", "ko", "--out", str(out))
    assert done.returncode == 2
    assert "--base {KRW,USD,JPY,EUR}" in done.stderr
    assert "required: --base" in done.stderr
    assert not out.exists()


@pytest.mark.parametrize("base", ["GBP", "krw"])
def test_build_refuses_a_base_not_on_the_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], base: str
) -> None:
    with pytest.raises(SystemExit) as stopped:
        main(["build", "--lang", "ko", "--base", base, "--out", str(tmp_path / "x.xlsx")])
    assert stopped.value.code == 2
    err = capsys.readouterr().err
    assert f"invalid choice: '{base}'" in err  # the choices' quoting varies by Python
    assert "USD" in err


@pytest.mark.parametrize(
    ("base", "example", "said"),
    [
        ("USD", "--edge-sample", "--edge-sample needs --base KRW"),
        ("JPY", "--edge-sample", "--edge-sample needs --base KRW"),
        # No yen example (decided 2026-12-05, #136), and no euro one.
        ("JPY", "--sample", "--sample needs --base KRW or USD: no example in JPY"),
        ("EUR", "--sample", "--sample needs --base KRW or USD: no example in EUR"),
    ],
)
def test_an_example_is_refused_in_a_base_without_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], base: str, example: str, said: str
) -> None:
    out = tmp_path / "x.xlsx"
    with pytest.raises(SystemExit) as stopped:
        main(["build", "--lang", "en", "--base", base, "--out", str(out), example])
    assert stopped.value.code == 2
    assert said in capsys.readouterr().err
    assert not out.exists()


def test_build_with_sample_in_dollars_writes_the_dollar_example(tmp_path: Path) -> None:
    """#47 piece 13b: the dollar's example and its check sheet, the 13th sheet."""
    out = tmp_path / "usd.xlsx"
    done = run("build", "--lang", "ko", "--base", "USD", "--out", str(out), "--sample")
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}\n{done.stderr}"
    assert [(r["base"], r["sample"]) for r in records(done)] == [("USD", True)]
    with opened(out) as wb:
        assert wb["입력"][f"{In.CODE}7"].value == "KRW"  # the won bought with dollars
        assert "모두 일치 (20개)" in str(wb["검증"]["A2"].value)


def test_build_in_english_in_dollars_names_the_sheets_and_the_base(tmp_path: Path) -> None:
    out = tmp_path / "en.xlsx"
    done = run("build", "--lang", "en", "--base", "USD", "--out", str(out))
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}\n{done.stderr}"
    assert [(r["lang"], r["base"]) for r in records(done)] == [("en", "USD")]
    with opened(out) as wb:
        assert wb.sheetnames[:2] == ["Dashboard", "Input"]
        assert wb["App contract"]["C2"].value == "USD"


def test_a_wrong_option_exits_2_with_the_usage_on_stderr() -> None:
    done = run("--no-such-option")
    assert done.returncode == 2
    assert done.stdout == ""
    assert f"usage: {PACKAGE} " in done.stderr
