"""mmfdb-admin: Multiparametric Fluorescence Database management.

The window is the native emtk app (``gui/app.py``, ``entrypoints.emtk`` in the
manifest); the shell opens it. Importing the package imports no GUI toolkit.
"""

from __future__ import annotations

if __name__ == "__main__":
    from chisurf.emtk.__main__ import main as _launch

    _launch(["--plugin", "mmfdb_admin"])
