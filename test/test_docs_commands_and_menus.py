"""What a page tells the reader to type or to click must exist.

A renamed command or a moved ribbon button leaves the documentation silently wrong: the
page still renders and every link still resolves, but the reader gets "No such command" or
looks for a button that is somewhere else. Two checks, both without running anything:

- every ``csc <command> [<subcommand>] [--option ...]`` names a registered command, one of
  its subcommands, and options that this command takes;
- every ``Tab → Group → Name`` path starting at a plugin tab is an address in the ribbon.
"""

from __future__ import annotations

import importlib
import json
import pathlib
import re
import shlex

import click
import pytest

from chisurf.core.plugin.ribbon_layout import GROUP_SEPARATOR, SPECIAL_TABS, split_address

REPO = pathlib.Path(__file__).resolve().parent.parent
DOCS = REPO / "docs"
SKIP = ("_build", "_old_manual", "_ext")

#: Written from the manifests, which also give hidden tools a (never shown) address.
GENERATED = ("docs/reference/plugins/", "docs/reference/tables.md")
#: Misspelled on purpose: the example of csc's "did you mean".
LITERAL_EXAMPLES = {"burst-backgroud"}

FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,})([^\n]*)\n(.*?)^[ \t]*\1[ \t]*$", re.M | re.S)
SPAN = re.compile(r"(?<!`)`([^`]+)`(?!`)")
COMMAND = re.compile(r"(?:^|[\s$(;&|])csc[ \t]+(.*)", re.S)
ARROW = re.compile(r"\s*(?:→|▸)\s*")
#: A menu path: words joined by arrows, ended by markup, punctuation or a line that has none.
PATH = re.compile(
    r"\b(Spectroscopy|Structure|Tools|File)((?:\s*(?:→|▸)\s*[^→▸*`|()\[\]{},;:.\"'\n]+(?:\n[ \t>]*(?=(?:→|▸)))?)+)"
)


def _pages():
    for path in sorted(DOCS.rglob("*.md")):
        if not any(part in path.parts for part in SKIP):
            yield path.relative_to(REPO).as_posix(), path.read_text(encoding="utf-8")


def _command_lines(text: str):
    """The arguments after ``csc`` of every command shown on a page."""
    pieces = [m.group(3) for m in FENCE.finditer(text) if not m.group(2).strip().startswith("{")]
    prose = FENCE.sub("", text)
    lines = [
        line
        for piece in pieces
        for line in re.sub(r"\\\n[ \t]*", " ", piece).splitlines()
        if not line.lstrip().startswith("#")
    ]
    lines += [" ".join(m.group(1).split()) for m in SPAN.finditer(prose)]
    for line in lines:
        match = COMMAND.search(line)
        if match:
            yield match.group(1).strip()


def _tokens(arguments: str) -> list[str]:
    """Words of one command, without a trailing comment, pipe or redirection."""
    arguments = re.split(r"\s#|\s\|\s|\s>\s|\s&&\s|;", arguments)[0]
    try:
        return shlex.split(arguments)
    except ValueError:
        return arguments.split()


@pytest.fixture(scope="module")
def commands():
    """``name -> click command, or None`` for a CLI that is not a click command."""
    from chisurf.core import cli

    cli._register_plugin_clis()
    targets = {name: command for name, command in cli.cli.commands.items() if name == "agent"}
    for metadata in cli._discover_plugin_metadata():
        spec = metadata.get("cli_entrypoint")
        if not spec:
            continue
        alias = str(metadata.get("plugin_id") or metadata.get("module_name") or "")
        name, module, attribute = cli._parse_cli_entrypoint(
            str(spec), alias.replace("_", "-") or None
        )
        targets.setdefault(name, (module, attribute))
    return targets


def _resolve(commands, name):
    target = commands[name]
    if isinstance(target, tuple):
        target = getattr(importlib.import_module(target[0]), target[1])
        commands[name] = target
    return target


def _options(command) -> set[str]:
    names = {"--help", "-h", "--version"}
    for parameter in command.params:
        names.update(parameter.opts)
        names.update(parameter.secondary_opts)
    return names


def _problem(commands, words: list[str]) -> str | None:
    """What is wrong with one command line, or None."""
    if not words or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", words[0]):
        return None  # ``csc --help``, ``csc <command>``
    name, rest = words[0], words[1:]
    if name in LITERAL_EXAMPLES:
        return None
    if name not in commands:
        return f"no command {name!r}"
    command = _resolve(commands, name)
    if not isinstance(command, click.Command) or name == "agent":
        return None  # an argparse CLI keeps its options to itself
    allowed = _options(command)
    while isinstance(command, click.Group):
        sub = next((w for w in rest if not w.startswith("-")), None)
        if sub is None or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", sub):
            break
        child = command.get_command(click.Context(command), sub)
        if child is None:
            if command.invoke_without_command:
                break
            return f"{name!r} has no subcommand {sub!r}"
        rest = rest[: rest.index(sub)] + rest[rest.index(sub) + 1 :]
        command = child
        allowed |= _options(child)
    if any(p.nargs == -1 and p.type is click.UNPROCESSED for p in command.params):
        return None
    if command.ignore_unknown_options:
        return None
    for word in rest:
        option = word.split("=", 1)[0].strip("[]")
        if re.fullmatch(r"--[a-z][a-z0-9-]*", option) and option not in allowed:
            return f"{name!r} takes no option {option!r}"
    return None


def test_every_command_on_a_page_exists(commands):
    """``csc`` command lines name registered commands, subcommands and options."""
    seen, bad = 0, set()
    for page, text in _pages():
        for arguments in _command_lines(text):
            seen += 1
            problem = _problem(commands, _tokens(arguments))
            if problem:
                bad.add(f"{page}: csc {arguments[:90]}\n    {problem}")
    assert seen > 100, "the scan found almost no commands; the pattern is broken"
    assert not bad, "commands that do not exist:\n" + "\n".join(sorted(bad))


def test_the_command_check_can_fail(commands):
    """A wrong command, subcommand and option are each reported."""
    assert _problem(commands, ["no-such-tool"])
    assert _problem(commands, ["h2mm", "no-such-step"])
    assert _problem(commands, ["h2mm", "compute", "folder", "--no-such-option"])
    assert _problem(commands, ["h2mm", "compute", "folder"]) is None


def _addresses() -> set[tuple[str, ...]]:
    """``(tab, group, ..., name)`` of every plugin that has a button."""
    found = set()
    for manifest in (REPO / "chisurf" / "plugins").rglob("manifest.json"):
        record = json.loads(manifest.read_text(encoding="utf-8"))
        name = record.get("display_name") or ""
        if ":" not in name or record.get("menu_hidden"):
            continue
        tab, group, label = split_address(name)
        if tab in SPECIAL_TABS:
            tab, group = SPECIAL_TABS[tab], tab
        found.add((tab, *group.split(GROUP_SEPARATOR), label))
    return found


def _menu_paths(text: str, groups: set[tuple[str, str]]):
    """Paths into the main window's ribbon.

    ndX and ChiMOL have a File and a Tools menu of their own; a path counts for those two tabs
    only when its second word is one of the ribbon's groups.
    """
    for match in PATH.finditer(text.replace("*", "")):
        parts = [" ".join(p.split()) for p in ARROW.split(match.group(0)) if p.strip()]
        parts = [re.sub(r"^[^\w⇄]+ ?| ·.*$", "", p) for p in parts]
        if len(parts) < 3:
            continue
        if parts[0] in ("File", "Tools") and (parts[0], parts[1]) not in groups:
            continue
        yield tuple(parts)


def _is_address(parts: tuple[str, ...], addresses) -> bool:
    """Whether *parts* leads to a button, to a group, or on into the tool behind a button.

    The last word may be cut short by a line break or run on into the sentence.
    """
    wanted = [p.casefold() for p in parts]
    for address in addresses:
        have = [p.casefold() for p in address]
        n = min(len(have), len(wanted))
        a, b = have[n - 1], wanted[n - 1]
        if wanted[: n - 1] == have[: n - 1] and (a.startswith(b) or b.startswith(a)):
            return True
    return False


def test_every_ribbon_path_on_a_page_exists():
    """``Tab → Group → Name`` is where the ribbon has the button."""
    addresses = _addresses()
    groups = {address[:2] for address in addresses}
    seen, bad = 0, set()
    for page, text in _pages():
        if page.startswith(GENERATED):
            continue
        for parts in _menu_paths(text, groups):
            seen += 1
            if not _is_address(parts, addresses):
                bad.add(f"{page}: {' → '.join(parts)}")
    assert seen > 100, "the scan found almost no menu paths; the pattern is broken"
    assert not bad, "menu paths that lead nowhere:\n" + "\n".join(sorted(bad))


def test_the_menu_check_can_fail():
    """A wrong group and a wrong name are reported, a path into a tool is not."""
    addresses = _addresses()
    assert not _is_address(("Spectroscopy", "No Such Group", "FCS"), addresses)
    assert not _is_address(("Tools", "Calculators", "No Such Tool"), addresses)
    assert _is_address(("File", "Setup", "Settings", "Channel Definition"), addresses)
