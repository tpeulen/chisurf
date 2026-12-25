import platform

import pytest

from chisurf.core.system_info import (
    ProcessUsage,
    gpu_device_name,
    gpu_usage,
    machine_info,
    process_usage,
    system_info_lines,
)


def test_process_usage_structure():
    usage = ProcessUsage(15.5, 1200.0, 25.0)
    assert usage.cpu == 15.5
    assert usage.mem == 1200.0
    assert usage.gpu == 25.0
    assert usage[0] == 15.5
    assert usage[1] == 1200.0
    assert usage[2] == 25.0

    # Unpacking compatibility
    cpu, mem, *gpu = usage
    assert cpu == 15.5
    assert mem == 1200.0
    assert gpu == [25.0]

    # Slicing compatibility with 2-element tuples
    c, m = usage[:2]
    assert c == 15.5
    assert m == 1200.0


def test_live_process_usage():
    usage = process_usage()
    if usage is not None:
        assert isinstance(usage, ProcessUsage)
        assert usage.cpu >= 0.0
        assert usage.mem > 0.0
        if usage.gpu is not None:
            assert 0.0 <= usage.gpu <= 100.0


def test_gpu_device_name_and_usage():
    name = gpu_device_name()
    usage = gpu_usage()
    if platform.system() == "Darwin":
        # On macOS, Apple Silicon or Intel GPU is detected
        assert name is not None
        assert isinstance(name, str)
        if usage is not None:
            assert 0.0 <= usage <= 100.0


def test_system_info_lines_includes_gpu():
    lines = system_info_lines()
    assert any(line.startswith("OS: ") for line in lines)
    if platform.system() == "Darwin":
        assert any(line.startswith("GPU: ") for line in lines)
