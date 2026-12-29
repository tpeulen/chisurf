"""``CHISURF_SETTINGS_DIR`` moves all of a user's state: nothing goes to ``~/.chisurf`` beside it.

Several modules built ``Path.home() / ".chisurf"`` themselves, so a run told to keep its state
elsewhere still created the folder in the home directory and read plugins, presets and
structures from it.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

ASK = """
import json
from pathlib import Path

import chisurf.plugins
from chisurf.core.agent.user_okf import okf_root
from chisurf.core.cli import _discover_plugin_metadata
from chisurf.plugins.core.formats.structure.fetch import default_cache_dir
from chisurf.plugins.core.lightpath_simulator.gui.panel import preset_dir

found = [str(entry["package_dir"]) for entry in _discover_plugin_metadata() if entry["source"] == "user"]
print("ANSWER" + json.dumps({
    "plugins": str(chisurf.plugins.user_plugins_dir),
    "okf": str(okf_root()),
    "structures": str(default_cache_dir()),
    "presets": str(preset_dir()),
    "found": found,
    "home made": (Path.home() / ".chisurf").exists(),
}))
"""


def test_every_user_folder_follows_the_variable(tmp_path):
    settings, home = tmp_path / "elsewhere", tmp_path / "home"
    plugin = settings / "plugins" / "mine"
    plugin.mkdir(parents=True)
    home.mkdir()
    (plugin / "__init__.py").write_text("")
    (plugin / "manifest.json").write_text('{"id": "mine", "version": "1"}')
    env = dict(
        os.environ,
        HOME=str(home),
        USERPROFILE=str(home),
        CHISURF_SETTINGS_DIR=str(settings),
        PYTHONPATH=os.pathsep.join([str(ROOT), os.environ.get("PYTHONPATH", "")]),
    )
    run = subprocess.run(
        [sys.executable, "-c", ASK], env=env, capture_output=True, text=True, timeout=300
    )
    assert run.returncode == 0, run.stderr[-2000:]
    answer = json.loads(run.stdout.split("ANSWER", 1)[1])
    assert answer["plugins"] == str(settings / "plugins")
    assert answer["okf"] == str(settings / "okf")
    assert answer["structures"] == str(settings / "structures")
    assert answer["presets"] == str(settings / "presets" / "lightpath_optical")
    assert any("mine" in path for path in answer["found"]), "the command line sees the plugin"
    assert not answer["home made"], "nothing is created in the home folder"


#: Places that may name the folder: the one that decides it, and what a module does when the
#: settings cannot be imported at all.
DECIDES = {
    "chisurf/core/user_folder.py",
    "chisurf/core/agent/user_okf.py",
    "chisurf/core/agent/local_model.py",
    "chisurf/core/console/history.py",
    "chisurf/core/project/recent.py",
    "chisurf/plugins/calculator/fcs_saturation_calc/gui/model.py",
    "chisurf/plugins/fluorescence_decay/maxent_decay/core/settings.py",
}


def test_no_other_module_builds_the_folder_itself():
    built = re.compile(r"""(home\(\)|expanduser\([^)]*\)).{0,40}["'/]\.chisurf|["']~/\.chisurf""")
    offenders = []
    for path in sorted((ROOT / "chisurf").rglob("*.py")):
        name = path.relative_to(ROOT).as_posix()
        if name in DECIDES or {"test", "tests", "junk"} & set(path.parts) or "/chimol/" in name:
            continue
        if path.name in ("emtk_hermetic.py", "conftest.py"):
            continue
        if built.search(path.read_text(encoding="utf-8", errors="replace")):
            offenders.append(name)
    assert not offenders, "use chisurf.core.settings.path_utils.get_path('settings')"
