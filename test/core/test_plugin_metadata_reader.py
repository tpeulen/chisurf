"""``csc`` and the menus read one source for a plugin: its ``manifest.json``.

Discovery (``chisurf.plugins``) and the ``csc`` command read a plugin's metadata without
importing it, so a plugin appears in the menu and on the command line without its import cost.
"""

from __future__ import annotations

import pathlib

import pytest

from chisurf.core.cli import _discover_plugin_metadata
from chisurf.plugins import _read_manifest_metadata

MANIFEST = (
    '{"id": "tool", "display_name": "Tools:The Name", "description": "What it does.",'
    ' "version": "1.0.0", "entrypoints": {"cli": "tool=chisurf.plugins.tool.cli:main"}}'
)


@pytest.fixture
def user_plugin(tmp_path: pathlib.Path, monkeypatch):
    """Return a factory writing a plugin into a throw-away user plugin directory.

    :func:`_discover_plugin_metadata` scans ``~/.chisurf/plugins`` alongside the
    built-in tree, so pointing the settings folder at ``tmp_path`` gives the scan a
    plugin whose manifest and source we control.
    """
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / ".chisurf"))

    def _write(name: str, source: bytes, manifest: str | None = None) -> pathlib.Path:
        plugin_dir = tmp_path / ".chisurf" / "plugins" / name
        plugin_dir.mkdir(parents=True)
        (plugin_dir / "__init__.py").write_bytes(source)
        if manifest is not None:
            (plugin_dir / "manifest.json").write_text(manifest, encoding="utf-8")
        return plugin_dir

    return _write


def _discovered_user_plugins() -> dict[str, dict]:
    """Return the discovered user-plugin metadata keyed by module name."""
    return {
        str(entry["module_name"]): entry
        for entry in _discover_plugin_metadata()
        if entry["source"] == "user"
    }


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(b'"""Another text."""\nname = "Tools:Another Name"\n', id="other-name"),
        pytest.param(b"# -*- coding: latin-1 -*-\n# Caf\xe9\n", id="latin-1"),
        pytest.param(b"def (\n", id="syntax-error"),
        pytest.param(b"", id="empty"),
    ],
)
def test_the_command_takes_name_and_text_from_the_manifest(user_plugin, source):
    """What ``__init__.py`` holds does not change how the plugin is listed."""
    user_plugin("tool", source, MANIFEST)
    entry = _discovered_user_plugins()["tool"]
    assert (entry["plugin_name"], entry["description"]) == ("Tools:The Name", "What it does.")


def test_a_plugin_without_a_manifest_has_no_command(user_plugin):
    """A package of the plugin folder without a manifest is not a plugin."""
    user_plugin("tool", b'name = "Tools:Tool"\ncli_entrypoint = "tool=chisurf.plugins.tool:main"\n')
    assert _discovered_user_plugins() == {}


def test_cli_and_gui_agree_on_every_built_in_display_name():
    """``csc`` and the menu must never label the same plugin differently."""
    mismatches = []
    for entry in _discover_plugin_metadata():
        if entry["source"] != "built-in":
            continue
        gui = _read_manifest_metadata(pathlib.Path(str(entry["package_dir"])))
        if gui["plugin_name"] != entry["plugin_name"]:
            mismatches.append((entry["module_path"], entry["plugin_name"], gui["plugin_name"]))
    assert not mismatches
