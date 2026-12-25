"""Tests for PluginRegistry discovery and registration."""

from __future__ import annotations

import json
import pathlib
import tempfile
from unittest.mock import MagicMock, patch

from chisurf.core.plugin.manifest import PluginManifest, PluginStatefulness
from chisurf.core.plugin.registry import (
    PluginRegistry,
    _read_legacy_metadata,
    resolve_plugin_statefulness,
)


def _make_plugin_dir(base: pathlib.Path, plugin_id: str, manifest: dict) -> pathlib.Path:
    """Create a plugin directory with manifest.json."""
    plugin_dir = base / plugin_id
    plugin_dir.mkdir(parents=True, exist_ok=True)
    (plugin_dir / "__init__.py").write_text("")
    (plugin_dir / "manifest.json").write_text(json.dumps(manifest))
    return plugin_dir


class TestPluginRegistryDiscovery:
    """PluginRegistry.discover() with manifest.json files."""

    def test_discover_empty_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            reg = PluginRegistry()
            manifests = reg.discover(search_paths=[base])
            assert manifests == []

    def test_discover_single_plugin(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            _make_plugin_dir(
                base,
                "burst",
                {
                    "id": "burst_selection",
                    "version": "2.0.0",
                    "display_name": "Burst Selection",
                    "entrypoints": {
                        "services": "chisurf.plugins.burst.burst_selection.server.services:register_burst_selection_services",
                    },
                },
            )
            reg = PluginRegistry()
            manifests = reg.discover(search_paths=[base])
            assert len(manifests) == 1
            assert manifests[0].id == "burst_selection"
            assert manifests[0].version == "2.0.0"
            assert reg.get_manifest("burst_selection") is not None

    def test_discover_multiple_plugins(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            _make_plugin_dir(base, "burst", {"id": "burst_selection", "version": "1.0.0"})
            _make_plugin_dir(base, "fcs", {"id": "fcs", "version": "1.0.0"})
            reg = PluginRegistry()
            manifests = reg.discover(search_paths=[base])
            assert len(manifests) == 2
            ids = {m.id for m in manifests}
            assert ids == {"burst_selection", "fcs"}

    def test_skip_dir_without_init(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            d = base / "no_init"
            d.mkdir()
            reg = PluginRegistry()
            manifests = reg.discover(search_paths=[base])
            assert len(manifests) == 0

    def test_skip_invalid_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            plugin_dir = base / "bad"
            plugin_dir.mkdir()
            (plugin_dir / "__init__.py").write_text("")
            (plugin_dir / "manifest.json").write_text("not json")
            reg = PluginRegistry()
            manifests = reg.discover(search_paths=[base])
            assert len(manifests) == 0

    def test_discover_dedup(self):
        """Duplicate paths should not produce duplicate manifests."""
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            _make_plugin_dir(base, "test", {"id": "test", "version": "1.0.0"})
            reg = PluginRegistry()
            manifests = reg.discover(search_paths=[base, base])
            assert len(manifests) == 1


class TestPluginRegistryServices:
    """PluginRegistry.register_services()."""

    def test_register_services_called(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            _make_plugin_dir(
                base,
                "burst",
                {
                    "id": "burst_selection",
                    "version": "1.0.0",
                    "entrypoints": {
                        "services": "test_register_fn",
                    },
                },
            )
            dispatcher = MagicMock()
            register_fn = MagicMock()

            reg = PluginRegistry()
            reg.discover(search_paths=[base])

            with patch.object(reg._loader, "load", return_value=register_fn):
                reg.register_services(dispatcher)

            register_fn.assert_called_once_with(dispatcher)

    def test_register_services_excludes_startup_entrypoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            _make_plugin_dir(
                base,
                "mmfdb",
                {
                    "id": "mmfdb_admin",
                    "version": "1.0.0",
                    "entrypoints": {
                        "services": "mmfdb_register_fn",
                    },
                },
            )
            _make_plugin_dir(
                base,
                "other",
                {
                    "id": "other_plugin",
                    "version": "1.0.0",
                    "entrypoints": {
                        "services": "other_register_fn",
                    },
                },
            )
            dispatcher = MagicMock()

            reg = PluginRegistry()
            reg.discover(search_paths=[base])

            with patch.object(reg._loader, "load") as load:
                load.side_effect = lambda entrypoint: MagicMock()
                reg.register_services(
                    dispatcher,
                    exclude_entrypoints={"mmfdb_register_fn"},
                )

            loaded = [call.args[0] for call in load.call_args_list]
            assert loaded == ["other_register_fn"]

    def test_register_services_skip_no_entrypoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            _make_plugin_dir(base, "test", {"id": "test", "version": "1.0.0"})
            dispatcher = MagicMock()

            reg = PluginRegistry()
            reg.discover(search_paths=[base])
            reg.register_services(dispatcher)

            # No entrypoint = no call
            dispatcher.register.assert_not_called()


class TestPluginRegistryCLI:
    """PluginRegistry.register_cli()."""

    def test_register_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            _make_plugin_dir(
                base,
                "burst",
                {
                    "id": "burst_selection",
                    "version": "1.0.0",
                    "entrypoints": {
                        "cli": "burst-selection=pkg:cli",
                    },
                },
            )
            group = MagicMock()
            cli_obj = MagicMock()
            cli_obj.name = "burst-selection"

            reg = PluginRegistry()
            reg.discover(search_paths=[base])

            with patch.object(reg._loader, "load", return_value=cli_obj):
                reg.register_cli(group)

            group.add_command.assert_called_once()


def _shipped_manifest_paths(plugins_root):
    """Every real plugin manifest under *plugins_root*.

    ``manifest.json`` is not a reserved name: chimol's render baselines use it
    for a completely different document (``chimol/test/renders/gl_baseline/``),
    and the cookiecutter template's is full of placeholders. Both live under a
    ``test``/template directory, so skipping those is what separates a plugin
    manifest from a file that merely shares its name.
    """
    for manifest_path in sorted(plugins_root.rglob("manifest.json")):
        parts = manifest_path.parts
        if any(part in ("test", "tests") for part in parts):
            continue
        if "cookiecutter" in str(manifest_path) or any("{{" in part for part in parts):
            continue
        yield manifest_path


class TestPluginRegistryStatefulness:
    """PluginRegistry manifest-driven window statefulness."""

    def test_resolve_plugin_statefulness_uses_manifest_default(self):
        manifest = PluginManifest(
            id="test_plugin",
            version="1.0.0",
            statefulness=PluginStatefulness(enabled=True),
        )
        assert resolve_plugin_statefulness(manifest, {"statefulness": {}}) is True

        manifest.statefulness.enabled = False
        assert resolve_plugin_statefulness(manifest, {"statefulness": {}}) is False

    def test_resolve_plugin_statefulness_global_override(self):
        manifest = PluginManifest(
            id="test_plugin",
            version="1.0.0",
            statefulness=PluginStatefulness(enabled=False),
        )
        assert (
            resolve_plugin_statefulness(
                manifest,
                {"statefulness": {"mode": "enabled"}},
            )
            is True
        )
        assert (
            resolve_plugin_statefulness(
                manifest,
                {"statefulness": {"mode": "disabled"}},
            )
            is False
        )

    def test_resolve_plugin_statefulness_per_plugin_override(self):
        manifest = PluginManifest(
            id="test_plugin",
            version="1.0.0",
            state_namespace="namespace_plugin",
            statefulness=PluginStatefulness(enabled=True),
        )
        plugin_settings = {
            "statefulness": {
                "mode": "enabled",
                "per_plugin": {
                    "test_plugin": False,
                    "namespace_plugin": "plugin_default",
                },
            }
        }
        assert resolve_plugin_statefulness(manifest, plugin_settings) is False

        manifest.id = "namespace_plugin"
        assert resolve_plugin_statefulness(manifest, plugin_settings) is True


class TestPluginRegistryState:
    """PluginRegistry state inspection."""

    def test_all_manifests(self):
        reg = PluginRegistry()
        assert reg.all_manifests == []

    def test_get_manifest_nonexistent(self):
        reg = PluginRegistry()
        assert reg.get_manifest("nonexistent") is None

    def test_builtin_manifests_all_valid(self):
        """DATA-01 guard: every built-in manifest.json must pass validate_manifest."""
        import json
        import pathlib

        import chisurf.plugins
        from chisurf.core.plugin.manifest import validate_manifest

        plugins_root = pathlib.Path(chisurf.plugins.__file__).parent
        bad: list[str] = []
        for mf in _shipped_manifest_paths(plugins_root):
            try:
                data = json.loads(mf.read_text())
            except json.JSONDecodeError:
                bad.append(f"{mf}: unparseable JSON")
                continue
            errors = validate_manifest(data)
            if errors:
                bad.append(f"{mf}: {errors}")
        assert not bad, "\n".join(bad)

    def test_builtin_category_vocabulary_is_case_consistent(self):
        """INC-07 guard: one spelling per category label across all manifests.

        ``categories`` is rendered verbatim into the generated plugin catalogue,
        so ``"Fluorescence decay"`` and ``"Fluorescence Decay"`` split one
        catalogue heading into two.
        """
        import collections
        import json
        import pathlib

        import chisurf.plugins

        plugins_root = pathlib.Path(chisurf.plugins.__file__).parent
        spellings: dict[str, set[str]] = collections.defaultdict(set)
        for mf in _shipped_manifest_paths(plugins_root):
            data = json.loads(mf.read_text())
            for category in data.get("categories") or []:
                spellings[category.casefold()].add(category)

        split = {k: sorted(v) for k, v in spellings.items() if len(v) > 1}
        assert not split, f"categories spelled inconsistently: {split}"

    def test_builtin_menu_paths_are_case_consistent(self):
        """INC-07 guard: one spelling per menu-path segment across all manifests.

        Unlike ``categories``, ``display_name`` is live: its ``:``-separated
        parent segments build the ribbon submenus, so ``"Fluorescence decay"``
        and ``"Fluorescence Decay"`` produce two sibling menus differing only
        in case (and two adjacent headings in the generated catalogue).
        """
        import collections
        import json
        import pathlib

        import chisurf.plugins

        plugins_root = pathlib.Path(chisurf.plugins.__file__).parent
        spellings: dict[str, set[str]] = collections.defaultdict(set)
        for mf in sorted(plugins_root.rglob("manifest.json")):
            if "cookiecutter" in str(mf):  # template placeholders, not real labels
                continue
            display_name = json.loads(mf.read_text()).get("display_name") or ""
            for segment in display_name.split(":")[:-1]:  # parents only, not the leaf
                spellings[segment.casefold()].add(segment)

        split = {k: sorted(v) for k, v in spellings.items() if len(v) > 1}
        assert not split, f"menu-path segments spelled inconsistently: {split}"

    def test_builtin_categories_agree_with_menu_path(self):
        """INC-07 guard: ``categories`` must not contradict the menu path.

        The generated catalogue prints ``Menu path`` and ``Categories`` in the
        same identity table, so a plugin reached via ``Tools → TTTR`` while
        tagged ``TTTR, Analysis`` advertises a top-level category the
        application does not have. Two rules, both case-insensitive:

        * the **first** category is the top-level menu segment (the ribbon tab);
        * **every** parent segment of the menu path also appears somewhere in
          ``categories``.

        Extra categories beyond the menu path are allowed — they are free
        taxonomy tags (e.g. ``Burst Analysis`` sits in ``Spectroscopy`` but is
        also tagged ``Single-Molecule``).
        """
        import json
        import pathlib

        import chisurf.plugins

        plugins_root = pathlib.Path(chisurf.plugins.__file__).parent
        bad: list[str] = []
        for mf in _shipped_manifest_paths(plugins_root):
            data = json.loads(mf.read_text())
            categories = data.get("categories") or []
            display_name = data.get("display_name") or ""
            parents = [p.strip() for p in display_name.split(":")[:-1] if p.strip()]
            if not parents or not categories:
                continue
            folded = {c.casefold() for c in categories}
            if categories[0].casefold() != parents[0].casefold():
                bad.append(
                    f"{mf.relative_to(plugins_root)}: first category "
                    f"{categories[0]!r} != top-level menu segment {parents[0]!r}"
                )
            missing = [p for p in dict.fromkeys(parents) if p.casefold() not in folded]
            if missing:
                bad.append(
                    f"{mf.relative_to(plugins_root)}: menu segments {missing} "
                    f"absent from categories {categories}"
                )
        assert not bad, "\n".join(bad)


class TestLegacyMetadata:
    """_read_legacy_metadata() fallback."""

    def test_legacy_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            plugin_dir = base / "legacy_plugin"
            plugin_dir.mkdir()
            init_py = plugin_dir / "__init__.py"
            init_py.write_text(
                'name = "Category:Legacy Plugin"\n'
                'cli_entrypoint = "legacy=pkg:cli"\n'
                "menu_hidden = True\n"
            )
            meta = _read_legacy_metadata(plugin_dir)
            assert meta is not None
            assert meta["id"] == "legacy_plugin"
            assert meta["display_name"] == "Category:Legacy Plugin"
            assert meta["cli_entrypoint"] == "legacy=pkg:cli"
            assert meta["menu_hidden"] is True

    def test_legacy_fallback_no_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            plugin_dir = base / "no_name"
            plugin_dir.mkdir()
            (plugin_dir / "__init__.py").write_text("# no name variable")
            meta = _read_legacy_metadata(plugin_dir)
            assert meta is None


def test_package_scan_is_the_sorted_rglob(tmp_path):
    """The directory walk finds what ``rglob("__init__.py")`` did, in its order."""
    from chisurf import plugins
    from chisurf.core.plugin.registry import _package_dirs

    for name in (
        "b",
        "a",
        "a/z",
        "a-b",
        "a/__pycache__",
        ".hidden/x",
        "{{cookie}}/p",
        "plain/deep",
    ):
        (tmp_path / name).mkdir(parents=True, exist_ok=True)
        (tmp_path / name / "__init__.py").touch()
    (tmp_path / "elsewhere").mkdir()
    try:
        (tmp_path / "link").symlink_to(tmp_path / "a", target_is_directory=True)
    except OSError:
        pass  # Windows without developer mode

    for base in (tmp_path, *map(pathlib.Path, plugins.__path__)):
        expected = []
        for init in sorted(base.rglob("__init__.py")):
            parts = init.parent.relative_to(base).parts
            if not any(p.startswith(".") or p == "__pycache__" or "{{" in p for p in parts):
                expected.append((init.parent, parts))
        assert _package_dirs(base) == expected
