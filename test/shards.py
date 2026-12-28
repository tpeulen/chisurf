"""``pytest --shard K/N``: run one of N parts of the tree, split by file and balanced by duration.

The whole selection takes hours in one process, longer than a CI job may run. Every shard is given
the same file list, sorted by the seconds in ``test/test_durations.json`` (a file without an entry
counts as the median), and takes each file in turn into the part with the least work. So the parts
need no agreement among the jobs, no file is in two of them, and none is left out: a test file the
list does not know is run by every shard rather than by none. Markers select as before.

A CI job runs its part in several pytest processes, one after another (the pixi task
``test-shard``): the memory a test keeps is returned with its process, and a process that is
killed takes only its own tests with it::

    python test/shards.py run --shard K/N --groups G [--cov=chisurf] <pytest arguments>

Each group writes ``junit/<number>.xml``. Until pytest has written it, that file holds one
error, so a group that was killed, or never started, is a failure in the summary.

Tests that no shard selects (marked slow) and one system is enough for follow in a process of
their own, with a report beside those of the groups::

    python test/shards.py extra NAME <pytest arguments>

Refresh the durations from the JUnit files that CI uploads::

    python test/shards.py junit-*/**/*.xml
"""

from __future__ import annotations

import functools
import json
import os
import pathlib
import shutil
import statistics
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
DURATIONS = ROOT / "test" / "test_durations.json"
#: ``testpaths`` and ``norecursedirs`` of pyproject.toml
ROOTS = ("test", "chisurf")
SKIPPED = {"build_tools", "modules", "repro", "manual", "benchmarks", "renders", "__pycache__"}
SKIPPED_TREE = "cookiecutter-chisurf-plugin"


def files() -> list[str]:
    """Every test file below the test paths, relative to the repository, sorted."""
    found = set()
    for root in ROOTS:
        for pattern in ("test_*.py", "*_test.py"):
            for path in (ROOT / root).rglob(pattern):
                parts = path.relative_to(ROOT).parts
                if not SKIPPED.intersection(parts) and SKIPPED_TREE not in parts:
                    found.add("/".join(parts))
    return sorted(found)


def split(names: list[str], count: int, seconds: dict[str, float]) -> list[list[str]]:
    """*names* in *count* parts of about equal duration; the same answer in every process."""
    default = statistics.median(seconds.values()) if seconds else 1.0
    parts: list[list[str]] = [[] for _ in range(count)]
    load = [0.0] * count
    for name in sorted(names, key=lambda n: (-seconds.get(n, default), n)):
        k = min(range(count), key=lambda i: (load[i], i))
        parts[k].append(name)
        load[k] += seconds.get(name, default)
    return [sorted(p) for p in parts]


def durations() -> dict[str, float]:
    """Seconds per test file, as last recorded."""
    return json.loads(DURATIONS.read_text(encoding="utf-8")) if DURATIONS.is_file() else {}


def parse(text: str) -> tuple[int, int]:
    """``"2/8"`` as ``(2, 8)``."""
    k, _, n = text.partition("/")
    if not (k.isdigit() and n.isdigit() and 1 <= int(k) <= int(n)):
        raise ValueError(f"--shard takes K/N with 1 <= K <= N, not {text!r}")
    return int(k), int(n)


class Shard:
    """The pytest plugin: ignores the files of the other parts before they are imported."""

    def __init__(self, text: str) -> None:
        self.k, self.n = parse(text)
        parts = split(files(), self.n, durations())
        self.mine = set(parts[self.k - 1])
        self.others = {name for i, part in enumerate(parts) if i != self.k - 1 for name in part}

    def pytest_report_header(self) -> str:
        """One line at the top of the log."""
        return f"shard {self.k}/{self.n}: {len(self.mine)} of {len(self.mine | self.others)} files"

    def pytest_ignore_collect(self, collection_path: pathlib.Path) -> bool | None:
        """True for a file of another shard."""
        return True if self._name(collection_path) in self.others else None

    @staticmethod
    @functools.cache
    def _name(path: pathlib.Path) -> str:
        try:
            return path.resolve().relative_to(ROOT).as_posix()
        except ValueError:
            return ""


def record(paths: list[str]) -> dict[str, float]:
    """Seconds per file from JUnit reports; files that were not in them keep their number."""
    import xml.etree.ElementTree as ET

    new: dict[str, float] = {}
    known = files()
    modules = {name[: -len(".py")].replace("/", "."): name for name in known}
    for path in paths:
        for case in ET.parse(path).getroot().iter("testcase"):
            dotted = case.get("classname", "")
            while dotted and dotted not in modules:  # Module.Class -> Module
                dotted = dotted.rpartition(".")[0]
            if dotted:
                name = modules[dotted]
                new[name] = new.get(name, 0.0) + float(case.get("time", 0.0))
    out = {n: s for n, s in durations().items() if n in set(known)}
    out.update({n: round(s, 1) for n, s in new.items()})
    return dict(sorted(out.items()))


def summary(folder: pathlib.Path) -> tuple[str, int, int]:
    """Markdown of the reports below *folder* (one folder per part, one file per group), the
    number of parts, the number of failed tests."""
    import xml.etree.ElementTree as ET

    lines = ["| part | tests | failed | skipped | minutes |", "|---|---|---|---|---|"]
    failures: list[str] = []
    reports: dict[str, list] = {}
    for path in sorted(folder.rglob("*.xml")):
        part = path.relative_to(folder).parts[0].removeprefix("junit-")
        reports.setdefault(part, []).extend(ET.parse(path).getroot().iter("testcase"))
    for part, cases in reports.items():
        bad = [c for c in cases if c.find("failure") is not None or c.find("error") is not None]
        skipped = sum(c.find("skipped") is not None for c in cases)
        minutes = sum(float(c.get("time", 0.0)) for c in cases) / 60.0
        lines.append(f"| {part} | {len(cases)} | {len(bad)} | {skipped} | {minutes:.1f} |")
        for case in bad:
            found = case.find("failure")
            found = case.find("error") if found is None else found
            why = str(found.get("message", "")).split("\n")[0][:200]
            failures.append(f"- {part}: `{case.get('classname')}::{case.get('name')}` {why}")
    if failures:
        lines += ["", f"{len(failures)} failed:", "", *failures]
    return "\n".join(lines), len(reports), len(failures)


def _no_report(path: pathlib.Path, part: str, why: str) -> None:
    """Write *path* as the report of a group that has none: one error that says *why*."""
    from xml.sax.saxutils import quoteattr

    path.write_text(
        f'<testsuites><testsuite name="pytest" tests="1" errors="1"><testcase classname="shard" '
        f"name={quoteattr(part)}><error message={quoteattr(why)}/></testcase></testsuite></testsuites>\n",
        encoding="utf-8",
    )


def _last_test(log: pathlib.Path) -> str:
    """The last test ``test/resource_guard.py`` saw finish."""
    import csv

    if not log.is_file():
        return "none"
    with log.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    return rows[-1][0] if len(rows) > 1 else "none"


def _pytest(arguments: list[str], env: dict[str, str]) -> int:
    """Run pytest and return its exit code; what it prints is shown without the code of private
    packages (``test/private_sources.py``) if there are any."""
    command = [sys.executable, "-m", "pytest", *arguments]
    if not env.get("CHISURF_PRIVATE_SOURCES"):
        return subprocess.run(command, env=env).returncode
    sys.path.insert(0, str(ROOT / "test"))
    import private_sources

    shown = private_sources.Filter()
    with subprocess.Popen(
        command,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
    ) as process:
        for line in process.stdout:
            if shown.shows(line):
                print(line, end="", flush=True)
    return process.returncode


def _reported(arguments: list[str], report: pathlib.Path, part: str) -> int:
    """Run pytest with *report* as its JUnit file, which says so when pytest left none; its exit code."""
    log = report.with_name(f"{report.stem}-resources.csv")
    written = report.with_suffix(".part")
    code = _pytest(
        [*arguments, f"--junitxml={written}"],
        {**os.environ, "CHISURF_TEST_RESOURCE_LOG": str(log.resolve())},
    )
    if written.is_file():
        written.replace(report)
    else:
        why = f"pytest ended with {code} and left no report; last finished: {_last_test(log)}"
        _no_report(report, part, why)
    return code


def extra(argv: list[str], folder: pathlib.Path = pathlib.Path("junit")) -> int:
    """Run the pytest arguments after the name in one process; its exit code.

    Unlike in a group, no test selected is a failure: the files are named one by one.
    """
    name, *arguments = argv
    folder.mkdir(exist_ok=True)
    return _reported(arguments, folder / f"{name}.xml", name)


def run(argv: list[str], folder: pathlib.Path = pathlib.Path("junit")) -> int:
    """Run part K of N in *groups* pytest processes; 1 when one of them failed.

    The groups are parts of the N * G split, so every file still runs exactly once.
    """
    import argparse

    parser = argparse.ArgumentParser(prog="shards.py run", allow_abbrev=False)
    parser.add_argument("--shard", required=True, type=parse, metavar="K/N")
    parser.add_argument("--groups", type=int, default=1)
    parser.add_argument("--cov", default=None, help="package to measure the coverage of")
    args, pytest_args = parser.parse_known_args(argv)
    (k, n), groups = args.shard, args.groups
    parts = [f"{(k - 1) * groups + i}/{n * groups}" for i in range(1, groups + 1)]
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    reports = [folder / f"{i}.xml" for i in range(1, groups + 1)]
    for part, report in zip(parts, reports):
        _no_report(report, part, "the group was not run")
    if args.cov:  # one data file, added to by every group
        pytest_args += [f"--cov={args.cov}", "--cov-append", "--cov-report="]
        subprocess.run([sys.executable, "-m", "coverage", "erase"], check=False)
        # The first measurement file a computer writes parses the mmCIF dictionaries: 3 s, but
        # five times that and more under the coverage tracer, inside whichever test comes first.
        subprocess.run([sys.executable, "-m", "chisurf.core.support.vocabulary"], check=False)
    lines = []
    for i, (part, report) in enumerate(zip(parts, reports), start=1):
        print(f"::group::pytest --shard {part} (group {i} of {groups})", flush=True)
        start = time.monotonic()
        code = _reported([*pytest_args, "--shard", part], report, part)
        print("::endgroup::", flush=True)
        minutes = (time.monotonic() - start) / 60
        # 5: no test selected, which is what a group of unselected files gives
        lines.append((code not in (0, 5), f"group {i} ({part}): exit {code}, {minutes:.1f} min"))
    if args.cov:
        for how in ("xml", "report"):
            subprocess.run([sys.executable, "-m", "coverage", how], check=False)
    print("\n".join(("FAILED " if bad else "ok     ") + text for bad, text in lines), flush=True)
    return int(any(bad for bad, _ in lines))


def main(argv: list[str]) -> int:
    """Refresh the durations, or (``--summary``) write the table of a CI run."""
    import argparse

    if argv[:1] == ["run"]:
        return run(argv[1:])
    if argv[:1] == ["extra"]:
        return extra(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("reports", nargs="*", help="JUnit files to take the durations from")
    parser.add_argument("--summary", type=pathlib.Path, help="folder of the reports of a CI run")
    parser.add_argument("--expect", type=int, default=0, help="reports a complete run has")
    parser.add_argument("--result", default="success", help="result of the test jobs")
    args = parser.parse_args(argv)
    if args.summary is None:
        text = json.dumps(record(args.reports), indent=0)
        DURATIONS.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {DURATIONS}")
        return 0
    table, reports, failed = summary(args.summary)
    print(table)
    if reports < args.expect:
        print(f"\n{args.expect - reports} of {args.expect} parts left no report.")
    return int(bool(failed) or reports < args.expect or args.result != "success")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
