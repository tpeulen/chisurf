"""The engine starts on its own and names no GPU binding.

chimol runs in a browser as well as on the desktop. ``wgpu-py``'s browser
backend is an explicit stub, so a module that says ``import wgpu`` cannot run
there: the GPU is reached through ``emtk.gpu``. And every engine module, the
default entry path and ``python -m chisurf.plugins.chimol`` work in a fresh
process, where nothing another test imported is there to help.

The check has no allow-list. If one is ever needed it should be a *shrinking*
list with a dated reason, not a place to add a module to.
"""

from __future__ import annotations

import inspect
import os
import pathlib
import re
import subprocess
import sys
import textwrap

import pytest

#: The shipped package: the relocated engine, installed from ``modules/chimol``
#: (``~/dev/chimol``) as top-level ``chimol``. Resolved through the import
#: system so the test follows the installation the host actually uses.
_CHIMOL = pathlib.Path(inspect.getfile(__import__("chimol"))).resolve().parent

#: The repository root, for the subprocess' working directory.
_ROOT = pathlib.Path(__file__).resolve().parents[4]

#: Where the engine is importable from in a subprocess: the sibling checkout
#: symlinked at ``modules/chimol``. The installed (editable) chimol also works;
#: this keeps the test independent of the install.
_ENGINE_ROOT = _ROOT / "modules" / "chimol"

#: The modules that make up the engine: everything needed to build a scene,
#: shade it, lay the panel out and decide what a click means.
ENGINE_MODULES = (
    "chimol",
    "chimol.core.colors",
    "chimol.core.settings.config",
    "chimol.commands",
    "chimol.ui.input.mouse_modes",
    "chimol.ui.menus.objects",
    "chimol.ui.menus.bar",
    "chimol.render.picking",
    "chimol.hosts.base",
    "emtk.events",
    "emtk.keys",
    "chimol.hosts.native.app",
    "chimol.io.structure",
    "chimol.render.backend",
    "chimol.viewport.canvas",
    "chimol.hosts.native.canvas",
    "chimol.ui.gui_state",
    "chimol.core.camera.state",
    "chimol.render.compute",
    "chimol.render.depth_cue",
    "emtk.gpu.api",
    "emtk.gpu.enums",
    "emtk.native",
    "emtk.web.page",
    "chimol.hosts.web.page",
    "chimol.ui.gui",
    "chimol.render.lighting",
    "chimol.render.markers",
    "chimol.render.pack",
    # The viewer itself, a plain object: a page runs *the* viewer and *the*
    # command layer rather than a second set of both.
    "chimol.core.viewer",
    "chimol.render.scene",
    "emtk.widgets.command_line",
    "emtk.painter",
    "emtk.quad_painter",
    "chimol.render.wgpu_backend",
)

#: ``import wgpu`` or ``from wgpu[.x] import ...``.
#:
#: Not bare ``wgpu.`` attribute access: the seam is imported as
#: ``from .gpu import api as wgpu`` precisely so call sites keep the binding's
#: spelling. The *import* is what ties a module to one implementation.
_IMPORTS_WGPU = re.compile(r"^\s*(?:import\s+wgpu\b|from\s+wgpu[\s.])", re.M)


def test_every_engine_module_imports_in_a_fresh_process():
    """The engine loads outside the test process, module by module."""
    result = _run(
        f"""
        import importlib

        failed = []
        for name in {ENGINE_MODULES!r}:
            try:
                importlib.import_module(name)
            except Exception as exc:
                failed.append(f"{{name}}: {{type(exc).__name__}}: {{exc}}")
        if failed:
            raise SystemExit("\\n".join(failed))
        print("ok")
        """
    )
    assert result.returncode == 0, (
        "these engine modules do not import on their own:\n"
        + (result.stdout + result.stderr)[-3000:]
    )


def _run(script: str) -> subprocess.CompletedProcess:
    """Run *script* in a fresh interpreter.

    Parameters
    ----------
    script : str
        Python source, dedented here.

    Returns
    -------
    subprocess.CompletedProcess
    """
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(_ENGINE_ROOT), env.get("PYTHONPATH", "")]).rstrip(
        os.pathsep
    )
    # The offscreen canvas, forced: the test does not depend on whether a
    # windowing library happens to be installed.
    env["CHIMOL_CANVAS"] = "offscreen"
    return subprocess.run(
        [sys.executable, "-c", textwrap.dedent(script)],
        capture_output=True,
        text=True,
        cwd=str(_ROOT),
        env=env,
    )


def test_the_default_entry_path_runs_in_a_fresh_process():
    """``chimol``'s default run mode builds a viewer and renders a frame.

    Importing the modules is not the claim; *running* them is. This drives
    :class:`chimol.hosts.native.app.ChimolApp` end to end in a fresh process --
    the viewer, the command layer, the in-viewport panel and one real frame
    through the WGSL renderer: a missing piece shows at the first click, the
    first menu or the first frame.

    Skipped where there is no WebGPU adapter, which is the one thing a build
    machine can legitimately lack.
    """
    result = _run(
        """
        from chimol.hosts.native.canvas import is_available

        if not is_available():
            print("SKIP: no WebGPU adapter")
            raise SystemExit(0)

        from chimol.hosts.native.app import ChimolApp
        from chimol.hosts.web.page import demo_pdb_path

        app = ChimolApp(size=(640, 480))
        # T4 lysozyme, the structure this project uses for every protein
        # rendering check, and through the same command a user would type.
        app.cmd.do("load " + demo_pdb_path())
        app.cmd.do("as cartoon")

        image = app.draw_frame()
        assert image is not None, "the offscreen canvas rendered nothing"
        assert image.shape[:2] == (480, 640), image.shape
        # A frame with something in it. An all-black image is what a viewer
        # that built a scene and drew none of it returns, and it is the exact
        # failure a "did it run?" test otherwise passes.
        assert float(image[..., :3].mean()) > 1.0, "the frame is empty"

        # The panel is chrome the engine builds as quads; a frame without it is
        # a viewer with no way to load anything into it.
        quads = app.renderer._chrome_quads()
        assert quads is not None and len(quads), "no chrome in the frame"

        assert app.viewer.list_objects(), "the command layer loaded nothing"

        # A click, all the way through: the press/release pair is what the
        # window's own pointer handlers call.
        from emtk.events import LEFT_BUTTON

        app.renderer.click(320.0, 240.0, LEFT_BUTTON)

        app.close()
        print("ok")
        """
    )
    assert result.returncode == 0, (
        "the default entry path failed:\n" + (result.stdout + result.stderr)[-4000:]
    )
    if "SKIP" in result.stdout:
        pytest.skip(result.stdout.strip())
    assert "ok" in result.stdout


def test_the_real_module_entry_point_runs_in_a_fresh_process():
    """``python -m chisurf.plugins.chimol`` opens chimol.

    The **real** dotted path, through ``runpy``, and that is the whole point of
    this test rather than the one above it: ``python -m <package>`` executes the
    package's ``__init__`` before its ``__main__``, and importing bare
    ``chimol.*`` off ``PYTHONPATH`` never runs the plugin-root ``__init__``.

    ``--check`` builds the viewer, the command layer and the panel, renders one
    frame and exits, so what is asserted is a run and not an import.
    """
    result = _run(
        """
        import runpy
        import sys

        sys.argv = ["chimol", "--check", "--size", "320x240"]
        try:
            runpy.run_module("chisurf.plugins.chimol", run_name="__main__")
        except SystemExit as exc:
            code = int(exc.code or 0)
        else:
            code = 0
        assert code == 0, f"the entry point exited {code}"
        print("ok")
        """
    )
    assert result.returncode == 0, (
        "`python -m chisurf.plugins.chimol` failed:\n" + (result.stdout + result.stderr)[-4000:]
    )
    assert "ok" in result.stdout


def test_the_entry_point_reaches_the_native_host():
    """``python -m chimol`` opens the desktop window of ``hosts/native``."""
    source = (_CHIMOL / "__main__.py").read_text(encoding="utf-8")
    assert "from .hosts.native.app import main" in source


def test_chimol_never_imports_the_gpu_binding():
    """No chimol module imports ``wgpu``: the GPU is reached through ``emtk.gpu``.

    The seam (``emtk.gpu.api``, served by ``emtk.gpu.native`` on the desktop
    and ``emtk.gpu.browser`` in a page) is emtk's, so the engine runs in both
    places unchanged -- and a direct import anywhere here is a module that
    cannot load in a browser.
    """
    offenders = []
    for path in sorted(_CHIMOL.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        code = "\n".join(
            line
            for line in path.read_text(encoding="utf-8").splitlines()
            if not line.lstrip().startswith("#")
        )
        if _IMPORTS_WGPU.search(code):
            offenders.append(str(path.relative_to(_CHIMOL)))
    assert not offenders, (
        "these modules reach the GPU binding directly instead of through "
        "emtk.gpu.api: " + ", ".join(offenders)
    )


def test_the_atom_dtype_matches_the_host():
    """Chimol's atom row is the host's -- because the host takes it from chimol.

    The direction was inverted on 2026-08-14: ``chimol.io.atoms.ATOM_DTYPE``
    is the single definition, and ``chisurf.plugins.core.formats.structure.coordinates``
    re-exports it, the same inversion the trajectory DCD reader follows.
    Reading a PDB no longer pulls in the host application from the engine
    side -- the portability leak this test originally guarded against is gone
    by construction, and this assertion is the guard that keeps it that way:
    the two must stay the same object, not a drifted copy.
    """
    coordinates = pytest.importorskip(
        "chisurf.plugins.core.formats.structure.coordinates",
        reason="the host application is not importable here",
    )
    from chimol.io.atoms import ATOM_DTYPE

    assert ATOM_DTYPE is coordinates.atom_dtype
