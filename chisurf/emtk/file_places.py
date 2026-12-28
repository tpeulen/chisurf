"""What ChiSurf adds to the side list of emtk's file dialogs.

Favourite and recent folders are kept in the user's ChiSurf folder, so every window and the next
start offer the same ones; the working folder is a place of its own.
"""

from __future__ import annotations

from emtk.i18n import mark


def _working_folder():
    import chisurf

    return getattr(chisurf, "working_path", None)


def install() -> None:
    """Keep the dialogs' favourites in the user's folder and offer the working folder. Repeatable."""
    from emtk import places

    from chisurf.core.user_folder import user_folder

    places.configure(user_folder() / "file_places.json")
    places.add(mark("Working folder"), _working_folder, "🧪")
