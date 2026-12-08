"""`scripts/build_templates.py`: the templates Pages serves, and the index beside them (#159).

The builds themselves are not run here: `owlfolio build` has its own tests. A stand-in
records what the script asks `owlfolio` to do, so this does not show that `owlfolio build`
takes those arguments; `pages / build` runs the script for real.
"""

from __future__ import annotations

import importlib.util
import json
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

from owlfolio.sheet.sheets import contract

ROOT = Path(__file__).resolve().parents[1]


def _script() -> ModuleType:
    path = ROOT / "scripts" / "build_templates.py"
    spec = importlib.util.spec_from_file_location("build_templates", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Owlfolio:
    """Answers `layout --json` with a version, and writes an empty file for each build."""

    def __init__(self, version: int = 8, names: dict[str, object] | None = None) -> None:
        self.version = version
        self.names = names or {}
        self.builds: list[list[str]] = []

    def __call__(self, args: Sequence[str]) -> str:
        if list(args) == ["layout", "--json"]:
            return json.dumps({"version": self.version, "names": self.names})
        self.builds.append(list(args))
        Path(args[args.index("--out") + 1]).write_bytes(b"")
        return ""


def _app_contract(tmp_path: Path, version: int) -> Path:
    path = tmp_path / "contract.json"
    path.write_text(json.dumps({"version": version, "names": {}}), encoding="utf-8")
    return path


def test_the_four_templates_and_their_index(tmp_path: Path) -> None:
    out, owlfolio = tmp_path / "templates", Owlfolio()
    argv = ["--out", str(out), "--commit", "abc123"]
    _script().main([*argv, "--app-contract", str(_app_contract(tmp_path, 8))], owlfolio)

    names = {f"owlfolio-{lang}-{base}.xlsx" for lang in ("ko", "en") for base in ("KRW", "USD")}
    assert {p.name for p in out.iterdir()} == names | {"index.json"}
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert index == {
        "templates": [
            {
                "lang": lang,
                "base": base,
                "file": f"owlfolio-{lang}-{base}.xlsx",
                "contractVersion": 8,
                "commit": "abc123",
            }
            for lang in ("ko", "en")
            for base in ("KRW", "USD")
        ]
    }
    # Each file is the blank build of the language and base in its name.
    assert owlfolio.builds == [
        [
            "build",
            "--lang",
            lang,
            "--base",
            base,
            "--out",
            str(out / f"owlfolio-{lang}-{base}.xlsx"),
        ]
        for lang in ("ko", "en")
        for base in ("KRW", "USD")
    ]


def test_the_release_notes_name_both_contract_versions(tmp_path: Path) -> None:
    out, notes = tmp_path / "templates", tmp_path / "notes.md"
    argv = ["--out", str(out), "--commit", "abc123", "--notes", str(notes)]
    _script().main([*argv, "--app-contract", str(_app_contract(tmp_path, 8))], Owlfolio())

    assert notes.read_text(encoding="utf-8") == (
        "Blank owlfolio templates. Pick the file by language (ko, en) and base currency "
        "(KRW, USD), then in Google Sheets: File > Import > Upload.\n"
        "\n"
        "- Contract version of these workbooks: 8\n"
        "- Contract version the app reads: 8\n"
    )


def test_another_contract_version_in_the_app_stops_before_any_build(tmp_path: Path) -> None:
    out, owlfolio = tmp_path / "templates", Owlfolio(version=9)
    argv = ["--out", str(out), "--commit", "abc123"]
    with pytest.raises(SystemExit) as stopped:
        _script().main([*argv, "--app-contract", str(_app_contract(tmp_path, 8))], owlfolio)

    assert "version 9" in str(stopped.value)
    assert "version 8" in str(stopped.value)
    assert owlfolio.builds == []
    assert not out.exists()


def test_an_app_contract_older_than_the_layout_stops_before_any_build(tmp_path: Path) -> None:
    # Same version, but the template has a name the app's list lacks (#164).
    name = {"about": "a value", "app": "read", "rows": 1, "cols": 1}
    out, owlfolio = tmp_path / "templates", Owlfolio(names={"owl_new": name})
    argv = ["--out", str(out), "--commit", "abc123"]
    with pytest.raises(SystemExit) as stopped:
        _script().main([*argv, "--app-contract", str(_app_contract(tmp_path, 8))], owlfolio)

    assert "older than `owlfolio layout --json`" in str(stopped.value)
    assert owlfolio.builds == []
    assert not out.exists()


def test_the_real_command_answers_the_version() -> None:
    run = _script().owlfolio
    assert json.loads(run(["layout", "--json"]))["version"] == contract.CONTRACT_VERSION


def test_the_app_contract_is_what_the_layout_prints() -> None:
    # Every name with read or write, rows and columns, in the app (#164).
    app = (ROOT / "app" / "contract.json").read_text(encoding="utf-8")
    assert app == _script().owlfolio(["layout", "--json"])
    assert json.loads(app)["version"] == contract.CONTRACT_VERSION
