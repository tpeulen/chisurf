"""The native ALEX Suite: Burst Analysis's pipeline with µs-ALEX in front of it.

The hub is :class:`~chisurf.plugins.burst.burst_analysis.gui.native.BurstAnalysisHubApp` and the steps
are Burst Analysis's own -- the same panels, the same hand-off (``BurstWorkflowContext``, ``_to_<role>``,
``_apply_downstream``), written to the same ``.pto`` container and companions -- picked from its
:data:`~chisurf.plugins.burst.burst_analysis.gui.native.STEPS` by role (:func:`_step`). What this module
adds is what only µs-ALEX has, and the defaults it wants:

* the alternation step in front: it converts µs-ALEX data on arrival and hands the converted container
  and the detected setup ("ALEX Suite (auto)") to every later step (:meth:`AlexHubApp.adopt_alex_conversion`);
* the files step offers a simulated µs-ALEX measurement (:mod:`..demo`) to walk the pipeline on;
* Accurate FRET and the burst cleanup are pipeline steps (Burst Analysis keeps them Advanced):
  Next on Accurate FRET calibrates (α, β, γ, δ from the bursts) once the background estimate is in;
* the E–S step opens the bursts in ndX with the constants the measurement stores, and the titration is
  seeded with the workflow's bursts and corrections.

No Burst MLE, H2MM or IRF step: under µs-ALEX the micro time is the alternation phase, not a lifetime.
So a user gets from files to an E–S histogram and a cleaned population with Next presses
only. Nothing here imports Qt.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from emtk.i18n import tr

from chisurf.emtk.tool_hub import ToolHubApp
from chisurf.plugins.burst.burst_analysis.gui import native as burst
from chisurf.plugins.burst.burst_analysis.gui.native import BurstAnalysisHubApp
from chisurf.plugins.burst.burst_analysis.workflow_context import burst_sources

HERE = Path(__file__).resolve().parent
BURST_GUI = HERE.parents[1] / "burst_analysis" / "gui"
#: Simple mode: drop the files, read the results; everything between runs by itself
#: (:mod:`..api.auto`). The names the two steps carry there.
SIMPLE = {"data": "1. Files", "results": "2. Results"}


def _step(role: str, **override: Any) -> dict[str, Any]:
    """Burst Analysis's step *role*, with what the ALEX rail changes (name, flags, description)."""
    panel = next(p for p in burst.STEPS if p.get("role") == role)
    return {**panel, **override}


#: The rail: Burst Analysis's steps by role, the alternation in front of the search. ``number_steps``
#: renumbers: the Simple steps 1, 2, 3 ..., the background ones (burst variance, 2CDE) and Fusion sub-steps.
STEPS: list[dict[str, Any]] = [
    {"name": "Pipeline steps", "separator": True},
    _step(
        "setup",
        name="1. Setup",
        description="The detector setup: which routing channels are the donor and the acceptor, and which "
        "micro-time window is which excitation. µs-ALEX data can leave it: step 3 measures it.",
    ),
    _step(
        "data",
        name="2. Files",
        description="The measurements: any format tttrlib reads, including the .sm files of the old "
        "ALEX-Suite. No measurement at hand: Load example.",
    ),
    {
        "name": "Results",
        "icon": "📈",
        "role": "results",
        "help": str(HERE / "help.md"),
        "description": "Simple mode: the whole µs-ALEX analysis runs by itself on the files — alternation, burst "
        "search, background, accurate FRET, burst variance, cleanup — with the choices listed and none asked.",
    },
    {
        "name": "3. Alternation (optional)",
        "icon": "🚦",
        "role": "alternation",
        "optional": True,
        "help": str(HERE / "help.md"),
        "description": "µs-ALEX only: the ALEX Creator's conversion folds the alternation into the micro-time on arrival, "
        "turning the measurement into ordinary PIE data; this step publishes the setup and tunes the gates. "
        "PIE / ns-ALEX: nothing to do.",
    },
    _step(
        "selection",
        name="4. Burst search",
        description="Find the bursts. All-photon (APBS) or dual-channel (DCBS): the old program's two search "
        "modes are the search settings here. Next runs the search; the background is then estimated by itself.",
    ),
    _step("fusion"),
    _step("variance"),
    _step("two_cde"),
    _step(
        "accurate_fret",
        name="5. Accurate FRET",
        advanced=False,
        description="α, δ, γ and β from the donor-only, acceptor-only and FRET populations of your own bursts. "
        "Next calibrates.",
    ),
    {
        "name": "6. E–S histogram",
        "icon": "📊",
        "role": "es",
        "plugin": "ndxplorer",
        "description": "The E vs S map, its projections, and any burst property against any other (ndX): the old "
        "E vs S and Dataset Viewer windows in one.",
    },
    _step("cleanup", name="7. Burst cleanup", advanced=False, optional=False),
    {"name": "Side tools", "separator": True},
    _step(
        "browser",
        name="Burst properties",
        advanced=False,
        description="The burst table: sizes, durations, per-channel counts, and every result stored beside "
        "the bursts (burst variance, 2CDE, cleanup).",
    ),
    _step(
        "background",
        advanced=False,
        description="Per-channel background rate from the inter-photon times, estimated by itself once the "
        "bursts are found: the numbers the old Accurate FRET panel asked you to type in.",
    ),
    {
        "name": "Titration",
        "icon": "🧪",
        "role": "titration",
        "optional": True,
        "help": str(HERE / "help.md"),
        "description": "A concentration series fitted together with shared population positions, and the binding "
        "isotherm in it.",
    },
]

#: The E–S step's axes, in order of preference (ndX's equations name them; the first one a table has wins).
ES_X = (
    "FRET efficiency (accurate)",
    "FRET efficiency(ALEX)",
    "FRET efficiency(PIE)",
    "FRET efficiency",
    "Proximity ratio(PIE)",
    "Proximity ratio",
)
ES_Y = (
    "Stoichiometry (accurate)",
    "Stoichiometry (ALEX)",
    "Stoichiometry (PIE)",
    "Sapp(PIE,S)",
    "Stoichiometry",
    "Sapp(S)",
)

#: What the status line asks for on each step (before anything else it says).
NEEDS = {
    "setup": "Pick your setup (PIE), or press Next (µs-ALEX: step 3 writes one).",
    "data": "Drop measurement files, or Load example; then Next.",
    "results": "The analysis runs by itself on the files; every choice is listed.",
    "alternation": "µs-ALEX is converted on arrival; then Next.",
    "selection": "Next runs the burst search.",
    "accurate_fret": "Next calibrates α, β, γ, δ and opens the E–S map.",
    "es": "The E–S histogram of your bursts; Next opens the burst cleanup.",
    "cleanup": "Next removes the photophysics and multi-molecule outliers of the S selection.",
}


class AlexHubApp(BurstAnalysisHubApp):
    """The ALEX Suite workflow on the Burst Analysis hub."""

    def __init__(self, title: str = "ALEX Suite", steps: list[dict] | None = None) -> None:
        #: Burst sources already opened in the E–S step (a revisit does not reload them over the user's gates).
        self._es_loaded: list[str] = []
        self._es_axes_pending = False
        #: The measurements the files step holds (the alternation step converts these, not the container it wrote).
        self._source_files: list[Path] = []
        #: Next on Accurate FRET while its table is still loading: calibrate once the load is done.
        self._pending_calibration = False
        super().__init__(title=title, steps=STEPS if steps is None else steps)
        from chisurf.emtk.help_guide import EmTkHelpWindow

        self.help = EmTkHelpWindow(title=f"{title} — Help", resource=HERE / "help.md", owner=self)
        self._load_guide(HERE / "guide.json")
        # The base class supplies the setup, data (``_make_data`` below), selection and plugin steps.
        extra = {
            "alternation": self._make_alternation,
            "titration": self._make_titration,
            "results": self._make_results,
        }
        for panel in self.tools:
            if panel["role"] in extra:
                panel["factory"] = extra[panel["role"]]
        if self.panel is not None and not self.shown(self.panel):
            self.selected = "data"  # Simple opens on the files

    def _load_guide(self, path: Path) -> None:
        """Point the hub's tour at the ALEX guide (the base class built it from Burst Analysis's)."""
        from chisurf.emtk.help_guide import EmTkGuidedTour

        self.tour = EmTkGuidedTour(
            path,
            owner=self,
            on_step_change=self._tour_step,
            get_target_rect=self._target_rect,
            wait_for_controls=True,
        )

    def _tour_step(self, index, step):
        """Bring the real example button into view while its tour waits for the user (the tour walks
        Advanced: its steps are the pipeline's)."""
        if not self.advanced:
            self.set_advanced(True)
        if (step.get("target") or {}).get("name") == "load_example":
            self.select("data", by_user=False)
        else:
            super()._tour_step(index, step)

    def _start_example(self) -> None:
        """The simulated µs-ALEX measurement, in the files step; Simple analyses it at once."""
        data = self.ensure_child("data")
        if data.source.paths():
            data.source.clear()
        self.select("data", by_user=False)
        try:
            data.load_example()
        except OSError as exc:
            self.status = tr("The example could not be made: {error}").format(error=exc)

    # -- the steps only ALEX has ------------------------------------------------------------------------------ #
    def _make_setup(self, app_class=None):
        from .step_apps import AlexSetupSelectionApp

        return super()._make_setup(app_class or AlexSetupSelectionApp)

    def _make_data(self):
        from chisurf.plugins.burst.burst_analysis.gui.data_selection_app import (
            BurstDataSelectionModel,
        )

        from .step_apps import AlexDataSelectionApp

        model = BurstDataSelectionModel(on_change=self._data_changed)
        app = AlexDataSelectionApp(
            model, on_proceed=lambda: self.select("alternation" if self.advanced else "results")
        )
        own = app.track

        def track(
            name: str,
        ) -> None:  # the step's controls (Load example) also advance the hub's tour
            own(name)
            self.tour.notify_used(name)

        app.track = track
        self.children["data"] = app  # labelled for the mode before the hub adopts it
        self._label_data_step()
        del self.children["data"]
        return app

    def _make_alternation(self):
        from .alternation_model import AlexAlternationModel
        from .step_apps import AlternationStepApp

        return AlternationStepApp(AlexAlternationModel(on_converted=self.adopt_alex_conversion))

    def _make_results(self):
        from .results_app import ResultsApp

        app = ResultsApp()
        app.model.on_done = self.adopt_auto_result
        return app

    # -- Simple / Advanced ------------------------------------------------------------------------------ #
    def shown(self, panel: dict) -> bool:
        """Simple: the files and the results (the rest runs by itself); Advanced: every step but the
        Simple results page."""
        if self.advanced:
            return panel.get("role") != "results"
        if panel.get("separator"):
            return panel.get("name") == "Pipeline steps"
        return panel.get("role") in SIMPLE

    def set_advanced(self, value: bool) -> None:
        super().set_advanced(value)
        self._label_data_step()
        if self.advanced and not self.context.raw_files and self.selected == "data":
            self.select("setup", by_user=False)  # Advanced, nothing loaded yet: its first step
        if self.selected is not None and self.panel is not None and not self.shown(self.panel):
            self.select("data", by_user=False)

    def _label_data_step(self) -> None:
        """The files step's Proceed names the step it goes to in this mode."""
        data = self.children.get("data")
        if data is None:
            return
        if self.advanced:
            data.PROCEED_LABEL, data.PROCEED_TIP = (
                "Proceed to 3. Alternation",
                type(data).PROCEED_TIP,
            )
        else:
            data.PROCEED_LABEL = "Proceed to 2. Results"
            data.PROCEED_TIP = (
                "Run the whole analysis on these files (it starts by itself when they arrive)."
            )

    def restore_settings(self, state):
        super().restore_settings(state)
        if self.panel is not None and not self.shown(self.panel):
            self.select("data", by_user=False)

    def _to_results(self, child) -> None:
        files = self._source_files or list(self.context.raw_files)
        if files and not self.advanced:
            child.model.set_files(files)

    def adopt_auto_result(self, result) -> None:
        """Simple mode finished: its container, setup and run become the workflow's, so Advanced opens
        every step on them (the alternation step finds the converted container and leaves it)."""
        container = Path(result.container)
        data = getattr(self.children.get("data"), "model", None)
        sources = getattr(data, "sources", None) or {}
        origin = next((sources[str(p)] for p in self._source_files if str(p) in sources), "")
        self._source_files = [container]
        self.context.raw_files = [container]
        self._adopt_setup(dict(result.setup))
        run = Path(result.run)
        self.context.set_burst_folder(run)
        self.context.bur_files = [run]
        # a dataset like the run of the search step, so every tool that reads bursts lists it
        from chisurf.core.plugin.workspace_input import register_result

        register_result(str(run), kind="bursts", result_of=origin)
        self._apply_downstream(skip=("data", "results"))
        self.status = tr(
            "Analysed with the measured setup “{name}”. Advanced shows each step."
        ).format(name=self.context.setup_name)
        self.wants_frame = True

    def _make_titration(self):
        from .step_apps import TitrationStepApp

        return TitrationStepApp()

    # -- the conversion becomes the workflow's data and setup -------------------------------------------------- #
    def _forget_bursts_not_in(self, containers: list[Path]) -> None:
        """Drop the current bursts unless they lie in one of *containers*: a conversion with
        another period starts a new container, and the later steps would ask it for a run it
        does not have."""
        from chisurf.plugins.core.formats.analysis_path import list_runs, split_container_path

        if self.context.burst_folder is None:
            return
        container, run = split_container_path(self.context.burst_folder)
        if container in containers:
            runs = list_runs(container)
            if run in runs or (runs and not run):  # a bare container is its newest run
                return
        self.context.burst_folder = None
        self.context.legacy_burst_folder = None
        self.context.bur_files = []
        self._fused_folder = None
        self.status = (
            "The photons were converted anew: search the bursts again. The earlier analyses are "
            "kept beside the measurement (*.stale-*.pto)."
        )

    def _adopt_setup(self, setup: dict) -> None:
        """The measured setup becomes the workflow's; saved, so the setup step and every step's own
        detector editor list and show it."""
        name = str(setup.get("setup_name") or "")
        try:
            from chisurf.plugins.burst.burst_selection.gui.model import save_setup

            save_setup(name, setup)
        except Exception as exc:  # noqa: BLE001 - the context still carries it
            self.status = f"The ALEX setup could not be saved: {exc}"
        self.context.channel_settings = dict(setup)
        self.context.setup_name = name

    def adopt_alex_conversion(self, setup: dict, converted) -> None:
        """Take the alternation step's output as the workflow's files and detector setup.

        Both change at once: the files every later step analyses become the converted container (the originals
        still have the alternation in the macro time, where every micro-time window is meaningless), and the setup
        becomes the one whose windows are the detected laser gates. The setup is saved to the setups store the
        detector editors read, so the setup step and every step's own editor list it.
        """
        converted = [Path(p) for p in converted or () if Path(p).exists()]
        if converted:
            self._forget_bursts_not_in(converted)
            self.context.raw_files = converted
            selection = self.children.get("selection")
            if selection is not None and list(selection.model.files) != converted:
                selection.model.clear()
                selection.model.add_paths(converted)
            for role in ("background", "irf_bg"):
                child = self.children.get(role)
                if child is not None and getattr(child, "model", None) is not None:
                    try:
                        child.model.files = []
                    except Exception:  # noqa: BLE001 - a step without a file list
                        pass
        if setup:
            self._adopt_setup(setup)
        self._apply_downstream(skip=("data", "alternation"))
        self.wants_frame = True

    # -- the hand-off to ALEX's steps ------------------------------------------------------------------------- #
    def _to_setup(self, child) -> None:
        name = self.context.setup_name
        if name and name != child.selected_setup_name():
            child.refresh_setups()
            child.select_setup(name)

    def _data_changed(self) -> None:
        super()._data_changed()
        self._source_files = list(self.context.raw_files)
        if not self.advanced and self._source_files and self.selected == "data":
            self.select("results", by_user=False)  # Simple: the analysis starts on arrival

    def _to_alternation(self, child) -> None:
        files = self._source_files or list(self.context.raw_files)
        if files:
            child.model.set_files(files)

    def _to_selection(self, child) -> None:
        files = [Path(p) for p in self.context.raw_files]
        if files and [Path(p) for p in child.model.files] != [p.resolve() for p in files]:
            child.model.clear()
            child.model.add_paths(files)
        settings = self._setup_payload()
        if settings.get("detectors") and self._changed("selection", "setup", settings):
            child.apply_setup(settings, self.context.setup_name)

    def _to_es(self, child) -> None:
        """Open the workflow's bursts in ndX, once per set of them; a revisit refreshes the stored constants."""
        features = {getattr(f, "name", ""): f for f in getattr(child, "features", [])}
        fret = features.get("accurate_fret")
        if fret is not None and self._es_loaded:
            try:
                fret.restore_stored()
            except Exception:  # noqa: BLE001 - nothing stored yet
                pass
        files, kind = self.ndx_sources()
        # by run, not by container: a second search is a new run of the same container
        runs = [str(p) for p in burst_sources(self.context)]
        if not files or "io" not in features:
            return
        if files == self._es_loaded and not self._changed("es", "runs", runs):
            return
        self._handed[("es", "runs")] = burst._signature(runs)
        features["io"].load(files, kind)
        self._es_loaded = files
        self._es_axes_pending = True

    def _es_axes(self, child) -> tuple[str, str]:
        """Show E against S once the bursts are in (ndX would open on its last-used pair of columns)."""
        options = set(
            child.model.parameter_names
        )  # the column names (parameter_options are (name, label))
        x = next((name for name in ES_X if name in options), "")
        y = next((name for name in ES_Y if name in options), "")
        for axis, name in (("x", x), ("y", y)):
            if name:
                child.model.set_parameter(axis, name)
                # E and S live in [0, 1]; an auto range would stretch to the odd burst with no donor photons.
                state = child.model.axis(axis)
                state.lo, state.hi, state.auto_scale = -0.1, 1.1, False
        child.model.invalidate()
        return x, y

    def ndx_sources(self) -> tuple[list[str], str | None]:
        """The burst sources in the form ndX opens: the ``.pto`` itself for container runs, else the tables."""
        from chisurf.plugins.core.formats.fluorescence import burst_tree

        sources = burst_sources(self.context)
        if not sources:
            return [], None
        containers: list[str] = []
        for path in sources:
            node = Path(path)
            while node.suffix.lower() != burst_tree.SUFFIX and node.parent != node:
                node = node.parent
            if node.suffix.lower() == burst_tree.SUFFIX:
                containers.append(str(node))
        if containers and len(containers) == len(sources):
            return list(dict.fromkeys(containers)), "pto"
        return [str(p) for p in sources], None

    def _calibration(self) -> dict[str, float]:
        """γ and β of the Accurate FRET step's result, if it has one."""
        child = self.children.get("accurate_fret")
        result = getattr(getattr(child, "model", None), "result", None)
        calibration = getattr(getattr(result, "calibration", None), "calibration", None)
        values = {}
        for key in ("gamma", "beta"):
            value = getattr(calibration, key, None)
            if value is None and isinstance(calibration, dict):
                value = calibration.get(key)
            if value is not None:
                values[key] = float(value)
        return values

    def _to_titration(self, child) -> None:
        sources = burst_sources(self.context)
        if sources:
            child.step.set_burst_files(sources)
        calibration = self._calibration()
        if calibration and self._changed("titration", "corrections", calibration):
            child.step.set_corrections(**calibration)

    # -- Run remaining --------------------------------------------------------------------------------------- #
    def fast_forward(self) -> None:
        """Run remaining (the tour's steps may wait for this button)."""
        self.tour.notify_used("fast_forward")
        super().fast_forward()

    def _busy(self) -> bool:
        child = self.child
        if child is None:
            return False
        self._take_pending_table()
        if (
            self._pending_calibration
            and self.selected == "accurate_fret"
            and not child.controller.running
            and not self._estimating_background()
        ):
            self._pending_calibration = False
            if child.model.result is None and child.model.can_run() is None:
                child.controller.run()
        if self._pending_calibration and self.selected == "accurate_fret":
            return True
        for obj in (child, getattr(child, "controller", None), getattr(child, "model", None)):
            if obj is not None and getattr(obj, "running", False) is True:
                return True
        return False

    def _estimating_background(self) -> bool:
        """The background estimate (started when the bursts arrived) is still running."""
        child = self.children.get("background")
        controller = getattr(child, "controller", None)
        return bool(controller is not None and getattr(controller, "running", False))

    def _run_current(self) -> bool:
        """Next on Accurate FRET calibrates (when its table is loaded and nothing ran yet); else the base rule."""
        child = self.child
        if self.selected == "accurate_fret" and child is not None:
            # The table may still be loading (it is read on arrival): calibrate as soon as it is in.
            self._pending_calibration = child.model.result is None
            return self._pending_calibration
        return super()._run_current()

    # -- the rail and the status line ------------------------------------------------------------------------- #
    def badge(self, role: str) -> str:
        if role == "results":
            child = self.children.get("results")
            model = getattr(child, "model", None)
            return (
                "✓"
                if getattr(model, "result", None) is not None
                else ("…" if getattr(model, "running", False) else "")
            )
        if role == "es":
            return "•" if self._es_loaded else ""
        if role in ("background", "accurate_fret", "cleanup") and not self.step_done(role):
            return "•" if self.context.burst_folder else ""
        return super().badge(role)

    def finish_ready(self) -> bool:
        """The last step (cleanup) is done -- in Simple, the automatic run is done."""
        results = getattr(self.children.get("results"), "model", None)
        return self.step_done("cleanup") or getattr(results, "result", None) is not None

    def show_finish(self) -> bool:
        return self.finish_ready()

    def finish(self) -> None:
        """Ask, then close: the suite has no lifetime fit that Burst Analysis runs before it closes."""
        ToolHubApp.finish(self)

    def finish_message(self) -> str:
        return (
            "Close the ALEX Suite? The bursts, the corrections, and the cleanup are kept "
            "beside the measurement."
        )

    def need(self, role: str) -> str:
        """What the open step needs now (the step's state moves it on: done steps say so)."""
        ctx, child = self.context, self.children.get(role)
        if role == "setup" and ctx.setup_name:
            return "Setup chosen; Next."
        if role == "data" and ctx.raw_files:
            return "Files chosen; Next opens 3. Alternation."
        if role == "alternation" and child is not None:
            if child.model.running:
                return "Converting the µs-ALEX alternation..."
            if child.model.converted:
                return "Converted; Next opens the burst search."
            if child.model.decision == "pie":
                return "Nothing to convert (PIE); Next."
        if role == "selection" and ctx.burst_folder is not None:
            return "Bursts found; Next (Restart searches again)."
        if (
            role == "accurate_fret"
            and getattr(getattr(child, "model", None), "result", None) is not None
        ):
            return "Calibrated; Next opens the E–S map."
        if role == "accurate_fret" and self._estimating_background():
            return "Estimating the background; Next calibrates once it is in."
        if role in burst.RUN_STEPS and child is not None:
            if child.model.running:
                return child.model.status_text
            if child.model.result is not None:
                return "Done."
        return NEEDS.get(role, "")

    def summary(self, width: float = 1200.0) -> str:
        """What the open step needs; on a wide window also the setup, the files and the bursts."""
        need = self.need(self.selected or "")
        if width < 1000:
            return need or super().summary(width)
        # with what the step needs before it, the name of the bursts' run asks for a wider window
        context = super().summary(width if width >= 1400 or not need else 999.0)
        return f"{need} · {context}" if need else context

    def render(self):
        # The two Simple steps are numbered for Simple; Advanced keeps the full numbering.
        for role, simple in SIMPLE.items():
            full = getattr(self, "_full_names", {}).get(role)
            if full is None:
                self._full_names = {
                    **getattr(self, "_full_names", {}),
                    role: self._base_names[role],
                }
                full = self._base_names[role]
            self._base_names[role] = full if self.advanced else simple
        results = self.children.get("results")
        if results is not None and self.selected != "results" and results.model.poll():
            self.wants_frame = True
        if results is not None and results.model.running:
            self.wants_frame = True
        es = self.children.get("es")
        if es is not None and self._es_axes_pending and getattr(es.model, "has_data", False):
            self._es_axes_pending = False
            self._es_axes(es)
        super().render()


def create_app(**kwargs) -> AlexHubApp:
    """Factory named by ``entrypoints.emtk``."""
    from chisurf.emtk.i18n import install

    install()
    return AlexHubApp(**kwargs)


make_app = create_app

__all__ = ["NEEDS", "STEPS", "AlexHubApp", "create_app", "make_app"]


def receive_titration(app, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``titration``): the burst runs ``payload["files"]`` of
    the Datasets workspace become titration points (one row each; type the concentrations).

    *app* is the hub (*Open in…*) or the titration step's panel (its own Input section)."""
    from chisurf.core.plugin.workspace_input import read_address
    from chisurf.plugins.burst.workspace_io import is_burst_source

    files = payload.get("files") or []
    files = files if isinstance(files, list) else [files]
    runs = [read_address(str(f)) for f in files]
    refused = [r for r in runs if not is_burst_source(r)]
    if refused:
        raise ValueError(f"{refused[0]} is not a burst run")
    panel = app
    if hasattr(app, "children") and hasattr(app, "select"):
        app.select("titration")
        child = app.children.get("titration")
        panel = getattr(child, "step", None) or getattr(child, "panel", None)
    model = getattr(panel, "model", None)
    if model is None:
        raise RuntimeError("the ALEX Suite has no titration step to take burst runs")
    known = {str(row["file"]) for row in model.rows}
    model.add_files([r for r in runs if str(r) not in known])
