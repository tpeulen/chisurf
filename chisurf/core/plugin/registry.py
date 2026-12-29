from __future__ import annotations

import importlib
import logging
import os
import pathlib
from contextlib import nullcontext
from typing import Any, Protocol

from chisurf.core.plugin.dependencies import (
    DependencyReport,
    log_problems,
    ordered_manifests,
)
from chisurf.core.plugin.discovery import PackageResolver
from chisurf.core.plugin.manifest import (
    PluginManifest,
    load_manifest,
)

_log = logging.getLogger(__name__)


class _EntrypointLoader(Protocol):
    """Protocol for objects that can load a plugin entrypoint."""

    def load(self, entrypoint: str) -> Any: ...


class _DefaultLoader:
    """Default entrypoint loader using ``importlib``."""

    def load(self, entrypoint: str) -> Any:
        if ":" in entrypoint:
            module_path, attr_name = entrypoint.rsplit(":", 1)
            module = importlib.import_module(module_path)
            return getattr(module, attr_name)
        return importlib.import_module(entrypoint)


class PluginRegistry:
    """Discovers and manages plugins from their ``manifest.json`` files."""

    def __init__(self, loader: _EntrypointLoader | None = None):
        self._loader = loader or _DefaultLoader()
        self._manifests: dict[str, PluginManifest] = {}
        self._dependency_report: DependencyReport | None = None

    # ── discovery ──────────────────────────────────────────────────

    def discover(
        self,
        search_paths: list[pathlib.Path] | None = None,
    ) -> list[PluginManifest]:
        """Walk plugin directories and load manifests.

        Parameters
        ----------
        search_paths : list of pathlib.Path, optional
            Directories to search. Defaults to ``chisurf.plugins.__path__``
            and ``~/.chisurf/plugins/``.

        Returns
        -------
        list of PluginManifest
            All successfully loaded manifests (deduplicated by directory).

        """
        if search_paths is None:
            search_paths = self._default_search_paths()

        importlib.invalidate_caches()
        packages = PackageResolver(search_paths)
        manifests: list[PluginManifest] = []
        seen_dirs: set[pathlib.Path] = set()
        seen_ids: dict[str, pathlib.Path] = {}
        seen_modules: dict[tuple[str, ...], pathlib.Path] = {}

        for base_path in search_paths:
            if not base_path.exists():
                continue
            found = _package_dirs(base_path)
            for plugin_dir in _packages_without_manifest(found):
                _log.warning(
                    "Plugin folder %s has no manifest.json and is not loaded. The file names "
                    "the plugin's id, version and entry points.",
                    plugin_dir,
                )
            for plugin_dir, module_parts in found:
                resolved = plugin_dir.resolve()
                if resolved in seen_dirs:
                    continue
                seen_dirs.add(resolved)

                # Import identity exists even when the manifest is absent or invalid.
                if module_parts:
                    preferred = packages.preferred_directory(module_parts)
                    if preferred != resolved:
                        _log.warning(
                            "Shadowed plugin module %r at %s ignored; Python selects %s",
                            ".".join(module_parts),
                            plugin_dir,
                            preferred or packages.parent_locations(module_parts),
                        )
                        continue
                if module_parts in seen_modules:
                    _log.warning(
                        "Duplicate plugin module %r at %s ignored; using %s",
                        ".".join(module_parts),
                        plugin_dir,
                        seen_modules[module_parts],
                    )
                    continue
                seen_modules[module_parts] = plugin_dir

                manifest = load_manifest(plugin_dir / "manifest.json")
                if manifest is None:  # no plugin, or one load_manifest has warned about
                    continue
                if manifest.id in seen_ids:
                    _log.warning(
                        "Duplicate plugin id %r at %s ignored; using %s",
                        manifest.id,
                        plugin_dir,
                        seen_ids[manifest.id],
                    )
                    continue
                seen_ids[manifest.id] = plugin_dir
                manifests.append(manifest)

        # Ordering happens once, here: ``_manifests`` is what register_services,
        # register_cli and the operation index all iterate, so
        # sorting the dict is what gives every one of them dependency order
        # instead of the filesystem order rglob happened to produce.
        manifests, report = ordered_manifests(manifests)
        log_problems(report)
        self._dependency_report = report
        self._manifests = {m.id: m for m in manifests}
        return manifests

    def get_manifest(self, plugin_id: str) -> PluginManifest | None:
        """Return the manifest for a given plugin ID."""
        return self._manifests.get(plugin_id)

    @property
    def all_manifests(self) -> list[PluginManifest]:
        """Return all registered manifests."""
        return list(self._manifests.values())

    # ── registration ───────────────────────────────────────────────

    def register_services(
        self,
        dispatcher: Any,
        exclude_entrypoints: set[str] | None = None,
    ) -> None:
        """Call each plugin's ``services`` entrypoint.

        Parameters
        ----------
        dispatcher : ServiceDispatcher
            The server's service dispatcher.
        exclude_entrypoints : set of str, optional
            Entrypoints already registered through central startup config.

        """
        # ``_manifests`` is in dependency order (see discover), so a plugin whose
        # services build on a sibling's finds them already registered. An
        # entrypoint in ``excluded`` is owned by the central startup config and
        # counts as satisfied for its dependants -- it is registered there, not
        # missing.
        excluded = exclude_entrypoints or set()
        for manifest in self._manifests.values():
            entrypoint = manifest.entrypoints.services
            if not entrypoint:
                continue
            if entrypoint in excluded:
                continue
            try:
                register_fn = self._loader.load(entrypoint)
                transaction = getattr(dispatcher, "registration_transaction", None)
                context = transaction(manifest.id) if callable(transaction) else nullcontext()
                with context:
                    register_fn(dispatcher)
                _log.info("Registered services for plugin %r", manifest.id)
            except ModuleNotFoundError as exc:
                # A plugin whose third-party dependency is not installed is
                # *unavailable*, not broken, and a stack trace at every start-up
                # says the opposite. The user cannot act on the traceback; they
                # can act on the module name.
                _log.warning(
                    "Plugin %r has no services: it needs %r, which is not "
                    "installed in this environment.",
                    manifest.id,
                    exc.name or str(exc),
                )
            except Exception:
                _log.exception(
                    "Failed to register services for plugin %r (%s)",
                    manifest.id,
                    entrypoint,
                )

    def register_cli(self, main_group: Any) -> None:
        """Attach each plugin's CLI command to a Click group.

        .. note::
           This is **not** how ``csc`` registers plugin commands. Attaching the
           command objects here imports every plugin CLI module — tttrlib, emtk and
           all — which ``csc --help`` cannot afford. Production registration lives
           in :mod:`chisurf.core.cli`, which reads the same manifest
           ``entrypoints.cli`` during its filesystem scan and imports a plugin only
           when its command is actually invoked. Use this method from in-process
           callers that have already paid the import cost.

        Parameters
        ----------
        main_group : click.Group
            The main CLI group.

        """
        for manifest in self._manifests.values():
            entrypoint = manifest.entrypoints.cli
            if not entrypoint:
                continue
            try:
                # The manifest owns the public name, not the Click object's
                # implementation name. Match the production lazy CLI path.
                alias, separator, target = entrypoint.partition("=")
                cmd_name = alias.strip() if separator else manifest.id.replace("_", "-")
                target = target.strip() if separator else entrypoint.strip()
                if not cmd_name or not target:
                    raise ValueError("CLI command alias and entrypoint must not be empty")
                commands = getattr(main_group, "commands", {})
                if isinstance(commands, dict) and cmd_name in commands:
                    _log.warning(
                        "Plugin %r CLI %r ignored; command is already registered",
                        manifest.id,
                        cmd_name,
                    )
                    continue
                cli_obj = self._loader.load(target)
                main_group.add_command(cli_obj, name=cmd_name)
                _log.info("Registered CLI for plugin %r as %r", manifest.id, cmd_name)
            except Exception:
                _log.exception(
                    "Failed to register CLI for plugin %r (%s)",
                    manifest.id,
                    entrypoint,
                )

    # ── internals ──────────────────────────────────────────────────

    @staticmethod
    def _default_search_paths() -> list[pathlib.Path]:
        from chisurf.plugins import __path__ as plugin_paths
        from chisurf.plugins import user_plugins_dir

        paths = [pathlib.Path(p) for p in plugin_paths]
        paths.append(user_plugins_dir)
        return paths


def _package_dirs(base_path: pathlib.Path) -> list[tuple[pathlib.Path, tuple[str, ...]]]:
    """Every directory under *base_path* with an ``__init__.py``, and its parts below it.

    In the order of the sorted ``__init__.py`` paths. Hidden directories, ``__pycache__``
    and template (``{{``) directories are not entered, nor are symbolic links.
    """
    found = []
    root = str(base_path)
    stack: list[tuple[str, ...]] = [()]
    while stack:
        parts = stack.pop()
        try:
            with os.scandir(os.path.join(root, *parts)) as entries:
                for entry in entries:
                    name = entry.name
                    if name == "__init__.py":
                        found.append(parts)
                    elif not (
                        name.startswith(".") or name == "__pycache__" or "{{" in name
                    ) and entry.is_dir(follow_symlinks=False):
                        stack.append((*parts, name))
        except OSError:
            continue
    found.sort(key=lambda parts: (*parts, "__init__.py"))
    return [(base_path.joinpath(*parts), parts) for parts in found]


def _packages_without_manifest(
    found: list[tuple[pathlib.Path, tuple[str, ...]]],
) -> list[pathlib.Path]:
    """The top-level packages of :func:`_package_dirs`' *found* that hold no manifest at any depth.

    A package folder in a plugin directory is a plugin or a group of plugins; one without a
    single manifest is a plugin that cannot be offered.
    """
    with_manifest = {
        parts[0] for path, parts in found if parts and (path / "manifest.json").exists()
    }
    return [path for path, parts in found if len(parts) == 1 and parts[0] not in with_manifest]


def _action_unavailable() -> str:
    """Explain why a contextual action cannot run in a standalone invocation."""
    from chisurf.core.support.i18n import tr

    return tr("This action requires an open ChiSurf main window.")


def execute_plugin_action(
    manifest: PluginManifest, context: Any = None, *, loader: _EntrypointLoader | None = None
) -> dict[str, Any]:
    """Invoke one declared action through the existing non-replayable action dispatcher."""
    from chisurf.core.api.context import PluginContext

    declaration = manifest.entrypoints.action
    if declaration is None:
        raise ValueError(f"Plugin {manifest.id!r} has no action entrypoint")
    if context is None:
        context = PluginContext()
    if not isinstance(context, PluginContext):
        return {"ok": False, "available": False, "error": "Plugin actions require PluginContext."}
    if declaration.requires_main_window and context.main_window is None:
        return {"ok": False, "available": False, "error": _action_unavailable()}
    from chisurf.core.actions import ActionDispatcher, ActionRegistry, ActionSpec

    action_registry = ActionRegistry()
    name = "plugin." + manifest.id
    try:
        target = (loader or _DefaultLoader()).load(declaration.target)
        if not callable(target):
            raise TypeError(f"Plugin action {declaration.target!r} is not callable")
        action_registry.register(
            ActionSpec(
                name=name,
                schema={"context": PluginContext},
                replayable=False,
                side_effect_class="ui",
                handler=target,
            )
        )
        result = ActionDispatcher(action_registry, history_provider=lambda: None).execute(
            name,
            payload={"context": context},
            summary=declaration.description,
        )
        if not isinstance(result, dict) or type(result.get("ok")) is not bool:
            raise TypeError("Plugin actions must return a result dictionary with boolean 'ok'")
        return result
    except Exception as error:
        _log.exception("Plugin action %r failed", manifest.id)
        return {
            "ok": False,
            "available": True,
            "error": f"Plugin action {manifest.id!r} failed: {error}",
        }


def resolve_plugin_statefulness(
    manifest: PluginManifest,
    plugin_settings: dict[str, Any] | None = None,
) -> bool:
    """Resolve whether a plugin should persist window state."""
    if plugin_settings is None:
        try:
            import chisurf as cs

            plugin_settings = cs.core.settings.cs_settings.get("plugins", {})
        except Exception:
            plugin_settings = {}
    if not isinstance(plugin_settings, dict):
        plugin_settings = {}

    statefulness_settings = plugin_settings.get("statefulness", {})
    if not isinstance(statefulness_settings, dict):
        statefulness_settings = {}

    overrides = statefulness_settings.get("per_plugin", {})
    if not isinstance(overrides, dict):
        overrides = {}

    for key in (manifest.id, manifest.state_namespace, manifest.display_name):
        if key not in overrides:
            continue
        override = overrides[key]
        if isinstance(override, str) and override.lower() == "plugin_default":
            continue
        return bool(override)

    mode = str(statefulness_settings.get("mode", "plugin_default")).lower()
    if mode in {"enabled", "force_enabled", "true"}:
        return True
    if mode in {"disabled", "force_disabled", "false"}:
        return False
    return manifest.statefulness.enabled
