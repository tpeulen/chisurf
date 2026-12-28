"""Bind ndX's shared EMTK explorer to ChiSurf's plugin and FRET bridges."""

from __future__ import annotations

import sys
from pathlib import Path


def _dataset_label(address: str) -> str:
    """A readable measurement and run name for a workspace dataset address."""
    if not address:
        return ""
    parts = Path(address).parts
    containers = [
        i
        for i, part in enumerate(parts)
        if part.lower().endswith(".pto") and not part.lower().endswith(".cs.pto")
    ]
    if containers:
        index = containers[-1]
        sample = Path(parts[index]).stem
        member = "/".join(parts[index + 1 :])
        return f"{sample}: {member}" if member else sample
    return Path(address).name or address


class _DatasetTooltip:
    """Read the address at draw time, including after an asynchronous load."""

    def __init__(self, app):
        self.app = app

    def __str__(self):
        return str(self.app.model.path or self.app.model.working_path or "No dataset loaded")


class ChiSurfNdxSource:
    """The numeric data and calibration surface consumed by native ChiSurf tools."""

    def __init__(self, app):
        self.app = app

    @property
    def data_source(self):
        """The active data source, or ``None`` before a dataset is opened."""
        return self.app.model.source

    @property
    def constants(self):
        """ndX equation constants (the same mapping its explorer model reads)."""
        return self.app.model.manager.constants

    @constants.setter
    def constants(self, values):
        self.app.model.manager.constants = dict(values or {})

    @property
    def equations(self):
        """The active derived-column equations."""
        return self.app.model.manager.equations

    def get_burst_columns(self):
        """Return the active table's numeric columns for Accurate-FRET."""
        from chisurf.plugins.ndxplorer.calibration_bridge import ndx_columns

        return ndx_columns(self.data_source)

    def apply_fret_calibration(self, calibration):
        """Apply a ChiSurf calibration to ndX constants and derived columns."""
        from chisurf.plugins.ndxplorer.calibration_bridge import push_calibration_to_ndx

        return push_calibration_to_ndx(self, calibration)

    def update_plots(self):
        """Recompute ndX histograms and wake the current EMTK host."""
        self.app.model.invalidate()
        self.app.request_frame()


def _add_mmfdb_integration(app):
    """Replace ndX's standalone placeholder with ChiSurf's native dataset picker."""
    from ndxplorer.app.features import Feature
    from ndxplorer.app.menus import build_menu_bar

    from chisurf.emtk.dataset_picker import DatasetPicker, session_client
    from chisurf.plugins.ndxplorer.mmfdb_launcher import BURST_FORMATS, BURST_KINDS

    class MmfdbFeature(Feature):
        name = "chisurf_mmfdb"

        def __init__(self, owner):
            super().__init__(owner)
            self.picker = None

        def actions(self):
            return {"open_from_mmfdb": self.open_from_mmfdb}

        def available(self, action):
            return True if action == "open_from_mmfdb" else None

        def menu_entries(self):
            return [
                (
                    ("File", "Import"),
                    {
                        "label": "From MMFDB…",
                        "action": "open_from_mmfdb",
                        "description": "Browse authenticated MMFDB burst selections and open one in ndX.",
                    },
                )
            ]

        def open_from_mmfdb(self):
            self.picker = DatasetPicker(
                client=session_client(),
                kinds=BURST_KINDS,
                formats=BURST_FORMATS,
                scope="all",
                on_paths=self.open_paths,
                on_selected=self.open_selection,
            )
            self.picker.open()

        def open_paths(self, paths):
            if not paths or not self.app.open_path(str(paths[0])):
                raise ValueError(
                    self.app.model.error or "The selected burst table could not be opened"
                )
            self.app.show_status(f"Opened burst selection: {Path(paths[0]).name}")

        def open_selection(self, selection):
            from chisurf.plugins.ndxplorer.selection_provenance import record_artifact_selection

            client, artifact_id = self.picker.client, selection.artifact_id
            self.app.burst_ids_recorder = lambda record: record_artifact_selection(
                client, artifact_id, record
            )

        def on_data_changed(self):
            # A replacement/merge must not inherit another artifact's provenance.
            self.app.burst_ids_recorder = None

        def draw_windows(self):
            if self.picker is None or not self.picker.is_open:
                return False
            self.picker.render(self.app.box)
            return self.picker.is_open

        def close(self):
            if self.picker is not None:
                self.picker.close()

    feature = MmfdbFeature(app)
    fret = next((item for item in app.features if item.name == "accurate_fret"), None)
    if fret is not None:
        old_available = fret.available
        fret.available = lambda action: (
            None if action == "open_from_mmfdb" else old_available(action)
        )
        fret.menu_entries = lambda: [
            (path, entry)
            for path, entry in fret.__class__.menu_entries(fret)
            if entry is None or entry.get("action") != "open_from_mmfdb"
        ]
    app.features.append(feature)
    app.panel.actions["open_from_mmfdb"] = feature.open_from_mmfdb
    app.menubar = build_menu_bar(
        app.panel.available, app._checked, extra=app._feature_menu_entries()
    )
    return feature


def _add_guide(app):
    """Give the shared ndX window ChiSurf's Guide and quick reference (Help menu).

    ndX itself is toolkit-light and ships neither, so the host adds both as a feature: the tour is
    ``guide.json`` beside this module, its targets are the controls ndX's own forms drew last frame, and
    it opens the demo table when nothing is loaded, and is drawn in the same frame as the window so the card lies over the plots.
    """
    from emtk.i18n import tr
    from ndxplorer.app.features import Feature
    from ndxplorer.app.menus import build_menu_bar

    from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
    from chisurf.plugins.emtk_layout import action_caption, action_tooltip

    here = Path(__file__).parent
    guide_feature_rects: dict[str, tuple] = {}

    def target_rect(key):
        """Where the control or plot part named *key* was drawn last frame."""
        if key == "menu_bar":
            return app._menu_box
        if key in guide_feature_rects:
            return guide_feature_rects[key]
        if key in app.plot_boxes:
            return app.plot_boxes[key]
        for form in app.forms.values():
            rect = form.rects.get(key)
            if rect is not None:
                return rect
        return None

    def data_is_loaded_for_the_example_step(index, step):
        """The example step is done at once when a table is open already: its steps need data to point at."""
        if step.get("target", {}).get("name") == "load_example" and app.model.source is not None:
            tour.notify_used("load_example")

    tour = EmTkGuidedTour(
        here / "guide.json",
        get_target_rect=target_rect,
        on_step_change=data_is_loaded_for_the_example_step,
        owner=app,
        wait_for_controls=True,
    )
    help_window = EmTkHelpWindow(
        title="ndXplorer - Quick reference",
        resource=here / "help.md",
        owner=app,
        on_start_guide=tour.start,
    )
    for form in app.forms.values():
        form.on_used = tour.notify_used
    app.tour, app.help_window = tour, help_window

    class GuideFeature(Feature):
        name = "chisurf_guide"
        item_rects = guide_feature_rects

        def load_example(self):
            """Open the simulated burst table of :mod:`..demo`, written into the settings cache."""
            from chisurf.plugins.ndxplorer.demo import make_demo

            try:
                path = make_demo()
            except OSError as exc:
                self.app.status = f"Could not write the example: {exc}"
                return False
            if not self.app.open_path(str(path)):
                return False
            tour.notify_used("load_example")
            return True

        def _draw_example_button(self):
            """While nothing is loaded, offer the simulated table over the empty map."""
            from emtk import im

            x, y, w, h = self.app.plot_boxes.get("map", (0.0, 0.0, 0.0, 0.0))
            guide_feature_rects.pop("load_example", None)
            if getattr(self.app, "workflow_step", False):
                return  # the workflow has the example, and hands its bursts over
            # The tour's example step keeps the button within reach once a table is open (the step is
            # done on arrival, and the example stays one press away), so a walk that started on a
            # table of the user's own never points at a control that is not there.
            on_example_step = bool(
                tour.active
                and tour.steps[tour.step_idx].get("target", {}).get("name") == "load_example"
            )
            if (self.app.model.source is not None and not on_example_step) or w < 120 or h < 120:
                return
            f = im.WindowFlags
            flags = f.NO_TITLE_BAR | f.NO_RESIZE | f.NO_MOVE | f.ALWAYS_AUTO_RESIZE
            im.set_next_window_pos((x + w * 0.5 - 62.0, y + h * 0.89))
            if im.begin("ndx_example", flags=flags):
                if im.button(f"{action_caption('example')}###load_example"):
                    self.load_example()
                im.set_item_tooltip(
                    action_tooltip(
                        "example",
                        tr(
                            "Open a simulated burst table (five populations with known FRET efficiency and stoichiometry) so ndX can be tried without data of your own."
                        ),
                    )
                )
                self.item_rects["load_example"] = im.get_item_rect()
            im.end()

        def actions(self):
            return {"chisurf_guide": tour.start, "chisurf_quick_reference": help_window.show}

        def available(self, action):
            return True if action in ("chisurf_guide", "chisurf_quick_reference") else None

        def menu_entries(self):
            from chisurf.plugins.emtk_layout import ACTIONS

            return [
                (
                    ("Help",),
                    {
                        "label": ACTIONS["guide"].label,
                        "action": "chisurf_guide",
                        "description": "A step-by-step tour of the window; it waits for you to press the controls it points at.",
                    },
                ),
                (
                    ("Help",),
                    {
                        "label": "Quick reference",
                        "action": "chisurf_quick_reference",
                        "description": "What the window's parts are, in a few lines.",
                    },
                ),
            ]

        def draw_windows(self):
            width, height = self.app.box[2], self.app.box[3]
            self._draw_example_button()
            help_window.draw((0.0, 0.0, width, height))
            tour.draw(width, height)
            return False

        def close(self):
            tour.stop()

    feature = GuideFeature(app)
    app.features.append(feature)
    app.panel.actions.update(feature.actions())
    app.menubar = build_menu_bar(
        app.panel.available, app._checked, extra=app._feature_menu_entries()
    )
    return feature


def _selection_label(selections) -> str:
    """The gate in a few words (``S 0.3..0.75``), for the tool that shows its photons."""
    from ndxplorer.analysis.burst_bridge import describe_selections

    parts = []
    for gate in describe_selections(selections):
        if not gate.get("enabled", True):
            continue
        name = gate.get("name") or gate.get("type", "")
        lo, hi = gate.get("lower"), gate.get("upper")
        bounds = f" {lo:.4g}..{hi:.4g}" if isinstance(lo, float) and isinstance(hi, float) else ""
        parts.append(f"{'not ' if gate.get('invert') else ''}{name}{bounds}")
    return ", ".join(parts)


def open_burst_selection(app, target: str, selections, slices, artifact=None):
    """Create a new dataset in the group of the photons (with provenance tracking) for the selected bursts."""
    from chisurf.core.plugin import handoff
    from chisurf.plugins.core.formats.address import canonical_address, container_of, join_address

    destinations = {
        "tcspc": ("microtime_histogram", "bursts"),
        "fcs": ("burst_fcs_correlator", "bursts"),
        "fcs_burstwise": ("burst_fcs_correlator", "bursts"),
        "fcs_standard": ("fcs_correlator", "burst_selection"),
        "pda": ("pda_histogram", "burst_ids"),
        "pch": ("pch", "bursts"),
    }
    if target not in destinations:
        return None
    plugin, kind = destinations[target]
    if not handoff.available(plugin, kind):
        return None

    containers = {str(Path(container_of(str(path))).resolve()) for path in slices}
    if not containers or not all(Path(c).suffix.lower() == ".pto" for c in containers):
        return None
    opened = str(getattr(app.model, "path", "") or "")
    source = getattr(app.model, "source", None)
    provenance = getattr(source, "provenance", None) or {}
    if opened and str(container_of(opened)) == opened and provenance.get("run"):
        opened = join_address(opened, str(provenance["run"]))
    opened_container = str(Path(container_of(opened)).resolve()) if opened else ""
    source_runs = getattr(source, "source_runs", {}) or {}
    runs = [
        canonical_address(source_runs.get(c) or (opened if opened_container == c else c))
        for c in sorted(containers)
    ]
    if target == "pch" and len(runs) != 1:
        raise ValueError("PCH currently accepts a selection from one burst run at a time")

    register = getattr(app, "register_burst_selection", None)
    if artifact and callable(register):
        for entry in artifact.get("artifacts", [artifact]):
            container = str(Path(entry["container"]).resolve())
            run = source_runs.get(container) or (
                opened if opened_container == container else container
            )
            register(entry, run, label=_selection_label(selections))

    ranges: dict[str, list] = {}
    for path, pairs in slices.items():
        ranges.setdefault(str(Path(container_of(str(path))).resolve()), []).extend(
            [list(pair) for pair in pairs]
        )
    label = _selection_label(selections) or "gated"
    container = sorted(containers)[0]
    run = runs[0] if runs else container

    # The processor (PDA, FCS correlator, microtime histogram, PCH) opens on the exported burst
    # IDs and the user sets the analysis up there: nothing is computed with default settings here.
    if target == "pda":
        # The PDA histogram tool takes the exported Burst IDs themselves.
        if not artifact:
            raise ValueError(
                "The burst IDs could not be saved in the measurement, so PDA cannot take them"
            )
        ids = [
            join_address(e["container"], e["name"]) for e in artifact.get("artifacts", [artifact])
        ]
        handoff.hand_off(plugin, kind, {"ids": ids}, new=True)
        n = sum(len(r) for r in ranges.values())
        return (
            f"Exported {n} burst IDs to Burst IDs and opened PDA histograms to set up the analysis."
        )
    payload = {"ranges": ranges, "selection": label, "selection_artifact": artifact}
    payload[
        {
            "tcspc": "bursts",
            "fcs": "files",
            "fcs_burstwise": "files",
            "fcs_standard": "runs",
            "pch": "files",
        }[target]
    ] = runs
    handoff.hand_off(plugin, kind, payload, new=True)
    n = sum(len(r) for r in ranges.values())
    return (
        f"Exported {n} burst IDs to Burst IDs and opened {target.upper()} to set up the analysis."
    )


def open_send_result(app, target: str, reply: dict):
    """ndX's ``send_result_opener``: show what *Send selection to* brought back, where it is used.

    A micro-time decay (the ``tcspc`` consumer) opens in the Microtime Histogram tool on the very
    photons that were sent (``reply["burst_slices"]``), so the histogram is drawn -- with the
    detector setup, binning, save and transfer to Datasets -- rather than summarised in a box.
    Returns the status line, or ``None`` when ChiSurf cannot open it (no tool host, bursts not in
    a ``.pto`` container): ndX then reports the reply in its message box.
    """
    from chisurf.core.plugin import handoff
    from chisurf.plugins.core.formats.address import canonical_address, container_of

    result = reply.get("result") if isinstance(reply, dict) else None
    slices = reply.get("burst_slices") if isinstance(reply, dict) else None
    if not (isinstance(result, dict) and result.get("decays") and slices):
        return None
    if not handoff.available("microtime_histogram", "bursts"):
        return None
    containers = {str(container_of(str(path))) for path in slices}
    if not all(Path(c).suffix.lower() == ".pto" for c in containers):
        return None
    opened = str(getattr(app.model, "path", "") or "")
    bursts = [
        canonical_address(opened) if opened and str(container_of(opened)) == c else c
        for c in sorted(containers)
    ]
    ranges: dict = {}
    for path, pairs in slices.items():
        ranges.setdefault(str(container_of(str(path))), []).extend(pairs)
    n = sum(len(r) for r in ranges.values())
    handoff.hand_off(
        "microtime_histogram",
        "bursts",
        {
            "bursts": bursts,
            "ranges": ranges,
            "selection": _selection_label(app.model.gates.selections()),
        },
    )
    return f"Micro-time histogram of {n} selected bursts: opened in Microtime Histogram."


def _load_ndx_app_factory():
    """Import the bundled ndX app whether its module root is installed or vendored."""
    root = Path(__file__).resolve().parents[4] / "modules" / "ndxplorer"
    if root.is_dir() and str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from ndxplorer.app.frame import NdxApp

    return NdxApp


def make_app(session_autosave: bool = True, chisurf_rpc=None):
    """Construct ChiSurf's ndX window (the manifest's ``entrypoints.emtk``) and share its source.

    The one construction every route uses: the emtk shell docks the app, the
    ``--qt`` shell hosts it in a ``ControlHost``, and :func:`open_in_ndx` /
    :func:`show_table_in_ndx` reach it through either.

    Parameters
    ----------
    session_autosave : bool
        Keep the analysis view in the opened measurement when ndX leaves it (the
        user's window does). A test or a capture passes ``False``: it must never
        write into a measurement unasked.
    chisurf_rpc : object, optional
        The ChiSurf RPC client "Send selection to" talks to; the in-process client
        when omitted.
    """
    from chisurf.emtk.session_sources import register_source, unregister_source

    NdxApp = _load_ndx_app_factory()
    from chisurf.emtk.i18n import install as install_translations

    install_translations()
    # The dock layout is bound to ChiSurf's native-state store below
    # (attach_native_state), so no ndX layout store is passed here.
    app = NdxApp(session_autosave=session_autosave)
    _open_another_ndx_for_a_second_file(app)
    from chisurf.plugins.ndxplorer.selection_provenance import (
        persist_burst_selection,
        register_burst_selection,
    )

    app.persist_burst_selection = lambda **kwargs: persist_burst_selection(app, **kwargs)
    app.register_burst_selection = register_burst_selection
    # A hosted view identifies its loaded dataset, not the import working
    # directory (which may be an anonymous temporary project directory).
    # Keep the address intact for the elided field's tooltip and provenance.
    app.panel.fields["dataset_identifier"] = (
        lambda: _dataset_label(str(app.model.path or app.model.working_path or "")),
        lambda _value: None,
    )
    for name in ("plot_header", "plot_toolbar_full"):
        field = app.specs[name]["sections"][0]["sections"][0]
        field.update(
            attr="dataset_identifier",
            label="Dataset",
            read_only=True,
            elide="end",
            description=_DatasetTooltip(app),
        )
    if chisurf_rpc is None:
        from chisurf.plugins.ndxplorer.rpc_bridge import make_inprocess_chisurf_client

        chisurf_rpc = make_inprocess_chisurf_client()
    app.chisurf_rpc = chisurf_rpc
    app.send_result_opener = lambda target, reply: open_send_result(app, target, reply)
    app.send_selection_opener = lambda target, selections, slices, artifact: open_burst_selection(
        app, target, selections, slices, artifact
    )
    root_split = app.docks.splits.get("root")
    if root_split is not None and not app.docks._saved:
        root_split.ratio = 0.44
    app.close_requested = False
    app._chisurf_request_frame_callback = None
    app._chisurf_closed = False
    source = ChiSurfNdxSource(app)
    app._chisurf_native_source = source
    register_source("ndx", source)
    mmfdb_feature = _add_mmfdb_integration(app)
    guide_feature = _add_guide(app)

    def set_frame_request_callback(callback):
        # emtk's Qt host (what the --qt shell wraps the app in) never calls the
        # app's close(); it only detaches this callback when its window closes
        # or is destroyed (also when it was embedded in another window). A
        # callback removed after one was set therefore means "the window is
        # gone": close (session kept, layout saved, Global View slot emptied).
        had_host = app._chisurf_request_frame_callback is not None
        app._chisurf_request_frame_callback = callback
        if callback is None and had_host and not app._chisurf_closed:
            app.close()

    def request_frame():
        callback = app._chisurf_request_frame_callback
        if callable(callback):
            callback()

    original_close = app.close

    def close():
        from chisurf.plugins.ndxplorer.global_view_slot import withdraw_constants

        if app._chisurf_closed:
            return
        app._chisurf_closed = True
        unregister_source("ndx", source)
        mmfdb_feature.close()
        guide_feature.close()
        app._chisurf_request_frame_callback = None
        original_close()
        # Empty the Global View slot if it still holds this app's constants.
        withdraw_constants(app)

    def exit_app():
        app.close_requested = True
        request_frame()

    app.set_frame_request_callback = set_frame_request_callback
    app.request_frame = request_frame
    app.close = close
    app.on_exit = exit_app
    from chisurf.emtk.state import attach_native_state

    attach_native_state("ndxplorer", app)
    return app


def open_ndx_apps() -> list:
    """The ChiSurf ndX apps of this process that are open, oldest first."""
    _load_ndx_app_factory()
    from ndxplorer.app.frame import live_apps

    return [app for app in live_apps() if not getattr(app, "_chisurf_closed", False)]


def _ndx_app():
    """The newest open ndX app; ChiSurf's window opens one when there is none.

    The window opens the plugin the way its menu does: the manifest's emtk
    entry point, docked in the emtk shell and hosted in a ``ControlHost`` by
    the ``--qt`` shell -- so a tool reaches the same app whichever shell runs.

    Raises
    ------
    RuntimeError
        When no ndX window is open and none can be started (no main window).
    """
    apps = open_ndx_apps()
    if not apps:
        import chisurf as cs

        window = getattr(cs, "cs", None)
        if window is None or not hasattr(window, "load_and_show_plugin"):
            raise RuntimeError("ndX is not open and there is no ChiSurf window to open it in")
        window.load_and_show_plugin("chisurf.plugins.ndxplorer")
        apps = open_ndx_apps()
        if not apps:
            raise RuntimeError("ndX did not start")
    return apps[-1]


def open_in_ndx(path, on_opened=None, new: bool = False) -> object:
    """Open *path* in ndX: the open window when there is one, else a new one.

    With *new* (and the emtk shell open) it always opens in a new ndX window, so what is
    open in ndX already stays as it is.

    A ``.cs.pto`` opens its stored sampling chain (ndX asks which, when the
    project holds several).

    Parameters
    ----------
    path : str or pathlib.Path
        What to open: anything ndX's File > Import reads.
    on_opened : callable, optional
        ``on_opened(app)`` with the ndX app once *path* is open in it -- the way to attach
        something to the app (a Save > Burst IDs recorder) that works both standalone and in
        the emtk shell, where the app is built after this returns.

    Returns
    -------
    object
        The ndX app the path went to; with the emtk shell open, the shell's record of the ndX
        dock the path is handed to (it opens once the dock's app is built).

    Raises
    ------
    RuntimeError
        When no ndX window is open and none can be started (no main window).
    """
    from chisurf.core.plugin import handoff

    if handoff.available("ndxplorer", "open_path"):
        extra = {"new": True} if new else {}
        return handoff.hand_off(
            "ndxplorer", "open_path", {"path": str(path)}, on_delivered=on_opened, **extra
        )
    app = _ndx_app()
    app.open_path(str(path))
    if on_opened is not None:
        on_opened(app)
    request = getattr(app, "request_frame", None)
    if callable(request):
        request()
    return app


def show_table_in_ndx(table, path=None) -> object:
    """Show an in-memory table in ndX (what a tool that has just computed bursts hands over).

    Parameters
    ----------
    table : DataSource or column store
        What :func:`receive_table` takes.
    path : str, optional
        Where the table came from, when there is such a place.

    Returns
    -------
    object
        The ndX app that shows it; with the emtk shell open, the shell's record of the ndX dock.

    Raises
    ------
    RuntimeError
        When no ndX window is open and none can be started (no main window).
    """
    from chisurf.core.plugin import handoff

    payload = {"table": table}
    if path:
        payload["path"] = str(path)
    if handoff.available("ndxplorer", "table"):
        return handoff.hand_off("ndxplorer", "table", payload)
    app = _ndx_app()
    receive_table(app, payload)
    return app


def _open_another_ndx_for_a_second_file(app) -> None:
    """A file opened while this window already shows data goes to a new ndX window.

    File > Open otherwise replaces the view. The shell's hand-off opens "ndX #2"
    and delivers the path there. The same file stays in this window.
    """
    raw = app.open_path
    busy = {"on": False}

    def open_path(path: str) -> bool:
        if busy["on"]:
            return raw(path)
        current = str(getattr(app.model, "path", "") or "")
        try:
            different = bool(current) and Path(current).resolve() != Path(path).resolve()
        except OSError:
            different = bool(current) and current != str(path)
        if different and getattr(app.model, "has_data", False):
            import chisurf as cs

            window = getattr(cs, "cs", None)
            if window is not None and hasattr(window, "hand_off"):
                window.hand_off("ndxplorer", "open_path", {"path": str(path)}, new=True)
                return True
        busy["on"] = True
        try:
            return raw(path)
        finally:
            busy["on"] = False

    app.open_path = open_path


def receive_path(app, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``open_path``): open ``payload["path"]``.

    Anything File > Open reads: a burst-analysis folder, a ``.pto``, a table -- or a burst run by
    its address (``m000.pto/<run>``, what *Open in…* on a run of the Datasets workspace hands over),
    which ndX reads with its burst-analysis reader.
    """
    from chisurf.core.plugin.workspace_input import read_address
    from chisurf.plugins.core.formats.address import container_of

    path = Path(read_address(str(payload["path"])))
    if not container_of(path).exists():
        raise FileNotFoundError(f"{path} does not exist")
    if not app.open_path(str(path)):
        raise ValueError(f"ndX could not read {path.name}")
    app.request_frame()


def receive_table(app, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``table``): show an in-memory table.

    ``payload["table"]`` is a :class:`ndxplorer.core.data_source.DataSource` or anything it
    wraps (a column store); ``path``, when given, names where it came from (the window title,
    where the stored calibration and session are looked up).
    """
    from ndxplorer.core.data_source import DataSource

    table = payload["table"]
    source = table if isinstance(table, DataSource) else DataSource(table)
    app.model.set_source(source)
    app.model.path = str(payload.get("path") or "")
    app.data_changed()
    request = getattr(app, "request_frame", None)
    if callable(request):
        request()
