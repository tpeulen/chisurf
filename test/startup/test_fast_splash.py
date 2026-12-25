"""The splash shown at launch by a standard-library process (chisurf._fast_splash)."""

from __future__ import annotations

import subprocess
import sys

import pytest

from chisurf import _fast_splash as fast
from chisurf.emtk import splash


def test_it_lays_out_like_chisurfs_splash():
    """Same art size, columns, bar and text, so the hand-over does not jump."""
    assert fast.ART_SIZE == splash.ART_SIZE
    assert fast.LEFT_COLUMN == splash.LEFT_COLUMN and fast.RIGHT_COLUMN == splash.RIGHT_COLUMN
    assert fast.BAR == splash.BAR and fast.STAGE_TOP == splash.STAGE_TOP
    assert fast.CONTRIBUTORS == splash.CONTRIBUTORS and fast.STARTING == splash.STARTING
    assert fast.BAR_TRACK_ALPHA == pytest.approx(splash.BAR_TRACK[3] / 255)
    assert fast.TEXT == splash.TEXT[:3]


@pytest.mark.parametrize(
    "orig, argv, expected",
    [
        (["python", "-m", "chisurf"], ["x"], []),
        (["python", "-m", "chisurf", "a.pto"], ["x"], ["a.pto"]),
        (["python", "-m", "chisurf.plugins.x"], ["x"], None),
        (["python", "-m", "pytest"], ["pytest"], None),
        (
            ["/env/bin/python", "/env/bin/chisurf", "b.pto"],
            ["/env/bin/chisurf", "b.pto"],
            ["b.pto"],
        ),
        (["/env/bin/python", "/env/bin/csc"], ["/env/bin/csc"], None),
    ],
)
def test_only_a_chisurf_launch_is_one(monkeypatch, orig, argv, expected):
    monkeypatch.setattr(sys, "orig_argv", orig, raising=False)
    monkeypatch.setattr(sys, "argv", argv)
    assert fast.launch_args() == expected


@pytest.mark.parametrize(
    "args, env, shown",
    [
        ([], {}, True),
        (["--screenshot", "x.png"], {}, False),
        (["--help"], {}, False),
        (["--backend=offscreen"], {}, False),
        ([], {"EMTK_CANVAS": "offscreen"}, False),
        ([], {"CHISURF_FAST_SPLASH": "0"}, False),
    ],
)
def test_a_headless_launch_gets_none(monkeypatch, args, env, shown):
    for name in ("EMTK_CANVAS", "CHISURF_FAST_SPLASH"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("DISPLAY", ":0")
    assert fast.wanted(args) is shown


def test_nothing_starts_outside_a_launch(monkeypatch):
    monkeypatch.setattr(sys, "orig_argv", ["python", "-m", "pytest"], raising=False)
    monkeypatch.setattr(fast, "_process", None)
    assert fast.show() is False and not fast.running()
    fast.send("version", "1")  # no process: nothing to tell, no error
    fast.close()


def test_the_splash_process_imports_only_the_standard_library():
    """It runs as ``python -S -I``: no site-packages, no chisurf."""
    code = (
        "import sys, runpy; runpy.run_path(sys.argv[1], run_name='probe'); "
        "bad = [m for m in sys.modules if m.split('.')[0] in ('chisurf', 'numpy', 'emtk')]; "
        "print(bad)"
    )
    out = subprocess.run(
        [sys.executable, "-S", "-I", "-c", code, fast.__file__],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "[]"


def test_labels_cover_every_line():
    keys = {label[0] for label in fast._labels(fast._lines("1.0", "MIT"))}
    assert {"copyright", "version", "license", "stage", "contributors.0"} <= keys
    rows = fast._contributor_rows(fast.CONTRIBUTORS)
    assert ", ".join(r.rstrip(",") for r in rows) == fast.CONTRIBUTORS


@pytest.mark.parametrize(
    "platform, choice, expected",
    [
        ("darwin", "", ("cocoa", "tk")),
        ("win32", "", ("tk",)),
        ("linux", "", ("tk",)),
        ("freebsd14", "", ("tk",)),
        ("darwin", "tk", ("tk",)),
        ("darwin", "TK ", ("tk",)),
        ("linux", "nonsense", ("tk",)),
    ],
)
def test_each_platform_tries_its_paths_fastest_first(platform, choice, expected):
    assert fast.paths(platform, choice) == expected


def test_every_path_named_in_an_order_exists():
    assert {name for names in fast.ORDER.values() for name in names} <= set(fast.PATHS)


def test_a_path_that_cannot_open_gives_way_to_the_next(monkeypatch):
    opened = []

    class Broken:
        def __init__(self, art):
            raise OSError("no display")

    class Works:
        def __init__(self, art):
            opened.append(art)

        def label(self, *args):
            pass

        def show(self):
            opened.append("shown")

    monkeypatch.setattr(fast, "PATHS", {"broken": Broken, "works": Works})
    monkeypatch.setattr(fast, "paths", lambda: ("broken", "works"))
    assert isinstance(fast.open_window("art.png"), Works)
    assert opened == ["art.png", "shown"]
    monkeypatch.setattr(fast, "paths", lambda: ("broken",))
    assert fast.open_window("art.png") is None
