"""Cross-references in the documentation must resolve.

Three kinds of link carry the documentation's connective tissue, and all three
fail silently: Sphinx emits a warning a full build buries, and the in-application
help browser renders a dead link as plain text. A reader sees a phrase that
looks like a reference to something and simply cannot follow it.

- ``{cite}`key```   -> an entry in docs/references/bibliography.yaml
- ``{ref}`anchor``` -> an ``(anchor)=`` target or ``:name:`` defined by some page
- ``{doc}`/path```  -> a page that exists on disk
"""

from __future__ import annotations

import pathlib
import re

import yaml

REPO = pathlib.Path(__file__).resolve().parent.parent
DOCS = REPO / "docs"
SKIP = ("_build", "_old_manual", "_ext")

CITE = re.compile(r"\{cite\}`([^`\n]+)`")
REF = re.compile(r"\{ref\}`([^`\n]+)`")
DOC = re.compile(r"\{doc\}`([^`\n]+)`")
ANCHOR = re.compile(r"^\(([A-Za-z0-9_.:-]+)\)=", re.M)
#: A directive's ``:name:`` option names a figure or equation; Sphinx and the
#: help browser's cross-reference resolver (``plugins/core/help/api/xref.py``)
#: both accept it as a ``{ref}`` target.
NAMED = re.compile(r"^[ \t]*:name:[ \t]*([A-Za-z0-9_.:-]+)[ \t]*$", re.M)

#: Used in documentation-maintenance prose as a literal example of the syntax,
#: not as a citation of a work named "key".
LITERAL_EXAMPLES = {"key"}

#: Targets Sphinx generates itself, which no page declares.
BUILTIN_TARGETS = {"genindex", "modindex", "search"}

#: A bare "/" appears on the maintenance page as an illustration of the role,
#: not as a link to anything.
LITERAL_DOC_TARGETS = {"/"}


def _pages():
    for path in sorted(DOCS.rglob("*.md")):
        if any(p in path.parts for p in SKIP):
            continue
        yield path, path.read_text(encoding="utf-8", errors="replace")
    for path in sorted(DOCS.rglob("*.rst")):
        if any(p in path.parts for p in SKIP):
            continue
        yield path, path.read_text(encoding="utf-8", errors="replace")


def _target_text(raw: str) -> str:
    """``{ref}`shown text <anchor>``` -> ``anchor``; otherwise unchanged."""
    match = re.search(r"<([^>]+)>\s*$", raw.strip())
    return (match.group(1) if match else raw).strip()


def test_every_citation_resolves():
    """A {cite} key names an entry in the bibliography."""
    bib = set(yaml.safe_load((DOCS / "references" / "bibliography.yaml").read_text()))
    bad = []
    for path, text in _pages():
        for m in CITE.finditer(text):
            for key in (k.strip() for k in m.group(1).split(",")):
                if key and key not in bib and key not in LITERAL_EXAMPLES:
                    bad.append(f"{path.relative_to(REPO).as_posix()}: {{cite}}`{key}`")
    assert not bad, "citations with no bibliography entry:\n" + "\n".join(sorted(set(bad)))


def test_bibliography_numbers_survive_yaml():
    """Volume and page fields are text: an unquoted ``022001`` is YAML octal.

    PyYAML reads a leading-zero integer as octal, so an article number
    ``022001`` rendered as page ``9217`` on the Literature page.
    """
    raw = (DOCS / "references" / "bibliography.yaml").read_text(encoding="utf-8")
    bad = re.findall(r"^\s+(?:pages|volume|issue): 0\d+\s*$", raw, flags=re.M)
    assert not bad, "quote these leading-zero numbers:\n" + "\n".join(bad)


def test_every_ref_resolves():
    """A {ref} names an anchor some page actually defines."""
    anchors = set()
    for _, text in _pages():
        anchors.update(ANCHOR.findall(text))
        anchors.update(NAMED.findall(text))
    bad = []
    for path, text in _pages():
        for m in REF.finditer(text):
            target = _target_text(m.group(1))
            if target and target not in anchors and target not in BUILTIN_TARGETS:
                bad.append(f"{path.relative_to(REPO).as_posix()}: {{ref}}`{target}`")
    assert not bad, "references to undefined anchors:\n" + "\n".join(sorted(set(bad)))


def test_every_doc_link_resolves():
    """A {doc} names a page that is on disk."""
    bad = []
    for path, text in _pages():
        for m in DOC.finditer(text):
            target = _target_text(m.group(1))
            if not target or target in LITERAL_DOC_TARGETS:
                continue
            base = DOCS / target.lstrip("/") if target.startswith("/") else path.parent / target
            if not (base.with_suffix(".md").exists() or base.with_suffix(".rst").exists()):
                bad.append(f"{path.relative_to(REPO).as_posix()}: {{doc}}`{target}`")
    assert not bad, "links to pages that do not exist:\n" + "\n".join(sorted(set(bad)))


def _markup_sphinx_prints_as_text(text: str) -> list[str]:
    """Lines whose markup the HTML site shows literally, without a build warning."""
    found, code, in_math = [], False, False
    lines = text.split("\n")
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("```"):
            code = not code
        if code:
            continue
        if re.match(r"#{1,6} .*\{#[-\w]+\}\s*$", line):
            found.append(f"{i + 1}: heading anchor {{#...}}; write (label)= above the heading")
        if line[:1].isspace() and stripped.startswith("$$"):
            before = lines[i - 1].strip() if i else ""
            after = lines[i + 1].strip() if i + 1 < len(lines) else ""
            opens, one_line = not in_math, stripped.count("$$") == 2
            if (opens and before) or ((one_line or not opens) and after):
                found.append(f"{i + 1}: $$ in a list item needs a blank line before and after")
            in_math = opens and not one_line
    return found


def test_no_markup_is_printed_as_text():
    """``{#id}`` on a heading and ``$$`` glued to list text appear verbatim on the HTML site."""
    bad = [
        f"{page.relative_to(DOCS)}:{problem}"
        for page in sorted(DOCS.rglob("*.md"))
        if "_old_manual" not in page.parts
        for problem in _markup_sphinx_prints_as_text(page.read_text(encoding="utf-8"))
    ]
    assert not bad, "\n".join(bad)


def test_the_markup_check_can_fail():
    assert _markup_sphinx_prints_as_text("## Title {#here}\n")
    assert _markup_sphinx_prints_as_text("- text\n  $$a$$\n  more\n")
    assert _markup_sphinx_prints_as_text("- text\n\n  $$\n  a\n  $$\n  more\n")
    assert not _markup_sphinx_prints_as_text("- text\n\n  $$\n  a\n  $$\n\n  more\n")


def _rows_with_the_wrong_number_of_cells(text: str) -> list[str]:
    """Table rows an unescaped ``|`` (as in ``G|G``) splits into more cells than the header has."""
    found, columns, code = [], None, False
    for number, line in enumerate(text.split("\n"), 1):
        if line.lstrip().startswith("```"):
            code = not code
        if code or not (line.startswith("|") and line.rstrip().endswith("|")):
            columns = None
            continue
        bars = len(re.findall(r"(?<!\\)\|", line))
        if columns is None:
            columns = bars
        elif bars != columns:
            found.append(f"{number}: {bars - 1} cells, the header has {columns - 1}")
    return found


def test_every_table_row_has_the_columns_of_its_header():
    bad = [
        f"{page.relative_to(DOCS)}:{problem}"
        for page in sorted(DOCS.rglob("*.md"))
        if "_old_manual" not in page.parts
        for problem in _rows_with_the_wrong_number_of_cells(page.read_text(encoding="utf-8"))
    ]
    assert not bad, "\n".join(bad)


def test_the_table_check_can_fail():
    head = "| a | b |\n|---|---|\n"
    assert _rows_with_the_wrong_number_of_cells(head + "| `G|G` | 1 |\n")
    assert not _rows_with_the_wrong_number_of_cells(head + "| `G\\|G` | 1 |\n")
