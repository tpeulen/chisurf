"""Formats: every file format of other software, in one place.

ChiSurf's own formats are ``.pto`` and decay sets (base). Whatever another program wrote or will
read -- decay histograms, Paris/Margarita setup files, ... -- is read and written here,
through :mod:`.api` (scripts), :mod:`.cli` (``chisurf-formats``) and the window (:mod:`.gui.app`).
"""

import importlib
import lzma
from typing import Any

import numpy as np

from .zipped import *

#: Attributes served lazily by :func:`__getattr__`, mapped to the submodule
#: that defines them. Importing the reader packages eagerly would pull the
#: whole fluorescence/pandas/scipy stack into every consumer of this package
#: -- including light ones such as :mod:`chisurf.plugins.core.formats.ascii` -- which
#: dominated GUI startup time.
_LAZY_SUBMODULES = ("fluorescence", "vv_vh")
_LAZY_ATTRIBUTES = {
    "write_vv_vh": "vv_vh",
    "read_vv_vh": "vv_vh",
    "read_vv_vh_pair": "vv_vh",
}


def __getattr__(name: str) -> Any:
    """Import reader submodules and their exports on first attribute access."""
    if name in _LAZY_SUBMODULES:
        module = importlib.import_module(f"{__name__}.{name}")
        globals()[name] = module
        return module
    if name in _LAZY_ATTRIBUTES:
        module = importlib.import_module(f"{__name__}.{_LAZY_ATTRIBUTES[name]}")
        value = getattr(module, name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    """List module contents including the lazily-imported names."""
    return sorted({*globals(), *_LAZY_SUBMODULES, *_LAZY_ATTRIBUTES})
