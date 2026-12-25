"""The formats plugin's burst-folder import: legacy burstwise analysis folders
(bi4_bur/bg4/br4/BIDs/Info/.mti) into one .pto per measurement, its TTTR files included."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

from chisurf.plugins.core.formats.fluorescence.burstwise_import import (
    BurstwiseImportError,
    ImportReport,
    convert_folder,
    dictionary_columns,
    parse_info,
    parse_mti,
    read_legacy_table,
    rename_columns,
    scan_folder,
)


def create_mti_resolver(
    old_prefix: str, new_prefix: str
) -> Callable[[str, dict[str, float]], Path | None]:
    """Resolve raw TTTR from .mti paths by replacing old root prefix with local root prefix.

    Parameters
    ----------
    old_prefix : str
        Old root prefix recorded in .mti (e.g. ``N:\\``).
    new_prefix : str
        Local directory path replacing the old prefix.

    Returns
    -------
    Callable[[str, dict[str, float]], Path | None]
    """
    old_clean = old_prefix.strip().replace("\\", "/").rstrip("/")
    new_path = Path(new_prefix.strip()).expanduser().resolve()

    def resolver(stem: str, mti: dict[str, float]) -> Path | None:
        norm_stem = stem.lower()
        matching_key = None
        for key in mti:
            p_name = key.replace("\\", "/").split("/")[-1]
            if Path(p_name).stem.lower() == norm_stem:
                matching_key = key
                break
        if not matching_key:
            for key in mti:
                if norm_stem in key.lower():
                    matching_key = key
                    break
        if not matching_key:
            return None

        key_norm = matching_key.replace("\\", "/")
        if old_clean and key_norm.lower().startswith(old_clean.lower()):
            rel = key_norm[len(old_clean) :].lstrip("/")
        elif old_clean and (":/" in key_norm or ":\\" in matching_key):
            drive_stripped = (
                re.sub(r"^[a-zA-Z]:[/|\\]+", "", matching_key).replace("\\", "/").lstrip("/")
            )
            rel = drive_stripped
        else:
            rel = key_norm.lstrip("/")

        cand = new_path / rel
        if cand.is_file():
            return cand
        if cand.parent.is_dir():
            for ext in (".ht3", ".spc", ".ptu", ".pt3", ".phu", ".t3r", ".ht2"):
                alt = cand.parent / f"{cand.stem}{ext}"
                if alt.is_file():
                    return alt
        return None

    return resolver


def create_beside_resolver(
    folder: str | Path,
) -> Callable[[str, dict[str, float]], Path | None]:
    """Match <stem>.ht3/.spc/.ptu next to the burstwise folder.

    Parameters
    ----------
    folder : str or Path
        The burstwise analysis directory.

    Returns
    -------
    Callable[[str, dict[str, float]], Path | None]
    """
    folder_path = Path(folder).expanduser().resolve()

    def resolver(stem: str, mti: dict[str, float]) -> Path | None:
        return stem_file(stem, [folder_path.parent, folder_path])

    return resolver


def stem_file(stem: str, dirs) -> Path | None:
    """``<stem>.<ext>`` (a split's ``Split_`` prefix and ``-NNNN`` suffix also stripped) in the
    first of *dirs* holding one."""
    unsplit = re.sub(r"-\d+$", "", re.sub(r"^Split_", "", stem, flags=re.IGNORECASE))
    stems = [stem] + ([unsplit] if unsplit and unsplit != stem else [])
    for d in dirs:
        for s in stems:
            for ext in (".ht3", ".spc", ".ptu", ".pt3", ".phu", ".t3r", ".ht2"):
                cand = Path(d) / f"{s}{ext}"
                if cand.is_file() and not cand.name.startswith("."):
                    return cand
    return None


def _mti_entry(stem: str, mti: dict[str, float]) -> str | None:
    """The .mti path whose file name has *stem* as its stem (else contains it)."""
    want = stem.lower()
    names = {key: key.replace("\\", "/").split("/")[-1] for key in mti}
    for key, name in names.items():
        if Path(name).stem.lower() == want:
            return key
    found = [key for key, name in names.items() if want in name.lower()]
    return found[0] if len(found) == 1 else None


def create_auto_resolver(
    folder: str | Path,
    old_prefix: str = "",
    new_prefix: str = "",
    search_depth: int = 3,
    search_dirs: list[str] | tuple[str, ...] = (),
) -> Callable[[str, dict[str, float]], Path | None]:
    """The measurement file of a stem, by what the folder says first: the path the ``.mti``
    recorded (when it exists here), that path with *old_prefix* replaced by *new_prefix*, its file
    name searched in *search_dirs* (folders the user located) and then the folder's parent tree
    (*search_depth* levels), then ``<stem>.<ext>`` in *search_dirs* and beside the folder
    (:func:`create_beside_resolver`)."""
    folder_path = Path(folder).expanduser().resolve()
    located = [Path(d).expanduser() for d in search_dirs if str(d)]
    remap = create_mti_resolver(old_prefix, new_prefix) if old_prefix and new_prefix else None

    def search(name: str) -> Path | None:
        roots = [*located, folder_path.parent, folder_path.parent.parent]
        for root in roots:
            if not root.is_dir():
                continue
            for depth in range(search_depth + 1):
                for cand in root.glob("/".join(["*"] * depth + [name]) if depth else name):
                    if cand.is_file():
                        return cand
        return None

    def resolver(stem: str, mti: dict[str, float]) -> Path | None:
        entry = _mti_entry(stem, mti or {})
        if entry is not None:
            recorded = Path(entry.replace("\\", "/"))
            if recorded.is_file():
                return recorded
            if remap is not None:
                found = remap(stem, mti)
                if found is not None:
                    return found
            found = search(recorded.name)
            if found is not None:
                return found
        return stem_file(stem, [*located, folder_path.parent, folder_path])

    return resolver


__all__ = [
    "BurstwiseImportError",
    "ImportReport",
    "convert_folder",
    "create_auto_resolver",
    "create_beside_resolver",
    "create_mti_resolver",
    "dictionary_columns",
    "parse_info",
    "parse_mti",
    "read_legacy_table",
    "rename_columns",
    "scan_folder",
]
