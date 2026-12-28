"""What the workspace says about the machine it runs on, without Qt.

The lines the Qt window painted as a watermark over its empty workspace (OS, RAM,
Python, ChiSurf and library versions, thread and tttrlib environment, the log level)
and the process's CPU and memory use. The emtk shell draws them in its Start
document (:meth:`chisurf.emtk.main_app.EmtkShellApp._draw_start`). ``psutil`` is
optional: without it the RAM, CPU and memory figures are left out, never raised.
"""

from __future__ import annotations

import datetime
import logging
import os
import platform
import re
import shutil
import subprocess
import time
from importlib import metadata
from typing import Any


def _version(distribution: str) -> str | None:
    try:
        return metadata.version(distribution)
    except Exception:  # noqa: BLE001 - not installed, or another name
        return None


def _module_version(name: str) -> str | None:
    import sys

    module = sys.modules.get(name)
    return str(getattr(module, "__version__", "")) or _version(name)


def _ram() -> str | None:
    try:
        import psutil

        return f"{psutil.virtual_memory().total / 1024.0**3:.1f} GB"
    except Exception:  # noqa: BLE001 - psutil is optional
        return None


def system_info_lines() -> list[str]:
    """The machine, the versions and the environment, a line each.

    Returns
    -------
    list of str
        ``"OS: …"``, ``"RAM: …"``, ``"Python: …"``, ``"Date: …"``, ``"ChiSurf: …"``,
        the numpy and tttrlib versions, the thread and tttrlib environment variables
        that are set, and ``"Log level: …"``.
    """
    import chisurf

    name, release = platform.system(), platform.release()
    if name == "Windows" and (release == "11" or platform.version().startswith("10.0.26")):
        os_info = f"Windows 11 ({platform.version()})"
    else:
        os_info = f"{name} {release}".strip() or "Unknown OS"
    lines = [f"OS: {os_info}"]
    ram = _ram()
    if ram:
        lines.append(f"RAM: {ram}")
    gpu = gpu_device_name()
    if gpu:
        lines.append(f"GPU: {gpu}")
    lines.append(f"Python: {platform.python_version()}")
    lines.append(f"Date: {datetime.date.today():%Y-%m-%d}")
    lines.append(f"ChiSurf: {getattr(chisurf, '__version__', '?')}")
    for package in ("numpy", "tttrlib", "emtk"):
        # emtk states its own version: a source checkout on the path carries stale metadata.
        version = _module_version(package) if package == "emtk" else _version(package)
        if version:
            lines.append(f"{package}: {version}")
    for title, names in (
        (
            "Env(tttr)",
            ("TTTRLIB_VERBOSE", "TTTRLIB_DATA", "TTTRLIB_USE_OPENMP", "TTTRLIB_NUM_THREADS"),
        ),
        ("Threads", ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "MKL_THREADING_LAYER")),
    ):
        short = {
            "MKL_NUM_THREADS": "MKL",
            "OMP_NUM_THREADS": "OMP",
            "MKL_THREADING_LAYER": "MKL_LAYER",
        }
        parts = [f"{short.get(n, n)}={os.environ[n]}" for n in names if os.environ.get(n)]
        if parts:
            lines.append(f"{title}: " + ", ".join(parts))
    level = logging.getLogger().getEffectiveLevel()
    lines.append(f"Log level: {logging.getLevelName(level)} ({level})")
    return lines


def machine_info() -> str:
    """One line naming the machine: processor, cores and memory (ChiMOL parity).

    Returns
    -------
    str
        e.g. ``"arm64 · 10 cores · 32 GB"``.
    """
    parts = [platform.machine() or platform.processor() or "cpu"]
    cores = os.cpu_count()
    if cores:
        parts.append(f"{cores} cores")
    ram = _ram()
    if ram:
        parts.append(ram)
    return " · ".join(parts)


_GPU_CACHE: dict[str, Any] = {"ts": 0.0, "usage": None, "model": None}


def gpu_device_name() -> str | None:
    """Return the GPU model name, or None if unavailable."""
    if _GPU_CACHE["model"] is not None:
        return _GPU_CACHE["model"]
    system = platform.system()
    if system == "Darwin":
        try:
            res = subprocess.run(
                ["ioreg", "-r", "-d", "1", "-w", "0", "-c", "IOAccelerator"],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=0.3,
                check=False,
            )
            # A virtual Mac's card has no model, only the name of its driver.
            m = re.search(r'"model"\s*=\s*"([^"]+)"', res.stdout) or re.search(
                r'"IOClass"\s*=\s*"([^"]+)"', res.stdout
            )
            if m:
                _GPU_CACHE["model"] = m.group(1).strip()
                return _GPU_CACHE["model"]
        except Exception:
            pass
    elif system in ("Linux", "Windows"):
        if shutil.which("nvidia-smi"):
            try:
                res = subprocess.run(
                    ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                    capture_output=True,
                    text=True,
                    errors="replace",
                    timeout=0.3,
                    check=False,
                )
                lines = [line.strip() for line in res.stdout.strip().splitlines() if line.strip()]
                if lines:
                    _GPU_CACHE["model"] = lines[0]
                    return _GPU_CACHE["model"]
            except Exception:
                pass
    return None


def gpu_usage() -> float | None:
    """Return current system GPU utilization percentage (0.0 to 100.0), or None."""
    now = time.monotonic()
    if now - _GPU_CACHE["ts"] < 0.8:
        return _GPU_CACHE["usage"]
    _GPU_CACHE["ts"] = now
    system = platform.system()
    if system == "Darwin":
        try:
            res = subprocess.run(
                ["ioreg", "-r", "-d", "1", "-w", "0", "-c", "IOAccelerator"],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=0.3,
                check=False,
            )
            m = re.search(r'"Device Utilization %"\s*=\s*(\d+)', res.stdout)
            if m:
                _GPU_CACHE["usage"] = float(m.group(1))
                return _GPU_CACHE["usage"]
        except Exception:
            pass
    elif system in ("Linux", "Windows"):
        if shutil.which("nvidia-smi"):
            try:
                res = subprocess.run(
                    ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                    capture_output=True,
                    text=True,
                    errors="replace",
                    timeout=0.3,
                    check=False,
                )
                lines = [line.strip() for line in res.stdout.strip().splitlines() if line.strip()]
                if lines:
                    _GPU_CACHE["usage"] = float(lines[0])
                    return _GPU_CACHE["usage"]
            except Exception:
                pass
    _GPU_CACHE["usage"] = None
    return None


class ProcessUsage(tuple):
    """(cpu percent, resident memory in MB, optional gpu percent).

    Behaves as a 3-element tuple (cpu, mem, gpu), with named attributes .cpu, .mem, .gpu.
    """

    def __new__(cls, cpu: float, mem: float, gpu: float | None = None):
        return super().__new__(cls, (cpu, mem, gpu))

    @property
    def cpu(self) -> float:
        return self[0]

    @property
    def mem(self) -> float:
        return self[1]

    @property
    def gpu(self) -> float | None:
        return self[2]


_PROCESS_CACHE: dict[int, Any] = {}


def process_usage() -> ProcessUsage | None:
    """``(cpu percent, resident memory in MB, gpu percent)`` of this process and system.

    Returns
    -------
    ProcessUsage or None
        ``None`` when ``psutil`` is not installed. The CPU figure is psutil's
        non-blocking reading (the share since the previous call; 0 on the first).
        GPU figure is system GPU utilization percentage if available, or None.
    """
    try:
        import psutil

        main_pid = os.getpid()
        if main_pid not in _PROCESS_CACHE:
            _PROCESS_CACHE[main_pid] = psutil.Process(main_pid)
            _PROCESS_CACHE[main_pid].cpu_percent(None)

        main_proc = _PROCESS_CACHE[main_pid]
        current_pids = {main_pid}
        try:
            for child in main_proc.children(recursive=True):
                pid = child.pid
                current_pids.add(pid)
                if pid not in _PROCESS_CACHE:
                    _PROCESS_CACHE[pid] = child
                    child.cpu_percent(None)
        except Exception:  # noqa: BLE001
            pass

        for pid in list(_PROCESS_CACHE):
            if pid not in current_pids:
                _PROCESS_CACHE.pop(pid, None)

        cpu = 0.0
        mem = 0.0
        for pid, proc in list(_PROCESS_CACHE.items()):
            try:
                cpu += proc.cpu_percent(interval=None)
                mem += proc.memory_info().rss / 1024.0**2
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                _PROCESS_CACHE.pop(pid, None)
            except Exception:  # noqa: BLE001
                pass

        gpu = gpu_usage()
        return ProcessUsage(cpu, mem, gpu)
    except Exception:  # noqa: BLE001 - psutil is optional
        return None


__all__ = [
    "ProcessUsage",
    "gpu_device_name",
    "gpu_usage",
    "machine_info",
    "process_usage",
    "system_info_lines",
]
