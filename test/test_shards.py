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


@pytest.mark.timing
def test_a_test_that_measures_time_runs_without_the_coverage_tracer(request):
    """The root conftest marks it for pytest-cov: every CI group runs under ``--cov``."""
    assert request.node.get_closest_marker("no_cover") is not None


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


#: The hooks of the repository's conftest.py that a shard needs, for a tree of its own.
_CONFTEST = """
import importlib.util, pathlib

def load(name):
    path = pathlib.Path(__file__).parent / "test" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def pytest_addoption(parser):
    parser.addoption("--shard")

def pytest_configure(config):
    config.pluginmanager.register(load("resource_guard"), "guard")
    config.pluginmanager.register(load("shards").Shard(config.getoption("--shard")))
"""


def _run_shard(root, tests: dict[str, str], groups: int, extra: tuple[str, ...] = ()):
    """``shards.py run``, and with *extra* also ``shards.py extra``, over *tests* in the tree *root*: exit code, output, folder of reports."""
    (root / "test").mkdir(parents=True)
    (root / "pytest.ini").write_text("[pytest]\n")
    (root / "conftest.py").write_text(_CONFTEST)
    for name in ("shards.py", "resource_guard.py", "resource_watchdog.py", "private_sources.py"):
        source = (ROOT / "test" / name).read_text(encoding="utf-8")
        (root / "test" / name).write_text(source, encoding="utf-8")
    for name, body in tests.items():
        (root / "test" / name).write_text(body)
    out = subprocess.run(
        [sys.executable, "test/shards.py", "run", "--shard", "1/1", "--groups", str(groups)]
        + ["-q", "-p", "no:cacheprovider"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if extra:
        out = subprocess.run(
            [sys.executable, "test/shards.py", "extra", *extra, "-q", "-p", "no:cacheprovider"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=300,
        )
    reports = root / "reports" / "junit-linux-1"
    reports.parent.mkdir()
    (root / "junit").rename(reports)
    return out.returncode, out.stdout + out.stderr, reports.parent


def test_a_part_runs_in_several_processes(tmp_path):
    body = "import os\ndef test_it():\n    open(f'pid-{os.getpid()}', 'w').close()\n"
    code, out, reports = _run_shard(tmp_path / "t", {f"test_{i}.py": body for i in range(4)}, 2)
    assert code == 0, out
    assert len(list((tmp_path / "t").glob("pid-*"))) == 2
    table, parts, failed = shards.summary(reports)
    assert (parts, failed) == (1, 0) and "| linux-1 | 4 | 0 | 0 |" in table


def test_a_killed_group_is_a_failure_and_the_others_still_run(tmp_path):
    ends = "import os\ndef test_first():\n    pass\ndef test_kills():\n    os._exit(137)\n"
    tests = {"test_a.py": ends, "test_b.py": "def test_b():\n    pass\n"}
    code, out, reports = _run_shard(tmp_path / "t", tests, 2)
    assert code == 1 and "ok     group 2 (2/2)" in out, out
    table, _, failed = shards.summary(reports)
    assert failed == 1
    assert (
        "pytest ended with 137 and left no report; last finished: test/test_a.py::test_first"
        in table
    )
    assert "| linux-1 | 2 | 1 | 0 |" in table  # test_b and the error in the place of test_a's


def test_an_extra_process_adds_its_report_to_those_of_the_part(tmp_path):
    slow = "import pytest\n@pytest.mark.slow\ndef test_slow():\n    {}\n"
    tests = {"test_a.py": "def test_a():\n    pass\n", "test_b.py": slow.format("pass")}
    more = ("browser", "-m", "slow", "test/test_b.py", "--shard", "1/1")
    code, out, reports = _run_shard(tmp_path / "t", tests, 1, more)
    assert code == 0, out
    table, parts, failed = shards.summary(reports)
    assert (parts, failed) == (1, 0) and "| linux-1 | 3 | 0 | 0 |" in table  # a and b, then b

    tests["test_b.py"] = slow.format("import os; os._exit(137)")
    code, out, reports = _run_shard(tmp_path / "u", tests, 0, more)
    assert code == 137
    assert "browser` pytest ended with 137 and left no report" in shards.summary(reports)[0]


def test_an_extra_process_that_selects_nothing_is_a_failure(tmp_path):
    more = ("browser", "-m", "slow", "test/test_a.py", "--shard", "1/1")
    code, out, _ = _run_shard(tmp_path / "t", {"test_a.py": "def test_a():\n    pass\n"}, 1, more)
    assert code == 5, out


def test_a_group_without_a_selected_test_is_no_failure(tmp_path):
    code, out, _ = _run_shard(tmp_path / "t", {"test_a.py": "def test_a():\n    pass\n"}, 2)
    assert code == 0 and "exit 5" in out, out


def test_the_shard_task_selects_what_the_test_task_selects():
    import tomllib

    tasks = tomllib.loads((ROOT / "pixi.toml").read_text(encoding="utf-8"))["tasks"]
    prefix = "python test/shards.py run "
    assert tasks["test-shard"]["cmd"].removeprefix(prefix) == tasks["test"]["cmd"].removeprefix(
        "pytest "
    )
