"""``--shard K/N`` neither loses a test file nor runs one twice (``test/shards.py``)."""

import importlib.util
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("shards_under_test", ROOT / "test" / "shards.py")
shards = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(shards)


@pytest.mark.parametrize("count", [1, 3, 8])
def test_the_parts_are_the_whole_tree_once(count):
    names = shards.files()
    parts = shards.split(names, count, shards.durations())
    assert sorted(name for part in parts for name in part) == names
    assert "test/test_shards.py" in names
    assert not [n for n in names if "cookiecutter-chisurf-plugin" in n or "/repro/" in n]


def test_the_parts_take_about_the_same_time():
    seconds = {f"test_{i}.py": float(1 + i % 7) for i in range(200)}
    parts = shards.split([*seconds, "test_new.py"], 4, seconds)
    load = [sum(seconds.get(n, 4.0) for n in part) for part in parts]
    assert max(load) - min(load) <= 7


def test_a_file_the_list_does_not_know_runs_in_every_shard(tmp_path):
    shard = shards.Shard("1/2")
    assert shard.pytest_ignore_collect(ROOT / next(iter(sorted(shard.others)))) is True
    assert shard.pytest_ignore_collect(ROOT / next(iter(sorted(shard.mine)))) is None
    assert shard.pytest_ignore_collect(tmp_path / "test_other.py") is None


@pytest.mark.parametrize("text", ["0/2", "3/2", "1", "a/b", "1/0"])
def test_a_wrong_shard_is_refused(text):
    with pytest.raises(ValueError, match="K/N"):
        shards.parse(text)


def test_pytest_collects_only_its_part():
    """Every file of two directories is collected by exactly one of the two shards.

    (A file named on the command line is always collected: pytest does not ask for those.)
    """
    seen: list[set[str]] = []
    for k in (1, 2):
        out = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"]
            + ["--shard", f"{k}/2", "test/docs", "test/plugins"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert out.returncode in (0, 5), out.stdout[-2000:] + out.stderr[-2000:]
        seen.append({line.split("::")[0] for line in out.stdout.splitlines() if "::" in line})
    expected = {n for n in shards.files() if n.startswith(("test/docs/", "test/plugins/"))}
    assert not seen[0] & seen[1]
    assert seen[0] and seen[1] and seen[0] | seen[1] <= expected


def test_the_summary_names_failures_and_missing_parts(tmp_path, capsys):
    folder = tmp_path / "junit-linux-1"
    folder.mkdir()
    (folder / "junit.xml").write_text(
        '<testsuites><testsuite><testcase classname="test.test_shards" name="a" time="60"/>'
        '<testcase classname="test.test_shards" name="b" time="3"><failure message="no&#10;x"/>'
        "</testcase></testsuite></testsuites>"
    )
    assert shards.main(["--summary", str(tmp_path), "--expect", "2"]) == 1
    out = capsys.readouterr().out
    assert "| linux-1 | 2 | 1 | 0 | 1.1 |" in out and "`test.test_shards::b` no\n" in out
    assert "1 of 2 parts left no report" in out
    assert shards.record([str(folder / "junit.xml")])["test/test_shards.py"] == 63.0
