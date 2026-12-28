"""Without the memory package the assistant works, and the user is not told about a Python module."""

from __future__ import annotations

import logging
import sys
import types

from chisurf.core.agent.memory import AgentMemory


def test_a_missing_package_is_no_message(monkeypatch, caplog):
    """The status line showed "No module named 'mnemosyne'" after the first question in the browser."""
    for name in ("mnemosyne", "mnemosyne.core", "mnemosyne.core.memory"):
        monkeypatch.setitem(sys.modules, name, None)
    memory = AgentMemory()
    with caplog.at_level(logging.INFO, "chisurf.core.agent.memory"):
        assert not memory.available
    assert not caplog.records
    assert "mnemosyne" in memory.why_unavailable  # the memory tools still give the reason


def test_a_store_that_fails_is_a_message(monkeypatch, caplog):
    def broken(**kwargs):
        raise OSError("the database is locked")

    core = types.ModuleType("mnemosyne.core.memory")
    core.Mnemosyne = broken
    for name in ("mnemosyne", "mnemosyne.core"):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    monkeypatch.setitem(sys.modules, "mnemosyne.core.memory", core)
    with caplog.at_level(logging.INFO, "chisurf.core.agent.memory"):
        assert not AgentMemory().available
    assert "the database is locked" in caplog.text
