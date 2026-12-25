"""cmc-light: SCPI-controlled 3-laser source for ALEX smFRET, on an ESP8266.

The names below are loaded when they are first used: the package itself imports none of its
modules, so none of them can wait for a package that is still loading.
"""

import sys
from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .client import LaserSource, ScpiError, find_instruments  # noqa: F401
    from .instrument import Instrument  # noqa: F401
    from .preview_edit import boundaries, drag_boundary, laser_windows, merge_windows  # noqa: F401
    from .sense import Reading, SenseError, Sensor, find_sensors  # noqa: F401
    from .sense_cal import Calibration  # noqa: F401
    from .seqcore import alex_steps  # noqa: F401
    from .sim import SimHardware, make_instrument  # noqa: F401
    from .steps_text import format_csv, format_steps  # noqa: F401
    from .steps_text import parse as parse_steps  # noqa: F401
    from .units import fmt_power  # noqa: F401

# Register 'cmc_light' in sys.modules if not present, pointing to this in-tree package
_self = sys.modules.get(__name__)
if _self is not None and "cmc_light" not in sys.modules:
    sys.modules["cmc_light"] = _self

#: Public name -> (module, name in it).
_EXPORTS = {
    "LaserSource": ("client", "LaserSource"),
    "ScpiError": ("client", "ScpiError"),
    "find_instruments": ("client", "find_instruments"),
    "Instrument": ("instrument", "Instrument"),
    "boundaries": ("preview_edit", "boundaries"),
    "drag_boundary": ("preview_edit", "drag_boundary"),
    "laser_windows": ("preview_edit", "laser_windows"),
    "merge_windows": ("preview_edit", "merge_windows"),
    "Reading": ("sense", "Reading"),
    "SenseError": ("sense", "SenseError"),
    "Sensor": ("sense", "Sensor"),
    "find_sensors": ("sense", "find_sensors"),
    "Calibration": ("sense_cal", "Calibration"),
    "alex_steps": ("seqcore", "alex_steps"),
    "SimHardware": ("sim", "SimHardware"),
    "make_instrument": ("sim", "make_instrument"),
    "format_csv": ("steps_text", "format_csv"),
    "format_steps": ("steps_text", "format_steps"),
    "parse_steps": ("steps_text", "parse"),
    "fmt_power": ("units", "fmt_power"),
}


def __getattr__(name: str) -> Any:
    """Load the module of an exported name on its first use."""
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module, attribute = _EXPORTS[name]
    value = getattr(import_module(f"{__name__}.{module}"), attribute)
    globals()[name] = value
    return value
