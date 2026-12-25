"""The command a plugin's contract names is one ``csc`` offers."""

from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).parents[1] / "chisurf" / "plugins"


def test_every_contract_names_a_registered_command():
    from chisurf.core.cli import _register_plugin_clis, cli

    _register_plugin_clis()
    named = {
        path.relative_to(ROOT).as_posix(): command
        for path in ROOT.rglob("contract.py")
        if "{{" not in path.as_posix()
        for command in re.findall(r'"cli": "([^"]+)"', path.read_text(encoding="utf-8"))
    }
    assert len(named) > 8
    wrong = {
        path: command
        for path, command in named.items()
        if not command.startswith("csc ") or command.split()[1] not in cli.commands
    }
    assert not wrong
