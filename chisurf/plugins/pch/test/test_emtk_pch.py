"""The native pch port: model, spec, drawing, workflow, no Qt."""

import json
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from emtk.testing import RecordingPainter

from chisurf.plugins.emtk_layout import action_caption
from chisurf.plugins.pch.gui.app import receive_file

HERE = Path(__file__).parent
REPO = HERE.parents[3]
GUI = HERE.parent / "gui"

#: Small BH photon stream (183 657 photons); channels 0 and 8 are the green detectors.
DATA = REPO / "test" / "data" / "tttr" / "BH" / "132" / "BH_SPC132.spc"

pytestmark = pytest.mark.skipif(not DATA.exists(), reason="PCH test data missing")


def make_model():
    from chisurf.plugins.pch.gui.model import PchModel

    model = PchModel()
    model.channels = "0,8"
    model.bin_time_us = 50.0
    return model


def pump(app, seconds=60.0):
    """Draw frames until the app's background job has finished."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.draw(RecordingPainter(), 0, 0, 1200, 800)
        if not app.job.busy:
            return
        time.sleep(0.02)
    raise AssertionError("the job did not finish")


# 1. the model does the science without any GUI
def test_model_produces_the_reference_result():
    # Reference numbers: channels 0,8, bin time 50 us, starting values eps=2 and
    # N=3 per species, region 0-24, Poisson-weighted over the populated bins
    # (2026-10-11). The retired Qt tool's unweighted fit gave eps=0.332, N=1.83
    # and chi2_r ~1e20; its numbers are no longer the reference.
    model = make_model()
    assert model.load_path(str(DATA))
    model.compute_now()
    result = model.result
    assert result.total_bins == 1246577
    assert len(result.k_vals) == 25
    assert result.hist_counts[:4] == [1137996, 95757, 7695, 2064]
    assert (model.fit_low, model.fit_high) == (0.0, 24.0)

    model.fit_now()
    fit = model.fit_result
    assert fit.epsilons[0] == pytest.approx(0.30775725585095803, rel=1e-4)
    assert fit.avg_Ns[0] == pytest.approx(1.922047169889705, rel=1e-4)
    assert fit.dof == 20  # 22 populated bins of 0-24, two parameters
    assert model.species[0]["epsilon"] == pytest.approx(0.30775725585095803, rel=1e-4)

    model.set_n_components(2)
    model.species[0].update(epsilon=2.0, n_mean=3.0)
    model.fit_now()
    fit = model.fit_result
    # Species labels are interchangeable; brightness and occupancy must remain paired.
    np.testing.assert_allclose(
        sorted(zip(fit.epsilons, fit.avg_Ns)),
        [(0.08369703933524852, 6.183498857726637), (9.574636828921552, 0.01848996942002179)],
        rtol=1e-4,
        atol=0,
    )
    assert fit.chi2 == pytest.approx(65.40727472787775, rel=1e-4)
    assert fit.dof == 18
    for i, (epsilon, occupancy, fraction) in enumerate(
        zip(fit.epsilons, fit.avg_Ns, fit.fractions), start=1
    ):
        assert (
            f"Comp{i}: ε={epsilon:.4f}  ⟨N⟩={occupancy:.4f}  x={fraction:.1f}%"
            in model.results_text
        )
    summary = model.results_text.splitlines()[-1].split()
    assert summary[0:2] == ["χ²", "="]
    assert summary[3:6] == ["red.", "χ²", "="]
    assert summary[7:9] == ["dof", "="]
    assert float(summary[2]) == pytest.approx(65.40727472787775, rel=1e-4)
    assert float(summary[6]) == pytest.approx(65.40727472787775 / 18, rel=1e-4)
    assert int(summary[9]) == 18


# 2. the model's actions
def test_actions_change_state_and_report_errors(tmp_path):
    model = make_model()
    assert not model.enabled("compute") and not model.enabled("fit") and not model.enabled("save")

    model.compute()
    assert model.status_line() == "Pick a photon stream first."
    model.fit()
    assert model.status_line() == "Compute the histogram first."
    model.save()
    assert model.status_line() == "Compute the histogram first."
    assert model.dialog == ""

    # a bad file: readable error, nothing half-loaded
    assert not model.load_path(str(tmp_path / "missing.ptu"))
    assert model.status_line().startswith("Cannot load the file")
    assert model.filename == "" and model.result is None

    # a good file arms Compute
    assert model.load_path(str(DATA))
    assert model.enabled("compute") and not model.enabled("fit")
    assert model.status_line().startswith("Loaded: ") and "183,657 photons" in model.status_line()

    # a bad channel list is an error, not an exception
    model.channels = "0,x"
    model.compute()
    assert "channel list" in model.status_line()
    assert model.result is None
    model.channels = "0,8"
    model.compute()
    assert model.result is not None and model.error_text == ""
    assert model.enabled("fit") and model.enabled("save")
    assert model.status_line() == "Computed PCH: 1,246,577 bins, 25 k-values"

    # components: resize keeps the values typed so far
    model.species[0].update(epsilon=5.0, n_mean=0.5)
    model.set_n_components(3)
    assert [r["component"] for r in model.species] == [1, 2, 3]
    assert model.species[0]["epsilon"] == 5.0 and model.species[0]["n_mean"] == 0.5
    assert model.species[2]["epsilon"] == 2.0 and model.species[2]["n_mean"] == 3.0
    model.set_n_components(1)
    assert len(model.species) == 1
    # a typed cell is clamped like the Qt spin box
    model.edit_species(model.species[0], "epsilon", -4.0)
    assert model.species[0]["epsilon"] == 0.0

    # save: three files, and a bad target is an error, not an exception
    model.fit()
    base = str(tmp_path / "out")
    assert model.save_to(base)
    assert model.status_line() == f"Saved {base}.npz / .csv / .txt"
    saved = np.load(f"{base}.npz")
    assert list(saved["k_vals"]) == list(range(25))
    assert (tmp_path / "out.csv").read_text().splitlines()[0] == "k,P_exp,P_fit"
    assert (tmp_path / "out.txt").read_text() == model.results_text
    assert not model.save_to(str(tmp_path / "no_such_dir" / "out"))
    assert model.status_line().startswith("Saving failed")

    # moving the fit range recomputes the chi2 of an existing fit
    model.set_n_components(1)
    model.fit_now()
    before = model.results_text
    model.set_region(0, 12)
    assert "Region: 0:12" in model.results_text and model.results_text != before


# 3. spec and model agree
def test_every_spec_key_exists_on_the_model():
    from chisurf.plugins.pch.gui.model import PchModel

    spec = json.loads((GUI / "pch.view.json").read_text(encoding="utf-8"))
    model = PchModel()

    def walk(sections):
        for s in sections:
            if s.get("attr"):
                assert hasattr(model, s["attr"]), s["attr"]
            for key in ("call", "source", "edited_call"):
                if s.get(key):
                    assert hasattr(model, s[key]), s[key]
            for b in s.get("buttons", []):
                assert callable(getattr(model, b["action"])), b["action"]
            for column in s.get("columns", []):
                assert column["key"] in model.species[0], column["key"]
            walk(s.get("sections", []))

    walk(spec["sections"])


# 4. the app draws, empty and populated, at both sizes
@pytest.mark.parametrize("size", [(1200, 800), (800, 600)])
def test_app_draws_empty_and_populated(size):
    from chisurf.plugins.pch.gui.app import make_app

    app = make_app()
    for _ in range(3):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, *size)
    empty = " ".join(painter.strings)
    assert "Ready. Pick a photon stream in the Input section." in empty
    assert "Comp1" not in empty

    model = app.model
    model.runner = None
    model.channels, model.bin_time_us = "0,8", 50.0
    model.load_path(str(DATA))
    model.compute_now()
    model.fit_now()
    for _ in range(3):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, *size)
    text = "\n".join(painter.strings)
    assert any("Comp1: ε=0.3078" in s for s in painter.strings), text
    assert "Fit complete" in text and "10⁻⁶" in text  # log axis of the histogram


# 5. the workflow through the UI path
def test_main_action_end_to_end(tmp_path):
    from emtk.file_dialog import FileDialog

    from chisurf.plugins.pch.gui.app import make_app

    app = make_app()
    model = app.model
    assert model.runner is not None  # work goes through the app's job, not the draw thread

    # the Input section is drawn; a stream picked there (the workspace) loads in the job
    app.draw(RecordingPainter(), 0, 0, 1200, 800)
    assert "workspace_input_rows" in app.item_rects and app.dialog is None
    receive_file(app, {"file": str(DATA)})
    pump(app)
    assert model.filename == str(DATA) and model.enabled("compute")

    model.channels, model.bin_time_us = "0,8", 50.0
    model.compute()
    pump(app)
    assert model.result.total_bins == 1246577
    assert model.trace_x.size and model.trace_x.size < 5000  # decimated for display

    model.set_n_components(2)
    model.species[0].update(epsilon=2.0, n_mean=3.0)
    model.fit()
    pump(app)
    assert model.fit_result.chi2 == pytest.approx(65.40727472787775, rel=1e-4)
    np.testing.assert_allclose(
        sorted((row["epsilon"], row["n_mean"]) for row in model.species),
        [(0.08369703933524852, 6.183498857726637), (9.574636828921552, 0.01848996942002179)],
        rtol=1e-4,
        atol=0,
    )

    # Save Results opens the save dialog; choosing a name writes the files
    model.save()
    app.draw(RecordingPainter(), 0, 0, 1200, 800)
    assert app.dialog is not None and app.dialog_kind == "save"
    app.dialog = None
    assert model.save_to(str(tmp_path / "run"))
    assert (tmp_path / "run.npz").exists()


# 6. no Qt, no chisurf.gui
def test_port_is_qt_free():
    from test.gui.emtk_port_parity import qt_free

    result = qt_free("pch")
    assert result["ok"], result["output"]


# 7. every control has a tooltip
def test_every_control_has_a_tooltip():
    from test.gui.emtk_port_parity import build_emtk_app, emtk_inventory

    inv = emtk_inventory(build_emtk_app("pch"))
    assert inv["controls_without_tooltip"] == []
    labelled = {row["label"] for row in inv["interactive"]}
    assert labelled == {
        action_caption("help"),
        action_caption("guide"),
        action_caption("example"),
        "Compute PCH",
        "Fit Model",
        "Save Results",
        "filename",
        "channels",
        "bin_time_us",
        "micro_time_min",
        "micro_time_max",
        "n_components",
    }

    # Visible fields now have recorded IDs; fields and table columns must still
    # say what they are through their description.
    spec = json.loads((GUI / "pch.view.json").read_text(encoding="utf-8"))

    def walk(sections):
        for s in sections:
            if s.get("type") in ("value", "choice", "toggle", "table"):
                assert s.get("description") or s.get("columns"), s
            for column in s.get("columns", []):
                assert column.get("description"), column
            for button in s.get("buttons", []):
                assert button.get("description"), button
            walk(s.get("sections", []))

    walk(spec["sections"])


# 8. persistence round trip
def test_settings_round_trip():
    from chisurf.plugins.pch.gui.app import make_app

    app = make_app()
    model = app.model
    model.folder, model.channels, model.bin_time_us = "/data/run1", "1", 25.0
    model.micro_time_min, model.micro_time_max = 100, 4000
    model.set_n_components(2)
    model.species[1].update(epsilon=7.5, n_mean=0.25)
    state = json.loads(json.dumps(app.export_settings()))  # must survive a settings file

    other = make_app()
    other.restore_settings(state)
    assert other.export_settings() == state
    assert other.model.folder == "/data/run1" and other.model.channels == "1"
    assert other.model.bin_time_us == 25.0 and other.model.n_components == 2
    assert other.model.species[1]["epsilon"] == 7.5

    other.restore_settings({"bin_time_us": "not a number", "n_components": "x", "epsilons": [None]})
    assert other.model.bin_time_us == 25.0 and other.model.n_components == 2


# guide: every step points at a control that is on screen, and awaits are released by the app
def test_guide_targets_are_drawn_and_awaits_release(tmp_path):
    from emtk.testing import Driver

    from chisurf.plugins.pch.gui.app import make_app

    app = make_app()
    model = app.model
    model.example_folder = tmp_path
    model.channels, model.bin_time_us = "0,8", 50.0
    for _ in range(3):
        app.draw(RecordingPainter(), 0, 0, 1200, 800)
    steps = app.tour.steps
    assert len(steps) >= 8 and sum(1 for s in steps if s.get("await")) == 3
    keys = [app.tour._target_key(s.get("target")) for s in steps]
    missing = [k for k in keys if k and not app.tour.get_target_rect(k)]
    assert missing == [], missing

    app.tour.start(1)
    assert app.tour.awaiting
    Driver(app, (1200, 800)).click("load_example")  # the real button, not the model call
    pump(app)
    assert model.filename.endswith("pch_demo.ptu") and not app.tour.awaiting

    app.tour.start(2)  # your own file: informational, the dialog is not an outcome
    assert not app.tour.awaiting
    receive_file(app, {"file": str(DATA)})
    pump(app)
    assert model.filename == str(DATA)

    app.tour.start(5)
    assert app.tour.awaiting
    model.compute()
    pump(app)
    assert not app.tour.awaiting
    assert not [k for k in keys if k and not app.tour.get_target_rect(k)]

    app.tour.start(8)
    assert app.tour.awaiting
    model.fit()
    pump(app)
    assert not app.tour.awaiting


def test_the_histogram_scales_to_the_data_not_to_the_fit_tail():
    """A one-species fit falls to 1e-27 at k = 24; the y axis stays on the measured P(k).

    Autoscaled to the fit, the data were squeezed into the top quarter of the plot and
    P(0) sat on the frame (found 2026-10-11).
    """
    from chisurf.plugins.pch.gui.app import make_app

    app = make_app()
    model = app.model
    model.runner = None
    model.channels, model.bin_time_us = "0,8", 50.0
    model.load_path(str(DATA))
    model.compute_now()
    model.fit_now()
    for _ in range(3):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, 1200, 800)
    digits = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
    powers = [s[3:] for s in painter.strings if s.startswith("10⁻")]
    exponents = [int(s.translate(digits)) for s in powers]
    assert exponents and max(exponents) <= 7, exponents


def test_selected_burst_handoff_loads_channels_and_records_provenance(monkeypatch, tmp_path):
    from chisurf.plugins.burst import workspace_io
    from chisurf.plugins.pch.gui.app import receive_bursts
    from chisurf.plugins.pch.gui.model import PchModel

    class Client:
        def load_tttr(self, filename):
            return {"n_photons": 100}

        def compute(self, **kwargs):
            assert kwargs["ranges"] == [[1, 20]]
            assert kwargs["channels"] == [4, 5]
            return {
                "k_vals": [0, 1],
                "p_exp": [0.5, 0.5],
                "hist_counts": [1, 1],
                "total_bins": 2,
                "trace_t": [0.0, 0.1],
                "trace_counts": [0, 1],
                "settings": {},
            }

    monkeypatch.setattr(
        workspace_io,
        "recorded_setup_for_runs",
        lambda paths: {"detectors": {"G|G": {"chs": [4, 5]}}},
    )
    model = PchModel(client=Client())
    app = SimpleNamespace(model=model)
    container = tmp_path / "sample.pto"
    container.write_bytes(b"")  # an address resolves to its container when that is a file
    artifact = {"address": f"{container}/run/selection"}
    assert receive_bursts(
        app,
        {
            "files": [f"{container}/run"],
            "ranges": {str(container): [[1, 20]]},
            "selection": "FRET population",
            "selection_artifact": artifact,
        },
    )
    assert model.result.settings["selection_artifact"] == artifact
    assert model.result.settings["selection_ranges"] == [[1, 20]]
    assert model.result.settings["selection"] == "FRET population"
    assert not model.enabled("fit") and model.enabled("save")
    model.fit()
    assert "does not account for burst selection" in model.error_text
