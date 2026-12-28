"""The native Burst Analysis hub: the burst workflow's steps and side tools behind one rail, drawn with emtk.

Built on :class:`chisurf.emtk.tool_hub.ToolHubApp` (rail, search, Back / Next / fast-forward, help, tour, input
routing). Each step is the emtk app of its own plugin, made on first selection and kept: the setup and data steps
(:mod:`.setup_selection_app`, :mod:`.data_selection_app`), Burst Selection's native app, and the native apps the
child plugins name in ``entrypoints.emtk``. Burst MLE appears twice, once per burst and once per burst *and* H2MM
state (the same app with ``split_by_state``).

What one step hands the next is a :class:`..workflow_context.BurstWorkflowContext`, applied to a step each time it
is opened and to every open step when the setup, the files or the bursts change, one method per step. Nothing
here imports Qt.
"""

from __future__ import annotations

import copy
import json
import logging
import threading
import time
from functools import partial
from pathlib import Path
from typing import Any

from emtk.i18n import tr

from chisurf.core.setup_channel_definition import ChannelDefinition
from chisurf.core.support.messages import plain_message, short_address
from chisurf.emtk.background_build import BackgroundBuild
from chisurf.emtk.jobs import SnapshotJob
from chisurf.emtk.tool_hub import ToolHubApp, step_windows
from chisurf.plugins.core.formats.address import canonical_address

from ..workflow_context import (
    BurstWorkflowContext,
    analysis_path,
    burst_sources,
    files_without_bursts,
    folder_from_result,
    materialize_handoff,
    searched_runs,
)

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent
PLUGINS = PLUGIN.parents[1]

#: Steps that read the bursts: they open once Burst Selection has found them.
NEEDS_BURSTS = frozenset(
    {
        "fusion",
        "variance",
        "two_cde",
        "mle",
        "h2mm",
        "browser",
        "accurate_fret",
        "cleanup",
        "burst_fcs",
        "burst_gs",
    }
)
#: Steps that read a burst run of a measurement container (``m.pto/<run>``) and store beside it.
RUN_STEPS = ("variance", "cleanup")
#: Steps that compute one result per burst run, by their own model: once the first measurement has its
#: result, the others get the same settings (:meth:`BurstAnalysisHubApp._follow_runs`).
FOLLOWED_STEPS = ("variance", "two_cde", "cleanup")
#: Steps that work on one burst run: with several measurements they read the first, and say so.
ONE_RUN_STEPS = frozenset({"h2mm", "browser", "accurate_fret", "burst_gs"})
#: Steps that read the measurements: they open once Data Selection has files.
NEEDS_FILES = frozenset({"selection", "background", "irf_bg"})

#: The rail: step order, names and roles of the legacy ``BURST_PANELS``; ``plugin`` names the child's folder.
STEPS: list[dict[str, Any]] = [
    {"name": "Pipeline steps", "separator": True},
    {
        "name": "0. Setup Selection",
        "icon": "⚙️",
        "role": "setup",
        "help": str(HERE / "setup_selection_help.md"),
        "description": "Which detector records which colour and polarisation, and when each laser fires.",
    },
    {
        "name": "1. Data Selection",
        "icon": "📂",
        "role": "data",
        "help": str(HERE / "data_selection_help.md"),
        "description": "Choose the photon files all later steps read, and say what each one is: the measurement, "
        "its buffer, the IRF or a reference dye.",
    },
    {
        "name": "2. Burst Selection",
        "icon": "🔍",
        "role": "selection",
        "plugin": "burst/burst_selection",
        "description": "Find the bursts in the measurements. The plots update as you change the search; Next keeps the bursts.",
    },
    {
        "name": "2.1 Burst Fusion (optional)",
        "icon": "🔗",
        "role": "fusion",
        "plugin": "burst/burst_fusion",
        "advanced": True,
        # Walking the pipeline must not fuse: only the step's own Fuse button hands a fused folder downstream.
        "optional": True,
        "description": "Optional: merge bursts the same molecule produced (recurrence P_same) into a new burst "
        "folder the later steps then use.",
    },
    {
        "name": "2.2 Burst variance",
        "icon": "📏",
        "role": "variance",
        "plugin": "burst/burst_variance",
        # Simple: not shown, run with its defaults once the bursts are there
        "background": True,
        "description": "Is the FRET efficiency (BVA), the stoichiometry (SVA, PIE / ALEX data) or the anisotropy (AVA, "
        "polarisation-resolved detectors) constant inside each burst? Every burst gets its standard "
        "deviations and a class: 1 static, 0 dynamic, -1 untested.",
    },
    {
        "name": "2.3 Burst 2CDE",
        "icon": "📊",
        "role": "two_cde",
        "plugin": "burst/burst_2cde",
        "background": True,
        "description": "FRET-2CDE and ALEX-2CDE of each burst: values that tell bursts with changing FRET or "
        "stoichiometry from steady ones.",
    },
    {
        "name": "3. Burst MLE",
        "icon": "🎯",
        "role": "mle",
        "plugin": "burst/burst_mle_analysis",
        "description": "Fit one lifetime per burst by maximum likelihood (Advanced: also one per H2MM state of "
        "each burst, after step 3.1).",
    },
    {
        "name": "3.1 Burst segmentation (H2MM)",
        "icon": "🔀",
        "role": "h2mm",
        "plugin": "burst/burst_h2mm",
        "advanced": True,
        "description": "Cut each burst into segments: photon-by-photon HMM (H2MM) assigns every photon a state.",
    },
    {
        "name": "3.2 Burst cleanup (optional)",
        "icon": "🧹",
        "role": "cleanup",
        "plugin": "burst/burst_cleanup",
        "help": str(PLUGINS / "burst" / "burst_cleanup" / "gui" / "help.md"),
        "advanced": True,
        "optional": True,
        "description": "Before a population analysis: remove photophysics and multi-molecule outliers of the S "
        "selection (Tukey fences on |T_GX − T_RR|, ALEX-2CDE, photons, duration; the SVA flag).",
    },
    {
        "name": "4. More samples",
        "icon": "➕",
        "role": "more",
        "help": str(HERE / "more_samples_help.md"),
        "description": "Further measurements, processed exactly as the first data: the same setup, "
        "calibration, burst search, Burst MLE settings and fit window, and the optional steps that ran.",
    },
    # The side tools are Advanced: Simple is the pipeline, pressed through with Next.
    {"name": "Side tools", "separator": True, "advanced": True},
    {
        "name": "Browser",
        "icon": "📋",
        "role": "browser",
        "advanced": True,
        "plugin": "burst/burst_browser",
        "description": "Inspect the current burst workflow result.",
    },
    {
        "name": "Accurate FRET",
        "icon": "🎯",
        "role": "accurate_fret",
        "advanced": True,
        "plugin": "burst/accurate_fret",
        "description": "Correction factors (alpha/beta/gamma/delta) for the bursts this workflow produced.",
    },
    {
        "name": "Burst FCS",
        "icon": "📊",
        "role": "burst_fcs",
        "advanced": True,
        "plugin": "burst/burst_fcs_correlator",
        "description": "Correlate the photons of the selected bursts.",
    },
    {
        "name": "Kinetics (GS)",
        "icon": "🔀",
        "role": "burst_gs",
        "advanced": True,
        "plugin": "burst/burst_gs",
        "description": "Photon-by-photon kinetics (Gopich-Szabo) on the selected bursts.",
    },
    {
        "name": "Background",
        "icon": "🌙",
        "role": "background",
        "advanced": True,
        "plugin": "burst/burst_background",
        "description": "Estimate background using the selected data and channel setup.",
    },
    {
        "name": "IRF & Background",
        "icon": "✨",
        "role": "irf_bg",
        "advanced": True,
        "plugin": "burst/burst_irf_bg",
        "description": "Extract a per-detector IRF and background from the non-burst photons and feed them to "
        "both MLE steps.",
    },
]

#: The steps whose detector editor takes the workflow's setup.
MLE_ROLES = ("mle", "segment_mle")


#: Seconds the second stage of the warm-up waits: its imports hold the interpreter in long stretches,
#: and the window's first frames need it for themselves.
WARM_LATER_S = 1.0
#: How long closing waits for the workers that write into the containers, seconds.
CLOSE_WAIT_S = 10.0


def _warm_steps() -> None:
    """Import and read once what the pipeline's steps need when they open, in two stages: what the
    first frames draw at once (icons, the plugin catalogue, the session API), the steps' own modules
    and the task processes after :data:`WARM_LATER_S` -- before the user can have dropped a file."""
    import time

    first = (
        lambda: getattr(__import__("emtk.icons", fromlist=["preload"]), "preload", lambda: None)(),
        lambda: __import__("chisurf.emtk.plugins", fromlist=["manifests"]).manifests(),
        lambda: __import__("chisurf.core.api"),  # the workspace tables' session API
    )
    later = (
        lambda: __import__("chisurf.core.registry.catalog", fromlist=["registry"]).registry(),
        lambda: tr("Burst Selection"),
        lambda: __import__("chisurf.plugins.burst.burst_selection.gui.native"),
        lambda: __import__("chisurf.plugins.burst.burst_mle_analysis.gui.native"),
        # BVA's and 2CDE's task processes, started now rather than when the bursts arrive
        lambda: __import__(
            "chisurf.plugins.burst.burst_analysis.gui.background_tasks", fromlist=["warm"]
        ).warm(),
    )
    for index, warm in enumerate((*first, *later)):
        if index == len(first):
            time.sleep(WARM_LATER_S)
        try:
            warm()
        except Exception:  # noqa: BLE001 - the step loads it itself when it opens
            pass


def _signature(value: Any) -> str:
    """What tells two hand-offs apart; a setup's micro-time previews by fingerprint."""
    from chisurf.core.setup_channel_definition import setup_signature

    return setup_signature(value)


class BurstAnalysisHubApp(ToolHubApp):
    """The burst workflow on the shared native hub; the steps share one :class:`BurstWorkflowContext`."""

    #: An unsaved setup (one proposed from a file) is not restored: the library's last used opens.
    library_setup_wins = True

    def __init__(self, title: str = "Burst Analysis", steps: list[dict] | None = None) -> None:
        self.context = BurstWorkflowContext()
        #: Makes a setup proposal from the first file (:meth:`_propose_setup_from_first_file`).
        self._proposal = BackgroundBuild()
        #: Simulates the example session (:meth:`load_example`).
        self._example = BackgroundBuild()
        #: Reads the files whose checksum the calibration report still lacks (:meth:`_update_report`).
        self._digests = BackgroundBuild()
        #: MLE steps whose hand-over was still running when the context changed again
        self._resync: set[str] = set()
        # What the steps load on first open (the search registry imports IMP.bff, the translations,
        # the MLE step's modules): loaded now, in the background, not as the step opens.
        threading.Thread(target=_warm_steps, name="burst-warm", daemon=True).start()
        self._fusion_source: Path | None = None
        self._fused_folder: Path | None = None
        #: Steps that were busy when their input changed: handed over once they are idle (render).
        self._waiting: set[str] = set()
        #: ``{role: the result the other measurements were last brought up to}``.
        self._followed: dict[str, Any] = {}
        self._no_bursts = False  # the last burst search found none in any file
        self._without_bursts: list[str] = []  # ... or none in these: later steps leave them out
        self._background_threads: list[threading.Thread] = []
        #: What a background computation of another measurement could not do (shown once).
        self._follow_errors: list[str] = []
        #: When and what :meth:`search_outdated` last found.
        self._outdated: tuple[float, bool] = (0.0, False)
        #: A burst run Accurate FRET was handed while busy (taken up by :meth:`_take_pending_table`).
        self._pending_table = ""
        #: ``{(role, what): signature}`` of what each step was last handed, so an unchanged hand-off is not
        #: re-applied (it would reset what the user has since changed in that step).
        self._handed: dict[tuple[str, str], str] = {}
        factories = {
            "setup": self._make_setup,
            "data": self._make_data,
            "selection": self._make_selection,
            "mle": lambda: self._make_mle(split_by_state=False),
            "irf_bg": self._make_irf_bg,
            "more": self._make_more,
            "cleanup": self._make_cleanup,
        }
        panels = [
            {**p, "factory": factories[p["role"]]} if p.get("role") in factories else dict(p)
            for p in (STEPS if steps is None else steps)
        ]
        for panel in panels:
            if panel.get("role") in {
                "selection",
                "mle",
                "segment_mle",
                "background",
                "irf_bg",
                "h2mm",
                "accurate_fret",
                "burst_fcs",
            }:
                panel["uses_setup"] = True
        super().__init__(
            title,
            panels,
            help_resource=HERE / "help.md",
            guide=HERE / "guide.json",
            initial="setup",
            # A pipeline: Next runs a step, and >> (documented in its help and in guides 27 and 66) walks the rest.
            steps=True,
        )
        self._base_names = {p["role"]: p["name"] for p in self.tools}

    # -- the step apps the hub owns the wiring of ------------------------------------------------------- #
    def _make_setup(self, app_class=None):
        from .setup_selection_app import BurstSetupSelectionApp

        app = (app_class or BurstSetupSelectionApp)(
            model=self.setup_model,
            on_changed=self._hub_setup_changed,
            on_proceed=lambda: self.select("data"),
        )
        app.on_load_example = self.load_example

        def take_setup_photons(paths):
            # A file dropped on Setup must have a workspace identity before Data Selection
            # creates its analysis container; otherwise the run is orphaned under "_".
            from chisurf.core.plugin.workspace_input import register_result

            datasets = [register_result(str(path), kind="photons") for path in paths]
            self.ensure_child("data").take_photons(
                paths, [str(getattr(dataset, "unique_identifier", "")) for dataset in datasets]
            )

        app.on_photons_dropped = take_setup_photons
        app.page.on_used = self._used(app.tour)
        return app

    def _make_data(self):
        from .data_selection_app import BurstDataSelectionApp, BurstDataSelectionModel

        model = BurstDataSelectionModel(on_change=self._data_changed)
        app = BurstDataSelectionApp(
            model,
            on_proceed=lambda: self.select("selection"),
            setup_provider=self._data_setup,
            on_apply_g=self.apply_reference_g,
            on_calibrated=self._calibrated,
        )
        app.on_wake = self._wake
        return app

    def _wake(self) -> None:
        self.wants_frame = True

    def _data_setup(self) -> dict:
        """The setup Data Selection makes its rows from: the workflow's, else the shared editor's."""
        settings = self.context.channel_settings or {}
        if settings.get("detectors"):
            return settings
        try:
            return self.setup_model.get_settings()
        except Exception:  # noqa: BLE001 - no setup yet
            return {}

    def _make_selection(self):
        from chisurf.plugins.burst.burst_selection.gui.native import create_app

        return create_app(on_run_done=self._selection_done, pipeline=True)

    def _make_mle(self, split_by_state: bool):
        from chisurf.plugins.burst.burst_mle_analysis.gui.native import create_app

        app = create_app()
        app.pipeline = True  # the bursts come from Burst Selection: no Input of its own
        # the IRF's time shifts, calibrated when the IRF is prepared, go into the report
        app.on_calibrated = lambda: self._update_report(write=True)
        app.model.split_by_state = bool(split_by_state)
        return app

    def _make_cleanup(self):
        from chisurf.plugins.burst.burst_cleanup.gui.cleanup_app import create_app

        return create_app()

    def _make_irf_bg(self):
        from chisurf.plugins.burst.burst_irf_bg.gui.app import create_app

        return create_app(mle_receiver=self.apply_irf_background_to_mle)

    def _make_more(self):
        from .more_samples_app import BurstMoreSamplesApp

        app = BurstMoreSamplesApp(recipe_provider=self.capture_recipe, on_change=self._wake)
        app.on_wake = self._wake
        return app

    def capture_recipe(self):
        """The pipeline as the steps are set now, as one :class:`..more_samples.Recipe`: the
        workflow's context, Burst Selection's and Burst MLE's settings, and the settings of each
        optional step that ran (``None`` before Burst MLE has fitted)."""
        from ..more_samples import Recipe

        if not self.step_done("mle"):
            return None
        selection = getattr(self.children.get("selection"), "model", None)
        session = getattr(getattr(self.children.get("mle"), "model", None), "session", None)
        optional: dict[str, Any] = {}
        if self._fused_folder is not None:
            fusion = getattr(self.children.get("fusion"), "model", None)
            settings = getattr(fusion, "settings", None)
            if settings is not None:
                optional["fusion"] = settings.to_dict()
        for role, read in (
            ("variance", "recipe_settings"),
            ("two_cde", "settings"),
            ("h2mm", "settings_dict"),
        ):
            child = self.children.get(role)
            if child is None and not self.advanced and role in ("variance", "two_cde"):
                child = self.ensure_child(role)
            model = getattr(child, "model", None)
            getter = getattr(model, read, None) if model is not None else None
            can_fn = getattr(model, "can_run", None)
            can = can_fn() if callable(can_fn) else None
            done = self.step_done(role) or (
                not self.advanced and can is None and role in ("variance", "two_cde")
            )
            if done and callable(getter):
                optional[role] = getter()
        return Recipe.capture(self.context, selection, session, optional)

    def _used(self, child_tour):
        """A step's control was used: its own tour and the hub's (whose steps may wait for it) both hear of it."""

        def notify(name: str) -> None:
            child_tour.notify_used(name)
            self.tour.notify_used(name)

        return notify

    # -- the example ------------------------------------------------------------------------------------- #
    @property
    def example_busy(self) -> bool:
        """Whether the example is being simulated."""
        return self._example.busy

    def _failure(self, role: str, exc: BaseException, sample: str = "") -> str:
        """What went wrong, with the step (and the measurement) it happened in."""
        step = self._step_name(role)
        return tr("{step}: {message}").format(
            step=f"{step} ({sample})" if sample else step, message=plain_message(exc)
        )

    def load_example(self) -> None:
        """Load example: a simulated session (sample, buffer, IRF, reference dye) and its detector
        setup, ready for *Run remaining*. Files already in the workflow are replaced only after a
        confirmation."""
        self.tour.notify_used("load_example")
        if not self.context.raw_files:
            self._start_example()
            return

        def answered(yes):
            if yes:
                self._start_example()

        self.dialogs.confirm(
            tr("Load example"),
            tr(
                "Replace the files and the detector setup of this workflow by the example? "
                "Your files and results stay in the project."
            ),
            on_answer=answered,
        )

    def _start_example(self) -> None:
        from ..sample_session import make_demo

        if self._example.start({"example": make_demo}, name="burst-example"):
            self.status = tr(
                "Simulating the example measurement (some seconds, the first time only)…"
            )
        self.wants_frame = True

    def collect_example(self, wait: bool = False) -> None:
        """Take the example once it is simulated (each frame asks): the setup, then the four files,
        each on its own row, and show Data Selection."""
        results = self._example.collect(wait=wait)
        if results is None:
            if self._example.busy:
                self.wants_frame = True
            return
        ((_key, (paths, error)),) = results.items()
        if error is not None:
            self.status = tr("The example could not be made: {error}").format(error=error)
            return
        from chisurf.core.plugin.workspace_input import register_result

        from ..sample_session import SETUP

        self.ensure_child("setup").page.load_definition(copy.deepcopy(SETUP))
        data = self.ensure_child("data")
        if data.model.paths():
            data.model.clear()
        files = [str(path) for path in paths.values()]
        datasets = [register_result(path, kind="photons") for path in files]
        data.take_photons(files, [str(getattr(d, "unique_identifier", "")) for d in datasets])
        self.select("data")
        self.status = tr(
            "Example loaded (simulated). Press Run remaining to find and fit its bursts."
        )
        self.wants_frame = True

    # -- context from the source steps ------------------------------------------------------------------- #
    def _hub_setup_changed(self, settings: dict) -> None:
        """Fan out shared acquisition settings and retain the workflow's context handoff."""
        self._shared_setup_changed(settings)
        self._setup_changed()

    def _setup_changed(self) -> None:
        setup = self.children.get("setup")
        if setup is None:
            return
        data = setup.selected_setup_data()
        if not data:
            return
        self.context.channel_settings = data
        self.context.setup_name = setup.selected_setup_name()
        self._apply_downstream(skip=("setup", "data"))
        self.wants_frame = True

    def _data_changed(self) -> None:
        data = self.children.get("data")
        if data is None:
            return
        measurements = getattr(data.model, "measurement_paths", None)
        # only the Measurement row is searched; the buffer, IRF and reference dyes calibrate
        self.context.raw_files = list(
            measurements() if callable(measurements) else data.model.paths()
        )
        assignments = getattr(data.model, "assignments", None) or {}
        self.context.samples = {
            str(p): assignments.get(str(p), "measurement") for p in data.model.paths()
        }
        if self.context.raw_files:
            # Every step reads these photons: read them now, in the background, while the user
            # is still on this step (the search, its check and its preview then find them read).
            from chisurf.plugins.core.formats.staging import prefetch_tttr

            prefetch_tttr(self.context.raw_files)
            self._prepare_containers(data)
        self._propose_setup_from_first_file()
        self.context.raw_mmfdb_artifacts = data.model.mmfdb_payload()
        self._apply_downstream(skip=("setup", "data"))
        self.wants_frame = True

    def _prepare_containers(self, data) -> None:
        """Make each file's analysis container in the project now, in the background: linking the
        photons hashes the whole file (1.5 s for 300 MB), which the first search waited for."""
        sources = getattr(getattr(data, "model", None), "sources", None) or {}
        files = [str(p) for p in self.context.raw_files]

        def work() -> None:
            from chisurf.core.project.analysis import container_dir
            from chisurf.plugins.core.formats.fluorescence.burst_container import ensure_container

            for path in files:
                try:
                    ensure_container(path, container_dir(sources.get(path, "")), raw_data="sidecar")
                except Exception:  # noqa: BLE001 - the search makes it, and says why it cannot
                    pass

        threading.Thread(target=work, name="burst-containers", daemon=True).start()

    def _propose_setup_from_first_file(self) -> None:
        """No setup chosen or defined yet: open the setup the library says was used last; only a
        library without one gets detectors and excitation windows proposed from the first file
        (editable in the setup step, saveable to the Settings library), so a PTU can be analysed at once.

        Photons handed in from the Datasets workspace ("Open in…") open the Data step before step 0
        ever drew, so step 0 had not opened the last used setup yet -- the proposal used to win."""
        model = self.setup_model
        files = self.context.raw_files
        if model.data.get("detectors") or not files:
            return
        try:
            model.refresh_setups()
            name = model.open_last_used()
        except Exception:  # noqa: BLE001 - the library is unreachable: propose from the file
            name = ""
        if name:
            model.changed()
            # step 0 may not exist yet: the workflow's context takes the setup from the shared model
            self.context.channel_settings = model.get_settings()
            self.context.setup_name = model.current_name
            setup = self.children.get("setup")
            if setup is not None:
                setup.open_last_used = False  # opened already: step 0 lists the library, keeps this
            self.status = f"Setup {name} (last used) for {Path(files[0]).name}."
            return
        # On a worker, with a setup model of its own: reading a large recording and finding its
        # pulses takes seconds. The frame that finds it done takes it (:meth:`collect_proposal`).
        path, settings = str(files[0]), copy.deepcopy(model.data)
        make = type(model) if isinstance(model, ChannelDefinition) else ChannelDefinition

        def propose() -> tuple[list[str], dict]:
            draft = make(settings)
            # the reading the prefetch is making for every step, not a second one
            tttr = draft.open_tttr(path, raw=True, auto=True, shared=True)
            names = draft.propose_from_tttr(tttr)
            header = tttr.get_header()
            reading = draft.data["tttr_reading"]
            reading["macro_time_resolution"] = float(header.macro_time_resolution) * 1e9
            reading["micro_time_resolution"] = float(header.micro_time_resolution) * 1e12
            return names, draft.data

        if self._proposal.start({path: propose}, name="burst-setup-proposal"):
            self.status = f"Reading {Path(path).name} to propose a setup…"
        self.wants_frame = True

    def collect_proposal(self, wait: bool = False) -> None:
        """Take the setup proposed from the first file, once it is made (each frame asks)."""
        results = self._proposal.collect(wait=wait)
        if results is None:
            if self._proposal.busy:
                self.wants_frame = True
            return
        model = self.setup_model
        ((path, (made, error)),) = results.items()
        files = self.context.raw_files
        if model.data.get("detectors") or not files:
            return  # the user chose or defined one meanwhile, or took the files away
        if str(files[0]) != path:
            self._propose_setup_from_first_file()  # another first file: its setup
            return
        name = Path(path).name
        if error is not None:  # the user still can define the setup by hand
            self.status = f"No setup could be proposed from {name}: {error}"
            return
        names, data = made
        for key in ("detectors", "windows", "alex_windows", "alex_period_s", "tttr_reading"):
            if key in data:
                model.data[key] = data[key]
        model.changed()
        self.context.channel_settings = model.get_settings()
        self.context.setup_name = model.current_name
        self._apply_downstream(skip=("setup", "data"))
        self.status = f"Setup proposed from {name}: detectors {', '.join(names)}"
        if "setup" in self.shown_roles():
            self.status += f"; review it in {self._base_names['setup']} and save it to the library."
        else:  # a Simple mode without the setup's page
            self.status += "; Advanced shows it."
        self.wants_frame = True

    def _selection_done(self, model) -> None:
        """Burst Selection finished a run: its output becomes the bursts every later step reads."""
        if model.files:
            self.context.raw_files = list(model.files)
        result = model.result or {}
        artifacts = result.get("mmfdb_artifacts") or {}
        if artifacts:
            self.context.mmfdb_artifacts = dict(artifacts)
        legacy_folder = folder_from_result(result)
        # The run the search wrote (into the project's analysis container) is what the later
        # steps read -- by its address, ``<container>/<run>``, so a new search is a new input
        # for them. Only a search that wrote no container gets one written here.
        # A file without bursts is left out; when no file has any, the later steps still get the
        # new, empty runs: what they show of the search before must go.
        empty = files_without_bursts(model.files, model.frames_by_file)
        self._no_bursts = not model.n_bursts
        self._without_bursts = [f.name for f in empty] if model.n_bursts else []
        holding = [f for f in model.files if f not in empty] if model.n_bursts else []
        sources = searched_runs(result, holding or model.files) or materialize_handoff(
            self.context,
            model.frames_by_file,
            run_name=legacy_folder.name if legacy_folder is not None else _search_run(model),
        )
        # A fresh burst search supersedes any fusion of the previous one.
        self._fusion_source = self._fused_folder = None
        folder = None
        if sources:
            # One measurement, one container: the first is what the status line names,
            # and every step reads the rest the same way. The legacy tree (when the
            # search wrote one) keeps the still folder-reading steps fed.
            self.context.set_burst_folder(sources[0])
            self.context.bur_files = sources
            self.context.legacy_burst_folder = legacy_folder
            folder = sources[0]
        elif legacy_folder is not None:
            self.context.set_burst_folder(legacy_folder)
            self.context.legacy_burst_folder = legacy_folder
            folder = legacy_folder
        if folder is not None:
            self.status = f"Bursts for the later steps: {short_address(folder)}"
            # the calibration's record goes beside the bursts it belongs to
            self._update_report(write=True)
        self._apply_downstream(skip=("data", "selection"))
        if folder is not None:
            # at once, each in a process of its own (background_tasks): while the user sets up Burst
            # MLE, without taking the interpreter from it or from the window
            self._run_in_background()
        if self._no_bursts:  # Next and the fast-forward stay here: there is nothing to go on with
            self._ff_queue, self._pending_next = [], False
            self.status = self.summary()
        self.wants_frame = True

    def _on_fused_folder(self, folder: str) -> None:
        """Adopt the fused bursts -- a run of the analysis container (``m000.pto/<run>``), or a
        legacy folder -- as what the later steps analyse."""
        from chisurf.plugins.core.formats.analysis_path import is_container_path

        path = Path(folder)
        run = is_container_path(path)
        if not (run or path.is_dir()):
            return
        self._fusion_source = self.context.burst_folder
        self._fused_folder = path
        self.context.set_burst_folder(path)
        if run:
            # one fused run per measurement: the later steps read them all, not only the first
            fusion = getattr(self.children.get("fusion"), "model", None)
            written = [Path(p) for p in getattr(fusion, "written_runs", ())]
            if path in written:
                self.context.bur_files = written
        # A legacy folder is what the folder-reading steps read; a run is read as a run.
        self.context.legacy_burst_folder = None if run else path
        self._apply_downstream(skip=("data", "selection", "fusion"))
        self.status = f"Fused bursts adopted by the later steps: {short_address(path)}"
        self.wants_frame = True

    def apply_irf_background_to_mle(self, patterns: dict[str, Any]) -> int:
        """IRF & Background's *Send to MLE*: the patterns go to both MLE steps (now, and when they are opened)."""
        self.context.irf_background_patterns = dict(patterns or {})
        applied = 0
        for role in MLE_ROLES:
            child = self.children.get(role)
            if child is not None:
                applied = max(
                    applied, self._patterns_to_mle(child, self.context.irf_background_patterns)
                )
        return applied or len(patterns or {})

    def _calibrated(self, result: dict) -> None:
        """Data Selection computed what its buffer, IRF and reference dyes give: into the
        workflow's context for every later step, each colour's confocal volume into the setup
        (the G factors were written by the step itself), and the full record into the analysis
        report -- the context, and once there are bursts each measurement's container."""
        self.context.calibration = dict(result or {})
        volumes = {
            colour: {
                k: v
                for k, v in (entry.get("volume") or {}).items()
                if k in ("detector", "D_um2_s", "w0_um", "z0_um", "veff_fl", "tau_d_ms", "s", "N")
            }
            for colour, entry in (result or {}).get("colours", {}).items()
            if entry.get("volume")
        }
        if volumes:
            for colour, volume in volumes.items():
                volume["files"] = list((result["colours"][colour] or {}).get("files") or [])
            self.setup_model.data["confocal_volume"] = volumes
            self.context.channel_settings = self.setup_model.get_settings()
        self._update_report(write=self.context.burst_folder is not None)
        self._apply_downstream(skip=("setup", "data"))
        self.wants_frame = True

    def _update_report(self, write: bool = False) -> None:
        """Rebuild the calibration report of the context; with *write*, put it into every
        measurement's container (on a thread: hashing and writing take a moment)."""
        from chisurf.core.project.links import digest_known, file_digest

        from ..calibration_report import build_report

        data = self.children.get("data")
        if data is None or not (self.context.calibration or self.context.samples):
            return
        applied = dict(getattr(getattr(data, "source", None), "applied_g", {}) or {})
        hand = set(getattr(data, "hand_edited_g", lambda: [])())
        applied = {d: ("edited by hand" if d in hand else g) for d, g in applied.items()}
        # A checksum nobody made yet reads its whole file: on a worker, and the report is
        # completed when it is there. One that is written to the measurements waits for it.
        unread = [] if write else [p for p in self.context.rows() if not digest_known(p)]
        if unread:
            self._digests.start({p: partial(file_digest, p) for p in unread}, name="burst-digests")
            self.wants_frame = True
        try:
            mle = self.children.get("mle")
            shifts = dict(
                getattr(
                    getattr(getattr(mle, "model", None), "session", None), "shift_calibration", {}
                )
                or {}
            )
            self.context.calibration_report = build_report(
                self.context.calibration,
                self.context.rows(),
                self.context.channel_settings,
                estimated=self.context.estimated(),
                applied_g=applied,
                irf_shift=shifts,
                read_files=write,
            )
        except Exception:  # noqa: BLE001 - the calibration is shown all the same
            logging.getLogger(__name__).exception("calibration report")
            return
        if not write or not self.context.raw_files:
            return
        report = dict(self.context.calibration_report)
        sources = dict(getattr(getattr(data, "model", None), "sources", None) or {})
        files = [str(p) for p in self.context.raw_files]
        # the report is the run's: the burst search the later steps read (``m.pto/<run>``)
        from chisurf.plugins.core.formats.analysis_path import split_container_path

        run = (
            split_container_path(self.context.burst_folder)[1] if self.context.burst_folder else ""
        )

        def work() -> None:
            from chisurf.core.project.analysis import container_dir

            from ..calibration_report import write_report

            for path in files:
                try:
                    write_report(path, report, container_dir(sources.get(path, "")), run=run or "")
                except Exception:  # noqa: BLE001 - the report stays in the context
                    logging.getLogger(__name__).exception("writing the calibration report")

        thread = threading.Thread(target=work, name="burst-calibration-report", daemon=True)
        self._background_threads = [t for t in self._background_threads if t.is_alive()]
        self._background_threads.append(thread)
        thread.start()

    def close(self) -> None:
        """Close the steps, after a short wait for what is still being written into the containers."""
        end = time.monotonic() + CLOSE_WAIT_S
        for thread in self._background_threads:
            thread.join(max(0.0, end - time.monotonic()))
        super().close()

    def apply_reference_g(self, values: dict) -> int:
        """Write the reference dye's G factors into the setup's G-Factor column (step 0); returns
        how many detectors changed."""
        detectors = self.setup_model.data.get("detectors") or {}
        changed = 0
        for det, value in (values or {}).items():
            if det in detectors and value and float(value) > 0:
                detectors[det]["g_factor"] = float(value)
                for key in ("g_factor_decay_uuid", "g_factor_calibration_id"):
                    detectors[det].pop(key, None)
                changed += 1
        if changed:
            self.setup_model.changed()
            self.context.channel_settings = self.setup_model.get_settings()
            self._apply_downstream(skip=("data",))
            self.status = "G factor from the reference dye: " + ", ".join(
                f"{d} {float(v):.3f}" for d, v in values.items() if d in detectors
            )
            self.wants_frame = True
        return changed

    # -- the hand-off ------------------------------------------------------------------------------------ #
    def _changed(self, role: str, what: str, value: Any) -> bool:
        """Whether *value* differs from what *role* was last handed as *what* (and remember it)."""
        sig = _signature(value)
        if self._handed.get((role, what)) == sig:
            return False
        self._handed[(role, what)] = sig
        return True

    def _runs(self) -> list[Path]:
        """What the later steps read, one burst run per measurement; the first is what a step that
        takes one run gets (:func:`..workflow_context.analysis_path`)."""
        from chisurf.plugins.core.formats.analysis_path import is_container_path

        first = analysis_path(self.context)
        if first is None:
            return []
        if not is_container_path(first):
            return [first]
        rest = [Path(p) for p in burst_sources(self.context)]
        return [first, *(p for p in rest if p != first and is_container_path(p))]

    def search_outdated(self) -> bool:
        """Whether the setup, the files or the search settings changed since the bursts the later
        steps read were searched (looked up a few times a second at most: it is asked every frame)."""
        if not (self.context.burst_folder or self.context.bur_files):
            return False
        now = time.monotonic()
        if now - self._outdated[0] < 0.3:
            return self._outdated[1]
        selection = self.children.get("selection")
        stored = getattr(selection, "stored_key", None)
        outdated = False
        if (
            selection is not None
            and stored is not None
            and not getattr(selection, "running", False)
        ):
            try:
                outdated = selection.model.search_key() != stored
            except Exception:  # noqa: BLE001 - settings that make no search: nothing to compare
                outdated = True
        self._outdated = (now, outdated)
        return outdated

    def _setup_payload(self) -> dict[str, Any]:
        settings = dict(self.context.channel_settings or {})
        if self.context.setup_name:
            settings["setup_name"] = self.context.setup_name
        return settings

    def _apply_downstream(self, skip: tuple[str, ...] = ()) -> None:
        """Hand the context to every open step but the ones it came from."""
        for role, child in list(self.children.items()):
            if role in skip:
                continue
            try:
                self.on_select(role, child)
            except Exception as exc:  # noqa: BLE001 - one step's hand-off must not stop the others'
                self.status = self._failure(role, exc)

    def _adopt(self, role, child, route, error):
        super()._adopt(role, child, route, error)
        # every step of the pipeline takes its input from the step before: no Input of its own
        made = self.children.get(role)
        for target in step_windows(made) if made is not None else ():
            try:
                target.pipeline = True
            except Exception:  # noqa: BLE001 - a tool without attributes stays as it is
                pass

    def on_select(self, role: str, child) -> None:
        handler = getattr(self, f"_to_{role}", None)
        if callable(handler):
            handler(child)

    def select(self, role: str, retry: bool = False, by_user: bool = True):
        child = super().select(role, retry=retry, by_user=by_user)
        if self.status == "Ready":
            self.status = self._summary_shown = self.summary()
        return child

    def _to_setup(self, child) -> None:
        name = self.context.setup_name
        if name and name != child.selected_setup_name():
            child.select_setup(name)

    def _to_selection(self, child) -> None:
        """All files of 1. Data Selection, kept identical to it (added, removed, reordered)."""
        data = self.children.get("data")
        sources = getattr(getattr(data, "model", None), "sources", None) or {}
        paths = [str(p) for p in self.context.raw_files]
        uids = [sources.get(p, "") for p in paths]
        use = getattr(child, "use_files", None)
        if callable(use):
            use(paths, uids)  # each file's runs go into its workspace dataset's analysis container
        elif paths and not child.model.files:
            child.model.add_paths(self.context.raw_files)
        prefetch = getattr(child, "prefetch", None)
        if callable(prefetch):
            prefetch()  # search ahead now: Next then only writes the bursts

    def _to_fusion(self, child) -> None:
        settings = self.context.channel_settings
        if settings and self._changed("fusion", "setup", settings):
            child.set_channel_settings(settings)
        if child.model.folder_written is None:
            child.model.folder_written = self._on_fused_folder
        folder = self.context.burst_folder
        if folder is not None and str(folder) != str(child.output_folder or ""):
            runs = (
                [canonical_address(r) for r in self._runs()]
                if folder == analysis_path(self.context)
                else []
            )
            if self._changed("fusion", "folder", [str(folder), runs]):
                child.set_folder(canonical_address(folder), runs[1:])

    def _to_two_cde(self, child) -> None:
        settings = self.context.channel_settings
        if settings and self._changed("two_cde", "setup", settings):
            child.model.apply_channel_settings(settings)
        folder = analysis_path(self.context)
        if folder is not None and Path(child.model.folder or "") != Path(folder):
            child.controller.release()  # a computation of the run before is not this run's
            child.model.set_folder(canonical_address(folder))

    def _to_run_step(self, role: str, child) -> None:
        """SVA, cleanup and PDA read the run the burst search (or fusion) wrote, with the workflow's
        setup; a legacy burst folder is not a run, and the step says so."""
        from chisurf.plugins.core.formats.fluorescence import burst_tree

        run = analysis_path(self.context)
        model = getattr(child, "model", None)
        if run is None or model is None:
            return
        if not burst_tree.is_container_path(Path(run)):
            model.status_text = tr(
                "This step reads a run of a measurement container; these bursts are a folder."
            )
            return
        setup = dict(self.context.channel_settings or {}) or None
        new_run = self._changed(role, "run", str(run))
        new_setup = setup is not None and self._changed(role, "setup", setup)
        if new_run or new_setup:
            model.set_run(canonical_address(run), setup)
        if role == "cleanup":
            sva = getattr(self.children.get("variance"), "model", None)
            if sva is not None and callable(getattr(sva, "options", None)):
                model.sva_options = (
                    sva.options()
                )  # SVA computed here is computed as the SVA step would

    def _to_variance(self, child) -> None:
        """BVA and SVA read the run the burst search (or fusion) wrote, with the workflow's setup. A
        legacy burst folder is taken too: BVA reads it, SVA says it needs a container run."""
        run = analysis_path(self.context)
        model = getattr(child, "model", None)
        if run is None or model is None:
            return
        setup = dict(self.context.channel_settings or {}) or None
        new_run = self._changed("variance", "run", str(run))
        new_setup = setup is not None and self._changed("variance", "setup", setup)
        if new_run or new_setup:
            model.set_run(canonical_address(run), setup)
            # computed on arrival, as BVA and 2CDE always were: its classes are there for the
            # browser, ndX and the recipe without a click
            if model.can_run() is None and not model.running:
                model.run()

    def _to_cleanup(self, child) -> None:
        self._to_run_step("cleanup", child)

    def _to_mle(self, child) -> None:
        role = child_role(self, child)
        bursts = [str(p) for p in self.context.bur_files or ()]
        settings = self.context.channel_settings
        patterns = self.context.irf_background_patterns
        take = getattr(child, "take_bursts", None)
        selection = self.children.get("selection")
        if (
            bursts
            and getattr(child, "ahead_key", None) is not None
            and child.ahead_key == getattr(selection, "stored_key", None)
            and self._changed(role, "bursts", bursts)
        ):
            # Next stored the bursts this step prepared (and fitted) ahead: that state becomes
            # the run's, its lifetimes are written into it -- nothing is read or fitted again
            self._handed[(role, "bursts")] = _signature(bursts)
            if settings:
                self._handed[(role, "setup")] = _signature(settings)
            prepare_from, references = self._mle_preparation(role, patterns)
            child.attach_ahead(self.context.bur_files, settings, prepare_from, references)
            if patterns:
                self._resync.add(role)
            return
        if (
            bursts
            and callable(take)
            and (
                # no bursts on show yet, and none on their way: a hand-over queued or running (the
                # bursts prepared ahead, attached once that job ends) is not taken a second time --
                # that read, prepared and fitted the same bursts again (~70 s for 22 000 bursts)
                (not child.model.session.bur_files and not getattr(child, "pending", False))
                or self._changed(role, "bursts", bursts)
            )
        ):
            # A new search is a new analysis: the step drops the previous bursts and their
            # lifetimes and takes the new run (``m.pto/<run> (2)``) -- never fits stale bursts.
            # In the step's background job, setup and IRF / background preparation included.
            self._handed[(role, "bursts")] = _signature(bursts)
            if settings:
                self._handed[(role, "setup")] = _signature(settings)
            prepare_from = ()
            references = self.context.references()
            if not patterns and self.context.raw_files:
                self._handed[(role, "prepared")] = _signature(
                    [str(self.context.burst_folder), references]
                )
                prepare_from = self.context.raw_files  # measured buffer / scatter, else estimated
            take(self.context.bur_files, settings, prepare_from, references)
            if patterns:
                self._resync.add(role)  # the patterns go in once the bursts are there
            return
        if getattr(child, "pending", False):
            self._resync.add(role)  # the hand-over is running: what changed meanwhile follows it
            return
        # The workflow's setup is the authority: a container may carry the setup of
        # the search that wrote it, so this goes to the session AFTER the files.
        refit = False
        if settings and self._changed(role, "setup", settings):
            refit = bool(getattr(child.model, "burst_results", None))
            child.model.set_setup(settings)
        if patterns and self._changed(role, "patterns", id(patterns)):
            self._patterns_to_mle(child, patterns)
        elif (
            child.model.session.bur_files
            and self.context.raw_files
            and self._changed(
                role, "prepared", [str(self.context.burst_folder), self.context.references()]
            )
        ):
            prepare = getattr(child, "prepare", None)
            if callable(prepare):
                # the IRF / buffer / reference dyes of Data Selection, else those beside the data
                prepare(self.context.raw_files, self.context.references())
        if refit:
            run = getattr(child, "run_step", None)
            if callable(run):
                run()  # a fitted batch must be recomputed with the new setup, after preparation

    _to_segment_mle = _to_mle

    def _mle_preparation(self, role: str, patterns) -> tuple:
        """``(prepare_from, references)`` of a hand-over to Burst MLE: the measurements whose
        buffer / scatter / reference dyes give its IRF and background (none when step 0's
        patterns come instead)."""
        references = self.context.references()
        if patterns or not self.context.raw_files:
            return (), references
        self._handed[(role, "prepared")] = _signature([str(self.context.burst_folder), references])
        return self.context.raw_files, references

    def _mle_ahead(self) -> None:
        """Burst MLE runs ahead of Next: as soon as Burst Selection's search ahead has found the
        bursts (in memory, not stored), the MLE step prepares their IRF, background and shift
        calibration and fits them in the background (:meth:`take_ahead` of its app); a change of
        the search settings drops that and starts on the new bursts. Next stores the bursts and
        hands the prepared state over to the run (:meth:`_to_mle`). Only in the pipeline, only
        before the first store, and only with every photon file's table in this process."""
        selection = self.children.get("selection")
        ahead = getattr(selection, "ahead_bursts", None)
        if not callable(ahead) or not any(tool["role"] == "mle" for tool in self.tools):
            return  # a pipeline without Burst MLE (the ALEX suite) has nothing to run ahead
        found = ahead()
        mle = self.children.get("mle")
        if found is None:
            if mle is not None and getattr(mle, "ahead_key", None) not in (
                None,
                getattr(selection, "stored_key", None),
            ):
                mle.drop_ahead()  # its settings were changed (or nothing is found yet)
            return
        key, tables = found
        if mle is None:
            mle = self.ensure_child("mle")
        if mle is None or not callable(getattr(mle, "take_ahead", None)) or mle.ahead_key == key:
            return
        if not tables or any(t is None for t in tables.values()):
            return
        settings = self.context.channel_settings
        prepare_from, references = (
            (self.context.raw_files, self.context.references())
            if self.context.raw_files and not self.context.irf_background_patterns
            else ((), self.context.references())
        )
        mle.take_ahead(tables, key, settings, prepare_from, references)
        self.wants_frame = True

    def _to_more(self, child) -> None:
        """The recipe as the steps are set now (each time the step opens or an earlier one changes)."""
        if not getattr(child, "running", False):
            child.refresh_recipe()

    @staticmethod
    def _patterns_to_mle(child, patterns: dict[str, Any]) -> int:
        """Per-detector IRF / background into an MLE step's session (what its fit reads), then refit."""
        import numpy as np

        session = child.model.session
        count = 0
        for det, pattern in (patterns or {}).items():
            try:
                session.irf_np[det] = np.asarray(pattern["irf"], dtype=float)
                session.bg_np[det] = np.asarray(pattern["bg"], dtype=float)
            except (KeyError, TypeError, ValueError):
                continue
            count += 1
        if count and session.decay is not None:
            try:
                child.model.refit()
            except Exception as exc:  # noqa: BLE001 - the patterns are in place; the step shows why it cannot fit
                child.model.status_text = f"IRF / background received; refit failed: {exc}"
        child.model.notify("patterns")
        return count

    def _to_h2mm(self, child) -> None:
        folder = analysis_path(self.context)
        context = {}
        if folder is not None:
            context["burst_folder"] = canonical_address(folder)
        if _working(child):
            # A finished fit brings the state it started with back: it is stopped, and the step
            # takes the new bursts once it is.
            if self._handed.get(("h2mm", "context")) != _signature(context):
                child.model.stop()
                self._waiting.add("h2mm")
            return
        if self._changed("h2mm", "context", context):
            child.model.apply_workflow_context(context)

    def _to_browser(self, child) -> None:
        folder = analysis_path(self.context)
        if folder is None:
            return
        if child.controller is not None and child.controller.running:
            self._waiting.add("browser")
            return
        if self._changed("browser", "folder", str(folder)):
            child.load_folder(folder)

    def _to_burst_fcs(self, child) -> None:
        folder = self.context.burst_folder
        if folder is None:
            return
        if child.controller.running:
            self._waiting.add("burst_fcs")
            return
        runs = (
            [canonical_address(r) for r in self._runs()]
            if folder == analysis_path(self.context)
            else []
        )
        if self._changed("burst_fcs", "runs", runs or [canonical_address(folder)]):
            # new bursts are new inputs: the previous ones and their curves go
            if child.controller.files:
                child.controller.clear()
            child.controller.add_files(runs or [canonical_address(folder)])

    def _to_burst_gs(self, child) -> None:
        settings = self.context.channel_settings
        if settings and self._changed("burst_gs", "setup", settings):
            child.model.apply_channel_settings(settings)
        # The run the later steps read (a fused run after Fusion), as the workspace hands it.
        run = analysis_path(self.context)
        if (
            run is not None
            and child.controller is not None
            and self._changed("burst_gs", "run", str(run))
        ):
            child.controller.set_run(canonical_address(run))

    def _to_accurate_fret(self, child) -> None:
        from chisurf.plugins.core.formats.fluorescence import burst_tree

        sources = burst_sources(self.context)
        if not sources:
            return
        first = Path(sources[0])
        if not (first.is_file() or burst_tree.is_container_path(first)):
            return
        if child.controller.running:
            # Not dropped: the hand-off happens once per arrival, and a busy step (reading its dye
            # catalogue) would otherwise lose the run for good. Taken up once it is idle (render).
            self._pending_table = canonical_address(first)
            return
        table = canonical_address(first)
        if self._changed("accurate_fret", "table", table):
            child.controller.load(table)

    def _take_pending_table(self) -> None:
        """Load the burst run Accurate FRET was handed while it was busy, once it is idle."""
        child = self.children.get("accurate_fret")
        if not self._pending_table or child is None or child.controller.running:
            return
        table, self._pending_table = self._pending_table, ""
        if self._changed("accurate_fret", "table", table):
            child.controller.load(table)

    def _hand_to_waiting(self) -> None:
        """Hand the context to the steps that were busy when it changed and are idle now."""
        for role in list(self._waiting):
            child = self.children.get(role)
            if _working(child):
                self.wants_frame = True
                continue
            self._waiting.discard(role)
            if child is None:
                continue
            try:
                self.on_select(role, child)
            except Exception as exc:  # noqa: BLE001 - shown in the status line
                self.status = self._failure(role, exc)

    def _to_background(self, child) -> None:
        controller = child.controller
        if controller is None:
            return
        if controller.running:
            self._waiting.add("background")
            return
        paths = [str(p) for p in self.context.raw_files]
        if paths and (self._changed("background", "files", paths) or not child.model.files):
            # each file's rates go into its workspace dataset's analysis container, where ndX
            # reads them (Bg_G|G, Bg_R|G, Bg_R|R), never beside the photons
            data = self.children.get("data")
            sources = getattr(getattr(data, "model", None), "sources", None) or {}
            for path in [p for p in child.model.files if p not in paths]:
                controller.remove_file(path)
            controller.take_photons(paths, [sources.get(p, "") for p in paths])
        # Compute on arrival: nothing is asked that the data cannot answer.
        reason = getattr(child.model, "can_estimate", lambda: None)()
        channels = {
            name: [(info or {}).get("chs"), (info or {}).get("micro_time_ranges")]
            for name, info in getattr(child.model, "_channels", dict)().items()
        }
        # Rates of other files or detectors are not this measurement's, and each burst run has its
        # own (the photons around its bursts): a new search or a fusion is estimated again.
        runs = [str(r) for r in self.context.bur_files]
        new = self._changed("background", "input", [list(child.model.files), channels, runs])
        if (new or not getattr(child.model, "diagnostics", None)) and reason is None:
            controller.run()
        elif reason is not None:
            # A refusal is a state the user has to be able to act on: dropping it
            # here left the step opened with a permanently blank plot and no
            # reason anywhere (the ALEX-on-pre-converted-data bug).
            child.model.status = reason
            controller.status = reason
            self.status = reason

    def _to_irf_bg(self, child) -> None:
        controller = child.controller
        if controller is None:
            return
        paths = [str(p) for p in self.context.raw_files]
        if not paths:
            return
        if getattr(controller, "running", False):
            self._waiting.add("irf_bg")
            return
        reading = (self.context.channel_settings or {}).get("tttr_reading") or {}
        binning = max(1, int(reading.get("micro_time_binning") or 1))
        if self._changed("irf_bg", "binning", binning):
            # The MLE steps fit at the setup's binning: patterns of another one have another length.
            child.model.micro_time_binning = binning
        if self._changed("irf_bg", "files", paths) or not child.model.files:
            if child.model.files:
                child.model.clear()  # the patterns of the files before
            controller.add_files(paths)

    # -- the rail ------------------------------------------------------------------------------------------ #
    def panel_enabled(self, role: str) -> bool:
        """The steps open in order: Burst Selection once there are files, everything that reads
        bursts (MLE, BVA, 2CDE, Fusion, H2MM and the burst side tools) once the bursts are there."""
        if role in NEEDS_BURSTS:
            return self.step_done("selection")
        if role in NEEDS_FILES:
            return bool(self.context.raw_files)
        if role == "more":
            return self.step_done("selection") and self.step_done("mle")
        return True

    def disabled_reason(self, role: str) -> str:
        if role in NEEDS_BURSTS:
            return tr("Run {step} first: this step reads its bursts.").format(
                step=self._step_name("selection")
            )
        if role in NEEDS_FILES:
            return tr("Add the measurements in {step} first.").format(step=self._step_name("data"))
        if role == "more":
            return tr("Run {step} first: more samples are processed as the first data was.").format(
                step=self._step_name("mle")
            )
        return super().disabled_reason(role)

    def step_done(self, role: str) -> bool:
        """Whether a step has done its work (its rail row gets a check)."""
        ctx = self.context
        child = self.children.get(role)
        model = getattr(child, "model", None)
        if role == "setup":
            return bool(ctx.setup_name or (ctx.channel_settings or {}).get("detectors"))
        if role == "data":
            return bool(ctx.raw_files)
        if role == "selection":
            return (ctx.burst_folder is not None or bool(ctx.bur_files)) and not self._no_bursts
        if role == "fusion":
            return self._fused_folder is not None
        if role == "two_cde":
            return getattr(model, "df", None) is not None
        if role in RUN_STEPS or role in ("h2mm", "accurate_fret"):
            return getattr(model, "result", None) is not None
        if role in ("background", "irf_bg"):
            return bool(getattr(model, "has_results", lambda: False)())
        if role == "burst_gs":
            return getattr(model, "analysis", None) is not None
        if role == "burst_fcs":
            return bool(getattr(getattr(child, "controller", None), "has_curves", False))
        if role == "mle":
            return bool(
                getattr(model, "burst_results", None) and getattr(model, "results_written", False)
            )
        if role == "more":
            return bool(getattr(child, "done_count", lambda: 0)())
        return False

    def badge(self, role: str) -> str:
        """What a rail row shows behind its name: a check once the step is done (the number of files of
        the data step), a dot where a step could run now."""
        ctx = self.context
        if role == "data" and ctx.raw_files:
            return f"✓ ({len(ctx.raw_files)})"
        if role == "more" and self.step_done("more"):
            return f"✓ ({self.children['more'].done_count()})"
        if role == "selection" and self.search_outdated():
            return "•"  # its bursts are those of the setup, files or settings before
        if self.step_done(role):
            return "✓"
        if role in ("variance", "two_cde", "mle", "h2mm") and self.step_done("selection"):
            return "•"
        return ""

    def finish_ready(self) -> bool:
        """The last required step (Burst MLE) has its lifetimes."""
        return self.step_done("mle")

    def show_finish(self) -> bool:
        return bool(self.context.bur_files) or self.finish_ready()

    def finish_message(self) -> str:
        return (
            "Close Burst Analysis? The bursts and every result are kept in the measurements' "
            "containers of the project."
        )

    def _finish_busy(self) -> bool:
        return (
            self._pending_next
            or self.fast_forwarding
            or bool(self._resync)
            or bool(self._waiting)
            or any(t.is_alive() for t in self._background_threads)
            or any(
                getattr(target, attr, False) is True
                for child in self.children.values()
                for target in (
                    child,
                    getattr(child, "job", None),
                    getattr(child, "controller", None),
                    getattr(child, "model", None),
                )
                if target is not None
                for attr in ("pending", "running", "busy")
            )
        )

    def finish(self) -> None:
        """Fit and store the lifetime results before closing the workflow."""
        self._finish_requested = True
        self._finish_started = False
        self._advance_finish()

    def _advance_finish(self) -> None:
        if not getattr(self, "_finish_requested", False):
            return
        if self.finish_ready():
            if not self._finish_busy():
                self._finish_requested = False
                self.close_requested = True
            self.request_frame()
            return
        child = self.children.get("mle")
        if child is None:
            self.select("mle", by_user=False)
            child = self.children.get("mle")
            if child is None:
                self.request_frame()
                return
        if not self._finish_started:
            self._to_mle(child)
            self._finish_started = bool(child.run_step())
            if not self._finish_started:
                self._finish_requested = False
                self.status = getattr(
                    child.model, "status_text", "Could not start lifetime fitting."
                )
                self.request_frame()
                return
            self.status = "Fitting and storing burst lifetimes before finishing…"
        elif not getattr(child, "pending", False):
            self._finish_requested = False
            error = getattr(getattr(child, "job", None), "error", "")
            self.status = error or getattr(
                child.model, "status_text", "Lifetime results were not stored."
            )
        self.request_frame()

    def _run_in_background(self) -> None:
        """Once the bursts are there: the background is estimated (in either mode) and stored in
        each measurement's container, so ndX and the accurate-FRET correction open with measured
        Bg_G|G / Bg_R|G / Bg_R|R; in Simple mode the steps not shown (BVA, 2CDE) run with their
        defaults too, so their results exist for the browser and the export."""
        self._estimate_background()
        if self.advanced or self._no_bursts or not self._runs():
            return
        for role in ("variance", "two_cde"):
            try:
                child = self.ensure_child(role)
                if child is None or self.step_done(role):
                    continue
                self.on_select(role, child)  # the variance computes on arrival
                if role == "two_cde" and not child.controller.running and not child.model.can_run():
                    self._start_two_cde(child.controller)
            except Exception as exc:  # noqa: BLE001 - a background check must not stop the pipeline
                self.status = self._failure(role, exc)

    @staticmethod
    def _start_two_cde(controller) -> None:
        """2CDE in a task process of its own, else as the step itself computes it."""
        from . import background_tasks

        try:
            if background_tasks.start_two_cde(controller):
                return
        except Exception:  # noqa: BLE001 - computed by the step itself instead
            logging.getLogger(__name__).exception("two_cde: no background task")
        controller.run(force=True, explicit=False)

    def _follow_runs(self) -> None:
        """The steps that store a result beside each burst run work on the first measurement. Once
        it has a new result there, the other measurements get the same analysis with the settings
        that result was computed with, in the background: a data set of several files is analysed
        whole, however the step was run."""
        for role in FOLLOWED_STEPS:
            model = getattr(self.children.get(role), "model", None)
            result = getattr(model, "df" if role == "two_cde" else "result", None)
            if result is None or self._followed.get(role) is result:
                continue
            runs = self._runs()
            read = getattr(model, "folder" if role == "two_cde" else "run_path", "")
            if not runs or canonical_address(runs[0]) != canonical_address(read):
                continue  # a result of other bursts: theirs comes
            self._followed[role] = result
            others = runs[1:]
            compute = self._follower(role, model) if others else None
            if compute is None:
                continue
            thread = threading.Thread(
                target=self._follow, args=(role, result, others, compute), daemon=True
            )
            thread.name = f"{role}-other-measurements"
            self._background_threads = [t for t in self._background_threads if t.is_alive()]
            self._background_threads.append(thread)
            thread.start()
        if self._follow_errors:
            self.status = self._follow_errors.pop(0)
        if any(t.is_alive() for t in self._background_threads):
            self.wants_frame = True

    @staticmethod
    def _follower(role: str, model):
        """``compute(run)``: *role*'s analysis of another run, as its present result was computed."""
        if role == "two_cde":
            settings = getattr(model, "computed_settings", None)
            if settings is None:
                return None

            def two_cde(run: Path) -> None:
                from ..more_samples import _stamp_args
                from . import background_tasks

                task = background_tasks.pool().submit(
                    background_tasks.two_cde_task,
                    canonical_address(run),
                    settings,
                    *_stamp_args(role, run, settings),
                )
                note = task.result()[2]
                if note:
                    raise RuntimeError(note.strip(" ()"))

            return two_cde
        return getattr(model, "compute_other", None)

    def _follow(self, role: str, result: Any, runs: list[Path], compute) -> None:
        """:meth:`_follow_runs`'s thread: *runs* one after the other, until a newer result
        replaces the one they follow."""
        from chisurf.core.project.analysis import container_changed

        for run in runs:
            if self._followed.get(role) is not result:
                return
            try:
                compute(run)
                container_changed(run)
            except Exception as exc:  # noqa: BLE001 - one measurement must not stop the rest
                logging.getLogger(__name__).warning("%s failed for %s: %s", role, run, exc)
                self._follow_errors.append(self._failure(role, exc, run.parent.name))

    def _estimate_background(self) -> None:
        """Run the Background step on the files (it computes on arrival and writes the rates into
        the containers), unless it already has a result."""
        try:
            child = self.ensure_child("background")
            if child is not None:
                self.on_select("background", child)
        except Exception as exc:  # noqa: BLE001 - a missing estimate must not stop the pipeline
            logging.getLogger(__name__).exception("background estimate")
            self.status = self._failure("background", exc)

    def summary(self, width: float = 1200.0) -> str:
        """The status line: the setup, the files and the bursts the later steps read (shorter when narrow, so it
        stays clear of Back / Next)."""
        ctx = self.context
        defined = bool((ctx.channel_settings or {}).get("detectors"))
        name = ctx.setup_name or (tr("not saved yet") if defined else tr("none"))
        count = len(ctx.raw_files)
        parts = [tr("Setup: {name}").format(name=name)]
        parts.append(
            tr("no measurement")
            if not count
            else tr("1 measurement")
            if count == 1
            else tr("{n} measurements").format(n=count)
        )
        if ctx.burst_folder is not None:
            folder = Path(ctx.burst_folder)
            # a run of a container reads "m000.pto/<run>": which measurement, which analysis
            shown = (
                f"{folder.parent.name}/{folder.name}"
                if folder.parent.suffix == ".pto"
                else folder.name
            )
            parts.append(f"bursts: {shown}" if width >= 1000 else "bursts ready")
            count = len(ctx.bur_files)
            # these two stand alone: behind the setup and the files their end, which says what to
            # do, is cut off in a window of usual width
            if self._no_bursts:
                return tr("No bursts found: lower the threshold or the minimum photons per burst")
            if self.search_outdated():
                return tr("Setup, files or search settings changed: run {step} again").format(
                    step=self._step_name("selection")
                )
            if self._without_bursts and self.selected in NEEDS_BURSTS:
                files = ", ".join(self._without_bursts)
                parts.append(tr("left out, no bursts: {files}").format(files=files))
            elif count > 1 and self.selected in ONE_RUN_STEPS:
                parts.append(tr("this step reads the first of {n} measurements").format(n=count))
        return " · ".join(parts)

    def export_settings(self):
        """Keep workflow sources, provenance and measured patterns beside child UI state."""
        state = super().export_settings()
        payload = self.context.to_payload()
        payload["irf_background_patterns"] = self.context.irf_background_patterns
        state["workflow"] = json.loads(json.dumps(payload, default=lambda value: value.tolist()))
        state["fusion_source"] = str(self._fusion_source) if self._fusion_source else None
        state["fused_folder"] = str(self._fused_folder) if self._fused_folder else None
        state["no_bursts"] = self._no_bursts
        state["without_bursts"] = list(self._without_bursts)
        return state

    def restore_settings(self, state):
        """Restore workflow authority before reconnecting saved child views."""
        from dataclasses import fields

        state = state or {}
        payload = dict(state.get("workflow") or {})
        if payload:
            for key in ("raw_files", "bur_files"):
                payload[key] = [Path(path) for path in payload.get(key, [])]
            if payload.get("burst_folder") is not None:
                payload["burst_folder"] = Path(payload["burst_folder"])
            if not payload.get("raw_files"):
                # Opened without its measurements (a new Burst Analysis): nothing of the last
                # run may come back -- no bursts, no fused run, no IRF -- only the settings.
                for key in (
                    "bur_files",
                    "burst_folder",
                    "legacy_burst_folder",
                    "irf_background_patterns",
                ):
                    payload.pop(key, None)
                state = {
                    k: v for k, v in state.items() if k not in ("fusion_source", "fused_folder")
                }
            names = {field.name for field in fields(BurstWorkflowContext)}
            self.context = BurstWorkflowContext(
                **{key: value for key, value in payload.items() if key in names}
            )
        self._fusion_source = Path(state["fusion_source"]) if state.get("fusion_source") else None
        self._fused_folder = Path(state["fused_folder"]) if state.get("fused_folder") else None
        with_files = bool(self.context.raw_files)
        self._no_bursts = with_files and bool(state.get("no_bursts"))
        self._without_bursts = list(state.get("without_bursts") or []) if with_files else []
        super().restore_settings(state)
        if self.context.raw_files:
            # files restored, an unsaved setup not: the library's last used one (else a proposal)
            self._propose_setup_from_first_file()
        self.context.channel_settings = self.setup_model.get_settings()
        self.context.setup_name = self.setup_model.current_name
        if not self.context.raw_files and not self.context.bur_files and self.selected != "setup":
            # restored without its data (the shell's reopen): the workflow starts at its first step
            self.select("setup", by_user=False)

    def render(self):
        if self.status == getattr(self, "_summary_shown", None) or self.status == "Ready":
            from emtk import im

            self.status = self._summary_shown = self.summary(float(im.get_main_viewport().size[0]))
        # A step whose hand-over still ran when the context changed again (the G of a reference dye
        # added after Burst MLE opened) takes what changed once it is free -- the step on screen
        # too: its own frame polls its job, so the loop below never did, and the G stayed 1.
        try:
            self._mle_ahead()
        except Exception as exc:  # noqa: BLE001 - the step prepares at Next as before
            self.status = self._failure("mle", exc)
        self._take_pending_table()
        self._hand_to_waiting()
        self._follow_runs()
        self.collect_proposal()
        self.collect_example()
        if self._digests.busy:
            self.wants_frame = True
            if self._digests.collect() is not None:
                self._update_report()
        for role in RUN_STEPS:
            child = self.children.get(role)
            if (
                child is not None
                and role != self.selected
                and getattr(child, "model", None) is not None
            ):
                if child.model.poll() or child.model.running:
                    self.wants_frame = True  # its result lands while another step is on screen
        for role in [r for r in self._resync if r == self.selected]:
            child = self.children.get(role)
            if child is not None and not getattr(child, "pending", False):
                self._resync.discard(role)
                try:
                    self._to_mle(child)
                except Exception as exc:  # noqa: BLE001 - shown in the status line
                    self.status = self._failure(role, exc)
        # A step that runs without being shown (BVA, 2CDE in Simple) is never drawn, so its own
        # frame never collects its result: the hub polls it until it is done.
        for role, child in list(self.children.items()):
            if role == self.selected:
                continue
            if role == "more":
                # its samples finish (and enter the workspace) while another step is on screen
                try:
                    child.poll()
                except Exception as exc:  # noqa: BLE001 - shown in the status line
                    self.status = self._failure("more", exc)
                if child.running:
                    self.wants_frame = True
                continue
            if role == "data":
                # its calibration runs (and is collected) while another step is on screen
                poll = getattr(child, "poll_calibration", None)
                if callable(poll):
                    try:
                        poll()
                    except Exception as exc:  # noqa: BLE001 - shown in the status line
                        self.status = self._failure("data", exc)
                continue
            controller = getattr(child, "controller", None)
            if controller is not None and getattr(controller, "running", False):
                poll = getattr(controller, "poll", None)
                if callable(poll):
                    try:
                        poll()
                    except Exception as exc:  # noqa: BLE001 - shown in the status line
                        self.status = self._failure(role, exc)
                self.wants_frame = True
            # A search or a fit (H2MM) can end while another step is on screen: collected here, else
            # it stays busy until its step is opened again, and Finish waits for it for ever.
            if role == "selection":
                if getattr(child, "running", False):
                    child.collect()
                    self.wants_frame = True
                continue
            job = getattr(child, "job", None)
            if role not in MLE_ROLES and isinstance(job, SnapshotJob) and job.busy:
                job.poll()
                self.wants_frame = True
            # MLE prepares the new bursts (references, IRF / background) as soon as they come,
            # also while another step is on screen; its job's poll is all its frame does with it.
            job = getattr(child, "job", None) if role in MLE_ROLES else None
            if job is not None and (getattr(child, "pending", False) or role in self._resync):
                try:
                    job.poll()
                    waiting = getattr(child, "_fit_if_waiting", None)
                    if callable(waiting):
                        waiting()  # the next queued job, or the fit Next asked for
                    if role in self._resync and not getattr(child, "pending", False):
                        self._resync.discard(role)
                        self._to_mle(child)
                except Exception as exc:  # noqa: BLE001 - shown in the status line
                    self.status = self._failure(role, exc)
                self.wants_frame = True
        for panel in self.tools:
            base = self._base_names.get(panel["role"], panel["name"])
            badge = self.badge(panel["role"])
            panel["name"] = f"{base} {badge}" if badge else base
        self._advance_finish()
        super().render()


def _search_run(model) -> str | None:
    """The run a burst search's results are named by -- what the search names its own run, and
    its legacy folder was called (``sliding_window_All 0.1500#60``). Without a name the bursts
    would land at a container's top level, where a run is listed under another name than the one
    it is read by, and every later step finds no burst table."""
    from chisurf.plugins.burst.burst_selection.api.selection import legacy_output_folder_name

    try:
        return legacy_output_folder_name(model.analysis_settings())
    except Exception:  # noqa: BLE001 - a model without settings hands an unnamed run on
        return None


def _working(child) -> bool:
    """Whether a step's controller or job is computing."""
    return bool(
        getattr(getattr(child, "controller", None), "running", False)
        or getattr(getattr(child, "job", None), "busy", False)
    )


def child_role(hub: BurstAnalysisHubApp, child) -> str:
    """The role a child app is open under."""
    return next((role for role, c in hub.children.items() if c is child), "")


def create_app(**kwargs) -> BurstAnalysisHubApp:
    """Factory named by ``entrypoints.emtk``."""
    from chisurf.emtk.i18n import install

    install()
    return BurstAnalysisHubApp(**kwargs)


make_app = create_app

__all__ = ["STEPS", "BurstAnalysisHubApp", "create_app", "make_app"]


def receive_photons(app, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``photons``): the photon streams
    ``payload["files"]`` of the Datasets workspace become the workflow's data (its Data step).

    *app* is the hub (*Open in…*) or its Data step (the step's own Input section)."""
    from chisurf.core.plugin.workspace_input import read_address

    files = payload.get("files") or []
    files = files if isinstance(files, list) else [files]
    paths = [read_address(str(f)) for f in files]
    data = app
    if hasattr(app, "children") and hasattr(app, "select"):
        # step 4 open: the photons are further samples, processed with the first data's recipe
        role = "more" if app.selected == "more" and app.children.get("more") is not None else "data"
        app.select(role)
        data = app.children.get(role)
    if data is None:
        raise RuntimeError("the burst analysis has no Data step to take photon streams")
    if not data.take_photons(paths, list(payload.get("datasets") or [])):
        if not {str(p) for p in paths} & {str(p) for p in data._paths()}:
            raise ValueError("nothing new to add (already listed, or not a photon stream)")


def receive_setup(app, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``setup``): the detector setup
    ``payload["setup_file"]`` of the Datasets workspace is loaded into the Setup step.

    *app* is the hub (*Open in…*) or its Setup step (the step's own Input section)."""
    from chisurf.core.plugin.workspace_input import read_address

    path = read_address(str(payload["setup_file"]))
    step = app
    if hasattr(app, "children") and hasattr(app, "select"):
        app.select("setup")
        step = app.children.get("setup")
    if step is None or not step.take_setup(path):
        raise ValueError(f"{path} is not a detector setup the editor reads")
