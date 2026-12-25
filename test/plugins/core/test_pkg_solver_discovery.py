import os
import sys
from unittest.mock import patch

from chisurf.plugins.core.updater.conda_manager import CondaManager
from chisurf.plugins.core.updater.updater import (
    PackageManager,
    normalize_list_results,
)


def test_normalize_list_results_micromamba_format():
    payload = {
        "log_history": [],
        "packages": [
            {
                "name": "numpy",
                "version": "2.1.0",
                "channel": "https://conda.anaconda.org/conda-forge",
                "build_string": "py312_1",
            },
            {
                "name": "scipy",
                "version": "1.14.0",
                "channel": "conda-forge",
                "build": "py312_0",
            },
        ],
    }
    clean = normalize_list_results(payload)
    assert len(clean) == 2
    assert clean[0]["name"] == "numpy"
    assert clean[0]["version"] == "2.1.0"
    assert clean[0]["channel"] == "conda-forge"
    assert clean[0]["build"] == "py312_1"

    assert clean[1]["name"] == "scipy"
    assert clean[1]["build"] == "py312_0"


def test_normalize_list_results_conda_list_format():
    payload = [
        {"name": "pytest", "version": "8.3.0", "channel": "defaults", "build": "0"},
    ]
    clean = normalize_list_results(payload)
    assert len(clean) == 1
    assert clean[0]["name"] == "pytest"
    assert clean[0]["version"] == "8.3.0"


def test_pkg_exe_discovery_real_or_fallback():
    pm = PackageManager()
    exe = pm.pkg_exe()
    assert exe is not None
    assert len(exe) > 0


def test_pkg_exe_prefers_micromamba_when_present(tmp_path):
    fake_micro = tmp_path / "bin" / "micromamba"
    fake_micro.parent.mkdir(parents=True, exist_ok=True)
    fake_micro.write_text("#!/bin/sh\n")
    fake_micro.chmod(0o755)

    pm = PackageManager()
    with patch("sys.prefix", str(tmp_path)):
        with patch.dict(os.environ, {"CONDA_PREFIX": ""}):
            exe = pm.pkg_exe()
            assert exe == str(fake_micro)
            assert pm.preferred_solver() == "micromamba"


def test_pkg_exe_falls_back_to_mamba_when_micromamba_missing(tmp_path):
    fake_mamba = tmp_path / "bin" / "mamba"
    fake_mamba.parent.mkdir(parents=True, exist_ok=True)
    fake_mamba.write_text("#!/bin/sh\n")
    fake_mamba.chmod(0o755)

    pm = PackageManager()
    with patch("sys.prefix", str(tmp_path)):
        with patch.dict(os.environ, {"CONDA_PREFIX": ""}):
            with patch("shutil.which", return_value=None):
                with patch("os.path.expanduser", return_value=str(tmp_path / "nowhere")):
                    exe = pm.pkg_exe()
                    assert exe == str(fake_mamba)
                    assert pm.preferred_solver() == "mamba"


def test_conda_manager_discovers_micromamba_or_falls_back(tmp_path):
    fake_micro = tmp_path / "bin" / "micromamba"
    fake_micro.parent.mkdir(parents=True, exist_ok=True)
    fake_micro.write_text("#!/bin/sh\n")
    fake_micro.chmod(0o755)

    with patch("sys.prefix", str(tmp_path)):
        # No PATH: a micromamba installed on this machine is found first, and rightly so.
        with patch.dict(os.environ, {"CONDA_PREFIX": "", "PATH": ""}):
            cm = CondaManager(conda_executable=str(fake_micro))
            assert cm.micromamba_exe == str(fake_micro)
