"""``pytest --shard K/N``: run one of N parts of the tree, split by file and balanced by duration.

The whole selection takes hours in one process, longer than a CI job may run. Every shard is given
the same file list, sorted by the seconds in ``test/test_durations.json`` (a file without an entry
counts as the median), and takes each file in turn into the part with the least work. So the parts
need no agreement among the jobs, no file is in two of them, and none is left out: a test file the
list does not know is run by every shard rather than by none. Markers select as before.

Refresh the durations from the JUnit files that CI uploads::

    python test/shards.py junit-*/**/*.xml
"""

from __future__ import annotations

import functools
import json
import pathlib
import statistics
import sys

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
    """Markdown of all reports below *folder*, the number of reports, the number of failed tests."""
    import xml.etree.ElementTree as ET

    lines = ["| part | tests | failed | skipped | minutes |", "|---|---|---|---|---|"]
    failures: list[str] = []
    reports = sorted(folder.rglob("*.xml"))
    for path in reports:
        cases = list(ET.parse(path).getroot().iter("testcase"))
        bad = [c for c in cases if c.find("failure") is not None or c.find("error") is not None]
        skipped = sum(c.find("skipped") is not None for c in cases)
        minutes = sum(float(c.get("time", 0.0)) for c in cases) / 60.0
        part = path.parent.name.removeprefix("junit-")
        lines.append(f"| {part} | {len(cases)} | {len(bad)} | {skipped} | {minutes:.1f} |")
        for case in bad:
            found = case.find("failure")
            found = case.find("error") if found is None else found
            why = str(found.get("message", "")).split("\n")[0][:200]
            failures.append(f"- {part}: `{case.get('classname')}::{case.get('name')}` {why}")
    if failures:
        lines += ["", f"{len(failures)} failed:", "", *failures]
    return "\n".join(lines), len(reports), len(failures)


def main(argv: list[str]) -> int:
    """Refresh the durations, or (``--summary``) write the table of a CI run."""
    import argparse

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
