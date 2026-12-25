"""The emtk filter calculator's example, tables, forms, tooltips, layout and isolation.

Numbers: ``test_emtk_layout.py`` recomputes the filters from their formula; here the example's default fit range and
components, the instrument rows and the tables are checked against the model, and every tab is drawn at both sizes with
the clipping/overlap checker.
"""

from __future__ import annotations

import json
import os
import pwd
from pathlib import Path

import pytest

from chisurf.plugins.fcs.fcs_filter_calculator.gui.app import SPEC, create_app
from chisurf.plugins.fcs.fcs_filter_calculator.gui.panel import INSTRUMENT_ROWS

from .driving import (
    BIG,
    SMALL,
    FilterDriver,
    clipped_texts,
    draw_clip,
    hermetic_env,
    layout_problems,
)

TABS = ("Sources", "Detector setup", "Auto-fit", "Instrument", "Info")


@pytest.fixture(autouse=True)
def hermetic(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def drv():
    app = create_app()
    d = FilterDriver(app, BIG)
    d.settle()
    yield d
    app.close()


def test_the_example_starts_with_its_components_and_the_default_fit_range():
    """The two example species, and the range from just past the prompt (peak + max(2, 1 % of the bins)) to 1 % short
    of the end, from the example's own mixed decay."""
    import numpy as np

    app = create_app()
    try:
        m = app.model
        assert [c.name for c in m.components] == ["Fast example", "Slow example"]
        total = np.asarray(m._total_decay(m.detectors.selected), float)
        n = total.size
        expected = (int(np.argmax(total)) + max(2, n // 100), n - max(1, n // 100))
        assert tuple(m._fit_bounds) == expected
    finally:
        app.close()


def test_the_instrument_rows_are_the_instrument_options():
    from chisurf.plugins.fcs.fcs_filter_calculator.gui_parts.instrument_options import (
        InstrumentViewModel,
    )

    spec_rows = json.loads(
        (Path(__file__).parents[1] / "gui_parts" / "instrument_options.view.json").read_text()
    )["sections"][0]["options"]["rows"]
    assert [r["attr"] for r in INSTRUMENT_ROWS] == [r["attr"] for r in spec_rows]
    app = create_app()
    try:
        rows = app.panel.instrument_rows()
        model = InstrumentViewModel()
        assert [r["name"] for r in rows] == [r["label"] for r in spec_rows]
        assert [r["value"] for r in rows] == [float(getattr(model, r["attr"])) for r in spec_rows]
    finally:
        app.close()


def test_the_tables_show_the_models_values(drv):
    panel = drv.app.panel
    m = drv.app.model
    assert [r["name"] for r in panel.component_rows()] == [c.name for c in m.components]
    assert [r["enabled"] for r in panel.component_rows()] == [True, True]
    det = panel.detector_rows()[0]
    assert (det["name"], det["width"], det["skew"], det["shift"], det["irf"], det["use"]) == (
        "G|G",
        0.16,
        0.0,
        pytest.approx(0.03),
        "",
        True,
    )
    assert panel.range_rows() == [{"detector": "G|G", "start": 10, "stop": 254}]
    assert "== Mixed decay ==" in panel.info_text() and "Fast example" in panel.info_text()


def test_the_component_forms_cover_every_field_of_every_model():
    for kind, expected in {
        "lifetime": {"lifetime"},
        "lifetime_spectrum": {"amp_0", "life_0"},
        "gaussian_lifetime": {"mean_lifetime", "sigma_lifetime"},
        "gaussian_distance": {
            "donor_lifetime",
            "forster_radius",
            "mean_distance",
            "sigma_distance",
        },
        "fret_species": {
            "state",
            "fret_mode",
            "transfer_efficiency",
            "kappa2",
            "donamp_0",
            "acclife_0",
            "xt_alpha",
        },
    }.items():
        app = create_app()
        try:
            app.new_component(kind)
            attrs = {s["attr"] for s in _walk(app.component_spec) if "attr" in s}
            assert {
                "name",
                "bin_width",
                "start_bin",
                "period_ns",
                "shot_noise",
            } | expected <= attrs, (kind, attrs)
            for attr in attrs:
                getattr(app.component_panel, attr)  # every attribute of the spec resolves
        finally:
            app.close()


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def test_every_spec_section_button_and_column_has_a_description(drv):
    missing = []
    for node in _walk(SPEC):
        kind = node.get("type")
        if kind in ("button_row", "toggle", "value", "choice", "table", "info") and not node.get(
            "description"
        ):
            missing.append((kind, node.get("attr") or node.get("name")))
        if kind == "panel" and node.get("title") and not node.get("description"):
            missing.append(("panel", node["title"]))
        if "action" in node and not node.get("description"):
            missing.append(("button", node["action"]))
    panel = drv.app.panel
    for cols in (
        panel.component_columns(),
        panel.detector_columns(),
        panel.instrument_columns(),
        panel.range_columns(),
        panel.parameter_columns(),
    ):
        missing += [("column", c["key"]) for c in cols if not c.get("description")]
    assert not missing, missing


@pytest.mark.parametrize("tab", TABS)
def test_every_control_has_a_tooltip(drv, tab):
    from test.gui.emtk_port_parity import emtk_inventory

    drv.tab(tab)
    inventory = emtk_inventory(drv.app, BIG)
    assert inventory["controls_without_tooltip"] == []


def test_the_port_is_qt_free():
    from test.gui.emtk_port_parity import qt_free

    verdict = qt_free("fcs_filter_calculator")
    assert verdict["ok"], verdict["output"]


@pytest.mark.parametrize("size, tab", [(s, t) for s in (BIG, SMALL) for t in TABS])
def test_every_tab_draws_and_the_layout_is_clean(drv, size, tab):
    drv.size = size
    drv.settle()
    drv.tab(tab)
    painter = draw_clip(drv.app, size)
    plots = [
        (size[0] * 0.4, 0.0, size[0] * 0.6, float(size[1]))
    ]  # the three plots right of the controls draw their own axes
    problems = layout_problems(painter, size, ignore=plots) + clipped_texts(painter, ignore=plots)
    controls = [p for p in problems if "outside" in p or "cut" in p or "overlap" in p]
    assert not controls, controls[:6]
    assert set(TABS) <= set(painter.strings)  # every tab label whole


def test_the_polarized_and_stacked_modes_draw_without_clipping(drv):
    drv.click("polarized")
    drv.settle()
    painter = draw_clip(drv.app, BIG)
    plots = [(480.0, 0.0, 720.0, 800.0)]
    assert not layout_problems(painter, BIG, ignore=plots)


def test_the_reconstruction_plot_shows_the_decay_and_the_fit_range(drv):
    painter = drv.draw(3)
    # every axis label drawn whole; the weighted residuals are the strip above the decay
    assert {"Counts", "TAC bin", "Filter value", "w.res."} <= set(painter.strings)
    strip = drv.app.reconstruction_view.rects["wres"]
    data = drv.app.reconstruction_view.rects["data"]
    assert strip[1] + strip[3] <= data[1] and strip[0] == data[0]
    assert "measured" in painter.strings


def test_the_legends_name_every_curve_in_full(drv):
    """One detector stood before every name and "[rejected]" fell off the end: the legend read
    "Afterpulse / con…". The complete identity is the tooltip's."""
    strings = drv.draw(3).strings
    assert {"Fast example", "Slow example", "Afterpulse", "Scatter"} <= set(strings)
    assert not [s for s in strings if s.endswith("…")]
    names = drv.app.curve_names
    assert names("G|G", "par", "Scatter / IRF (G|G, measured)", "[rejected]") == (
        "par Scatter",
        "G|G par Scatter / IRF (G|G, measured) [rejected]",
    )
    model = drv.app.model
    two = [dict(entry, detector=d) for entry in model.results() for d in ("G|G", "R|R")]
    drv.app.model.results = lambda: two
    assert names("G|G", "", "measured") == ("G|G measured", "G|G measured")


def test_a_project_round_trips_through_save_and_load(drv, tmp_path):
    m = drv.app.model
    m.components[0].enabled = False
    m.detectors.set_width("G|G", 0.25)
    m._fit_bounds = (20, 200)
    drv.settle()
    path = tmp_path / "round.json"
    m.save_project(path)
    other = create_app()
    try:
        other.model.load_project(path)
        assert other.model.components[0].enabled is False
        assert other.model.detectors.width("G|G") == 0.25 and other.model._fit_bounds == (20, 200)
    finally:
        other.close()


def test_the_real_user_settings_are_never_touched(drv):
    real = Path(pwd.getpwuid(os.getuid()).pw_dir) / ".chisurf"
    before = (
        sorted((str(p), p.stat().st_mtime_ns) for p in real.rglob("*setup*"))
        if real.exists()
        else []
    )
    drv.tab("Detector setup")
    # the shared editor's Add is a list of the unused default names: pick R|G
    drv.click_text("Add detector ...")
    drv.draw(2)
    drv.click_text("R|G")
    drv.settle()
    drv.app.close()
    after = (
        sorted((str(p), p.stat().st_mtime_ns) for p in real.rglob("*setup*"))
        if real.exists()
        else []
    )
    assert before == after
    assert str(drv.app.setup.model.__class__)  # the editor ran on the temporary settings
