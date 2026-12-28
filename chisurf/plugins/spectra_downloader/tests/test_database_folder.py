"""The staging database lies in the user's folder: an installed program may not write into its own."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import chisurf.plugins.spectra_downloader as plugin


def test_the_tool_opens_and_writes_only_into_the_settings_folder(tmp_path):
    package = Path(plugin.__file__).parent
    before = {path: path.stat().st_mtime_ns for path in package.glob("spectra.db*")}
    settings = tmp_path / "settings"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "chisurf.emtk.validation",
            "--factory",
            "chisurf.plugins.spectra_downloader.gui.app:create_app",
        ],
        env={**os.environ, "HOME": str(tmp_path), "CHISURF_SETTINGS_DIR": str(settings)},
        capture_output=True,
        text=True,
    )
    assert '"pass"' in result.stdout, result.stdout + result.stderr
    assert (settings / "spectra.db").is_file()
    assert {path: path.stat().st_mtime_ns for path in package.glob("spectra.db*")} == before
