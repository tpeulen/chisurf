"""Work of threads and pools on a host that can start neither (the web page)."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

_HOST = r"""
import concurrent.futures, json, threading

def refuse(*args, **kwargs):
    raise RuntimeError("can't start new thread")

for name in ("_start_new_thread", "_start_joinable_thread"):
    if hasattr(threading, name):
        setattr(threading, name, refuse)

from chisurf.core.runtime import foreground
from chisurf.core.runtime.idle_pool import IdlePool

out, turns = {}, []
out["installed"] = foreground.install(turns.append)

def turn():
    waiting, turns[:] = list(turns), []
    for work in waiting:
        work()

# A thread of a listed module works after the frame that started it, and counts as alive until then.
done = []
def work():
    done.append(1)
work.__module__ = "chisurf.server.jobs"
thread = threading.Thread(target=work)
thread.start()
out["before"] = [list(done), thread.is_alive()]
turn()
out["after"] = [list(done), thread.is_alive()]
thread.join()
out["once"] = list(done)

# Waiting for a thread runs it at once, and its turn does not run it again.
thread = threading.Thread(target=work)
thread.start(); thread.join(0.01); turn()
out["joined"] = [list(done), thread.is_alive()]

# A thread nobody listed may be an endless loop: it raises, as without the foreground.
def loop():
    done.append("loop")
loop.__module__ = "some.server"
try:
    threading.Thread(target=loop).start()
    out["loop"] = "started"
except RuntimeError as exc:
    out["loop"] = str(exc)

# A failure in the work is reported, not raised into the page's frame.
said = []
threading.excepthook = lambda args: said.append(str(args.exc_value))
def fail():
    raise ValueError("broken")
fail.__module__ = "chisurf.server.jobs"
threading.Thread(target=fail).start(); turn()
out["said"] = said

# Pools of threads and of processes: result(), map, as_completed, wait, cancel, and a failure.
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    first = pool.submit(int, "4")
    out["pending"] = first.done()
    turn()
    out["first"] = [first.done(), first.result()]
    out["map"] = list(pool.map(int, "123"))
    futures = [pool.submit(int, c) for c in "56"]
    out["completed"] = [f.result() for f in concurrent.futures.as_completed(futures)]
    late = pool.submit(int, "7")
    out["cancelled"] = late.cancel()
    out["wait"] = len(concurrent.futures.wait([pool.submit(int, "8")]).done)
    out["error"] = type(pool.submit(int, "x").exception()).__name__
    left = pool.submit(int, "9")
out["at_exit"] = [left.done(), left.result()]
turn()
prepared = []
with concurrent.futures.ProcessPoolExecutor(3, initializer=prepared.append, initargs=(1,)) as pool:
    out["process"] = [pool.submit(int, "1").result(), pool.submit(int, "2").result(), prepared]
future = IdlePool(2).submit(int, "3")
turn()
out["idle"] = [future.done(), future.result()]
print(json.dumps(out))
"""


def test_work_runs_in_the_foreground_where_no_thread_starts():
    result = subprocess.run(
        [sys.executable, "-c", _HOST],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        errors="replace",
        timeout=120,
    )
    assert result.returncode == 0, result.stderr[-3000:]
    assert json.loads(result.stdout.strip().splitlines()[-1]) == {
        "installed": True,
        "before": [[], True],
        "after": [[1], False],
        "once": [1],
        "joined": [[1, 1], False],
        "loop": "can't start new thread",
        "said": ["broken"],
        "pending": False,
        "first": [True, 4],
        "map": [1, 2, 3],
        "completed": [5, 6],
        "cancelled": True,
        "wait": 1,
        "error": "ValueError",
        "at_exit": [True, 9],
        "process": [1, 2, [1]],
        "idle": [True, 3],
    }


def test_a_host_with_threads_keeps_them():
    import threading

    from chisurf.core.runtime import foreground

    start = threading.Thread.start
    assert foreground.install(lambda work: work()) is False
    assert not foreground.installed() and threading.Thread.start is start


#: Modules on the page that start a thread which is not taken into the foreground, and why.
NOT_IN_THE_FOREGROUND = {
    # they catch the refusal and do without, or do the work themselves
    "chisurf.core.registry.catalog": "runs it itself",
    "chisurf.emtk.background_build": "runs it itself",
    "chisurf.emtk.channel_setup_bar": "runs it itself",
    "chisurf.emtk.console": "runs it itself",
    "chisurf.emtk.jobs": "runs it itself",
    "chisurf.emtk.main_app": "does without the memory display",
    "chisurf.plugins.core.code_editor.gui.process_tools": "does without",
    "chisurf.plugins.core.code_editor.rpc_server": "does without",
    "chisurf.plugins.core.zenodo_deposit.gui.model": "runs it itself",
    # they never end
    "chisurf.core.runtime.idle_pool": "watches processes; there are none",
    "chisurf.core.server_events": "listens to a socket",
    "chisurf.emtk.session": "serves a socket",
    "chisurf.plugins.burst.burst_analysis.api.workflow": "serves a socket (a demo)",
    "chisurf.plugins.modelling.proteinmc.api.server": "serves a socket",
    "chisurf.server.startup": "serves a socket",
    "chisurf.startup.services": "serves a socket",
    "chisurf.core.fitting.mcts.execution": "watches for Stop, which nobody can press meanwhile",
    # they read from another program, which a page cannot start
    "chisurf._fast_splash": "the splash of the installed program",
    "chisurf.__main__": "the start of the installed program",
    "chisurf.core.agent.acp_server": "another program's pipe",
    "chisurf.core.api.fitting_client": "another program's server",
    "chisurf.core.console.shellcmd": "another program's output",
    "chisurf.plugins.core.code_editor.acp_client": "another program's pipe",
    "chisurf.plugins.core.code_editor.gui.editor_app": "another program's output",
    "chisurf.plugins.core.code_editor.gui.native_lsp": "another program's pipe",
    "chisurf.plugins.core.plugin_check.gui.model": "starts a program per plugin",
    "chisurf.plugins.core.terminal.session": "another program's output",
    "chisurf.plugins.fluorescence_decay.lltf.gui.model": "another program's output",
    "chisurf.plugins.fluorescence_decay.maxent_decay.gui.controller": "another program's output",
    "chisurf.plugins.modelling.hydropro.gui.model": "starts HYDROPRO",
    "chisurf.plugins.misc.games._audio": "a game without music",
}


def test_every_thread_of_the_page_is_classified():
    """A new ``threading.Thread`` in a module of the page: does its work end (list it in
    ``foreground.FOREGROUND``), or is it a loop or another program's reader (say so here)?"""
    from chisurf.core.runtime.foreground import FOREGROUND
    from chisurf.web import CHISURF_EXCLUDE, PLUGIN_EXCLUDE

    skip = [f"chisurf/{name}/" for name in CHISURF_EXCLUDE]
    skip += [f"chisurf/plugins/{name}/" for name in PLUGIN_EXCLUDE]
    skip += ["chisurf/plugins/core/acq/"]  # acquisition: devices, see the exclusions of the page
    starting = set()
    for path in (ROOT / "chisurf").rglob("*.py"):
        name = path.relative_to(ROOT).as_posix()
        if "/test/" in name or "/tests/" in name or any(name.startswith(s) for s in skip):
            continue
        source = path.read_text(encoding="utf-8")
        if "Thread(" not in source:
            continue
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Call) and ast.unparse(node.func).split(".")[-1] == "Thread":
                starting.add(name[: -len(".py")].replace("/", "."))
    starting.discard("chisurf.core.runtime.foreground")
    classified = {m for m in FOREGROUND if m.startswith("chisurf.")} | set(NOT_IN_THE_FOREGROUND)
    assert sorted(starting - classified) == [], "say whether these threads end"
    assert sorted(classified - starting) == [], "these start no thread any more"
