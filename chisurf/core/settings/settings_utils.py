from __future__ import annotations

import copy
import json
import logging
import pathlib
import shutil
from collections.abc import Callable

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


def get_chisurf_settings(setting_file: pathlib.Path, use_source_folder: bool = False) -> dict:
    """Return a settings file's content: packaged defaults, overlaid by the user's.

    The packaged settings are deep-merged *underneath* the user file, so that file needs to
    hold only what the user changed. It is read and never written here: a key that nothing
    reads does nothing, and a file that cannot be read gives the defaults.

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
    if not isinstance(user, dict):
        return defaults
    return _deep_merge(defaults, user)


#: The settings files a user edits in their own folder. ``settings_chisurf.yaml`` is not among
#: them: it is read as defaults overlaid by the user's file, and a copy would pin every default
#: of this release (see :func:`get_chisurf_settings`).
USER_COPIES = ("anisotropy_corrections.json", "settings_colors.yaml")


def copy_settings_to_user_folder():
    """Put the files of :data:`USER_COPIES` into the user's folder where they are missing."""
    package_path = pathlib.Path(__file__).parent
    user_settings_path = get_path("settings")
    user_settings_path.mkdir(parents=True, exist_ok=True)

    for name in USER_COPIES:
        destination_file = user_settings_path / name
        if not destination_file.exists():  # Avoid overwriting existing files
            shutil.copyfile(package_path / name, destination_file)

    # Also copy style files
    copy_styles_to_user_folder()


#: SHA-256 of the style sheets of the releases that kept no :data:`SHIPPED_STYLES`. A file that is
#: one of them was never edited, and is replaced like one the record names.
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


def _change_user_settings(change: Callable[[dict], None]) -> bool:
    """Let *change* edit the content of the user's ``settings_chisurf.yaml`` and write it back.

    The one writer of that file. It writes the user's file, not the packaged defaults inside
    the installed package, and only what the user's file holds: dumping the live settings would
    pin every default of this release. A file that cannot be read is kept beside the new one as
    ``settings_chisurf.yaml.unreadable``.

    Returns
    -------
    bool
        True when the file was written.
    """
    settings_file = get_path("settings") / "settings_chisurf.yaml"
    unreadable = object()
    try:
        data = (
            safe_open_file(
                file_path=settings_file,
                processor=_safe_load,
                default_value=unreadable,
                error_message=f"Error opening settings file {settings_file}",
            )
            if settings_file.is_file()
            else {}
        )
        if data is unreadable:
            shutil.copyfile(settings_file, f"{settings_file}.unreadable")
        if not isinstance(data, dict):
            data = {}
        change(data)
        settings_file.parent.mkdir(parents=True, exist_ok=True)
        with open(settings_file, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh, default_flow_style=False, sort_keys=False)
        return True
    except Exception:
        logging.getLogger(__name__).exception("Could not write %s", settings_file)
        return False


def _section(data: dict, *path: str) -> dict:
    """The mapping at *path* in *data*, made when it is missing."""
    for key in path:
        if not isinstance(data.get(key), dict):
            data[key] = {}
        data = data[key]
    return data


def update_settings_section(section: str, values: dict) -> bool:
    """Merge *values* into one top-level section of the user's settings file.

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
    values = copy.deepcopy(values)
    return _change_user_settings(lambda data: _section(data, section).update(values))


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
    values: dict = {
        "rda_min": float(rda_min),
        "rda_max": float(rda_max),
        "rda_resolution": int(rda_resolution),
    }
    if rda_scale is not None:
        values["rda_scale"] = str(rda_scale)
    return update_settings_section("fret", values)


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

    def change(data: dict) -> None:
        for key, values in (("sampling", sampling), ("leastsq", leastsq), ("mcts", mcts)):
            if values:
                _section(data, "optimization", key).update(values)

    return _change_user_settings(change)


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
    return update_settings_section("mmfdb", mmfdb_settings)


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
    if not update_settings_section("data_loading", data_loading_settings):
        return False
    import chisurf.core.settings as _cs_settings

    _section(_cs_settings.cs_settings, "data_loading").update(data_loading_settings)
    return True


def set_gui_setting(key: str, value) -> bool:
    """Persist ``gui.<key>`` in the user's settings YAML and in the running settings.

    The user's file holds only what they changed, over the packaged defaults, so it is
    created empty when missing. Returns True when the value was saved.
    """
    if not update_settings_section("gui", {key: value}):
        return False
    # The running settings follow, so a window made later in this process starts alike.
    from chisurf.core.settings import cs_settings

    _section(cs_settings, "gui")[key] = value
    return True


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
        on the next start of the window.

    Returns
    -------
    bool
        True if the setting was saved successfully, False otherwise.
    """
    return set_gui_setting("language", str(code).strip() or "en")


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
    return set_gui_setting("acquisition", acquisition_settings)
