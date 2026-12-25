"""The user's settings folder, for code that must not load the settings to find it.

``chisurf.core.settings`` reads every settings file and imports MMFDB when it is imported, its
``path_utils`` with it. ``chisurf.plugins`` needs the folder on every import, before any of that.
"""

from __future__ import annotations

import ctypes
import os
import pathlib
import sys


def _set_hidden_on_windows(path: pathlib.Path) -> None:
    """Set the hidden attribute on Windows for the given path.

    This uses WinAPI via ctypes to OR the FILE_ATTRIBUTE_HIDDEN flag without
    clearing existing attributes.
    """
    if sys.platform != "win32":  # also tells the type checker ctypes.windll exists
        return
    try:
        FILE_ATTRIBUTE_HIDDEN = 0x2
        GetFileAttributesW = ctypes.windll.kernel32.GetFileAttributesW
        SetFileAttributesW = ctypes.windll.kernel32.SetFileAttributesW
        GetFileAttributesW.argtypes = [ctypes.c_wchar_p]
        GetFileAttributesW.restype = ctypes.c_uint32
        SetFileAttributesW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32]
        SetFileAttributesW.restype = ctypes.c_int

        attrs = GetFileAttributesW(str(path))
        if attrs == 0xFFFFFFFF:  # INVALID_FILE_ATTRIBUTES
            return
        # OR the hidden flag
        SetFileAttributesW(str(path), attrs | FILE_ATTRIBUTE_HIDDEN)
    except Exception:
        # Fail silently if we cannot set the attribute
        pass


def user_folder() -> pathlib.Path:
    """The folder of all per-user state (settings, database, object store, plugins), made when missing.

    ``CHISURF_SETTINGS_DIR`` names it, for the hermetic tests and for users who want another place;
    without it it is ``~/.chisurf``, hidden on Windows when this call makes it.
    """
    override = os.environ.get("CHISURF_SETTINGS_DIR")
    if override:
        path = pathlib.Path(override).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path
    path = pathlib.Path.home() / ".chisurf"
    existed_before = path.exists()
    path.mkdir(parents=True, exist_ok=True)
    if not existed_before:
        _set_hidden_on_windows(path)
    return path
