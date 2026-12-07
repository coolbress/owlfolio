"""No workflow job is skipped with a job-level `if:` (#200).

A skipped check is not counted as green; #197 and #198 each had such a job and were split
into two workflows. A step's `if:` is not a check of its own and is left alone.
"""

from __future__ import annotations

from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
ADVICE = (
    "split the workflow: a skipped check is not counted as green "
    "(워크플로를 나눈다: 건너뛴 검사는 초록으로 셈하지 않는다)"
)


def _workflows(folder: Path) -> list[Path]:
    return sorted([*folder.glob("*.yml"), *folder.glob("*.yaml")])


def _skippable(folder: Path) -> list[str]:
    return [
        f"{path.name}, job {name}: {ADVICE}"
        for path in _workflows(folder)
        for name, job in yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"].items()
        if "if" in job
    ]


def test_no_job_is_skipped_with_if() -> None:
    assert _workflows(WORKFLOWS), f"no workflow found in {WORKFLOWS}"
    found = _skippable(WORKFLOWS)
    assert not found, "\n".join(found)


def test_a_job_with_if_is_named_with_its_file(tmp_path: Path) -> None:
    (tmp_path / "a.yml").write_text(
        "on: push\n"
        "jobs:\n"
        "  plain:\n"
        "    runs-on: x\n"
        "    steps:\n"
        "      - if: failure()\n"
        "        run: a\n"
        "  guarded:\n"
        "    if: github.event_name == 'push'\n"
        "    runs-on: x\n",
        encoding="utf-8",
    )
    (tmp_path / "b.yaml").write_text(
        "on: push\njobs:\n  caller:\n    if: false\n    uses: ./.github/workflows/c.yml\n",
        encoding="utf-8",
    )
    assert _skippable(tmp_path) == [
        f"a.yml, job guarded: {ADVICE}",
        f"b.yaml, job caller: {ADVICE}",
    ]
