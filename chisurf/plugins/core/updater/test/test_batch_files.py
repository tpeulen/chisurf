"""The batch files of the updater find a folder whose name is not ASCII, such as the home of a user "Müller"."""

from __future__ import annotations

import sys

import pytest

from chisurf.plugins.core.updater.updater import BATCH_HEAD

from .fakes import REAL_POPEN


@pytest.mark.skipif(sys.platform != "win32", reason="batch files are for Windows")
def test_a_batch_file_writes_into_a_folder_with_an_umlaut(tmp_path):
    folder = tmp_path / "Müller Größe τ"
    folder.mkdir()
    script, log = folder / "run.bat", folder / "log.txt"
    script.write_text(f'{BATCH_HEAD}echo done > "{log}"\n', encoding="utf-8")
    assert REAL_POPEN(["cmd", "/c", str(script)]).wait(timeout=60) == 0
    assert log.read_text(encoding="utf-8").strip() == "done"
