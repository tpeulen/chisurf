import importlib
import logging
import os
import pathlib

from chisurf.core.plugin.discovery import PackageResolver
from chisurf.core.plugin.manifest import load_manifest
from chisurf.core.user_folder import user_folder

_log = logging.getLogger(__name__)

# The user's plugins, in the settings folder (``~/.chisurf``, or CHISURF_SETTINGS_DIR)
user_plugins_dir = user_folder() / "plugins"
chisurf_user_dir = user_plugins_dir.parent

# Ensure the plugins directory exists
user_plugins_dir.mkdir(parents=True, exist_ok=True)

# Add the user plugins directory to the module's __path__
if str(user_plugins_dir) not in __path__:
    __path__.append(str(user_plugins_dir))


def _read_manifest_metadata(plugin_dir: pathlib.Path):
    """Read plugin metadata from ``manifest.json`` when present."""
    manifest = load_manifest(plugin_dir / "manifest.json")
    if manifest is None:
        return None

    return {
        "plugin_name": manifest.display_name or manifest.id,
        "description": (
            manifest.entrypoints.action.description
            if manifest.entrypoints.action
            else manifest.description or "No description available."
        ),
        "cli_entrypoint": manifest.entrypoints.cli,
        # A tool is CLI-only when it offers no way in from a menu.
        "cli_only": not (manifest.entrypoints.emtk or manifest.entrypoints.action),
        "menu_hidden": bool(manifest.menu_hidden),
        "manifest_id": manifest.id,
        "manifest_version": manifest.version,
        "state_namespace": manifest.state_namespace,
        "requires": dict(manifest.requires),
        "optional_requires": dict(manifest.optional_requires),
        "library": bool(manifest.library),
        # Maturity travels with the record every menu is built from. Without it a
        # host could only mark a tool it happens to embed as a navigation panel,
        # so a menu-launched experimental tool carried no warning anywhere.
        "experimental": bool(manifest.experimental),
        "experimental_message": manifest.experimental_message,
        "deprecated": bool(manifest.deprecated),
        "deprecation_message": manifest.deprecation_message,
        # A demo declares what it is; whether it reaches a menu is decided once,
        # in _iter_plugins_uncached, so every host gets the same answer.
        "demo": bool(manifest.demo),
    }


def demo_plugins_enabled() -> bool:
    """Whether demo plugins are offered in the generated menus.

    Demos (the built-in games) ship with the application but are not what it is
    for, so discovery hides them from every menu unless the user opts in with the
    ``plugins.show_demo_plugins`` setting. Discovery is cached, so a change takes
    effect after :func:`invalidate_plugin_cache` or a restart.

    Returns
    -------
    bool
        ``True`` when ``plugins.show_demo_plugins`` is set, ``False`` otherwise
        (including when settings are unavailable, as in a headless test).

    """
    try:
        import chisurf as cs

        plugin_settings = cs.core.settings.cs_settings.get("plugins", {})
    except Exception:
        return False
    if not isinstance(plugin_settings, dict):
        return False
    return bool(plugin_settings.get("show_demo_plugins", False))


#: Cached result of :func:`_iter_plugins_uncached`. Discovery walks the whole
#: plugin tree and parses ~200 ``__init__.py``/``manifest.json`` files, and
#: startup calls it several times (main window, ribbon file/main/plugin
#: categories). Invalidate via :func:`invalidate_plugin_cache` after installing,
#: enabling or removing a plugin.
_PLUGIN_CACHE: list[dict] | None = None


def invalidate_plugin_cache() -> None:
    """Refresh discovery and import finders after plugin installation/removal."""
    global _PLUGIN_CACHE
    _PLUGIN_CACHE = None
    importlib.invalidate_caches()


def iter_plugins():
    """Iterate over discovered plugins, using a process-wide cache.

    Yields
    ------
    dict
        Plugin metadata as produced by :func:`_iter_plugins_uncached`.
    """
    global _PLUGIN_CACHE
    if _PLUGIN_CACHE is None:
        _PLUGIN_CACHE = _in_dependency_order(_iter_plugins_uncached())
    return iter(_PLUGIN_CACHE)


def _in_dependency_order(records) -> list[dict]:
    """Order discovery records so a dependency precedes its dependants.

    Applied once, where the cache is filled, because every host -- the plugin
    menu, the three ribbon categories, the help index, the doc generator --
    reads this one list. Deciding it here is the only way they all agree, the
    same reasoning that puts the demo gate in ``_iter_plugins_uncached``.

    Menus re-sort by name for display; this order matters to whoever *imports*
    in iteration order.
    """
    from chisurf.core.plugin.dependencies import log_problems, resolve  # noqa: PLC0415

    items = list(records)
    try:
        report = resolve(
            {
                "id": r.get("manifest_id") or "",
                "version": r.get("manifest_version") or "",
                "requires": r.get("requires") or {},
                "optional_requires": r.get("optional_requires") or {},
            }
            for r in items
        )
    except Exception:  # pragma: no cover - resolution must never break discovery
        return items
    log_problems(report)
    rank = {plugin_id: index for index, plugin_id in enumerate(report.order)}
    return sorted(items, key=lambda r: rank.get(r.get("manifest_id") or "", len(rank)))


def _iter_plugins_uncached():
    base_prefix = __name__ + "."
    show_demos = demo_plugins_enabled()
    try:
        user_root = user_plugins_dir.resolve()
    except Exception:
        user_root = user_plugins_dir
    seen = set()
    seen_ids: dict[str, pathlib.Path] = {}
    seen_modules: dict[str, pathlib.Path] = {}
    search_paths = list(__path__)
    importlib.invalidate_caches()
    packages = PackageResolver(search_paths)
    for path_entry in search_paths:
        try:
            base_path = pathlib.Path(path_entry)
        except Exception:
            continue
        try:
            base_path = base_path.resolve()
        except Exception:
            pass
        try:
            if not base_path.exists() or not base_path.is_dir():
                continue
        except Exception:
            continue

        for root, dirs, files in os.walk(str(base_path)):
            dirs[:] = sorted(
                directory
                for directory in dirs
                if not directory.startswith(".")
                and directory != "__pycache__"
                and "{{" not in directory
            )
            try:
                if "__init__.py" not in files:
                    continue
                package_dir = pathlib.Path(root)

                # For nested packages, finder.path already points at the parent
                # directory of the *first* package component. Joining all "parts"
                # would therefore duplicate path segments (e.g. traj/traj_align
                # under a finder.path of .../plugins/traj). Instead, only join the
                # final component relative to finder.path.
                try:
                    rel = package_dir.relative_to(base_path)
                except Exception:
                    continue
                parts = rel.parts
                if not parts:
                    continue

                local_name = parts[-1]
                init_py = package_dir.joinpath("__init__.py")
                if not init_py.exists():
                    continue
                module_path = base_prefix + ".".join(parts)
                key = (module_path, str(package_dir))
                if key in seen:
                    continue
                seen.add(key)
                preferred = packages.preferred_directory(parts)
                if preferred != package_dir.resolve():
                    _log.warning(
                        "Shadowed plugin module %r at %s ignored; Python selects %s",
                        module_path,
                        package_dir,
                        preferred or packages.parent_locations(parts),
                    )
                    continue
                if module_path in seen_modules:
                    _log.warning(
                        "Duplicate plugin module %r at %s ignored; using %s",
                        module_path,
                        package_dir,
                        seen_modules[module_path],
                    )
                    continue
                # A real Python package shadows later roots even without metadata.
                seen_modules[module_path] = package_dir
                record = _read_manifest_metadata(package_dir)
                if record is None:
                    continue
                manifest_id = record["manifest_id"]
                if manifest_id in seen_ids:
                    _log.warning(
                        "Duplicate plugin id %r at %s ignored; using %s",
                        manifest_id,
                        package_dir,
                        seen_ids[manifest_id],
                    )
                    continue
                seen_ids[manifest_id] = package_dir
                # One gate for every menu: the ribbon, the plugin menu and the
                # ribbon categories all filter on ``menu_hidden``, so deciding it
                # here is the only way a demo cannot leak into one of them.
                if record["demo"] and not show_demos:
                    record["menu_hidden"] = True
                yield {
                    "module_path": module_path,
                    "module_name": local_name,
                    "package_dir": package_dir,
                    "source": "user" if package_dir.is_relative_to(user_root) else "built-in",
                    **record,
                }
            except Exception:
                continue
