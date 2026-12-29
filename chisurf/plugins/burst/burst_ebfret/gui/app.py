"""The ebFRET main window, drawn with emtk.

A plain port of ``ebfret.ui.MainWindow``: the same panels in the same places,
the same controls under the same names, the same menus and the same dialogs.
The layout is the MATLAB constructor's normalized geometry -- the *Time Series*
panel over the top 60 % of the window, the *Select Series* and *Crop* row under
it, the *Ensemble* panel with its four plots, and the *Select States*,
*States* and *Analysis* row along the bottom.

What differs is where the work happens. MATLAB's window *is* the data and runs
the analysis on its own thread between ``drawnow`` calls; here the window holds
only what it last drew. Every action goes to the backend through
:class:`~chisurf.plugins.burst.burst_ebfret.api.client.EbfretClient`, the
analysis runs there, and the window polls for a new revision to redraw.

Structure, as in the other emtk applications: :class:`EbfretGui` holds the
state and draws the panel bodies (``draw_*``); :class:`App` is the host
adapter -- layout, the menu bar, the modal dialog and pointer/key routing --
and is what the shell or a ``PixelPainter`` drives.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from typing import Any

import emtk
from emtk import boxes, im, implot, keys, style
from emtk.i18n import tr
from emtk.overlays import holding
from emtk.view_form import FormState, draw_form, draw_sections, find_section
from emtk.widgets.menus import Menu, MenuBar, MenuItem
from emtk.widgets.view_spec import load_view_spec

from chisurf.core.support.messages import plain_message
from chisurf.plugins.emtk_layout import tool_header, window_size

from ..core.session import RAW, SESSION, SF_TRACER, SMD_JSON, SMD_JSON_GZ, SMD_MAT
from . import dialogs as dlg
from .controls import MainControls

SPECS = dlg.SPECS

__all__ = ["EbfretGui", "App", "GEOMETRY"]

TOUR_TARGETS = {
    "ebfret_menu_file": "menu.File",
    "ebfret_menu_analysis": "menu.Analysis",
    "ebfret_menu_view": "menu.View",
    "ebfret_plot_signal": "plot.signal",
    "ebfret_plot_raw": "plot.raw",
    "ebfret_series_slider": "series_value.slider",
    "ebfret_series_edit": "series_value.edit",
    "ebfret_crop_min": "crop_min",
    "ebfret_crop_max": "crop_max",
    "ebfret_exclude": "exclude",
    "ebfret_plot_obs": "plot.obs",
    "ebfret_plot_mean": "plot.mean",
    "ebfret_plot_noise": "plot.noise",
    "ebfret_plot_dwell": "plot.dwell",
    "ebfret_states_slider": "ensemble_value.slider",
    "ebfret_min_states": "min_states",
    "ebfret_max_states": "max_states",
    "ebfret_run_all": "run_scope",
    "ebfret_restarts": "restarts",
    "ebfret_precision": "run_precision",
    "ebfret_run": "run",
    "ebfret_stop": "stop",
    "ebfret_reset": "reset",
    "load_example": "load_example",
}
PAD = 4.0
#: The caption that breaks a panel's frame.
CAPTION_H = 12.0

#: A plot line without a colour of its own: a mid grey, readable on either theme. The
#: window's own colours (panel frames, titles, the dialog) come from emtk.style as it draws.
DEFAULT_LINE = (150, 152, 160, 255)

#: Panel geometry as ``MainWindow.m`` writes it: ``(x, y_bottom, w, h)`` in
#: normalized window units, with ``hp``/``vp``/``bh`` resolved at draw time.
GEOMETRY = {
    "Time Series": lambda hp, vp, bh: (hp, 0.40 + 2 * vp + bh, 1 - 2 * hp, 0.60 - 3 * vp - bh),
    "Select Series": lambda hp, vp, bh: (hp, 0.40 + vp, 0.7 - hp, bh),
    "Crop": lambda hp, vp, bh: (0.7 + hp, 0.40 + vp, 0.3 - 2 * hp, bh),
    "Ensemble": lambda hp, vp, bh: (hp, 2 * vp + bh, 1 - 2 * hp, 0.40 - 2 * vp - bh),
    "Select States": lambda hp, vp, bh: (hp, vp, 0.3 - hp, bh),
    "States": lambda hp, vp, bh: (0.3 + hp, vp, 0.15 - hp, bh),
    "Analysis": lambda hp, vp, bh: (0.45 + hp, vp, 0.55 - 2 * hp, bh),
}

#: ``MainWindow.m``'s axis labels and titles.
SERIES_AXES = (
    ("signal", "", "Time (Δt)", "Signal (E_FRET)"),
    ("raw", "", "Time (Δt)", "Donor / Acceptor"),
)
ENSEMBLE_AXES = (
    ("obs", "Histograms", "Signal (E_FRET)", "Probability"),
    ("mean", "Centers", "μ (E_FRET)", ""),
    ("noise", "Noise", "σ (E_FRET)", ""),
    ("dwell", "Dwell Time", "τ (Δt)", ""),
)


def _rgb255(colour: Sequence[float] | None) -> tuple | None:
    """A MATLAB ``[r g b]`` in 0..1 as bytes."""
    if colour is None:
        return None
    return tuple(int(round(float(c) * 255)) for c in list(colour)[:3]) + (255,)


from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow, TourTarget


class EbfretGui(TourTarget):
    """The window's state and its panel bodies.

    Parameters
    ----------
    client : EbfretClient
        The backend session this window shows.
    directory : str, optional
        Where the file dialogs start.
    poll_interval : float
        Seconds between status polls while nothing is happening.

    Attributes
    ----------
    view : dict
        The last view the backend returned (see ``core.views``).
    dialogs : list of Dialog
        Open modal dialogs; the last one is on top and receives the pointer.
    item_rects : dict
        Screen rectangle of each named control as last drawn, for the guided
        tour's spotlight.
    used : list of str
        Controls the user has used, in order -- what a waiting tour step
        listens for.
    """

    def __init__(
        self, client: Any, directory: str | None = None, poll_interval: float = 0.1
    ) -> None:
        self.client = client
        self.directory = directory or dlg.default_directory()
        self.poll_interval = float(poll_interval)
        self.view: dict = {}
        self.status: dict = {}
        self.revision = -1
        self._last_poll = 0.0
        self.dialogs: list[dlg.Dialog] = []
        self.item_rects: dict[str, tuple] = {}
        self.used: list[str] = []
        self.on_used: Callable[[str], None] | None = None
        self.error = ""
        self.spec = load_view_spec(SPECS / "main.view.json")
        self.form_state = FormState(on_used=self.track)
        self.controls_model = MainControls(self)
        self.shown_tables: set[str] = set()
        self.refresh(force=True)

    # -- backend ---------------------------------------------------------- #
    def refresh(self, force: bool = False) -> None:
        """Poll the backend; fetch a new view when the revision moved.

        Parameters
        ----------
        force : bool
            Poll now regardless of the interval.
        """
        now = time.monotonic()
        if not force and now - self._last_poll < self.poll_interval:
            return
        self._last_poll = now
        try:
            self.status = self.client.status()
            if force or self.status.get("revision") != self.revision:
                view = self.client.view(timeout=0.05 if self.status.get("running") else 1.0)
                if not view.get("busy"):
                    self.view = view
                    self.revision = view.get("revision", self.status.get("revision"))
        except Exception as exc:  # the window must keep drawing; say what failed
            self.error = plain_message(exc)
        if self.status.get("error"):
            self.error = plain_message(self.status["error"].strip().splitlines()[-1])

    def act(self, fn: Callable[[], Any], title: str = "ebFRET") -> Any:
        """Call the backend, show an error dialog when it raises, then refresh.

        Parameters
        ----------
        fn : callable
            The client call.
        title : str
            Error dialog title.

        Returns
        -------
        object
            What the call returned, or ``None`` after an error.
        """
        try:
            result = fn()
        except Exception as exc:
            self.show(dlg.MessageBox(title, str(exc)))
            result = None
        self.refresh(force=True)
        return result

    @property
    def controls(self) -> dict:
        """The control values of the last view."""
        return self.view.get("controls") or self.status.get("controls") or {}

    @property
    def has_data(self) -> bool:
        """Whether any series is loaded."""
        return bool(self.view.get("n_series") or self.status.get("n_series"))

    @property
    def running(self) -> bool:
        """Whether the analysis is running on the backend."""
        return bool(self.status.get("running"))

    # -- small widgets the panels and dialogs share ------------------------ #
    def track(self, name: str) -> None:
        """Record that control *name* was used (the tour waits on these)."""
        self.used.append(name)
        if self.on_used is not None:
            self.on_used(name)

    def show(self, dialog: dlg.Dialog) -> None:
        """Open a modal dialog on top."""
        self.dialogs.append(dialog)

    def draw_panel(self, title: str) -> None:
        """Draw a control panel from ``main.view.json`` by its MATLAB title."""
        section = find_section(self.spec, title)
        if section is not None:
            draw_sections(
                section.get("sections") or [],
                self.controls_model,
                self.form_state,
                int(section.get("n_col") or 1),
                titles=False,
            )

    def _plot(
        self,
        name: str,
        title: str,
        xlabel: str,
        ylabel: str,
        size: tuple,
        hide_y_ticks: bool = False,
    ) -> None:
        """One axes of a ``PlotPanel``: the view's lines, limits and scale."""
        origin = im.get_cursor_screen_pos()
        spec = (self.view.get("plots") or {}).get(name) or {}
        implot.begin_plot(f"{title}##{name}", size, implot.FLAGS_NO_LEGEND)
        implot.setup_axes(
            xlabel, ylabel, 0, implot.AXIS_FLAGS_NO_TICK_LABELS if hide_y_ticks else 0
        )
        if spec.get("xscale") == "log":
            implot.setup_axis_scale(implot.AXIS_X1, implot.SCALE_LOG10)
        xlim, ylim = spec.get("xlim"), spec.get("ylim")
        if xlim and all(v is not None for v in xlim):
            implot.setup_axis_limits(implot.AXIS_X1, float(xlim[0]), float(xlim[1]))
        if ylim and all(v is not None for v in ylim):
            implot.setup_axis_limits(implot.AXIS_Y1, float(ylim[0]), float(ylim[1]))
        for index, line in enumerate(spec.get("lines") or []):
            colour = _rgb255(line.get("color")) or DEFAULT_LINE
            label = f"##{name}{index}"
            xs, ys = line.get("x") or [], line.get("y") or []
            if not xs:
                continue
            if line.get("marker") and line.get("linestyle") in ("none", "", None):
                implot.set_next_marker_style(implot.MARKER_CIRCLE, 2.5, colour)
                implot.plot_scatter(label, xs, ys)
                continue
            dash = (6.0, 4.0) if line.get("linestyle") == "--" else None
            implot.set_next_line_style(colour, float(line.get("width", 1.2)), dash=dash)
            implot.plot_line(label, xs, ys)
        implot.end_plot()
        self.remember(f"plot.{name}", (origin[0], origin[1], size[0], size[1]))

    def draw_time_series(self, w: float, h: float) -> None:
        """The *Time Series* panel: signal over donor/acceptor."""
        plot_h = (h - 8.0) / 2.0
        for name, title, xlabel, ylabel in SERIES_AXES:
            self._plot(name, title, xlabel, ylabel, (w, plot_h))

    def draw_ensemble(self, w: float, h: float) -> None:
        """The *Ensemble* panel: histograms, centers, noise and dwell time."""
        plot_w = (w - 3 * 8.0) / 4.0
        for index, (name, title, xlabel, ylabel) in enumerate(ENSEMBLE_AXES):
            if index:
                im.same_line()
            self._plot(name, title, xlabel, ylabel, (plot_w, h), hide_y_ticks=True)

    def draw_select_series(self, w: float, h: float) -> None:
        """*Select Series* (declared in ``main.view.json``)."""
        self.draw_panel("Select Series")

    def draw_crop(self, w: float, h: float) -> None:
        """*Crop* (declared in ``main.view.json``)."""
        self.draw_panel("Crop")

    def draw_select_states(self, w: float, h: float) -> None:
        """*Select States* (declared in ``main.view.json``)."""
        self.draw_panel("Select States")

    def draw_states(self, w: float, h: float) -> None:
        """*States* (declared in ``main.view.json``)."""
        self.draw_panel("States")

    def draw_analysis(self, w: float, h: float) -> None:
        """*Analysis* (declared in ``main.view.json``)."""
        self.draw_panel("Analysis")

    def draw_table_panel(self, title: str) -> None:
        """A declared table panel (*Series List* or *States Table*).

        ChiSurf additions -- ebFRET's window has no tables -- opened from the
        View menu over the right of the panel they belong to.
        """
        im.text(title)
        self.draw_panel(title)

    # -- actions (the menus and buttons) ----------------------------------- #
    def run(self) -> None:
        """``analysisRunStopButtonCallBack``: Run."""
        self.act(self.client.run)

    def stop(self) -> None:
        """``analysisRunStopButtonCallBack``: Stop."""
        self.act(self.client.stop)

    def reset(self) -> None:
        """``analysisResetButtonCallBack``."""
        self.act(self.client.reset)

    def load_data(self) -> None:
        """*File > Load* (``load_data.m``): the time series come from the Datasets workspace."""
        if getattr(self, "input", None) is None:
            from chisurf.plugins.curve_input import CurveInput

            self.input = CurveInput("burst_ebfret", self, name="traces", title="", height=120.0)
        self.show(dlg.WorkspaceTraces(self.input))

    def load_files(self, files: list[str]) -> None:
        """Load the time-series *files* by their type (a ``.mat`` is asked: session or SMD)."""
        types = {".tsv": SF_TRACER, ".json": SMD_JSON, ".dat": RAW}
        files = [str(f) for f in files if str(f)]
        if not files:
            return
        first = files[0].lower()
        if first.endswith(".json.gz"):
            ftype = SMD_JSON_GZ
        elif first.endswith(".mat"):
            self.show(
                dlg.Question(
                    "Load .mat",
                    "Is this an ebFRET saved session or an SMD time-series file?",
                    ["ebFRET session", "SMD time series", "Cancel"],
                    lambda answer: (
                        None
                        if answer == "Cancel"
                        else self._loaded(files, SESSION if answer == "ebFRET session" else SMD_MAT)
                    ),
                )
            )
            return
        else:
            ftype = types.get("." + first.rsplit(".", 1)[-1], RAW)
        self._loaded(files, ftype)

    def _loaded(self, files: list[str], ftype: int) -> None:
        import os

        self.directory = os.path.dirname(files[0]) or self.directory
        if ftype == SESSION:
            if len(files) > 1:
                self.show(
                    dlg.MessageBox(
                        "Warning",
                        "You cannot load more than one ebfret session at a time. "
                        "The first selected file will be loaded.",
                    )
                )
            self.act(lambda: self.client.load(files[:1], ftype))
            return
        if self.has_data:
            self.show(
                dlg.Question(
                    "Append Data?",
                    "Would you like to keep already loaded time series, or replace them?\n\n"
                    " Warinng: Previous analysis will be lost.",
                    ["Keep", "Replace", "Cancel"],
                    lambda answer: (
                        None
                        if answer == "Cancel"
                        else self._load_files(files, ftype, answer == "Keep")
                    ),
                )
            )
        else:
            self._load_files(files, ftype, False)

    def _load_files(self, files: list[str], ftype: int, append: bool) -> None:
        if ftype not in (SMD_MAT, SMD_JSON, SMD_JSON_GZ):
            self._finish_load(files, ftype, append, None)
            return
        columns = self.act(lambda: self.client.smd_columns(files)) or []
        channels: list = []

        def ask(index: int) -> None:
            if index >= len(files):
                self._finish_load(files, ftype, append, channels)
                return

            def got(value: dict | None) -> None:
                channels.append(value)
                ask(index + 1)

            self.show(
                dlg.assign_smd_channels_dialog(
                    columns[index] if index < len(columns) else [], got, lambda: got(None)
                )
            )

        ask(0)

    def _finish_load(
        self, files: list[str], ftype: int, append: bool, channels: list | None
    ) -> None:
        result = self.act(lambda: self.client.load(files, ftype, append, channels))
        if result and result.get("message"):
            self.used.append("loaded")

    def load_demo(self) -> None:
        """Write the simulated demo dataset and load it (the tour's first step)."""
        from .. import demo

        path = demo.make_demo()
        try:  # the demo enters the workspace as a trace row, as a dropped file would
            from chisurf.core.plugin.workspace_input import register_result

            register_result(str(path), kind="trace", name=path.name)
        except Exception:  # noqa: BLE001 - the demo still loads without its row
            pass
        self._loaded([str(path)], RAW)
        self.track("load_example")

    def save_data(self) -> None:
        """*File > Save* (``save_data.m``)."""
        self.show(
            dlg.FileChooser(
                "Save",
                "save",
                [("ebFRET saved session (.mat)", ["*.mat"])],
                lambda paths, _i: self.act(lambda: self.client.save(paths[0])),
                directory=self.directory,
            )
        )

    def export_summary(self) -> None:
        """*File > Export > Analysis Summary* (``export_summary.m``)."""
        self.show(
            dlg.FileChooser(
                "Export Analysis Summary",
                "save",
                [("ebFRET analysis summary (.csv)", ["*.csv"])],
                lambda paths, _i: self.act(lambda: self.client.export_summary(paths[0])),
                directory=self.directory,
            )
        )

    def export_traces(self) -> None:
        """*File > Export > Traces* (``export_traces.m``)."""

        def chosen(paths: list[str], index: int) -> None:
            fmt = "dat" if index == 1 else "mat"
            self.show(
                dlg.select_channels_dialog(
                    lambda channels: (
                        self._select_analysis(
                            lambda k, g: self.act(
                                lambda: self.client.export_traces(paths[0], channels, k, g, fmt)
                            )
                        )
                        if any(channels.values())
                        else None
                    )
                )
            )

        self.show(
            dlg.FileChooser(
                "Export Traces",
                "save",
                [
                    ("ebFRET time series (.dat)", ["*.dat"]),
                    ("ebFRET time series (.mat)", ["*.mat"]),
                ],
                chosen,
                directory=self.directory,
            )
        )

    def export_smd(self) -> None:
        """*File > Export > Single-molecule Dataset (SMD)* (``export_smd.m``)."""

        def chosen(paths: list[str], index: int) -> None:
            fmt = {1: "mat", 2: "json", 3: "gz"}[index]
            self._select_analysis(
                lambda k, g: self.act(lambda: self.client.export_smd(paths[0], k, g, fmt))
            )

        self.show(
            dlg.FileChooser(
                "Export SMD",
                "save",
                [
                    ("ebFRET SMD export (.mat)", ["*.mat"]),
                    ("ebFRET SMD export (.json)", ["*.json"]),
                    ("ebFRET SMD export (.json.gz)", ["*.json.gz"]),
                ],
                chosen,
                directory=self.directory,
            )
        )

    def _select_analysis(self, on_ok: Callable[[int, str], None]) -> None:
        c = self.controls
        states = list(range(int(c.get("min_states", 2)), int(c.get("max_states", 6)) + 1))
        self.show(dlg.select_analysis_dialog(states, self.status.get("groups") or [], on_ok))

    def remove_bleaching(self) -> None:
        """*Analysis > Remove Photo-bleaching* (``remove_bleaching.m``)."""
        if not self.has_data:
            return

        def ok(method: int, params: dict) -> None:
            message = self.act(lambda: self.client.remove_bleaching(method, params))
            if message:
                self.show(dlg.MessageBox("Remove Photo-bleaching", message))
            self.update_priors()

        self.show(dlg.remove_bleaching_dialog(ok))

    def clip_outliers(self) -> None:
        """*Analysis > Clip Outliers* (``clip_outliers.m``)."""

        def ok(x_lim: tuple, max_outliers: int) -> None:
            message = self.act(lambda: self.client.clip_outliers(x_lim, max_outliers))
            if message:
                self.show(dlg.MessageBox("Clip Outliers", message))
            self.update_priors()

        self.show(dlg.clip_outliers_dialog(ok))

    def update_priors(self) -> None:
        """``update_priors.m``'s question."""

        def answer(choice: str) -> None:
            if choice == "By hand":
                self.init_priors()
            else:
                self.act(lambda: self.client.update_priors(choice))

        self.show(
            dlg.Question(
                "Update Priors",
                "Update prior distributions ?",
                ["Auto", "By hand", "Keep Current"],
                answer,
            )
        )

    def init_priors(self) -> None:
        """*Analysis > Set Priors* (``init_priors.m``)."""
        self.show(
            dlg.set_priors_dialog(
                lambda theta, counts, status: self.act(
                    lambda: self.client.init_priors(theta, counts, status)
                )
            )
        )

    def toggle(self, name: str) -> None:
        """A View menu checkmark."""
        self.act(lambda: self.client.set(name, not bool(self.controls.get(name, True))))


class App:
    """Host adapter: the layout, the menu bar, dialogs and input routing.

    Parameters
    ----------
    gui : EbfretGui
        The window state.
    on_exit : callable, optional
        *File > Exit*.
    """

    #: The fits are watched as they converge, and Stop stands beside Run: no overlay over them.
    busy_overlay = False

    def __init__(self, gui: EbfretGui, on_exit: Callable[[], None] | None = None) -> None:
        self.gui = gui
        self.window_size = window_size(gui.spec, (1100, 720))
        self.on_exit = on_exit
        #: Set by *File > Exit*; the host then closes the window or dock (and calls :meth:`close`).
        self.close_requested = False
        self.tour = EmTkGuidedTour(
            steps=SPECS / "guide.json",
            owner=gui,
            wait_for_controls=True,
            get_target_rect=lambda key: gui.item_rects.get(TOUR_TARGETS.get(key or "", key or "")),
        )
        self.help = EmTkHelpWindow(
            title=tr("ebFRET — Help"),
            resource=SPECS / "help.md",
            owner=gui,
            on_start_guide=self.start_guide,
        )
        gui.on_used = self._used
        self.io = emtk.IO()
        self.storage: dict[Any, Any] = {}
        #: The dialog is its own frame, drawn after the panels have flushed, so
        #: the dimming lies over them rather than under them -- and its own IO,
        #: so while it is open the panels receive no pointer at all.
        self.dialog_io = emtk.IO()
        self.dialog_storage: dict[Any, Any] = {}
        #: The table overlays are drawn after the panels, in their own frame; they
        #: share the panels' input, delivered to them when the pointer is over one.
        self.table_io = emtk.IO()
        self.table_storage: dict[Any, Any] = {}
        self.table_boxes: list[tuple] = []
        self._pressed_io: Any = None
        self._focus_io: Any = None
        self.items = {
            "load": MenuItem("Load"),
            "save": MenuItem("Save"),
            "export_summary": MenuItem("Analysis Summary"),
            "export_traces": MenuItem("Traces"),
            "export_smd": MenuItem("Single-molecule Dataset (SMD)"),
            "exit": MenuItem("Exit"),
            "remove_bleaching": MenuItem("Remove Photo-bleaching"),
            "clip_outliers": MenuItem("Clip Outliers"),
            "init_priors": MenuItem("Set Priors"),
            "show_viterbi": MenuItem("Viterbi Paths", checked=True),
            "show_prior": MenuItem("Prior", checked=True),
            "show_posterior": MenuItem("Posterior", checked=True),
            "scale_plots": MenuItem("Normalize by Occupancy", checked=True),
            "table_series": MenuItem("Series List", checkable=True),
            "table_states": MenuItem("States Table", checkable=True),
        }
        it = self.items
        self.export_menu = Menu(
            "Export", [it["export_summary"], it["export_traces"], it["export_smd"]]
        )
        self.menus = {
            "File": Menu("File", [it["load"], it["save"], self.export_menu, it["exit"]]),
            "Analysis": Menu(
                "Analysis", [it["remove_bleaching"], it["clip_outliers"], it["init_priors"]]
            ),
            "View": Menu(
                "View",
                [
                    it["show_viterbi"],
                    it["show_prior"],
                    it["show_posterior"],
                    it["scale_plots"],
                    None,
                    it["table_series"],
                    it["table_states"],
                ],
            ),
        }
        self.menubar = MenuBar(list(self.menus.values()))
        self.box = (0.0, 0.0, 0.0, 0.0)
        self.panels: dict[str, tuple] = {}
        #: Heights of the window's rows, measured from the theme as it draws (:meth:`_measure`).
        self.row_h = self.menu_h = self.actions_h = self.controls_h = 0.0

    def _used(self, control: str) -> None:
        """A control was used: the tour hears it under the control's name and the tour's own."""
        self.tour.notify_used(control)
        for target, name in TOUR_TARGETS.items():
            if name.split(".")[0] == control:
                self.tour.notify_used(target)

    @property
    def item_rects(self) -> dict[str, tuple]:
        """Return the real control rectangles shared with the guide."""
        return self.gui.item_rects

    @property
    def running(self) -> bool:
        """Whether the analysis is running."""
        return self.gui.running

    def animating(self) -> bool:
        """Ask the window for frames while the analysis runs: each shows the state it has reached."""
        return self.running

    def load_example(self) -> None:
        """Load the known donor/acceptor input without starting an analysis."""
        self.gui.load_demo()

    def start_guide(self) -> None:
        """Start the native guide without acting on any highlighted control."""
        self.tour.start()

    def show_help(self) -> None:
        """Open the shared method and workflow reference."""
        self.help.show()

    def close(self) -> None:
        """Release the backend session once: the host closed the tool (window or dock ``×``).

        Without it a closed ebFRET kept its analysis session (and a running fit) alive, since
        hosts close a tool through ``close()`` and only *File > Exit* reached ``on_exit``.
        """
        on_exit, self.on_exit = self.on_exit, None
        if on_exit is not None:
            on_exit()

    # -- commands ---------------------------------------------------------- #
    def command(self, name: str) -> None:
        """Run a menu entry by its key."""
        g = self.gui
        self.gui.track(f"menu.{name}")
        if name == "exit":
            self.close()
            # Every host closes a tool that asks to (ControlHost, the shell's dock).
            self.close_requested = True
        elif name in ("show_viterbi", "show_prior", "show_posterior", "scale_plots"):
            g.toggle(name)
        elif name in ("table_series", "table_states"):
            title = "Series List" if name == "table_series" else "States Table"
            g.shown_tables ^= {title}
        else:
            # the menu keys are the MATLAB handle names; two callbacks are named
            # after their files instead (load_data.m, save_data.m)
            getattr(g, {"load": "load_data", "save": "save_data"}.get(name, name))()

    def modal(self) -> bool:
        """Whether a dialog is open."""
        return bool(self.gui.dialogs)

    def _sync_menus(self) -> None:
        c, data = self.gui.controls, self.gui.has_data
        for name in ("show_viterbi", "show_prior", "show_posterior", "scale_plots"):
            self.items[name].checked = bool(c.get(name, True))
            self.items[name].enabled = data
        self.items["table_series"].checked = "Series List" in self.gui.shown_tables
        self.items["table_states"].checked = "States Table" in self.gui.shown_tables

    # -- layout ------------------------------------------------------------ #
    def layout(self, x: float, y: float, w: float, h: float) -> dict[str, tuple]:
        """Screen boxes of the seven panels, from ``MainWindow.m``'s geometry.

        Returns
        -------
        dict
            Panel title -> ``(x, y, w, h)`` with ``y`` downwards.
        """
        above = self.menu_h + self.actions_h
        top = y + above
        body_h = max(h - above, 200.0)
        hp, vp, bh = PAD / w, PAD / body_h, self.controls_h / body_h
        boxes = {}
        for title, geometry in GEOMETRY.items():
            nx, ny, nw, nh = geometry(hp, vp, bh)
            boxes[title] = (x + nx * w, top + (1.0 - ny - nh) * body_h, nw * w, nh * body_h)
        return boxes

    def _measure(self, painter: Any) -> None:
        """The heights of the bars and of a panel with one row of controls, from the theme's row."""
        self.row_h = painter.line_height() + 2.0 * style.METRICS["frame_padding"][1]
        self.menu_h = self.row_h + 1.0
        self.actions_h = self.row_h + 2.0 * PAD
        self.controls_h = CAPTION_H + self.row_h + 3.0 * PAD

    def draw(self, painter: Any, x: float, y: float, w: float, h: float) -> None:
        """Draw the window: panels, dialogs, popups and the menu bar."""
        g = self.gui
        g.refresh()
        self.box = (x, y, w, h)
        self._sync_menus()
        self.menubar.set_viewport(x + w, y + h)
        painter.fill_rect(x, y, w, h, style.WINDOW_BG)
        self._measure(painter)
        self.panels = self.layout(x, y, w, h)
        for title, (px, py, pw, ph) in self.panels.items():
            _panel_frame(painter, px, py, pw, ph, title)

        modal = self.modal()
        with emtk.frame(painter, (x, y, w, h), io=self.io, storage=self.storage):
            # Windows without a box of their own: the panel's frame is the one drawn around them.
            bare = im.WindowFlags.NO_TITLE_BAR | im.WindowFlags.NO_BACKGROUND
            im.push_style_var("window_padding", (0.0, 0.0))
            actions = (x + 6, y + self.menu_h + PAD, w - 12, self.row_h + PAD)
            im.begin("##example-actions", actions, bare)
            tool_header(
                self,
                example=self.load_example,
                example_tip=tr(
                    "Load 40 simulated donor/acceptor traces with four known FRET states. "
                    "The analysis starts when you press Run."
                ),
                enabled=not g.status.get("running", False),
                separator=False,
            )
            im.end()
            bodies = {
                "Time Series": g.draw_time_series,
                "Select Series": g.draw_select_series,
                "Crop": g.draw_crop,
                "Ensemble": g.draw_ensemble,
                "Select States": g.draw_select_states,
                "States": g.draw_states,
                "Analysis": g.draw_analysis,
            }
            for title, body in bodies.items():
                px, py, pw, ph = self.panels[title]
                inner = (px + 6.0, py + CAPTION_H, pw - 12.0, ph - CAPTION_H - PAD)
                if title not in ("Time Series", "Ensemble"):
                    # One row of controls, halfway between the caption and the frame.
                    gap = max(inner[3] - self.row_h, 0.0) / 2.0
                    inner = (inner[0], inner[1] + gap, inner[2], self.row_h + gap)
                im.begin(f"##panel-{title}", inner, bare)
                im.begin_disabled(modal or self.help.open)
                body(inner[2] - 8.0, inner[3] - 8.0)
                im.end_disabled()
                im.end()
            im.pop_style_var()
            # Inside the panels' frame, so a choice's list -- drawn over
            # that frame at its end (emtk.overlays) -- lies over the tables too.
            self._draw_tables(painter, x, y, w, h, modal or self.help.open)
            g.item_rects.update(g.form_state.rects)
            self.help.draw((x, y, w, h))
            if self.tour.active:
                self.tour.draw(w, h)
        if modal:
            self._draw_dialog(painter, x, y, w, h)
        g.dialogs = [d for d in g.dialogs if not d.done]
        if g.error:
            painter.text(
                x + w - 520.0, y + 3.0, 510.0, self.menu_h - 6.0, 2, g.error[:90], style.TEXT_DANGER
            )
        self.menubar.draw(painter, x, y, w, self.menu_h)
        self._remember_menu_rects()

    def _draw_tables(
        self, painter: Any, x: float, y: float, w: float, h: float, modal: bool
    ) -> None:
        """The table overlays, each a frame of its own over its panel."""
        g = self.gui
        self.table_boxes = []
        for title, host in (("Series List", "Time Series"), ("States Table", "Ensemble")):
            if title not in g.shown_tables:
                continue
            tx, ty, tw, th = self.panels[host]
            box = (tx + tw * 0.5, ty + 14.0, tw * 0.5 - 8.0, th - 22.0)
            painter.fill_rect(box[0] - 1, box[1] - 1, box[2] + 2, box[3] + 2, style.BORDER)
            painter.fill_rect(box[0], box[1], box[2], box[3], style.WINDOW_BG)
            self.table_boxes.append(box)
            with emtk.frame(painter, (x, y, w, h), io=self.table_io, storage=self.table_storage):
                im.begin(
                    f"##table-{title}",
                    (box[0] + 6.0, box[1] + 4.0, box[2] - 12.0, box[3] - 8.0),
                    im.WindowFlags.NO_TITLE_BAR,
                )
                im.begin_disabled(modal)
                g.draw_table_panel(title)
                im.end_disabled()
                im.end()

    def _draw_dialog(self, painter: Any, x: float, y: float, w: float, h: float) -> None:
        dialog = self.gui.dialogs[-1]
        painter.fill_rect(x, y, w, h, style.MODAL_DIM_BG)
        dw, dh = min(dialog.size[0], w - 20.0), min(dialog.size[1] + 24.0, h - 40.0)
        dx, dy = x + (w - dw) / 2.0, y + max(self.menu_h + 10.0, (h - dh) / 2.0)
        painter.fill_rect(dx - 1, dy - 1, dw + 2, dh + 2, style.BORDER)
        painter.fill_rect(dx, dy, dw, dh, style.POPUP_BG)
        painter.text(dx + 8.0, dy + 3.0, dw - 16.0, 18.0, 0, dialog.title, style.HEADING_1)
        with emtk.frame(painter, (x, y, w, h), io=self.dialog_io, storage=self.dialog_storage):
            im.begin(
                f"##dialog-{id(dialog)}",
                (dx + 6.0, dy + 24.0, dw - 12.0, dh - 28.0),
                im.WindowFlags.NO_TITLE_BAR,
            )
            dialog.draw(self.gui)
            im.end()
        self.gui.item_rects["dialog"] = (dx, dy, dw, dh)

    def _remember_menu_rects(self) -> None:
        for menu, rect in getattr(self.menubar, "_titles", []):
            self.gui.item_rects[f"menu.{menu.label}"] = tuple(rect)

    # -- input ------------------------------------------------------------- #
    def active_io(self, px: float | None = None, py: float | None = None) -> Any:
        """The IO that receives input at a point: a dialog's while one is open,
        a table overlay's over one, the panels' otherwise."""
        if self.modal():
            return self.dialog_io
        if holding(self.storage):
            return self.io  # a choice's list is up: the press is its
        if px is not None and any(
            bx <= px < bx + bw and by <= py < by + bh for bx, by, bw, bh in self.table_boxes
        ):
            return self.table_io
        return self.io

    def hover(self, px: float, py: float, *_box: Any) -> None:
        """Pointer moved with no button down."""
        target = self.active_io(px, py)
        for io in (self.io, self.dialog_io, self.table_io):
            io.mouse_pos = (px, py) if io is target else (-1.0, -1.0)

    def drag(self, px: float, py: float, *_box: Any) -> None:
        """Pointer moved with the button down."""
        (self._pressed_io or self.active_io(px, py)).mouse_pos = (px, py)

    def press(self, px: float, py: float, *extra: Any, **_kw: Any) -> None:
        """A button went down: the menu bar, then the frame (a choice's list
        that is up takes it first: emtk.overlays)."""
        x, y, w, h = self.box
        clicks = extra[5] if len(extra) > 5 else 1
        if not (self.help.open or holding(self.storage) or holding(self.dialog_storage)):
            result = self.menubar.press(px, py, x, y, w, self.menu_h)
            if result.item is not None:
                for name, item in self.items.items():
                    if item is result.item:
                        self.command(name)
                return
            if result.consumed or py < y + self.menu_h:
                if py < y + self.menu_h:
                    for menu, rect in getattr(self.menubar, "_titles", []):
                        if rect[0] <= px < rect[0] + rect[2]:
                            self.gui.track(f"menu.{menu.label}")
                return
        io = self._pressed_io = self._focus_io = self.active_io(px, py)
        io.mouse_pos = io.mouse_clicked_pos[0] = (px, py)
        io.mouse_clicked[0] = io.mouse_down[0] = True
        io.mouse_double_clicked[0] = clicks >= 2

    def release(self, *_args: Any, **_kw: Any) -> None:
        """The button came up."""
        self._pressed_io = None
        for io in (self.io, self.dialog_io, self.table_io):
            if io.mouse_down[0]:
                io.mouse_down[0] = False
                io.mouse_released[0] = True

    def scroll(self, rows: int) -> None:
        """Wheel: only a choice's list scrolls."""
        io = self.active_io()
        io.mouse_wheel += -float(rows) / 3.0

    def key(self, key: int, text: str = "", modifiers: int = 0) -> bool:
        """A key press: Escape closes the top popup/menu/dialog, the rest types."""
        listing = holding(self.storage) and not self.modal()
        if key == keys.KEY_ESCAPE and self.tour.active:
            self.tour.stop()
            return True
        if key == keys.KEY_ESCAPE and self.help.open:
            self.help.open = False
            return True
        if key == keys.KEY_ESCAPE and not listing:
            if any(m.open for m in self.menubar.menus):
                self.menubar.close()
            elif self.gui.dialogs:
                self.gui.dialogs.pop()
            return True
        io = (
            self.dialog_io
            if self.modal()
            else (self.io if listing else (self._focus_io or self.io))
        )
        io.key = int(key)
        io.text = "".join(c for c in (text or "") if c >= " " and c != "\x7f")
        return True


def _panel_frame(painter: Any, x: float, y: float, w: float, h: float, title: str) -> None:
    """A ``uipanel`` with a title: an etched rectangle broken by its caption."""
    rounding = im.Style().window_rounding
    boxes.outline(painter, x, y + 6.0, w, h - 6.0, style.BORDER, rounding)
    tw = painter.text_width(title) + 8.0
    painter.fill_rect(x + 8.0, y, tw, 12.0, style.WINDOW_BG)
    painter.text(x + 12.0, y - 1.0, tw, 14.0, 0, title, style.HEADING_4)


def make_app(**kwargs) -> App:
    from chisurf.emtk.i18n import install

    from ..api.client import EbfretClient

    install()
    client = EbfretClient()
    gui = EbfretGui(client)
    return App(gui, on_exit=client.close)


def receive_traces(app, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``traces``): the time-series files to load (``app``
    is the window or its :class:`EbfretGui`)."""
    from chisurf.core.plugin.workspace_input import read_address

    gui = getattr(app, "gui", app)
    value = payload.get("files") or []
    addresses = [value] if isinstance(value, str) else [str(v) for v in value if str(v)]
    gui.load_files([read_address(a) for a in addresses])
