"""Compare the captions named on the documentation pages with the texts of the program.

The pages write the name of a button, a panel, a field or a menu entry in bold. This
script collects every bold span of ``docs/**/*.md`` and looks it up in the texts the
program can show:

* the translation catalogue ``chisurf/gui/i18n/chisurf_en.ts`` (its ``<source>`` texts),
* every string of every ``.json`` and ``.yaml`` file below ``chisurf/`` (the forms
  ``*.view.json``, the tours ``guide.json``, the model lists),
* every string constant of the Python sources below ``chisurf/`` (windows that are
  drawn by code).

A menu path such as ``Tools → TTTR → LUT Tools`` is known when each of its parts is. A
field is known without its unit (``Code width`` for ``Code width (ns)``) and a button
without its sign or number (``Add to HDF5`` for ``➕ Add to HDF5``, ``Alternation`` for
``3. Alternation``).

Bold is also used for emphasis, so a span that is not found is not an error by itself.
Two modes make the list usable:

``python build_tools/docs/check_captions.py``
    Print the number of spans and, with ``--list``, the spans that look like a caption
    (they start with a capital and are no lead of a paragraph, no number and no
    formula) and are found nowhere in the program. Read this list once before a
    release.

``python build_tools/docs/check_captions.py --before <other checkout>``
    Print only the spans that the program of the other checkout has and this one has
    not: captions that were renamed or removed since. This list should be empty; the
    exit code is 1 when it is not.

``--program <checkout>`` reads the program from another checkout than the pages, for
example the branch that is about to be merged. ``--also <folder>`` (repeatable) adds
the texts of a program that lives elsewhere and has pages here: the photon explorer
and the molecular viewer.
"""

from __future__ import annotations

import argparse
import ast
import collections
import html
import json
import pathlib
import re
import sys

BOLD = re.compile(r"\*\*([^*\n]+?)\*\*")
FENCE = re.compile(r"```.*?```", re.S)
PATH_SEPARATOR = re.compile(r"\s*(?:→|->|▸|›|/)\s*")
NUMBER = re.compile(r"[\d\s.,%±+\-–×x/]+")
#: Folders of ``docs/`` that are generated or not part of the site.
LEFT_OUT = ("/reference/plugins/", "/_old_manual/", "/_build/")
MAX_LENGTH = 120
UNIT = re.compile(r"\s*[\[(][^\[\]()]*[\])]$")
PREFIX = re.compile(r"^(?:\d+\.\s+|[^\w\s(\[<$`'\"]+\s+)")


def normalise(text: str) -> str:
    """Return *text* as it is compared: no markup, no mnemonic, no final colon or dots."""
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text).replace("&", "").replace("\\|", "|").strip()
    return text.rstrip(":").rstrip("…").rstrip(".").strip().lower()


def _strings(node: object, found: set[str]) -> None:
    """Add every string of a parsed JSON or YAML document to *found*."""
    if isinstance(node, dict):
        for key, value in node.items():
            _strings(key, found)
            _strings(value, found)
    elif isinstance(node, list):
        for item in node:
            _strings(item, found)
    elif isinstance(node, str) and len(node) <= MAX_LENGTH:
        found.add(node)


def program_texts(checkout: pathlib.Path, folder: str = "chisurf") -> set[str]:
    """Return every text of the program in *checkout*, normalised.

    Parameters
    ----------
    checkout : pathlib.Path
        Root of a checkout.
    folder : str
        The texts are read from this folder below it; empty for the checkout itself.

    Returns
    -------
    set of str
        Normalised texts.
    """
    package = checkout / folder if folder else checkout
    found: set[str] = set()
    for catalogue in package.rglob("*_en.ts"):
        for match in re.finditer(r"<source>(.*?)</source>", catalogue.read_text("utf-8"), re.S):
            found.add(html.unescape(match.group(1)))
    for path in package.rglob("*.json"):
        try:
            _strings(json.loads(path.read_text("utf-8")), found)
        except (ValueError, UnicodeDecodeError):
            continue
    try:
        import yaml
    except ImportError:  # the lists of models are then read as Python strings only
        yaml = None
    if yaml is not None:
        for path in [*package.rglob("*.yaml"), *package.rglob("*.yml")]:
            try:
                _strings(yaml.safe_load(path.read_text("utf-8")), found)
            except (yaml.YAMLError, UnicodeDecodeError):
                continue
    for path in package.rglob("*.py"):
        try:
            tree = ast.parse(path.read_text("utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if len(node.value) <= MAX_LENGTH:
                    found.add(node.value)
    # "Tab:Group:Name" is how a tool says where its button is
    for text in list(found):
        if ":" in text and " : " not in text:
            found.update(part.strip() for part in text.split(":"))
    texts = {normalise(text) for text in found}
    plain = {PREFIX.sub("", text) for text in texts}
    return texts | plain | {UNIT.sub("", text) for text in texts | plain}


def bold_spans(checkout: pathlib.Path) -> dict[str, list[str]]:
    """Return the bold spans of the pages in *checkout* with the pages that hold them."""
    spans: dict[str, list[str]] = collections.defaultdict(list)
    for page in sorted((checkout / "docs").rglob("*.md")):
        name = page.relative_to(checkout).as_posix()
        if any(part in "/" + name for part in LEFT_OUT):
            continue
        text = FENCE.sub("", page.read_text("utf-8"))
        for match in BOLD.finditer(text):
            if name not in spans[match.group(1)]:
                spans[match.group(1)].append(name)
    return spans


def is_known(span: str, texts: set[str]) -> bool:
    """Whether *span*, or every part of it as a menu path, is a text of the program."""
    name = normalise(span)
    if name in texts or UNIT.sub("", name) in texts or PREFIX.sub("", name) in texts:
        return True
    parts = [part for part in PATH_SEPARATOR.split(span) if part]
    return len(parts) > 1 and all(normalise(part) in texts for part in parts)


def looks_like_a_caption(span: str) -> bool:
    """Whether a span that was not found is worth reading: no lead, number or formula."""
    if "$" in span or NUMBER.fullmatch(span):
        return False
    if span.endswith((".", ":", "?", "!", ",", ";")):
        return False
    return span[:1].isupper()


def main(argv: list[str] | None = None) -> int:
    """Run the comparison; see the module text for the modes."""
    here = pathlib.Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--pages", type=pathlib.Path, default=here, help="checkout with docs/")
    parser.add_argument("--program", type=pathlib.Path, default=None, help="checkout with chisurf/")
    parser.add_argument(
        "--before", type=pathlib.Path, default=None, help="checkout of the state before"
    )
    parser.add_argument(
        "--also", type=pathlib.Path, action="append", default=[], help="further program folder"
    )
    parser.add_argument("--list", action="store_true", help="print the spans that are not found")
    parser.add_argument("--only", default="", help="print only pages whose path contains this text")
    arguments = parser.parse_args(argv)

    spans = bold_spans(arguments.pages)
    texts = program_texts(arguments.program or arguments.pages)
    for folder in arguments.also:
        texts |= program_texts(folder, "")
    missing = [span for span in spans if not is_known(span, texts)]

    if arguments.before is not None:
        texts_before = program_texts(arguments.before)
        for folder in arguments.also:
            texts_before |= program_texts(folder, "")
        gone = sorted(
            (span for span in missing if is_known(span, texts_before)),
            key=lambda span: (spans[span][0], span),
        )
        for span in gone:
            print(
                f"{spans[span][0]}: **{span}**"
                + (f" (+{len(spans[span]) - 1} pages)" if len(spans[span]) > 1 else "")
            )
        print(f"{len(gone)} captions of the pages are no longer texts of the program")
        return 1 if gone else 0

    candidates = sorted(
        (span for span in missing if looks_like_a_caption(span)),
        key=lambda span: (spans[span][0], span),
    )
    if arguments.list:
        for span in candidates:
            if arguments.only in spans[span][0]:
                print(f"{spans[span][0]}: **{span}**")
    print(
        f"{len(spans)} bold spans, {len(spans) - len(missing)} are texts of the program, "
        f"{len(candidates)} look like a caption and are not"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
