from __future__ import annotations

import pathlib

from chisurf.core.user_folder import user_folder


def get_path(path_type: str = "settings") -> pathlib.Path:
    """Get key chisurf paths.

    - For path_type == 'settings': returns the user's folder (chisurf/core/user_folder.py).
      Ensures it exists and marks it hidden on Windows (only when newly created).
    - For path_type == 'chisurf': returns the installed chisurf package directory.
      Never modifies attributes of the installed package directory.

    Any other ``path_type`` is a programming error and raises: the former
    catch-all silently returned the user settings directory, which turned a
    typo (``get_path('cs')``) into a path that merely never exists — the
    packaged experiment configuration was read from it and quietly ignored.

    Raises
    ------
    ValueError
        If ``path_type`` is neither ``'settings'`` nor ``'chisurf'``.
    """
    if path_type == "settings":
        return user_folder()

    elif path_type == "chisurf":
        # Return the chisurf package root directory
        return pathlib.Path(__file__).parent.parent.parent
    else:
        raise ValueError(f"Unknown path_type {path_type!r}; expected 'settings' or 'chisurf'.")
