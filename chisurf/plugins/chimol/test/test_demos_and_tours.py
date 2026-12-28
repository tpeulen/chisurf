"""Every shipped demo runs, and every shipped tour steps to its end -- with no Qt.

The browser had this check (`test_browser_demos`) and the desktop did not: the
only demo tests here asserted that the menu *lists* them and that `demo <key>`
*resolves*, neither of which runs a line of the script. A demo that referred to
a moved module, a renamed command or a file that stopped shipping would pass
both and fail the moment anyone chose it from the menu -- which is how they are
found, since a demo is the fastest way to tell whether a host works at all.

So this runs each demo for real in the toolkit-free host, and steps each tour through every step.
Every demo has a child process of its own: it starts as it does for a user who chose it first, and
its memory is given back. Together in one process they passed ten gigabytes. Qt is made
*unimportable* in the child: a demo, an editor or a tour that quietly needs a toolkit is exactly
what this is here to catch.

Marked slow: some five minutes. CI runs the file in a step of its own, on Linux.
"""

from __future__ import annotations

import os
import re

import pytest
from chimol.plugins.demos import material
from chimol.plugins.demos.catalog import DEMOS, read_demo, resolve_structure
from chimol.plugins.demos.fetch import url_for
from public_servers import SERVER_AWAY, skip_if_the_server_is_away
from toolkit_free import probe

pytestmark = pytest.mark.slow


#: What needs more memory than a test may take (4 GB, the test process included), in gigabytes.
#: The containers are read a brick at a time, 0.4 GB: only *building* one takes this much.
BUILDING = {
    "postsynmushroom.chm.pto": 4.3,
    "postsynstubby.chm.pto": 5.2,
    "presynapse.chm.pto": 6.0,
}
#: This demo loads its twelve million atoms at once.
LOADING = {"syngap": 9.3}


def _why_not_here(name: str) -> str | None:
    """Why demo *name* cannot run on this computer now, or ``None``."""
    if os.environ.get("CHISURF_LARGE_DEMOS") == "1":
        return None
    script = read_demo(name)
    if name in LOADING:
        return f"needs {LOADING[name]} GB of memory; CHISURF_LARGE_DEMOS=1 runs it"
    for container, gigabytes in BUILDING.items():
        ready = material.cache_dir() / container
        if f"stream {container}" in script and not (
            ready.is_file() and material.GENERATED_DEMO_VALID[container](ready)
        ):
            return (
                f"{container} is not in the demo cache, and building it needs {gigabytes} GB of "
                "memory; CHISURF_LARGE_DEMOS=1 does it once"
            )
    return None


#: "Drew something" has three shapes: vertices in the scene; a container, whose atoms stay on disk
#: and are streamed by the frame that needs them; a volume, whose bricks stay there too. And with
#: all three the picture must be another one than before.
#:
#: The pore demos average the particles of a published measurement when its archive answers, minutes
#: on first use, and show the packed result when it does not. The archive never answers here, so
#: that a demo does the same on every day; one that says ``fetch`` asks it, and is told so.
DEMO = """
import socket

import numpy as np

look_up = socket.getaddrinfo


def without_the_archive(host, *args, **kwargs):
    if host == "ftp.ebi.ac.uk" and not {fetches}:
        raise OSError("the archive is not asked in this test")
    return look_up(host, *args, **kwargs)


socket.getaddrinfo = without_the_archive
app = open_app(size=(900, 600))
errors = []
app.cmd._emit_error = errors.append
before = np.array(app.draw_frame())[..., :3].astype(int)
app.cmd.do("demo {name}")
emit("errors", " | ".join(errors))
viewer = app.viewer
container, volume = getattr(viewer, "container", None), getattr(viewer, "volume", None)
if container is not None:
    size = int(container.index.meta["n_atoms"])
elif volume is not None:
    size = int(np.prod(volume.shape))
else:
    scene = viewer.get_current_scene()  # None while nothing is loaded
    shown = [o.geometry.positions for o in (scene.objects if scene is not None else ())]
    size = sum(len(positions) for positions in shown if positions is not None)
changed = 0
for _ in range(30):
    frame = np.array(app.draw_frame())[..., :3].astype(int)
    changed = int((abs(frame - before).max(axis=2) > 24)[150:450, 225:675].sum())
    if changed > 500:
        break
emit("size", size)
emit("changed", changed)
"""


@pytest.mark.parametrize("name", [name for name, _title, _note in DEMOS])
def test_a_demo_runs_and_draws_something(name):
    """Every line is a real command, so this is a test of the command surface too."""
    reason = _why_not_here(name)
    if reason:
        pytest.skip(reason)
    script = read_demo(name)
    for made, build in material.GENERATED_DEMO_DATA.items():
        # Computed on first use, some of it with a program that is not everywhere. What has a
        # packed copy to fall back to is the child's affair.
        there = (material.cache_dir() / made).is_file() or made in material.FROZEN_DEMO_DATA
        if f"load {made}" in script and not there:
            try:
                build(material.cache_dir() / made)
            except material.DemoDataUnavailable as missing:
                pytest.skip(str(missing))
    for model in re.findall(r"^load ([^,\s]+)", script, re.MULTILINE):
        if model not in material.GENERATED_DEMO_DATA and url_for(model):
            assert os.path.isfile(resolve_structure(model)), f"{model} could not be downloaded"
    text = DEMO.replace("{name}", name).replace("{fetches}", str("\nfetch " in script))
    ran = probe(text, timeout=110, block_qt=True)
    skip_if_the_server_is_away(ran.get("errors", ""))
    assert ran.get("errors") == ""
    assert int(ran["size"]) > 0, "the demo left the scene empty"
    assert int(ran["changed"]) > 500, "the demo drew nothing in the middle of the window"


#: One child process for the tours and the editor: every case below is a command against the same
#: viewer, and booting it costs seconds.
SCRIPT = """
from chimol.ui.tours import available_tours

app = open_app(size=(900, 600))
cmd = app.cmd
errors = []
cmd._emit_error = lambda message: errors.append(message)

emit("tour_keys", ",".join(key for key, _title in available_tours()))

for key, _title in available_tours():
    errors.clear()
    gui = app.viewer.gui
    try:
        cmd.do(f"tour {key}")
        started = gui.tour is not None
        steps = 0
        while gui.tour is not None and steps < 50:
            steps += 1
            gui.advance_tour()
        cmd.do("tour stop")
    except Exception as exc:
        emit(f"tour:{key}", f"raised {type(exc).__name__}: {exc}")
        continue
    emit(f"tour:{key}", ("errors: " + " | ".join(errors)) if errors
         else f"ok started={started} steps={steps}")

# The script editor: the Qt shell has its own window, every other host gets the
# in-viewport panel -- and this child has no Qt at all.
errors.clear()
cmd.do("demo_edit")
emit("demo_edit", ("errors: " + " | ".join(errors)) if errors
     else ",".join(sorted(w.key for w in app.viewer.gui.windows)))
errors.clear()
cmd.do("demo_edit new")
emit("demo_edit_new", ("errors: " + " | ".join(errors)) if errors
     else ",".join(sorted(w.key for w in app.viewer.gui.windows)))
"""


@pytest.fixture(scope="module")
def ran():
    return probe(SCRIPT, timeout=110, block_qt=True)


def _keys(ran, name):
    raw = ran.get(name, "")
    return [part for part in raw.split(",") if part]


def test_there_are_demos_and_tours(ran):
    """A guard on the harness: an empty catalogue would pass every case below."""
    assert len(DEMOS) >= 8
    assert len(_keys(ran, "tour_keys")) >= 3


def test_every_tour_starts_and_reaches_its_end(ran):
    broken = {}
    for key in _keys(ran, "tour_keys"):
        result = ran.get(f"tour:{key}", "missing")
        # Zero steps is a tour that never opened; fifty is one that never closes, which reads as a
        # hang rather than a lesson.
        if not re.fullmatch(r"ok started=True steps=(?!0$|50$)\d+", result):
            broken[key] = result
    wrong = {key: result for key, result in broken.items() if not SERVER_AWAY.search(result)}
    assert not wrong, f"tours that did not run: {wrong}"
    skip_if_the_server_is_away(" ".join(broken.values()))  # the others have reached their end


def test_the_script_editor_opens_on_a_host_with_no_qt(ran):
    """`demo_edit` used to answer "this host has no script editor" everywhere but Qt."""
    windows = ran.get("demo_edit", "")
    assert "editor:" in windows, windows
    assert "editor:scratch" in ran.get("demo_edit_new", ""), ran.get("demo_edit_new")
