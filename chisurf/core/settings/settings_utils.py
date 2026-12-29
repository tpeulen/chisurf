from __future__ import annotations

import copy
import json
import logging
import pathlib
import shutil

import numpy as np
import yaml

from .file_utils import safe_open_file

#: The C (libyaml) safe loader where PyYAML has one: the settings files are read before the first
#: frame, and the pure-Python reader took ~0.25 s for them. Both build the same data.
_SafeLoader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def _safe_load(stream):
    """``yaml.safe_load`` through :data:`_SafeLoader`."""
    return yaml.load(stream, Loader=_SafeLoader)


from .path_utils import get_path


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively overlay ``override`` onto ``base`` (override wins on leaves).

    Nested dicts are merged key-by-key; every other value (including lists) is
    replaced wholesale by ``override``.
    """
    merged = dict(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def prune_defaults(values, defaults):
    """Recursively drop entries of *values* that match *defaults*.

    Parameters
    ----------
    values, defaults : dict
        A user settings mapping and the packaged defaults it overlays.

    Returns
    -------
    dict
        Only what differs; a section left empty is dropped.

    Examples
    --------
    >>> prune_defaults({"a": 1, "b": {"c": 2, "d": 3}}, {"a": 1, "b": {"c": 2}})
    {'b': {'d': 3}}
    """
    if not isinstance(values, dict) or not isinstance(defaults, dict):
        return values
    out = {}
    for key, value in values.items():
        if key not in defaults:
            out[key] = value
            continue
        default = defaults[key]
        if isinstance(value, dict) and isinstance(default, dict):
            nested = prune_defaults(value, default)
            if nested:
                out[key] = nested
        elif value != default:
            out[key] = value
    return out


#: Settings whose shipped default changed, with the values it used to have. A
#: user file holding one of those was, as far as anyone can tell, holding the
#: old default -- files were seeded with a full copy of the defaults until
#: 26.1 -- so the value is dropped and the new default applies.
FORMER_DEFAULTS: dict[tuple, tuple] = {
    # Shipped as 0.2 while nothing read it; the plots drew the other fits of a
    # group at a hard-coded 0.4, which is the look the setting now keeps.
    ("gui", "plot", "colors", "inactive_transparency"): (0.2,),
    # 0.35 was ignored (the grid drew at the theme's strength); 0.3 is that strength.
    ("gui", "plot", "grid_alpha"): (0.35,),
}

#: Settings that no longer exist. A user file still holding one is cleaned on load,
#: so a value that does nothing cannot sit in the file looking as if it did.
#: ``gui.plot``: the renderer choice (emtk is the only one), the options of the
#: removed pyqtgraph renderer, and a "hide titles" switch no plot ever read. The other ``gui``
#: keys belonged to the removed Qt window; the code editor keeps its look in its own settings.
RETIRED_KEYS: tuple[tuple, ...] = (
    ("gui", "plot", "backend"),
    ("gui", "plot", "pyqtgraph_config"),
    ("gui", "plot", "hideTitle"),
    ("gui", "application_font_size"),
    ("gui", "table"),
    ("gui", "fit_models"),
    ("gui", "fit_progress_close_delay_ms"),
    ("gui", "dock_tab_colors"),
    ("gui", "memory_widget_update_interval_ms"),
    ("gui", "collapsible_box"),
    ("gui", "ribbon"),
    ("gui", "dev_mode"),
    ("gui", "editor", "caret_line_background_color"),
    ("gui", "editor", "caret_line_visible"),
    ("gui", "editor", "color_scheme"),
    ("gui", "editor", "default_color"),
    ("gui", "editor", "font_family"),
    ("gui", "editor", "font_size"),
    ("gui", "editor", "language"),
    ("gui", "editor", "line_numbers_visible"),
    ("gui", "editor", "margins_background_color"),
    ("gui", "editor", "marker_background_color"),
    ("gui", "editor", "paper_color"),
)


def _parent(mapping: dict, path: tuple) -> dict | None:
    """The mapping holding the last key of *path*, or ``None``."""
    parent: object = mapping
    for key in path[:-1]:
        parent = parent.get(key) if isinstance(parent, dict) else None
    return parent if isinstance(parent, dict) else None


def _drop_former_defaults(user: dict) -> dict:
    """Remove the values :data:`FORMER_DEFAULTS` lists, and the :data:`RETIRED_KEYS`, from a user mapping."""
    for path, former in FORMER_DEFAULTS.items():
        parent = _parent(user, path)
        if parent is not None and parent.get(path[-1]) in former:
            del parent[path[-1]]
    for path in RETIRED_KEYS:
        parent = _parent(user, path)
        if parent is not None:
            parent.pop(path[-1], None)
    return user


def _migrate_plugin_addresses(settings: dict) -> dict:
    """Move stored menu-address preferences to the current spectroscopy hierarchy."""

    def address(value):
        if not isinstance(value, str):
            return value
        for old, new in (
            ("Imaging:", "Spectroscopy:Imaging:"),
            ("Spectroscopy:Fluorescence Correlation Spectroscopy:", "Spectroscopy:Correlation:"),
            ("Spectroscopy:Fluorescence decay:", "Spectroscopy:Decay:"),
        ):
            if value.startswith(old):
                return new + value[len(old) :]
        return value

    def keyed(mapping):
        if not isinstance(mapping, dict):
            return mapping
        result = dict(mapping)
        for key in mapping:
            current = address(key)
            if current != key:
                result.setdefault(current, result[key])
                del result[key]
        return result

    plugins = settings.get("plugins")
    if not isinstance(plugins, dict):
        return settings
    for key in ("disabled_plugins", "toolbar_plugins"):
        if isinstance(plugins.get(key), list):
            plugins[key] = [address(value) for value in plugins[key]]
    if "plugin_order" in plugins:
        plugins["plugin_order"] = keyed(plugins["plugin_order"])
    statefulness = plugins.get("statefulness")
    if isinstance(statefulness, dict) and "per_plugin" in statefulness:
        statefulness["per_plugin"] = keyed(statefulness["per_plugin"])
    return settings


def get_chisurf_settings(setting_file: pathlib.Path, use_source_folder: bool = False) -> dict:
    """Return a settings file's content: packaged defaults, overlaid by the user's.

    The packaged (source) settings are deep-merged *underneath* the user file,
    so the user file needs to hold only what the user changed -- and it is not
    seeded any more. A file seeded by an older ChiSurf holds a copy of every
    default of its day, which froze each of them as if chosen; on load such a
    file is migrated once: values equal to the current defaults, or to a
    former default (:data:`FORMER_DEFAULTS`), are removed and the file is
    rewritten with what remains. Pass ``use_source_folder=True`` to read the
    packaged defaults directly.

    Parameters
    ----------
    setting_file : pathlib.Path
        The user's settings file. It need not exist.
    use_source_folder : bool
        Read the packaged defaults only.

    Returns
    -------
    dict
    """
    package_path = pathlib.Path(__file__).parent
    original_settings = package_path / setting_file.parts[-1]

    def _read(path: pathlib.Path) -> dict:
        return safe_open_file(
            file_path=path,
            processor=_safe_load,
            default_value={},
            error_message=f"Error opening settings file {path}",
        )

    if use_source_folder or not setting_file.is_file():
        return _read(original_settings)
    defaults = _read(original_settings)
    user = _read(setting_file)
    if not (isinstance(defaults, dict) and isinstance(user, dict)):
        return user if user else defaults
    if setting_file.name == "settings_chisurf.yaml":
        migrated = prune_defaults(
            _drop_former_defaults(_migrate_plugin_addresses(copy.deepcopy(user))), defaults
        )
        if migrated != user:
            try:
                with open(setting_file, "w", encoding="utf-8") as fh:
                    yaml.safe_dump(migrated, fh, default_flow_style=False, sort_keys=False)
            except OSError:
                logging.getLogger(__name__).warning(
                    "could not rewrite %s without its copied defaults", setting_file
                )
            user = migrated
    return _deep_merge(defaults, user)


def copy_settings_to_user_folder():
    """Copies all settings files from the package directory to the user folder,
    ensuring that existing files are not overwritten.
    """
    package_path = pathlib.Path(__file__).parent
    user_settings_path = get_path("settings")
    user_settings_path.mkdir(parents=True, exist_ok=True)

    for file in package_path.iterdir():
        if not file.is_file():
            continue
        # The main settings file is not copied: it is read as defaults overlaid by
        # the user's file, and a copy would pin every default of this release (see
        # get_chisurf_settings).
        if file.name == "settings_chisurf.yaml":
            continue
        destination_file = user_settings_path / file.name
        if not destination_file.exists():  # Avoid overwriting existing files
            shutil.copyfile(file, destination_file)

    # Also copy style files
    copy_styles_to_user_folder()


#: SHA-256 of the style sheets earlier versions put into the user's folder. A file that is one of
#: them was never edited and is replaced; from now on :data:`SHIPPED_STYLES` remembers them.
FORMER_STYLES = frozenset(
    {
        "a474c5d5d631a0ca3526c83a7f0566f997ba323bd500cfb3cb333149bbc97b56",  # dark.css
        "d494982aa27f0a4224d73a91168745055c3159d6cde10e4191fdcbf39a9dd34e",  # dark.css
        "ed9ada5189e2dc1cf7c57907fa7fdd613a42ababf0c1254e9bf412ed4f9b5d67",  # dark.css
        "f4dbef68791f169c3b2c2090a314d1ae5098b235d6dc5c61e1ce88472a1dfa2d",  # dark.css
        "9dc227230b1bd8e858905fcf28257ecc516a88b803a332da4a1c00f967089ce3",  # dark_blue.css
        "5e56371e835a8263850e4da73ce8adecb520485cc8feabf297bb2e55c80b259e",  # dark_green.css
        "c276a70913b15c072a389e9cd5dc61a823f97c77f121a46836b00fc67ce36e8a",  # dark_orange.css
        "f3b913da769dfd5301aa101541443972e49d99514ec818f4c785b3cc8baaea23",  # dark_violet.css
        "527b6d4ccb7d26ed8b3b9cbab444f2d4f7553ddc10947d5f6cbd491d0a01c3e4",  # light.css
        "ba5f900bc51c2297b55fba28115ca7efcfa4d822197659b013e2dc602d62ff86",  # light.css
    }
)

#: Beside the user's style sheets: name -> SHA-256 of what ChiSurf put there.
SHIPPED_STYLES = ".shipped.json"


def _shipped_styles() -> list[pathlib.Path]:
    """The style sheets of emtk, found by file system path, never by import.

    This module runs at chisurf.core.settings import time, and importing emtk here would drag the
    GUI toolkit stack into every pure-compute process (the burst MLE engine must stay importable
    without it). find_spec() locates the package without executing it; a browser page that ships
    chisurf.core alone has none.
    """
    import importlib.util

    try:
        spec = importlib.util.find_spec("emtk")
    except (ImportError, ValueError):
        return []
    if spec is None or not spec.origin:
        return []
    return sorted((pathlib.Path(spec.origin).parent / "styles").glob("*.css"))


def copy_styles_to_user_folder():
    """Put emtk's style sheets into the user's styles folder, as examples to edit.

    A sheet that is still the one ChiSurf put there is replaced when emtk has a new version of it;
    one the user has edited stays as it is.
    """
    import hashlib

    sheets = _shipped_styles()
    if not sheets:
        return
    folder = get_path("settings") / "styles"
    record = folder / SHIPPED_STYLES
    try:
        put = json.loads(record.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        put = {}
    before = dict(put) if isinstance(put, dict) else {}
    put = dict(before)
    for sheet in sheets:
        target = folder / sheet.name
        try:
            new = sheet.read_bytes()
            old = target.read_bytes() if target.is_file() else None
            if old != new:
                if old is not None:
                    known = hashlib.sha256(old).hexdigest()
                    if known != before.get(sheet.name) and known not in FORMER_STYLES:
                        continue  # edited by the user
                folder.mkdir(parents=True, exist_ok=True)
                target.write_bytes(new)
            put[sheet.name] = hashlib.sha256(new).hexdigest()
        except OSError:
            continue
    if put != before:
        try:
            record.write_text(json.dumps(put, indent=1), encoding="utf-8")
        except OSError:
            pass


def update_settings_section(section: str, values: dict) -> bool:
    """Merge *values* into one top-level section of the user's settings file.

    The one place that writes ``settings_chisurf.yaml`` for a caller that owns a
    single section. Three things it gets right that hand-rolled writers in the
    tree did not:

    **It writes the user's file**, ``get_path('settings')/settings_chisurf.yaml``
    -- not the packaged defaults inside the installed package. Settings are
    loaded as *packaged defaults deep-merged with the user file, user wins*, so
    a write into the package directory is silently discarded on the next start
    (and may not even be writable on a pip/conda install).

    **It merges rather than dumps the whole tree.** Dumping the live
    ``cs_settings`` bakes every merged default into the user file and destroys
    the explanatory comments in it.

    **It uses ``safe_dump``**, so a stray non-plain object cannot write
    python-specific YAML tags that later fail to load.

    Parameters
    ----------
    section : str
        Top-level key, e.g. ``"plugins"``.
    values : dict
        Keys to set within that section. Keys absent here are left alone, so two
        tools owning different keys of the same section do not clobber each
        other.

    Returns
    -------
    bool
        True when the file was written.

    """
    settings_file = get_path("settings") / "settings_chisurf.yaml"
    try:
        # No user file yet is the normal first write, not an error to report.
        data = (
            safe_open_file(
                file_path=settings_file,
                processor=_safe_load,
                default_value={},
                error_message=f"Error opening settings file {settings_file}",
            )
            if settings_file.is_file()
            else {}
        )
        if not isinstance(data, dict):
            data = {}
        block = data.get(section)
        if not isinstance(block, dict):
            block = {}
        block.update(copy.deepcopy(values))
        data[section] = block
        settings_file.parent.mkdir(parents=True, exist_ok=True)
        with open(settings_file, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh, default_flow_style=False, sort_keys=False)
        return True
    except Exception:
        logging.getLogger(__name__).exception(
            "Could not write section %r to %s", section, settings_file
        )
        return False


def build_fret_rda_axis(
    rda_min: float,
    rda_max: float,
    rda_resolution: int,
    rda_scale: str | None = None,
) -> np.ndarray:
    if rda_resolution < 2:
        rda_resolution = 2
    scale = str(rda_scale or "log").lower()
    try:
        if scale.startswith("lin"):
            axis = np.linspace(
                float(rda_min),
                float(rda_max),
                int(rda_resolution),
                dtype=np.float64,
            )
        else:
            axis = np.logspace(
                start=np.log10(float(rda_min)),
                stop=np.log10(float(rda_max)),
                num=int(rda_resolution),
                dtype=np.float64,
            )
    except Exception:
        try:
            axis = np.linspace(
                float(rda_min),
                float(rda_max),
                int(rda_resolution),
                dtype=np.float64,
            )
        except Exception:
            axis = np.linspace(1.0, 130.0, 96, dtype=np.float64)
    return axis


def set_fret_rda_axis(
    rda_min: float,
    rda_max: float,
    rda_resolution: int,
    rda_scale: str | None = None,
) -> bool:
    """Persist global FRET R_DA axis settings in the user's settings YAML.

    The values are stored under the ``fret`` section as ``rda_min``,
    ``rda_max``, ``rda_resolution`` and optionally ``rda_scale`` ("log" or
    "lin") and are used to build the distance grid for FRET-related models.
    """
    try:
        settings_file = get_path("settings") / "settings_chisurf.yaml"
        data = safe_open_file(
            file_path=settings_file,
            processor=_safe_load,
            default_value={},
            error_message=f"Error opening settings file {settings_file}",
        )
        if not isinstance(data, dict):
            data = {}
        fret_cfg = data.get("fret")
        if not isinstance(fret_cfg, dict):
            fret_cfg = {}
            data["fret"] = fret_cfg
        fret_cfg["rda_min"] = float(rda_min)
        fret_cfg["rda_max"] = float(rda_max)
        fret_cfg["rda_resolution"] = int(rda_resolution)
        if rda_scale is not None:
            fret_cfg["rda_scale"] = str(rda_scale)
        with open(settings_file, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh, default_flow_style=False)
        return True
    except Exception:
        return False


def apply_fret_rda_axis(
    rda_min: float,
    rda_max: float,
    rda_resolution: int,
    rda_scale: str = "log",
) -> np.ndarray | None:
    """Persist the FRET R_DA axis, make it the live one and return it.

    Swaps *rda_min* and *rda_max* when they are reversed and falls back to a
    ``"log"`` scale for anything but ``"log"`` / ``"lin"``. The live settings
    (``chisurf.core.settings.fret``) and ``chisurf.core.fluorescence.rda_axis``
    change only after the settings file was written; fits that use the axis
    must be updated by the caller.

    Returns
    -------
    numpy.ndarray or None
        The new axis, ``None`` when the settings could not be written.
    """
    import chisurf

    scale = str(rda_scale or "log").strip().lower()
    if scale not in ("log", "lin"):
        scale = "log"
    low, high = sorted((float(rda_min), float(rda_max)))
    count = int(rda_resolution)
    if not set_fret_rda_axis(rda_min=low, rda_max=high, rda_resolution=count, rda_scale=scale):
        return None
    settings = chisurf.core.settings
    if not isinstance(getattr(settings, "fret", None), dict):
        settings.fret = {}
    settings.fret.update(rda_min=low, rda_max=high, rda_resolution=count, rda_scale=scale)
    axis = build_fret_rda_axis(low, high, count, scale)
    chisurf.core.fluorescence.rda_axis = axis
    return axis


def set_optimization_settings(
    sampling: dict | None = None,
    leastsq: dict | None = None,
    mcts: dict | None = None,
) -> bool:
    """Persist optimisation settings in the user's settings YAML.

    The sampling settings are what a run is actually configured by -- which
    sampler, how long, how the chains are stored -- so a dialog that changed
    them only for the session would be a dialog that lies about what the next
    run does.

    Parameters
    ----------
    sampling : dict, optional
        Keys to merge into ``optimization.sampling``.
    leastsq : dict, optional
        Keys to merge into ``optimization.leastsq``.
    mcts : dict, optional
        Keys to merge into ``optimization.mcts`` (the model search).

    Returns
    -------
    bool
        Whether the file was written.
    """
    try:
        settings_file = get_path("settings") / "settings_chisurf.yaml"
        data = safe_open_file(
            file_path=settings_file,
            processor=_safe_load,
            default_value={},
            error_message=f"Error opening settings file {settings_file}",
        )
        if not isinstance(data, dict):
            data = {}
        optimization = data.get("optimization")
        if not isinstance(optimization, dict):
            optimization = {}
            data["optimization"] = optimization
        for key, values in (("sampling", sampling), ("leastsq", leastsq), ("mcts", mcts)):
            if not values:
                continue
            section = optimization.get(key)
            if not isinstance(section, dict):
                section = {}
                optimization[key] = section
            section.update(values)
        with open(settings_file, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh, default_flow_style=False)
        return True
    except Exception:
        return False


def set_check_experiment_config_updates_on_startup(check_updates: bool) -> bool:
    try:
        settings_file = get_path("settings") / "settings_chisurf.yaml"
        data = safe_open_file(
            file_path=settings_file,
            processor=_safe_load,
            default_value={},
            error_message=f"Error opening settings file {settings_file}",
        )
        if not isinstance(data, dict):
            data = {}
        data["check_experiment_config_updates_on_startup"] = bool(check_updates)
        with open(settings_file, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh, default_flow_style=False)
        return True
    except Exception:
        return False


def set_mmfdb_login_settings(mmfdb_settings: dict) -> bool:
    """Persist MMFDB login settings in the user's settings YAML.

    Parameters
    ----------
    mmfdb_settings : dict
        MMFDB settings to merge into the ``mmfdb`` section of
        ``settings_chisurf.yaml``.

    Returns
    -------
    bool
        ``True`` when the settings file was written successfully.
    """
    try:
        settings_file = get_path("settings") / "settings_chisurf.yaml"
        data = safe_open_file(
            file_path=settings_file,
            processor=_safe_load,
            default_value={},
            error_message=f"Error opening settings file {settings_file}",
        )
        if not isinstance(data, dict):
            data = {}
        mmfdb_cfg = data.get("mmfdb")
        if not isinstance(mmfdb_cfg, dict):
            mmfdb_cfg = {}
            data["mmfdb"] = mmfdb_cfg
        mmfdb_cfg.update(mmfdb_settings)
        with open(settings_file, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh, default_flow_style=False)
        return True
    except Exception:
        return False


def set_data_loading_settings(data_loading_settings: dict) -> bool:
    """Persist data-loading (slow-storage staging) settings in the user YAML.

    Merges *data_loading_settings* into the ``data_loading`` section of
    ``settings_chisurf.yaml`` and also updates the in-memory
    ``chisurf.core.settings.cs_settings`` so the change takes effect without a
    restart.

    Parameters
    ----------
    data_loading_settings : dict
        Keys understood by :func:`chisurf.plugins.core.formats.staging._settings`
        (``enabled``, ``threshold_mbps``, ``min_size``, ``chunk_bytes``,
        ``probe_bytes`` ...).

    Returns
    -------
    bool
        ``True`` when the settings file was written successfully.
    """
    try:
        settings_file = get_path("settings") / "settings_chisurf.yaml"
        data = safe_open_file(
            file_path=settings_file,
            processor=_safe_load,
            default_value={},
            error_message=f"Error opening settings file {settings_file}",
        )
        if not isinstance(data, dict):
            data = {}
        section = data.get("data_loading")
        if not isinstance(section, dict):
            section = {}
            data["data_loading"] = section
        section.update(data_loading_settings)
        with open(settings_file, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh, default_flow_style=False)
        # Reflect the change in the live settings dict.
        try:
            import chisurf.core.settings as _cs_settings

            live = _cs_settings.cs_settings.get("data_loading")
            if not isinstance(live, dict):
                live = {}
                _cs_settings.cs_settings["data_loading"] = live
            live.update(data_loading_settings)
        except Exception:
            pass
        return True
    except Exception:
        return False


def set_gui_setting(key: str, value) -> bool:
    """Persist ``gui.<key>`` in the user's settings YAML and in the running settings.

    The user's file holds only what they changed, over the packaged defaults, so it is
    created empty when missing. Returns True when the value was saved.
    """
    try:
        settings_file = get_path("settings") / "settings_chisurf.yaml"

        # Create an empty settings file if it doesn't exist: it holds only what
        # the user changed, over the packaged defaults.
        if not settings_file.is_file():
            settings_file.parent.mkdir(parents=True, exist_ok=True)
            with open(settings_file, "w", encoding="utf-8") as fh:
                yaml.safe_dump({}, fh)

        data = safe_open_file(
            file_path=settings_file,
            processor=_safe_load,
            default_value={},
            error_message=f"Error opening settings file {settings_file}",
        )
        if not isinstance(data, dict):
            data = {}

        # Ensure gui section exists *and is the one attached to ``data``* — a
        # ``data.get('gui', {})`` default is an orphan dict, so the write would be
        # silently dropped for a settings file that has no ``gui:`` section yet.
        gui_cfg = data.get("gui")
        if not isinstance(gui_cfg, dict):
            gui_cfg = {}
        data["gui"] = gui_cfg

        gui_cfg[key] = value
        with open(settings_file, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh, default_flow_style=False)
        # The in-memory settings follow, so a window made later in this process starts alike.
        try:
            from chisurf.core.settings import cs_settings

            cs_settings.setdefault("gui", {})[key] = value
        except Exception:
            pass
        return True
    except Exception:
        return False


def set_use_ribbon_interface(use_ribbon: bool) -> bool:
    """Persist the ribbon interface state in the user's settings YAML.

    Args:
        use_ribbon: If True, the ribbon interface will be enabled on startup.
                   If False, the traditional menu bar will be used.
    Returns:
        True if the setting was saved successfully, False otherwise.
    """
    return set_gui_setting("use_ribbon_interface", bool(use_ribbon))


def set_modal_blur(enabled: bool) -> bool:
    """Persist whether a modal window blurs what is behind it (``gui.modal_blur``)."""
    return set_gui_setting("modal_blur", bool(enabled))


def set_language(code: str) -> bool:
    """Persist the UI language code in the user's settings YAML (``gui.language``).

    Parameters
    ----------
    code
        Two-letter locale code (e.g. ``"en"``, ``"de"``). The change takes effect
        on the next GUI start, when the ``QTranslator`` is installed.

    Returns
    -------
    bool
        True if the setting was saved successfully, False otherwise.
    """
    try:
        settings_file = get_path("settings") / "settings_chisurf.yaml"

        # Create an empty settings file if it doesn't exist: it holds only what
        # the user changed, over the packaged defaults.
        if not settings_file.is_file():
            settings_file.parent.mkdir(parents=True, exist_ok=True)
            with open(settings_file, "w", encoding="utf-8") as fh:
                yaml.safe_dump({}, fh)

        data = safe_open_file(
            file_path=settings_file,
            processor=_safe_load,
            default_value={},
            error_message=f"Error opening settings file {settings_file}",
        )
        if not isinstance(data, dict):
            data = {}

        # See the note in :func:`set_use_ribbon`: the section has to be attached
        # to ``data`` before it is written, or the language never persists.
        gui_cfg = data.get("gui")
        if not isinstance(gui_cfg, dict):
            gui_cfg = {}
        data["gui"] = gui_cfg

        gui_cfg["language"] = str(code).strip() or "en"
        with open(settings_file, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh, default_flow_style=False)

        # Update the in-memory settings so a subsequent get_locale() is consistent.
        try:
            from chisurf.core.settings import cs_settings

            cs_settings.setdefault("gui", {})["language"] = gui_cfg["language"]
        except Exception:
            pass
        return True
    except Exception:
        return False


def set_acquisition_settings(acquisition_settings: dict) -> bool:
    """Persist acquisition settings in the user's settings YAML.

    Writes the full ``gui.acquisition`` section to ``settings_chisurf.yaml``
    and updates the in-memory ``cs_settings`` / ``gui`` dicts so changes
    take effect immediately without a restart.

    Parameters
    ----------
    acquisition_settings : dict
        Acquisition settings dict to store under ``gui.acquisition``.

    Returns
    -------
    bool
        ``True`` when the settings file was written successfully.
    """
    try:
        settings_file = get_path("settings") / "settings_chisurf.yaml"
        data = safe_open_file(
            file_path=settings_file,
            processor=_safe_load,
            default_value={},
            error_message=f"Error opening settings file {settings_file}",
        )
        if not isinstance(data, dict):
            data = {}

        # Ensure the gui section exists and is attached to ``data`` (see
        # :func:`set_use_ribbon`).
        gui_cfg = data.get("gui")
        if not isinstance(gui_cfg, dict):
            gui_cfg = {}
        data["gui"] = gui_cfg

        gui_cfg["acquisition"] = acquisition_settings

        with open(settings_file, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh, default_flow_style=False)

        # Also update the in-memory dicts so the change is immediate
        try:
            import chisurf.core.settings as _cs

            # gui is the same object as cs_settings['gui'], so updating one
            # updates both.  Use direct assignment to ensure the dict reference
            # is preserved.
            _cs.gui["acquisition"] = acquisition_settings
        except Exception:
            pass

        return True
    except Exception:
        return False
