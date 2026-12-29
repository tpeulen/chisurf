"""Guide 115: Excitation Windows, the setup editor's Auto-detect and Record's live check (headless emtk).

Uses the plugin's simulated PIE measurement (32 ps channels, 3125 per 100 ns, pulses at 2 and
52 ns) and a setup made for an SPC-130 (50 ps, prompt 0–2048, delayed 2048–4095), and writes
``docs/guides/figures/115_excitation_windows_{check,setup_editor,record}.png``; ``record_alex`` replays a
simulated µs-ALEX stream, ``burst_selection`` previews the demo there. Arguments name the shots to
take (none: all). Read the PNGs afterwards.

Run from the repository root::

    CHISURF_SETTINGS_DIR=$(mktemp -d) python docs/guides/screenshots/excitation_windows_shot.py
"""

from __future__ import annotations

import pathlib
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from emtk_shot import FIG  # noqa: E402
from program_window import picture  # noqa: E402


def tool() -> None:
    """The Excitation Windows tool checking the SPC-130 setup against the demo."""
    from chisurf.core.fluorescence.simulation.pie_demo import make_demo, wrong_setup
    from chisurf.plugins.core.excitation_windows.gui.app import make_app

    app = make_app(setup=wrong_setup())
    app.setup_text = "Setup: SPC-130 setup (50 ps, prompt 0–2048, delayed 2048–4095)"
    app.review.set_measurement(str(make_demo(pathlib.Path(tempfile.mkdtemp()))))
    picture(app, FIG / "115_excitation_windows_check.png", size=(860, 900), frames=4)


def setup_editor() -> None:
    """The setup editor's Auto-detect on the demo, the setup still holding the SPC-130 windows."""
    from chisurf.core.fluorescence.simulation.pie_demo import make_demo, wrong_setup
    from chisurf.plugins.core.setup_channel_definition.gui.app import make_app

    settings = wrong_setup()
    settings["tttr_reading"]["file_type"] = "Auto"
    app = make_app(settings=settings, autoload=False, open_last_used=False)
    app.page.read(str(make_demo(pathlib.Path(tempfile.mkdtemp()))))
    while app.page._future is not None:
        app.page.poll()
        time.sleep(0.05)
    app.model.data["tttr_reading"]["micro_time_resolution"] = 50.0  # as made on the SPC-130
    app.model.data["windows"] = {"prompt": [0, 2048], "delayed": [2048, 4095]}
    app.page.auto_detect_windows()
    picture(app, FIG / "115_excitation_windows_setup_editor.png", size=(1000, 760), frames=4)


def _settings_beside(app, plot: str, width: int) -> None:
    """The Settings on their Analysis page (which holds the warning), *width* wide, and *plot* beside them."""
    from emtk.testing import Driver

    driver = Driver(app, (1500, 720))
    driver.frame(3)
    app.focus_dock("analysis")
    app.docks.split_region("main", "right", "beside", ratio=1.0 - width / 1050.0)
    app.docks.dock(plot, "beside")
    app.docks.focus(plot)
    app.docks.focus("settings")
    driver.frame(6)


def record() -> None:
    """A simulated PIE run in Record under windows of another instrument: the warning."""
    from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
    from chisurf.plugins.core.acq.gui.record_settings import SETTINGS_SETUP

    m = RecordModel(output_dir=tempfile.mkdtemp(), realtime=False)
    m.load_example()
    m.stop_after, m.duration_s = True, 4.0
    app = RecordApp(m)  # starts the simulated instrument with its own windows; these replace them
    m.settings_setup = {"detectors": {"G|G": {"chs": [0]}, "R|G": {"chs": [1]}},
                        "windows": {"prompt": [2048, 3000], "delayed": [3000, 4000]}}
    m.settings_name, m.setup_address, m.preset = "SPC-130 setup", SETTINGS_SETUP, "pie"
    m.start()
    while m.running:
        m.poll(force=True)
        time.sleep(0.02)
    m.poll(force=True)
    assert m.window_check_asking, "the run did not warn"
    _settings_beside(app, "plot_decays", 620)
    picture(app, FIG / "115_excitation_windows_record.png", size=(1500, 720), frames=4)


def record_alex() -> None:
    """A stored µs-ALEX stream (100 µs) replayed in Record with *Alternation period* 60 µs: the warning."""
    from chisurf.core.fluorescence.simulation.alex_sm import simulate_alex_sm
    from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel

    stream = pathlib.Path(tempfile.mkdtemp()) / "alex_100us.sm"
    simulate_alex_sm(stream, [{"E": 0.3, "S": 0.5, "n": 400}, {"E": 0.8, "S": 0.5, "n": 400}])
    m = RecordModel(output_dir=tempfile.mkdtemp(), realtime=False)
    app = RecordApp(m)
    m.source_kind = "replay"
    m.source_changed()
    m.replay_address = str(stream)
    m.preset, m.alex_period_us, m.stop_after = "alex", 60.0, False
    assert m.start(), m.status_detail
    while m.running:
        m.poll(force=True)
        time.sleep(0.02)
    m.poll(force=True)
    assert m.window_check_asking, m.window_check_text or "the run did not warn"
    _settings_beside(app, "plot_hist", 620)
    picture(app, FIG / "115_excitation_windows_record_alex.png", size=(1500, 720), frames=4)


def burst_selection() -> None:
    """Burst selection previewing the demo with the SPC-130 setup: the warning, the detected windows on offer."""
    from emtk.testing import Driver
    from emtk_shot import app_from, hand_over, render, wait

    from chisurf.core.fluorescence.simulation.pie_demo import make_demo, wrong_setup

    app = app_from("burst_selection")
    app.apply_setup(wrong_setup(), "SPC-130 setup")
    driver = Driver(app, (1400, 950))
    driver.frame(3)
    hand_over(app, "burst_selection", make_demo(pathlib.Path(tempfile.mkdtemp())))
    app.model.select_file(0)
    wait(driver, lambda: not app.job.busy, timeout=120)
    app.docks.focus("settings")
    render(app, "115_excitation_windows_burst_selection.png", size=(1400, 950), driver=driver)
    app.close()


SHOTS = {
    "check": tool,
    "setup_editor": setup_editor,
    "record": record,
    "record_alex": record_alex,
    "burst_selection": burst_selection,
}

if __name__ == "__main__":
    for shot in sys.argv[1:] or SHOTS:
        SHOTS[shot]()
        print("wrote", f"115_excitation_windows_{shot}.png", flush=True)
