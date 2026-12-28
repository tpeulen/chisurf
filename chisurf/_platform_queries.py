"""Windows' version without WMI.

``platform.system()`` and its siblings ask WMI for the version of Windows since Python 3.12. The
query runs on a thread of its own, and the caller gives up when WMI takes more than about a second
(a busy computer, the minutes after an installation or a login) -- while that thread goes on and
writes to the caller's stack, which is no longer there (CPython's ``PC/_wmimodule.cpp``). ChiSurf
asks on two threads at once, the frame loop and the update check. Starts on a busy Windows ended
with an access violation or an RPC error, or stayed in memory after the window had closed.

:func:`install` makes :mod:`platform` take the way it has for a Python without WMI: the version
Windows gives every program, the registry and the environment. The ``ver`` command, which that way
tries first, is left out: it starts two processes for the same number.
"""

from __future__ import annotations

import platform
import sys
from typing import Any


def install(module: Any = platform, system: str = sys.platform) -> bool:
    """Keep *module* from asking WMI; whether there was anything to do.

    Parameters
    ----------
    module : module
        :mod:`platform`, or a stand-in of a test.
    system : str
        ``sys.platform``.
    """
    if system != "win32" or not hasattr(module, "_wmi_query"):
        return False

    def no_wmi(*_keys: str) -> tuple[str, ...]:
        raise OSError("ChiSurf does not ask WMI")

    def no_ver(
        system: str = "", release: str = "", version: str = "", _platforms: tuple[str, ...] = ()
    ) -> tuple[str, str, str]:
        return system, release, version

    module._wmi_query = no_wmi
    module._syscmd_ver = no_ver
    return True
