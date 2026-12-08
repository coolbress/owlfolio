"""No job a pull request can run is skipped with a job-level `if:` (#200).

A skipped check is not counted as green here; #197 and #198 each had such a job and were
split into two workflows. Looked at: the workflows run on `pull_request` or
`pull_request_target`, and those they call from this repository. A workflow run only on a
push, a tag or a schedule puts no check on a pull request. A step's `if:` is not a check of
its own and is left alone.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
ADVICE = (
    "split the workflow: a skipped check is not counted as green "
    "(워크플로를 나눈다: 건너뛴 검사는 초록으로 셈하지 않는다)"
)
LOCAL = "./.github/workflows/"
# The one job-level `if:` allowed, compared as the whole value: it skips a job when a merged
# or closed pull request's title or description is edited, an event no check is waiting on.
# Temporary: remove this exception and its tests once the template brings the same line
# (coolbress/plinth#1500).
CLOSED_EDIT = (
    "${{ !(github.event.action == 'edited' && github.event.pull_request.state == 'closed') }}"
)


def _on_a_pull_request(workflow: dict[Any, Any]) -> bool:
    # YAML 1.1 reads the bare key `on` as true.
    on = workflow.get(True, workflow.get("on"))
    events = {on} if isinstance(on, str) else set(on or ())
    return bool(events & {"pull_request", "pull_request_target"})


def _skippable(folder: Path) -> list[str]:
    workflows = {
        path.name: yaml.safe_load(path.read_text(encoding="utf-8"))
        for path in [*folder.glob("*.yml"), *folder.glob("*.yaml")]
    }
    waiting = [name for name, workflow in workflows.items() if _on_a_pull_request(workflow)]
    seen: set[str] = set()
    found = []
    while waiting:
        file = waiting.pop()
        if file in seen:
            continue
        seen.add(file)
        for name, job in workflows[file]["jobs"].items():
            if "if" in job and job["if"] != CLOSED_EDIT:
                found.append(f"{file}, job {name}: {ADVICE}")
            if job.get("uses", "").startswith(LOCAL):
                waiting.append(job["uses"].removeprefix(LOCAL))
    return sorted(found)


def _write(folder: Path, name: str, on: str, jobs: str) -> None:
    (folder / name).write_text(f"on: {on}\njobs:\n{jobs}", encoding="utf-8")


GUARDED = "  guarded:\n    if: false\n    runs-on: x\n"


def test_no_job_a_pull_request_runs_is_skipped_with_if() -> None:
    # This repository has such workflows: an empty look would pass without looking.
    assert any(
        _on_a_pull_request(yaml.safe_load(p.read_text(encoding="utf-8")))
        for p in WORKFLOWS.glob("*.yml")
    )
    found = _skippable(WORKFLOWS)
    assert not found, "\n".join(found)


def test_an_if_in_a_pull_request_workflow_is_named_with_its_file(tmp_path: Path) -> None:
    step = "  plain:\n    runs-on: x\n    steps:\n      - if: failure()\n        run: a\n"
    _write(tmp_path, "a.yml", "pull_request", step + GUARDED)
    _write(tmp_path, "b.yaml", "[push, pull_request_target]", GUARDED)
    _write(tmp_path, "c.yml", "{pull_request: {paths: [x]}}", GUARDED)
    assert _skippable(tmp_path) == [
        f"{name}, job guarded: {ADVICE}" for name in ("a.yml", "b.yaml", "c.yml")
    ]


def test_an_if_in_a_workflow_no_pull_request_runs_passes(tmp_path: Path) -> None:
    _write(tmp_path, "push.yml", "{push: {branches: [main]}}", GUARDED)
    _write(tmp_path, "timer.yml", "{schedule: [{cron: '0 0 * * *'}]}", GUARDED)
    assert _skippable(tmp_path) == []


def test_only_the_exact_closed_edit_expression_passes(tmp_path: Path) -> None:
    def job(name: str, condition: str) -> str:
        return f'  {name}:\n    if: "{condition}"\n    runs-on: x\n'

    _write(tmp_path, "exact.yml", "pull_request", job("allowed", CLOSED_EDIT))
    _write(
        tmp_path,
        "open.yml",
        "pull_request",
        job("state", "github.event.pull_request.state == 'open'"),
    )
    _write(tmp_path, "spaced.yml", "pull_request", job("spaced", CLOSED_EDIT.replace("&&", " && ")))
    _write(tmp_path, "bare.yml", "pull_request", job("bare", CLOSED_EDIT[4:-3]))
    assert _skippable(tmp_path) == [
        f"bare.yml, job bare: {ADVICE}",
        f"open.yml, job state: {ADVICE}",
        f"spaced.yml, job spaced: {ADVICE}",
    ]


def test_a_workflow_a_pull_request_workflow_calls_is_looked_at(tmp_path: Path) -> None:
    def calls(name: str) -> str:
        return f"  call:\n    uses: {LOCAL}{name}\n"

    _write(tmp_path, "pr.yml", "pull_request", calls("middle.yml"))
    _write(tmp_path, "middle.yml", "workflow_call", calls("last.yml"))
    _write(tmp_path, "last.yml", "workflow_call", GUARDED)
    _write(tmp_path, "caller.yml", "pull_request", "  far:\n    if: false\n    uses: o/r/x.yml@v\n")
    assert _skippable(tmp_path) == [
        f"caller.yml, job far: {ADVICE}",
        f"last.yml, job guarded: {ADVICE}",
    ]
