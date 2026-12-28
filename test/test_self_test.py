"""``python -m chisurf --self-test`` finds what an installer lost, and installers lose nothing."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

import pytest

from chisurf.startup import self_test

ROOT = Path(__file__).resolve().parents[1]


def test_every_tool_with_an_example_is_asked():
    names = self_test.demo_modules()
    assert "chisurf.plugins.modelling.fret.demo" in names
    assert "chisurf.core.experiments.fcs.demo" in names
    assert len(names) > 60 and not [n for n in names if ".test" in n]


@pytest.mark.parametrize(
    "check",
    [c for c in self_test.checks() if not c[0].startswith("example ")],
    ids=lambda c: c[0],
)
def test_the_checks_pass_in_a_whole_program(check, tmp_path):
    label, call = check
    assert call(tmp_path)


def test_a_missing_example_file_fails_the_run(tmp_path, monkeypatch, capsys):
    from chisurf.plugins.traj import demo_data

    monkeypatch.setattr(demo_data, "TRAJECTORY", tmp_path / "gone.dcd")
    name = "chisurf.plugins.traj.traj_align.demo"
    calls = [
        ("example traj_align", lambda folder: self_test.check_example(name, folder)),
        ("next", lambda folder: "fine"),
    ]
    monkeypatch.setattr(self_test, "checks", lambda: calls)
    assert self_test.run() == 1
    said = capsys.readouterr().out
    assert "FAILED example traj_align" in said and "gone.dcd" in said
    assert "ok     next" in said and "1 checks failed: example traj_align" in said


def test_a_data_folder_that_is_not_found_fails_the_run(monkeypatch, capsys):
    """IMP.bff did not find a folder on Windows: importing it worked, rotamer dyes did not."""
    import IMP.bff

    def lookup(name):
        raise OSError(f"Unable to find data file {name}")

    monkeypatch.setattr(IMP.bff, "get_data_path", lookup)
    chosen = [c for c in self_test.checks() if c[0] in ("packages", "structure data")]
    monkeypatch.setattr(self_test, "checks", lambda: chosen)
    assert self_test.run() == 1
    said = capsys.readouterr().out
    assert "ok     packages" in said and "1 checks failed: structure data" in said


def test_the_command_line_ends_with_the_result(monkeypatch):
    monkeypatch.setattr(self_test, "run", lambda: 1)
    monkeypatch.setattr(sys, "argv", ["chisurf", "--self-test"])
    with pytest.raises(SystemExit) as ended:
        runpy.run_module("chisurf", run_name="__main__")
    assert ended.value.code == 1


def test_the_installer_removes_no_folder_the_program_reads(tmp_path):
    from build_tools import build_installer

    package = tmp_path / "chisurf" / "plugins" / "tool"
    for folder in ("examples", "tests", "test"):
        (package / folder).mkdir(parents=True)
        (package / folder / "data.pdb").write_text("x", encoding="utf-8")
    build_installer._strip_chisurf_payload(tmp_path)
    assert [p.name for p in package.iterdir()] == ["examples"]


def test_every_installer_job_runs_the_self_test():
    workflow = (ROOT / ".github/workflows/pixi-ci.yml").read_text(encoding="utf-8")
    assert workflow.count("--self-test\n") == 3
