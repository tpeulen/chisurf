"""Write what the sweeps opened, clicked and computed as a table a reader can check.

    python test/e2e/coverage_table.py okf/workflows/ui-coverage.md \
        --click <results of the base sweep> --compute <results of the compute variant> \
        --editors <results of the model editor sweep>

Each results folder is a ``CHISURF_E2E_DIR`` (``CHISURF_MODEL_EDITORS_DIR``): one JSON file per tool,
written by the worker that drove it. Only the tables between the markers are replaced; the last
column ("Found, fixed, left") is written by hand and kept, and so is what a sweep that is not given,
or did not open a tool, had found before.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOGUE = ROOT / "test/project/fixtures/scientific_model_catalogue.json"


def _results(folder: Path | None) -> dict[str, dict]:
    if folder is None:
        return {}
    found = {}
    for path in sorted(folder.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        found[str(data.get("plugin") or data.get("case") or path.stem)] = data
    return found


def _rows(text: str) -> dict[str, list[str]]:
    """``{first cell: all cells}`` of every row in the tables between the markers."""
    found = {}
    tables = re.findall(r"<!-- (\w+):start -->\n(.*?)<!-- \1:end -->", text, re.S)
    for line in "".join(rows for _name, rows in tables).splitlines():
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        if len(cells) > 2 and not set(cells[0]) <= {"-", ":"}:
            found[cells[0].strip("`")] = cells
    return found


def _names(entries, limit: int = 6) -> str:
    """The first few controls by their captions, and how many more."""
    names = []
    for entry in entries:
        name = str(entry).split(" / ")[-1].split("##")[0].strip()
        name = re.sub(r"\s+", " ", name.replace("|", "/"))
        if name and name not in names:
            names.append(name)
    more = len(names) - limit
    return ", ".join(names[:limit]) + (f", +{more}" if more > 0 else "")


def _guide(result: dict) -> str:
    if not result:
        return "—"
    if "missing guided tour" in " ".join(result.get("errors") or []):
        return "missing"
    if result.get("tour_completed"):
        return f"to the end ({len(set(result.get('tour_indices') or []))} steps)"
    steps = len(set(result.get("tour_indices") or []))
    return f"first {steps} steps" if steps else "none by design"


def tools(click: dict, compute: dict, notes: dict, before: dict | None = None) -> list[str]:
    """One row per tool; *before* is its old row, for a sweep that did not open the tool now."""
    before = before or {}
    rows = [
        "| Tool | Opened | Clicked | Computed | Guide | Result | Found, fixed, left |",
        "|---|---|---|---|---|---|---|",
    ]
    for tool in sorted(set(click) | set(compute) | set(before)):
        a, b = click.get(tool, {}), compute.get(tool, {})
        old = before.get(tool)
        old_status = old[5].split(" / ") if old else []
        clicked = a.get("clicked") or []
        computed = b.get("computed") or []
        pages = len(b.get("pages") or [])
        statuses = [
            str(r["status"]) if "status" in r else (old_status[i] if i < len(old_status) else "—")
            for i, r in enumerate((a, b))
        ]
        opened = f"{'yes' if a or b else 'no'}{f', {pages} pages' if pages else ''}"
        cells = [
            opened if b or not old else old[1],
            str(len(clicked)) if a or not old else old[2],
            f"{len(computed)}{': ' + _names(computed) if computed else ''}"
            if b or not old
            else old[3],
            _guide(a) if a or not old else old[4],
            " / ".join(statuses),
            notes.get(tool, ""),
        ]
        rows.append(f"| `{tool}` | " + " | ".join(cells) + " |")
    return rows


def editors(results: dict, notes: dict) -> list[str]:
    """One row per catalogued model."""
    rows = [
        "| Model | Fits opened | Controls pressed | Fit run | Result | Found, fixed, left |",
        "|---|---|---|---|---|---|",
    ]
    for case, entry in enumerate(json.loads(CATALOGUE.read_text(encoding="utf-8"))):
        name = entry["configured_path"].split(".")[-1]
        result = results.get(str(case))
        if result is None:
            rows.append(f"| `{name}` | no | — | — | — | {notes.get(name, '')} |")
            continue
        fits = result["fits"]
        pressed = [p for fit in fits for p in fit["pressed"]]
        run = sum(1 for fit in fits if fit.get("chi2r") is not None)
        bad = len(result["errors"]) + sum(len(fit["errors"]) for fit in fits)
        rows.append(
            f"| `{name}` | {len(fits)} | {len(pressed)}: {_names(pressed)} | {run} of {len(fits)} "
            f"| {'passed' if not bad else f'{bad} errors'} | {notes.get(name, '')} |"
        )
    return rows


def replace(text: str, marker: str, rows: list[str]) -> str:
    """*text* with the lines between the *marker* comments replaced by *rows*."""
    start, end = f"<!-- {marker}:start -->", f"<!-- {marker}:end -->"
    head, rest = text.split(start, 1)
    _old, tail = rest.split(end, 1)
    return head + start + "\n" + "\n".join(rows) + "\n" + end + tail


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("page", type=Path)
    parser.add_argument("--click", type=Path)
    parser.add_argument("--compute", type=Path)
    parser.add_argument("--editors", type=Path)
    options = parser.parse_args()
    text = options.page.read_text(encoding="utf-8")
    known = _rows(text)
    notes = {name: cells[-1] for name, cells in known.items()}
    click, compute = _results(options.click), _results(options.compute)
    if click or compute:
        table = re.search(r"<!-- tools:start -->\n.*?<!-- tools:end -->", text, re.S)
        before = {k: v for k, v in _rows(table.group(0)).items() if k != "Tool"} if table else {}
        text = replace(text, "tools", tools(click, compute, notes, before))
    if options.editors:
        text = replace(text, "editors", editors(_results(options.editors), notes))
    options.page.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
