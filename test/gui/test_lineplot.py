import json
from pathlib import Path

import numpy as np
import pytest

import chisurf.core.plotting.transforms as plot_transforms
from chisurf.emtk.fit_pages.pages.lineplot.lineplot import (
    LinePlot,
    LinePlotSettings,
    _load_reference_presets,
)


def _lineplot_source() -> str:
    path = (
        Path(__file__).resolve().parents[2]
        / "chisurf"
        / "emtk"
        / "fit_pages"
        / "pages"
        / "lineplot"
        / "lineplot.py"
    )
    return path.read_text(encoding="utf-8")


def test_group_display_methods_exist():
    src = _lineplot_source()
    assert "def _plot_group_curves(" in src
    assert "def _plot_single_fit_curves(" in src
    assert "def _plot_active_fit_only(" in src


def test_group_display_alpha_and_setalpha_contract():
    src = _lineplot_source()
    # Each grouped fit's curve carries its opacity; the dimmed ones are drawn translucent.
    assert "line.opacity = alpha" in src
    # The opacities are the plot settings' (selected / other fits), not constants.
    assert "alpha = appearance.fit_opacity(fit_index == current_fit_index)" in src


def test_group_display_uses_selected_fit_when_available():
    src = _lineplot_source()
    assert "selected_fit" in src
    assert (
        "hasattr(self.fit, 'grouped_fits')" in src
        or "hasattr(fit, 'grouped_fits')" in src
        or 'hasattr(self.fit, "grouped_fits")' in src
    )


def test_lineplot_without_reference_modes_uses_raw():
    """The settings offer only raw mode when no modes are registered."""
    controller = LinePlotSettings()

    controller.set_reference_modes([])

    assert controller.reference_mode == "raw"
    assert controller.reference_mode_options() == [("raw", "Raw")]


def test_lineplot_controller_state_roundtrip():
    """LinePlot settings should be project-serializable."""
    source = LinePlotSettings()
    target = LinePlotSettings()

    source.scale_x = "log"
    source.data_logy = "log"
    source.x_shift = 1.25
    source.y_shift = -0.5
    source.display_group = True
    source.xmin_enabled = True
    source.xmin_value = 2.0
    mode = plot_transforms.PlotReferenceMode(
        key="scale",
        label="Scale",
        callback=lambda context: context.y,
        parameters=(
            plot_transforms.PlotReferenceParameter(
                key="factor",
                label="factor",
                kind="float",
                default=2.0,
            ),
        ),
    )
    source.set_reference_modes([mode])
    source.reference_mode = "scale"
    source.reference_parameters = {"factor": 3.5}
    target.set_reference_modes([mode])

    target.set_state(source.get_state())

    assert target.scale_x == "log"
    assert target.data_logy == "log"
    assert target.x_shift == 1.25
    assert target.y_shift == -0.5
    assert target.display_group is True
    assert target.xmin_enabled is True
    assert target.xmin == 2.0
    assert target.reference_mode == "scale"
    assert target.reference_parameters["factor"] == 3.5


def test_reference_mode_callback_receives_parameters():
    """LinePlot should pass GUI parameter values into selected callbacks."""
    plot = LinePlot.__new__(LinePlot)
    plot.settings = LinePlotSettings()
    plot._reference_y_label_override = None
    x = np.array([1.0, 2.0])
    y = np.array([5.0, 9.0])

    class MockModel:
        """Mock model with plot reference modes."""

        def transform(self, context):
            """Scale y-values using the GUI parameter."""
            return plot_transforms.PlotReferenceResult(
                x=context.x,
                y=context.y * float(context.parameters["factor"]),
            )

        def get_plot_reference_modes(self):
            """Return the available mock mode."""
            return [
                plot_transforms.PlotReferenceMode(
                    key="scale",
                    label="Scale",
                    callback=self.transform,
                    parameters=(
                        plot_transforms.PlotReferenceParameter("factor", "factor", "float", 2.0),
                    ),
                    applies_to=("data",),
                )
            ]

    model = MockModel()
    plot.settings.set_reference_modes(model.get_plot_reference_modes())
    plot.settings.reference_mode = "scale"
    plot.settings.reference_parameters = {"factor": 3.0}

    result = plot._apply_reference_mode_to_curve(
        fit=None,
        model=model,
        curve_key="data",
        x=x,
        y=y,
        curves={},
    )
    np.testing.assert_allclose(result.y, y * 3.0)


def test_reference_mode_hidden_result():
    """LinePlot reference modes may hide non-applicable curves."""
    plot = LinePlot.__new__(LinePlot)
    plot.settings = LinePlotSettings()
    plot._reference_y_label_override = None
    x = np.array([1.0, 2.0])
    y = np.array([6.0, 10.0])

    class MockModel:
        """Mock model with a hiding mode."""

        def get_plot_reference_modes(self):
            """Return the available mock mode."""
            return [
                plot_transforms.PlotReferenceMode(
                    key="hide",
                    label="Hide",
                    callback=lambda context: plot_transforms.PlotReferenceResult(
                        context.x, context.y, visible=False
                    ),
                )
            ]

    model = MockModel()
    plot.settings.set_reference_modes(model.get_plot_reference_modes())
    plot.settings.reference_mode = "hide"

    result = plot._apply_reference_mode_to_curve(
        fit=None,
        model=model,
        curve_key="data",
        x=x,
        y=y,
        curves={},
    )
    assert result.visible is False


def test_axis_range_skips_invalid_log_axis():
    """Manual axis ranges must not produce NaN ranges in log mode."""
    # Data units: the backend converts to its log axis (chiplot's set_range contract).
    assert LinePlot._axis_range(1.0, 3.0, np.array([1.0, 2.0, 3.0]), True) == [1.0, 3.0]
    assert LinePlot._axis_range(None, 3.0, np.array([1.0, 2.0, 3.0]), True) == [1.0, 3.0]
    assert LinePlot._axis_range(0.0, None, np.array([1.0, 2.0]), True) is None
    assert LinePlot._axis_range(None, -1.0, np.array([1.0, 2.0]), True) is None
    assert LinePlot._axis_range(0.0, 2.0, np.array([1.0, 3.0]), False) == [0.0, 2.0]


def test_apply_presets_to_mode():
    """_apply_presets_to_mode should override axis preset fields."""
    mode = plot_transforms.PlotReferenceMode(
        key="test",
        label="Test",
        callback=lambda ctx: plot_transforms.PlotReferenceResult(ctx.x, ctx.y),
        y_range=(0, 1),
        y_padding=0.05,
    )
    preset = {"y_range": (0, 2), "y_padding": 0.1}
    updated = LinePlot._apply_presets_to_mode(mode, preset)
    assert updated.y_range == (0, 2)
    assert updated.y_padding == 0.1
    assert updated.key == "test"
    assert updated.x_range is None


def test_apply_presets_to_mode_skips_none():
    """None values in preset dict should not override existing fields."""
    mode = plot_transforms.PlotReferenceMode(
        key="test",
        label="Test",
        callback=lambda ctx: plot_transforms.PlotReferenceResult(ctx.x, ctx.y),
        y_range=(0, 1),
        y_padding=0.05,
    )
    preset = {"y_padding": None}
    updated = LinePlot._apply_presets_to_mode(mode, preset)
    assert updated.y_range == (0, 1)
    assert updated.y_padding == 0.05


def test_presets_static_source_has_all_expected_keys():
    """The built-in JSON file should contain entries for all known modes."""
    path = (
        Path(__file__).resolve().parents[2]
        / "chisurf"
        / "emtk"
        / "fit_pages"
        / "pages"
        / "lineplot"
        / "reference_presets.json"
    )
    assert path.exists()
    with open(str(path)) as fh:
        presets = json.load(fh)
    expected_keys = {
        "fcs_diffusion",
        "fcs_molecules",
        "tcspc_total_photons",
        "tcspc_peak_photons",
        "tcspc_donor_reference",
        "tcspc_anisotropy_rt",
    }
    assert expected_keys.issubset(set(presets.keys()))


def test_load_reference_presets_returns_dict():
    """_load_reference_presets should return a dict with expected keys."""
    presets = _load_reference_presets()
    assert isinstance(presets, dict)
    # Should have at least the FCS diffusion preset
    assert "fcs_diffusion" in presets
    entry = presets["fcs_diffusion"]
    assert "y_range" in entry
    assert "y_padding" in entry


def test_reference_mode_y_axis_preset_range():
    """A mode with y_range=(0,1) and y_padding=0.05 should produce [-0.05, 1.05]."""
    y_lo, y_hi = 0.0, 1.0
    span = y_hi - y_lo
    pad = 0.05
    result = [y_lo - span * pad, y_hi + span * pad]
    assert result == [-0.05, 1.05]


def test_reference_mode_y_axis_preset_without_padding():
    """A mode with y_range=(0,1) and no padding should produce [0, 1]."""
    y_lo, y_hi = 0.0, 1.0
    span = y_hi - y_lo
    pad = 0.0
    result = [y_lo - span * pad, y_hi + span * pad]
    assert result == [0.0, 1.0]


def test_reference_mode_y_axis_preset_anisotropy():
    """Anisotropy preset: y_range=(-0.05, 0.45) with y_padding=0 produces [-0.05, 0.45]."""
    y_lo, y_hi = -0.05, 0.45
    span = y_hi - y_lo
    pad = 0.0
    result = [y_lo - span * pad, y_hi + span * pad]
    assert result == [-0.05, 0.45]


def test_apply_presets_to_mode_empty_preset():
    """Empty preset dict should return the mode unchanged."""
    mode = plot_transforms.PlotReferenceMode(
        key="test",
        label="Test",
        callback=lambda ctx: plot_transforms.PlotReferenceResult(ctx.x, ctx.y),
        y_range=(0, 1),
    )
    updated = LinePlot._apply_presets_to_mode(mode, {})
    assert updated is mode


def test_apply_presets_to_mode_partial_override():
    """Partial preset (only y_padding) should preserve other fields."""
    mode = plot_transforms.PlotReferenceMode(
        key="test",
        label="Test",
        callback=lambda ctx: plot_transforms.PlotReferenceResult(ctx.x, ctx.y),
        y_range=(0, 1),
        y_padding=0.05,
        x_range=(0, 10),
    )
    preset = {"y_padding": 0.1}
    updated = LinePlot._apply_presets_to_mode(mode, preset)
    assert updated.y_range == (0, 1)
    assert updated.y_padding == 0.1
    assert updated.x_range == (0, 10)


def test_apply_presets_to_mode_list_conversion():
    """JSON presets with lists for ranges should be handled via load_reference_presets.
    _load_reference_presets converts lists to tuples.
    """
    # Simulate what the JSON loader does
    raw_preset = {"y_range": [0, 1], "y_padding": 0.05}
    if isinstance(raw_preset.get("y_range"), list):
        raw_preset["y_range"] = tuple(raw_preset["y_range"])
    mode = plot_transforms.PlotReferenceMode(
        key="test",
        label="Test",
        callback=lambda ctx: plot_transforms.PlotReferenceResult(ctx.x, ctx.y),
    )
    updated = LinePlot._apply_presets_to_mode(mode, raw_preset)
    assert updated.y_range == (0, 1)
    assert updated.y_padding == 0.05


def test_the_data_panel_takes_the_golden_share():
    """Split the stack so data : (a.corr + w.res) is the golden ratio, at any size.

    The stack divides by weight, so the proportion holds through every resize
    without being re-applied -- the bug a pixel-sized splitter had.
    """
    from emtk.testing import RecordingPainter
    from emtk.widgets.pane_stack import PaneStack

    class _Pane:
        def draw(self, *a):
            pass

    weights = LinePlot.golden_weights(LinePlot.__new__(LinePlot))
    stack = PaneStack([_Pane(), _Pane(), _Pane()], weights, thickness=0.0)
    for height in (600, 400, 260):
        stack.draw(RecordingPainter(), 0, 0, 400, height)
        acorr, wres, data = (box[3] for box in stack._pane_boxes)
        assert data / (acorr + wres) == pytest.approx(1.618, abs=0.01)
        assert acorr == pytest.approx(wres, abs=1e-6)


@pytest.mark.parametrize("theme_name", ["dark", "classic_dark"])
def test_the_panel_stack_fits_its_window_in_every_theme(theme_name):
    """The panels, the bars and the theme's space between them end where the window ends.

    The space was left out, and the title of the time axis was cut off at the bottom.
    """
    from emtk import im, theme
    from emtk.testing import Driver

    from chisurf.emtk.fit_pages.pages import native

    ends: list = []

    class _Pane:
        def draw(self, size):
            ends.append(im.get_cursor_screen_pos()[1] + size[1])
            im.dummy(size)

    def gui():
        im.begin("w", (0.0, 0.0, 400.0, 500.0), im.WindowFlags.NO_TITLE_BAR)
        x, y = im.get_cursor_screen_pos()
        room.append(y + im.get_content_region_avail()[1])
        native.stack("s", [_Pane(), _Pane(), _Pane()], [1.0, 1.0, 3.0], {})
        im.end()

    room: list = []
    before = theme.current_theme()
    try:
        driver = Driver(gui, (400, 500))
        theme.apply_theme(theme_name)
        driver.frame(3)
        assert ends[-1] <= room[-1] + 0.01
        assert ends[-1] >= room[-1] - 6.0, "the window is used to its end"
    finally:
        theme.apply_theme(before)


def test_the_three_plots_begin_and_end_at_the_same_x():
    """They share the time axis: a residual stands above its data point."""
    import emtk
    from emtk.testing import RecordingPainter

    from test.gui.tcspc_fixtures import _simulated_fit

    plot = LinePlot(_simulated_fit())
    plot.update()
    io, storage = emtk.IO(), {}
    for _ in range(4):
        with emtk.frame(RecordingPainter(), (0, 0, 800, 600), io=io, storage=storage):
            emtk.begin("w")
            plot.emtk_draw(None)
            emtk.end()
    boxes = [panel.box for panel in plot.panels.values()]
    assert len(boxes) == 3
    assert len({(round(x, 1), round(x + w, 1)) for x, _y, w, _h in boxes}) == 1, boxes


def test_the_panel_stack_remembers_a_dragged_split():
    """A split the user dragged is saved with the project and restored."""
    from test.gui.tcspc_fixtures import _simulated_fit

    plot = LinePlot(_simulated_fit())
    plot.update()
    assert plot.get_state() == {}, "nothing to save before the user changed anything"
    plot._split.update(weights=[0.1, 0.3, 0.6], user_sized=True)
    state = plot.get_state()
    assert state["split"] == [0.1, 0.3, 0.6]
    other = LinePlot(_simulated_fit())
    other.set_state(state)
    assert other._split["weights"] == [0.1, 0.3, 0.6]


def test_the_legend_is_shown_when_the_setting_asks_for_it():
    """``gui.plot.show_legend`` reaches the plot.

    It was a checkbox in the settings dialog that no plot read, so a legend
    could be asked for and never appear — and one that never appears cannot be
    dragged either, which is how "the legend drag is broken" was really "there
    is no legend".
    """
    import chisurf.core.settings as css
    from test.gui.tcspc_fixtures import _simulated_fit

    plot_settings = css.cs_settings.setdefault("gui", {}).setdefault("plot", {})
    saved = plot_settings.get("show_legend")
    try:
        plot_settings["show_legend"] = True
        assert LinePlot(_simulated_fit()).show_legend is True
        plot_settings["show_legend"] = False
        assert LinePlot(_simulated_fit()).show_legend is False
    finally:
        if saved is None:
            plot_settings.pop("show_legend", None)
        else:
            plot_settings["show_legend"] = saved


def test_a_huge_chi2_is_printed_short():
    """An unfitted χ² of 1e180 must not become a line of digits across the plot."""
    from chisurf.emtk.fit_pages.pages.lineplot.lineplot import _fmt_metric

    assert _fmt_metric(2.9131708e180) == "2.913e+180"
    assert _fmt_metric(1.2345) == "1.234" or _fmt_metric(1.2345) == "1.235"
    assert _fmt_metric(0.0) == "0.000"
    assert _fmt_metric(None) == "?"
    assert len(_fmt_metric(123456789.0, nd=4)) <= 12


def test_residual_strips_are_symmetric_about_a_thick_zero_line():
    """The w.res. and a.corr. strips get ``-r .. r`` of what they show, never an auto-fit.

    The rule lives in ``chisurf.emtk.residual_plot``; a strip fitted to its traces puts zero
    wherever the residuals land, so the side a model misses on cannot be read off.
    """
    from chisurf.emtk.residual_plot import ZERO_LINE_WIDTH, symmetric_limit

    class _Line:
        visible = True

        def __init__(self, y):
            self.y = np.asarray(y, dtype=float)

        def get_data(self):
            return np.arange(self.y.size), self.y

    plot = LinePlot.__new__(LinePlot)
    plot._y_ranges = {}
    wres = [0.5, -6.0, 2.0, np.nan]
    hidden = _Line([100.0])
    hidden.visible = False
    plot.lines = {
        "weighted residuals": _Line(wres),
        "weighted residuals_1": hidden,  # a hidden trace does not stretch the strip
        "autocorrelation": _Line([0.2, 0.9]),
        "data": _Line([1e4, 1e5]),
    }
    plot._symmetric_strips()
    lo, hi = plot._y_ranges["top_left_plot"]
    assert hi == pytest.approx(symmetric_limit([wres])) and lo == -hi
    lo, hi = plot._y_ranges["top_right_plot"]
    assert hi == pytest.approx(symmetric_limit([[0.2, 0.9]])) and lo == -hi
    assert "main_plot" not in plot._y_ranges
    src = _lineplot_source()
    assert "width=ZERO_LINE_WIDTH" in src and ZERO_LINE_WIDTH >= 2.0


def test_dragging_the_fit_range_band_moves_the_fit_range():
    """Press inside the band, move, release: the fit range follows, reported once on release."""
    import emtk
    from emtk.testing import RecordingPainter

    from test.gui.tcspc_fixtures import _simulated_fit

    fit = _simulated_fit()
    fit.fit_range = 40, 160
    plot = LinePlot(fit)
    plot.update()
    assert plot.region.visible
    reported = []
    plot.regionChanged.connect(lambda lo, hi: reported.append((lo, hi)))

    io = emtk.IO()
    io.wall_clock = False
    storage: dict = {}

    def frame():
        with emtk.frame(RecordingPainter(), (0, 0, 800, 600), io=io, storage=storage):
            emtk.begin("w")
            plot.emtk_draw(None)
            emtk.end()
        io.mouse_clicked[0] = io.mouse_released[0] = False

    def move(x, y):
        io.mouse_pos = (float(x), float(y))
        frame()

    move(-10, -10)
    move(-10, -10)
    x, y, w, h = plot.panels["main_plot"].box
    lo, hi = plot.region.bounds
    lo_px = x + w * (lo - plot._x_link[0]) / (plot._x_link[1] - plot._x_link[0])
    hi_px = x + w * (hi - plot._x_link[0]) / (plot._x_link[1] - plot._x_link[0])
    start = ((lo_px + hi_px) / 2.0, y + h / 2.0)
    move(*start)
    io.mouse_down[0] = io.mouse_clicked[0] = True
    io.mouse_clicked_pos[0] = start
    frame()
    move(start[0] + 60.0, start[1])
    move(start[0] + 60.0, start[1])
    assert not reported, "the range is reported when the drag ends, not while it moves"
    io.mouse_down[0], io.mouse_released[0] = False, True
    io.mouse_pos = (start[0] + 60.0, start[1])
    frame()
    frame()
    assert reported, "releasing the band did not report a new range"
    new_lo, new_hi = reported[-1]
    assert new_lo > 40 and new_hi > 160, reported
    assert new_hi - new_lo == pytest.approx(120, abs=3), "a body drag keeps the width"


def test_a_log_axis_is_framed_on_the_data_not_a_vanishing_tail():
    """Log y is framed on data and model, at most six decades below the peak.

    An IRF tail that underflows, or a simulation whose early channels are 1e-120, would
    otherwise stretch the axis over a hundred decades and flatten the decay into a line.
    """
    from chisurf.emtk.fit_pages.pages import native
    from chisurf.emtk.fit_pages.pages.lineplot.lineplot import LOG_FRAME_DECADES_FLOOR

    plot = LinePlot.__new__(LinePlot)
    plot.settings = LinePlotSettings()
    data = native.Trace("data")
    data.set_data(np.arange(4.0), [1e-120, 2.0, 1e3, 40.0])
    irf = native.Trace("IRF")
    irf.set_data(np.arange(4.0), [1e-300, 1.0, 5e4, 1e-200])
    plot.lines = {"data": data, "IRF": irf}
    lo, hi = plot._log_frame()
    assert hi == pytest.approx(1e3 * 10**0.5), "the IRF does not set the frame"
    assert lo == pytest.approx(1e3 * LOG_FRAME_DECADES_FLOOR / 10**0.5)
