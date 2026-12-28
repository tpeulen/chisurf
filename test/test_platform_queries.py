"""ChiSurf learns the version of Windows without WMI (:mod:`chisurf._platform_queries`)."""

from __future__ import annotations

import platform
import subprocess
import sys
import types

import pytest

from chisurf import _platform_queries


def test_only_windows_is_changed():
    module = types.SimpleNamespace(_wmi_query=1, _syscmd_ver=2)
    assert not _platform_queries.install(module, system="darwin")
    assert (module._wmi_query, module._syscmd_ver) == (1, 2)
    # A Python before 3.12 does not know WMI.
    assert not _platform_queries.install(types.SimpleNamespace(), system="win32")


def test_wmi_and_the_ver_command_are_not_asked():
    module = types.SimpleNamespace(_wmi_query=None, _syscmd_ver=None)
    assert _platform_queries.install(module, system="win32")
    with pytest.raises(OSError):  # what platform expects of a Python without WMI
        module._wmi_query("OS", "Version")
    assert module._syscmd_ver("win32", "", "") == ("win32", "", "")


@pytest.mark.skipif(sys.platform != "win32", reason="the version of Windows")
def test_windows_is_still_known():
    code = (
        "import sys, chisurf, platform, subprocess\n"
        "subprocess.Popen = None\n"  # no process is started for it
        "u = platform.uname()\n"
        "print(u.system, u.release, u.version, u.machine, sep='|')"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    system, release, version, machine = out.stdout.strip().splitlines()[-1].split("|")
    assert system == "Windows" and release and machine
    assert version == ".".join(map(str, sys.getwindowsversion().platform_version))
    assert platform.system() == "Windows"
