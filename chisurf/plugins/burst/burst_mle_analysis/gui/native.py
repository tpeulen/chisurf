"""The emtk burst-MLE app over :class:`MleViewModel` (cards ML2 to ML5).

Files, detector window, IRF settings and the fit-parameter table are the spec ``mle_native.view.json`` (the files and the
parameters as ``data_table`` sections); the detector definition is the shared one-page detector editor; the decay fit,
the lifetime table and the inspected burst draw only what the engine computed, or say there is none.
Auto IRF/background and the batch over every burst run on a snapshot through ``SnapshotJob``.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
from emtk import im, implot
from emtk import style as _style
from emtk.app import ImApp
from emtk.docking import DockManager, Region, Split
from emtk.im_core import get_current_context
from emtk.view_form import FormState, draw_form, draw_sections
from emtk.widgets.view_spec import load_view_spec

from chisurf.core.plugin.handoff import HandoffRefused
from chisurf.core.plugin.workspace_input import read_address
from chisurf.core.registry import catalog
from chisurf.core.support.i18n import tr
from chisurf.core.support.messages import error_line, plain_message
from chisurf.emtk.channel_definition import ChannelDefinitionWidget
from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow, TourTarget
from chisurf.emtk.jobs import SnapshotJob
from chisurf.plugins.emtk_layout import (
    LabelColumn,
    action_caption,
    button_row,
    cap_widths,
    labelled,
    tool_header,
    window_size,
)

from .. import engine
from . import fit_view
from .model import MleViewModel

HERE = Path(__file__).parent
#: The decay plot's highlighted ranges: the fit window, and the IRF range the IRF clip keeps.
FIT_FILL = (90, 170, 90, 50)
IRF_FILL = (220, 150, 60, 50)
DECAY_TOOLTIP = tr(
    "Drag the green lines to set the fit window (in either half); the decay is fitted again when "
    "a line is let go. Orange: where the IRF is. Background (fit): what the model adds as "
    "background (gamma of the window's photons) -- flat at the burst decay's own floor before the "
    "prompt (dark counts, afterpulsing, uncorrelated light), plus the scatter."
)
WRES_TOOLTIP = tr(
    "(data - model) / sigma in the fit window of each half, sigma = sqrt(model) (the Poisson noise "
    "the model expects; sqrt(data) where the model is zero). Scattered about zero within +-2 for a "
    "good fit; χ²ᵣ = sum of squares / (bins - free parameters), about 1."
)
#: First id of the decay plot's drag lines (fit window and IRF range, both halves).
DRAG_IDS = 720


def _pipeline_drop(section: dict) -> bool:
    """A part of the spec the pipeline step does without: its bursts are Burst Selection's (no file
    list) and the models it cannot offer are not worth a line each."""
    if section.get("type") == "info" and section.get("source") == "model_availability":
        return True
    options = section.get("options") or {}
    return section.get("type") == "custom" and options.get("source") == "file_rows"


def _without_attrs(section: dict, attrs: set) -> dict:
    """*section* with no field (at any depth) bound to one of *attrs*."""
    if not isinstance(section.get("sections"), list):
        return section
    return dict(
        section,
        sections=[
            _without_attrs(s, attrs) for s in section["sections"] if s.get("attr") not in attrs
        ],
    )


def pipeline_sections(sections: list) -> list:
    """*sections* for the pipeline step: without :func:`_pipeline_drop`'s parts; the files panel,
    left with the fit model alone, is called that."""
    out = []
    for section in sections:
        if _pipeline_drop(section):
            continue
        if isinstance(section.get("sections"), list):
            section = dict(section, sections=pipeline_sections(section["sections"]))
            if section.get("title") == "Burst files":
                section["title"] = "Lifetime model"
                section["description"] = "The fit model of every detector's burst fit."
        out.append(section)
    return out


class MleNativeApp(TourTarget, ImApp):
    """Immediate-mode burst-MLE app: files, detector editor, settings, fit, batch, plots."""

    DIALOGS = {
        "save_settings": ("Save burst-MLE settings", "save", [("JSON", ["*.json"])]),
    }

    def __init__(self, model: MleViewModel | None = None) -> None:
        self.model = model or MleViewModel()
        self.job = SnapshotJob(self.model)
        self.item_rects: dict[str, tuple[float, float, float, float]] = {}
        self.form = FormState()
        primary = json.loads((HERE / "mle_native.view.json").read_text(encoding="utf-8"))
        self.window_size = window_size(primary, (1100, 720))
        spec = load_view_spec(str(HERE / "mle_native.view.json"))
        sections = spec["sections"]
        self.sections = [
            s
            for s in sections
            if s.get("title")
            not in ("Burst", "Burst lifetimes", "IRF from", "Measured IRF and background")
        ]
        self.pattern_sections = [
            s for s in sections if s.get("title") == "Measured IRF and background"
        ]
        self.irf_sections = [s for s in sections if s.get("title") == "IRF from"]
        for s in self.irf_sections:
            s["collapsed"] = False
        self.burst_sections = [s for s in sections if s.get("title") == "Burst"]
        self.tables = [s for s in sections if s.get("type") == "table"]
        for table in self.tables:
            table["height"] = 90
        cap_widths(self.sections + self.burst_sections + self.irf_sections + self.pattern_sections)
        self.labels = LabelColumn()
        #: The Decay and fit panel: the weighted residuals in a strip over the decay, one x axis.
        from chisurf.emtk.residual_plot import ResidualPlot

        self._decay_view = ResidualPlot("mle_decay", fraction=0.22)
        self._measured = False
        self.dialog = None
        self.dialog_action = ""
        self._dialog_window: Any = None
        self._editor_read_only_before_job: bool | None = None

        # The inputs come from the Datasets workspace: the burst runs, and measured IRF and
        # background photon streams, each its own generated Input section (manifest ``accepts``).
        from chisurf.plugins.burst.workspace_io import NamedWorkspaceInput, input_spec

        manifest = HERE.parent / "manifest.json"
        self.inputs = {
            name: (
                NamedWorkspaceInput("burst_mle_analysis", name, app=self),
                input_spec(manifest, name, title=title),
                FormState(),
            )
            for name, title in (
                ("bursts", "Input"),
                ("irf_measurement", "Measured IRF"),
                ("background_measurement", "Measured background"),
            )
        }
        self.editor = ChannelDefinitionWidget(
            self.model.session.definition_payload(),
            on_changed=self.model.set_setup,
            host_app=self,
        )
        self.help_window = EmTkHelpWindow(
            title="Burst Lifetime MLE - Help & Reference",
            resource=HERE / "help.md",
            owner=self,
            on_start_guide=self.start_guide,
            size=(700.0, 520.0),
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "guide.json",
            on_step_change=self._tour_step,
            get_target_rect=lambda k: self.item_rects.get(k) or self.form.rects.get(k),
            owner=self,
            wait_for_controls=True,
        )
        self.form.on_used = self.tour.notify_used
        self.on_used = self.tour.notify_used
        self.editor.on_used = self.tour.notify_used
        self.docks = DockManager(
            Split(
                "h",
                0.40,
                Region("controls"),
                Split("v", 0.62, Region("plots_a"), Region("plots_b")),
            ),
            name="burst_mle",
        )
        add = self.docks.add_window
        add("controls", "Burst MLE", self._controls, dock="controls", closable=False)
        add("irf", "IRF", self._irf, dock="controls", closable=False)
        add("patterns", "IRF/BG files", self._patterns, dock="controls", closable=False)
        add("detectors", "Detector setup", self._detectors, dock="controls", closable=False)
        add("decay", "Decay and fit", self._decay, dock="plots_a", closable=False)
        add("inspect", "Inspected burst", self._inspect, dock="plots_a", closable=False)
        add("results", "Lifetime table", self._results, dock="plots_b", closable=False)
        super().__init__(gui=self._render)

    # -- tour / help -------------------------------------------------------------------------------------- #
    def _tour_step(self, index, step) -> None:
        """Expose the real example control when the tour awaits its use."""
        name = (step.get("target") or {}).get("name")
        if name in (
            "irf_measurement:workspace_input_rows",
            "background_measurement:workspace_input_rows",
        ):
            self.docks.focus("patterns")
        elif name == "irf_from":
            self.docks.focus("irf")
        elif name in ("load_example", "optimize", "window_start"):
            self.docks.focus("controls")

    def start_guide(self) -> None:
        self.tour.start()

    def show_help(self) -> None:
        self.help_window.show()

    def track(self, name: str) -> None:
        self.on_used(name)

    def _load_example(self) -> None:
        try:
            self.model.load_example()
        except Exception as exc:  # noqa: BLE001 - shown in the status line
            self.model.status_text = f"The example could not be loaded: {plain_message(exc)}"

    # -- the step's settings (the workflow hub keeps them) ----------------------------------------- #
    def export_settings(self) -> dict[str, Any]:
        """What the step keeps between sessions: per detector the time shifts set by hand and
        whether each shift is fixed (the calibration itself is made again from the references)."""
        session = self.model.session
        fixed = {
            det: {
                f"fix_{k}": bool(getattr(session.settings_of(det), f"fix_{k}"))
                for k, _label in engine.SHIFT_PARAMETERS
            }
            for det in session.detectors
        }
        return {
            "shift_edits": {d: dict(v) for d, v in session.shift_edits.items() if v},
            "shift_fixed": fixed,
        }

    def restore_settings(self, state: dict[str, Any] | None) -> None:
        """Take back :meth:`export_settings` (edits stay over the calibration until reset)."""
        state = state or {}
        session = self.model.session
        session.shift_edits = {
            str(d): dict(v)
            for d, v in (state.get("shift_edits") or {}).items()
            if isinstance(v, dict)
        }
        for det, flags in (state.get("shift_fixed") or {}).items():
            if str(det) not in session.detectors:  # applied when the setup brings the detector
                session.pending_shift_fixed[str(det)] = dict(flags or {})
                continue
            settings = session.settings_of(str(det))
            for key, value in (flags or {}).items():
                if hasattr(settings, key):
                    setattr(settings, key, bool(value))

    # -- actions ------------------------------------------------------------------------------------------ #
    def auto_extract(self) -> None:
        self.model.status_text = "Estimating IRF and background ..."
        self._start_job("auto_extract")

    def prepare(self, analysed, references: dict | None = None) -> bool:
        """Get the step ready without a click (the pipeline, when the bursts arrive): measured
        buffer / scatter beside the data, else IRF and background from the non-burst photons."""
        if self.job.busy:
            return False
        self.model.status_text = (
            "Looking for buffer and scatter measurements, preparing IRF and background ..."
        )
        return bool(self._start_job("prepare_patterns", [str(p) for p in analysed], references))

    def take_bursts(
        self, paths, settings: dict | None = None, prepare_from=(), references: dict | None = None
    ) -> None:
        """The pipeline hands new bursts over: read, set up and prepared in the background (reading a
        run and its photons on the UI thread froze the window as the step opened)."""
        self.model.status_text = "Taking the bursts, preparing IRF and background ..."
        self._queue_job(
            "take_bursts",
            [str(p) for p in paths],
            settings,
            [str(p) for p in prepare_from or ()],
            references,
        )

    # -- ahead of Next: the bursts Burst Selection searched ahead ---------------------------------- #
    @property
    def busy_overlay(self) -> bool:
        """Keep speculative fitting interactive; explicit jobs retain their progress overlay."""
        return self.__dict__.get("_job_method") not in ("take_ahead", "fit_ahead")

    @property
    def ahead_key(self) -> str | None:
        """The search ahead this step prepares (and fits) the bursts of, ``None``: none."""
        return self.__dict__.get("_ahead_key")

    def take_ahead(
        self,
        tables: dict,
        key: str,
        settings: dict | None = None,
        prepare_from=(),
        references: dict | None = None,
    ) -> None:
        """Prepare and fit the bursts of a search ahead in the background (:meth:`.model.
        MleViewModel.take_ahead`), before Next wrote them; another one replaces it."""
        import threading

        self.drop_ahead()
        self._ahead_key: str | None = str(key)
        self._ahead_inputs = self._ahead_input_signature(settings, prepare_from, references)
        self._ahead_dropped = threading.Event()  # its own: a dropped one runs out beside the next
        self._ahead_hurry = threading.Event()  # Next: its fit takes every thread
        self._queue_job(
            "take_ahead",
            tables,
            str(key),
            settings,
            [str(p) for p in prepare_from or ()],
            references,
            self._ahead_dropped,
            self._ahead_hurry,
            True,
        )
        self._queue_job("fit_ahead", self._ahead_dropped, self._ahead_hurry)

    def drop_ahead(self) -> None:
        """The search settings changed: the preparation ahead is not wanted (queued, it never
        starts; running, it stops and merges nothing)."""
        if self.__dict__.get("_ahead_key") is None:
            return
        self._ahead_key = None
        queued = self.__dict__.get("_queued_jobs") or []
        self._queued_jobs = [job for job in queued if job[0] not in ("take_ahead", "fit_ahead")]
        dropped = self.__dict__.get("_ahead_dropped")
        if dropped is not None:
            dropped.set()  # running, it stops at its next chunk and merges nothing

    def attach_ahead(
        self, paths, settings: dict | None = None, prepare_from=(), references: dict | None = None
    ) -> bool:
        """Next wrote the bursts searched ahead as the runs *paths*: the state prepared ahead
        becomes theirs and its lifetimes are written (or, when it is not theirs, they are taken
        as usual). ``False`` when nothing was prepared ahead."""
        key = self.__dict__.get("_ahead_key")
        if key is None:
            return False
        if self.__dict__.get("_ahead_inputs") != self._ahead_input_signature(
            settings, prepare_from, references
        ):
            # The speculative fit used different calibration inputs. Never write its rows under
            # the new setup: cancel it and prepare and fit the stored bursts with current inputs.
            self.drop_ahead()
            self.take_bursts(paths, settings, prepare_from, references)
            self._fit_when_ready = True
            return True
        self._ahead_key = None
        hurry = self.__dict__.get("_ahead_hurry")
        if hurry is not None:
            hurry.set()  # the user waits for the fit ahead now: every thread, from its next chunk
        self._queue_job(
            "attach_ahead",
            [str(p) for p in paths],
            key,
            settings,
            [str(p) for p in prepare_from or ()],
            references,
        )
        return True

    @staticmethod
    def _ahead_input_signature(settings, prepare_from, references):
        from chisurf.core.setup_channel_definition import setup_signature

        return setup_signature(
            {
                "settings": settings,
                "prepare_from": [str(p) for p in prepare_from or ()],
                "references": references,
            }
        )

    def _queue_job(self, method: str, *args) -> None:
        """Start *method* as the job, or after the job that is running."""
        queued = self.__dict__.setdefault("_queued_jobs", [])
        if self.job.busy or queued:
            queued.append((method, args))
        else:
            self._start_job(method, *args)

    def _start_job(self, method: str, *args) -> bool:
        """``job.start``, remembering which method runs (:meth:`drop_ahead` stops only its own)."""
        self._job_method = method
        return self.job.start(method, *args)

    @property
    def pending(self) -> bool:
        """A job runs or waits: the hub's Next waits for it."""
        return bool(
            self.job.busy
            or self.__dict__.get("_queued_jobs")
            or getattr(self, "_fit_when_ready", False)
        )

    def run_step(self) -> bool:
        """The workflow hub's Next / fast-forward: fit the bursts -- once the hand-over and the IRF
        and background the pipeline prepares in the background are there."""
        if self.pending:
            self._fit_when_ready = True
            return True
        if self.model.session.df_bursts is None:
            return False
        if not self.model.input_status()[0]:
            # no IRF and background (nothing beside the data, a preparation that failed): estimate
            # them from the photons outside the bursts first -- Next is the only button in Simple
            self._queue_job("auto_extract")
            self._fit_when_ready = True
            return True
        self.fit_bursts()
        return bool(self.job.busy)

    def _fit_if_waiting(self) -> None:
        """Start the next queued job, then the fit :meth:`run_step` asked for, once each is due."""
        if self.job.busy:
            return
        queued = self.__dict__.get("_queued_jobs")
        if queued:
            method, args = queued.pop(0)
            self._start_job(method, *args)
            return
        if getattr(self, "_fit_when_ready", False):
            self._fit_when_ready = False
            if not self.model.input_status()[0]:
                self._queue_job("auto_extract")
                self._fit_when_ready = True
                return
            self.fit_bursts()

    def fit_bursts(self, force: bool = False) -> None:
        """Fit every burst; ``force`` (Restart) fits again even when nothing changed."""
        if self.model.session.df_bursts is None:
            self.model.status_text = "Add burst files first."
            return
        ready, _n = self.model.input_status()
        if not ready:
            self.model.status_text = (
                "No IRF and background for the current detector yet: press Auto IRF/background."
            )
            return
        self.model.status_text = "Fitting bursts ..."
        self._start_job("run_batch", force)

    def optimize(self) -> None:
        """Run Opt on a snapshot: the search refits many times and applies the best configuration at the end."""
        if not self.model.input_status()[0]:
            self.model.status_text = str(
                tr(
                    "Nothing to optimise yet: press Auto IRF/background or load an IRF and a background."
                )
            )
            return
        self.model.status_text = str(tr("Optimising ..."))
        self._start_job("optimize")

    def save_fit(self) -> None:
        """Store the current detector's fit settings on the selected detector setup."""
        try:
            self.model.save_fit_to_setup(self.editor.model)
        except Exception as exc:
            self.model.status_text = error_line(exc)

    def stop(self) -> None:
        self.model.stop()

    def browse(self, action: str) -> None:
        from emtk.dialog_window import DialogWindow
        from emtk.file_dialog import FileDialog

        title, mode, filters = self.DIALOGS[action]
        options: dict[str, Any] = {"filters": filters} if filters else {}
        files = self.model.session.bur_files
        if files:
            # burst tables sit in <measurement folder>/<analysis>/<ending>/; measured IRF / background files beside the raw data
            pattern = action in ("add_irf_files", "add_bg_files")
            first = files[0]
            if engine._is_container(
                first
            ):  # a run in a .pto is not a directory: start beside the container
                from chisurf.plugins.core.formats.analysis_path import split_container_path

                container = split_container_path(first)[0]
                options["directory"] = str((container or first).parent)
            else:
                options["directory"] = str(first.parents[2] if pattern else first.parent)
        filename = "burst_mle_settings.json" if action == "save_settings" else ""
        # not-input: saved settings (an output); they come back as setup rows of the workspace
        self.dialog = FileDialog(title, mode=mode, filename=filename, **options)
        self.dialog_action = action
        self._dialog_window = DialogWindow(title, size=(640.0, 460.0), key="burst-mle-file")
        self._dialog_window.show()

    def _dialog_done(self, result: list[str]) -> None:
        action = self.dialog_action
        try:
            if action == "save_settings":
                self.model.save_settings(result[0])
                self.model.status_text = f"Settings saved to {result[0]}"
        except Exception as exc:
            self.model.status_text = error_line(exc)

    # -- drawing ------------------------------------------------------------------------------------------ #
    def _fields(self):
        if not self._measured:
            fields = list(labelled(self.sections + self.irf_sections + self.pattern_sections))
            self.labels.measure([f["label"] for f in fields])
            self.labels.pad(fields)
            self._measured = True
        if getattr(self, "pipeline", False):
            if getattr(self, "_pipeline_sections", None) is None:
                self._pipeline_sections = pipeline_sections(self.sections)
            if self._simple():
                # the model, which detector, its fit window and the start values: enough to bring
                # the fit onto the decay before every burst is fitted; H2MM states are Advanced
                keep = ("Lifetime model", "Detector and window", "Fit parameters")
                if getattr(self, "_simple_sections", None) is None:
                    self._simple_sections = [
                        _without_attrs(x, {"current_file"})  # one measurement per run here
                        for x in self._pipeline_sections
                        if x.get("title") in keep
                        # the time shifts are rows of Fit parameters: their reset goes with them
                        or any(b.get("action") == "reset_shifts" for b in x.get("buttons", []))
                    ]
                if self.model.fit_model == engine.TAIL_MODEL:
                    return [
                        _without_attrs(section, {"micro_time_start", "micro_time_stop"})
                        for section in self._simple_sections
                    ]
                return self._simple_sections
            return self._pipeline_sections
        return self.sections

    def _simple(self) -> bool:
        """The pipeline's Simple mode: the fit and its result, nothing to tune."""
        return bool(getattr(self, "pipeline", False)) and not getattr(self.model, "advanced", True)

    def _simple_status(self, running: bool) -> None:
        """One line: what runs, what failed, or what is missing -- not the history of the inputs."""
        if running or self.job.progress:
            im.text_wrapped(self.job.progress or self.model.status_text)
        elif self.job.error:
            im.push_style_color(im.Col.TEXT, _style.TEXT_DANGER)
            im.text_wrapped(self.job.error)
            im.pop_style_color()
        elif not self.model.input_status()[0]:
            im.push_style_color(im.Col.TEXT, _style.TEXT_WARNING)
            im.text_wrapped(str(tr("No IRF and background yet: Next estimates them and fits.")))
            im.pop_style_color()
        elif self.model.burst_results:
            im.text_wrapped(str(tr("Fitted {count} bursts.")).format(count=self.model.n_bursts))
        else:
            im.text_wrapped(str(tr("IRF and background ready: Next fits the bursts.")))

    def _draw_input(self, name: str) -> None:
        """One generated Input section (the workspace data of the ``accepts`` entry *name*)."""
        model, spec, form = self.inputs[name]
        model.workspace_input_on_used = self.tour.notify_used
        form.on_used = self.tour.notify_used
        form.rects.clear()
        draw_form(spec, model, form)
        prefix = "" if name == "bursts" else f"{name}:"
        for key, rect in form.rects.items():
            self.item_rects[prefix + key] = tuple(rect)

    def set_advanced(self, advanced: bool) -> None:
        """The pipeline's Simple / Advanced mode. Simple: no detector setup (step 0's), no tables,
        no split by H2MM state; Advanced: all of them, the tables and the setup as tabs behind the
        fit (not shown by default, so not computed)."""
        self.model.advanced = bool(advanced)
        if not advanced and self.model.split_by_state:
            try:
                self.model.split_by_state = False
            except Exception:  # noqa: BLE001 - a running job keeps its setting
                pass
        # Simple: the fit and its result. The IRF and its files are prepared by the pipeline; their
        # tabs, the setup, the tables and the single-burst inspector are Advanced.
        # the IRF tab stays: the IRF the fit uses is shown and can be replaced or cleaned in Simple too
        for key in ("detectors", "results", "patterns", "inspect"):
            if key not in self.docks.windows:
                continue
            if key == "patterns" and getattr(self, "pipeline", False):
                # in the pipeline the IRF, reference-dye and buffer files are Data Selection's
                self.docks.hide(key)
                continue
            if advanced:
                self.docks.show(key)
            else:
                self.docks.hide(key)
        self.docks.focus("controls")
        self.docks.focus("decay")
        if "lifetimes" in self.docks.windows:
            self.docks.focus("lifetimes")

    def _controls(self, box=None) -> None:
        running = self.job.busy
        tool_header(
            self,
            example=self._load_example,
            example_tip=tr(
                "Replace the bursts by a simulated example: 16 bursts of 1000 photons with a lifetime of 2 ns. "
                "Saved measurement files are not changed."
            ),
            enabled=self.model.enabled("load_example"),
        )
        if getattr(self, "pipeline", False):
            # In the pipeline the bursts are Burst Selection's: no Input to pick from.
            files = self.model.session.bur_files
            im.text(
                tr("Bursts: {run} from Burst Selection").format(
                    run=Path(str(files[0])).name if files else tr("none yet")
                )
            )
            im.set_item_tooltip(
                tr("The bursts of step 2; run another search there to fit other bursts.")
            )
        else:
            im.begin_disabled(running)
            self._draw_input("bursts")
            im.end_disabled()
        has_data = self.model.session.df_bursts is not None
        has_results = bool(self.model.burst_results)
        ready, _n = self.model.input_status()
        buttons = [
            {
                "label": "Clear",
                "key": "clear_files",
                "enabled": has_data and not running,
                "tip": "Remove all burst files and the results."
                if has_data
                else "No burst files to remove.",
            },
            {
                "label": "1. Auto IRF/background",
                "key": "auto",
                "enabled": has_data and not running,
                "tip": "Pick the binning and fit window and estimate a Gaussian IRF and the background from the photons "
                "outside the bursts, then fit. A measured IRF and background give better lifetimes."
                if has_data
                else "Add burst files first.",
            },
            {
                "label": str(tr("Fit this decay")),
                "key": "toolAction_restart",
                "enabled": ready and not running,
                "tip": "Fit the current decay again with the current settings."
                if ready
                else "Needs an IRF and a background.",
            },
            {
                "label": str(tr("Optimize settings")),
                "key": "optimize",
                "enabled": ready and not running,
                "tip": str(
                    tr(
                        "Optimise the VH shift, the sub-bin shifts, the IRF window and the IRF thresholds "
                        "(their number is set in the IRF tab) for the lowest 2I*, then refit. The result is never "
                        "worse than the current settings."
                    )
                )
                if ready
                else str(tr("Needs an IRF and a background.")),
            },
            {
                "label": "2. Fit bursts",
                "key": "toolAction_run",
                "enabled": has_data and ready and not running,
                "tip": "Fit every burst of every file and detector by maximum likelihood (worker processes)."
                if ready
                else "Needs burst files and an IRF and a background: press Auto IRF/background first.",
            },
            {
                "label": action_caption("restart"),
                "key": "burst_restart",
                "enabled": has_results and ready and not running,
                # A skipped run points at Restart (the other tools' flag_attention).
                "colours": (
                    (0.78, 0.47, 0.08, 1.0),
                    (0.86, 0.55, 0.16, 1.0),
                    (0.70, 0.40, 0.05, 1.0),
                )
                if self.model.restart_attention
                else None,
                "tip": "Fit every burst again, even when the files and settings are unchanged."
                if has_results
                else "Nothing to restart: press Fit bursts first.",
            },
            {
                "label": "Stop",
                "key": "Stop",
                "enabled": running,
                "tip": "Stop the running fit."
                if running
                else "Nothing is running; a fit in progress can be stopped here.",
            },
            {
                "label": "Save results",
                "key": "save_results",
                "enabled": has_results and not running,
                "tip": "Write the per-burst fits as b?4 tables beside the burst folders."
                if has_results
                else "Fit the bursts first.",
            },
            {
                "label": str(tr("Save fit")),
                "key": "save_fit",
                "enabled": not running,
                "tip": str(
                    tr(
                        "Store this detector's window, IRF thresholds, shifts, 2I*/BIFL options and fix flags "
                        "on the selected detector setup; they are applied again whenever the detector is selected."
                    )
                ),
            },
            {
                "label": "Save settings",
                "key": "save_settings",
                "tip": "Write the settings and the detector definition to a JSON file.",
            },
        ]
        simple = self._simple()
        if simple:
            # no buttons: the IRF and background are prepared when the bursts arrive and Next (or >>)
            # fits; Stop while a fit runs
            keep = {"toolAction_restart"} | ({"Stop"} if running else set())  # Refit: try values
            buttons = [b for b in buttons if b["key"] in keep]
        pressed = button_row(buttons, remember=self.remember) if buttons else None
        if pressed == "toolAction_run":
            self.track("toolAction_run")
            self.fit_bursts()
        elif pressed == "burst_restart":
            self.track("burst_restart")
            self.fit_bursts(force=True)
        elif pressed == "toolAction_restart":
            self.track("toolAction_restart")
            self.model.refit()
        elif pressed == "auto":
            self.track("auto")
            self.auto_extract()
        elif pressed == "optimize":
            self.track("optimize")
            self.optimize()
        elif pressed == "save_fit":
            self.save_fit()
        elif pressed == "Stop":
            self.stop()
        elif pressed == "clear_files":
            self.model.clear_files()
        elif pressed == "save_results":
            try:
                self.model.export_results()
            except Exception as exc:
                self.model.status_text = error_line(exc)
        elif pressed in self.DIALOGS:
            self.browse(pressed)
        if simple:
            self._simple_status(running)
        elif running or self.job.progress:
            im.text_wrapped(self.job.progress or self.model.status_text)
        elif self.job.error:
            im.push_style_color(im.Col.TEXT, _style.TEXT_DANGER)
            im.text_wrapped(self.job.error)
            im.pop_style_color()
        else:
            im.text_wrapped(self.model.status_text)
        ok, n_files = self.model.input_status()
        if simple:
            pass
        elif ok:
            im.push_style_color(im.Col.TEXT, _style.TEXT_TIP)
            message = str(tr("IRF and background loaded for {detector}; {count} burst file(s)"))
            im.text_wrapped(message.format(detector=self.model.current_detector, count=n_files))
            im.pop_style_color()
        else:
            im.push_style_color(im.Col.TEXT, _style.TEXT_WARNING)
            message = str(tr("No IRF and background for {detector} yet; {count} burst file(s)"))
            im.text_wrapped(
                message.format(
                    detector=self.model.current_detector or str(tr("the detector")),
                    count=n_files,
                )
            )
            im.pop_style_color()
        self.remember("input_status")
        im.separator()
        target = (
            self.model.values_snapshot() if running else self.model
        )  # edits during a run go to a throw-away copy
        im.begin_disabled(running)
        draw_sections(self._fields(), target, self.form)
        im.end_disabled()
        for attr, key in (
            ("fit_model", "fit_model"),
            ("micro_time_start", "window_start"),
            ("micro_time_stop", "window_stop"),
            ("current_detector", "detector"),
        ):
            if attr in self.form.rects:
                self.item_rects[key] = tuple(self.form.rects[attr])

    def _irf(self, box=None) -> None:
        """Where the IRF comes from -- one selector -- what it is, in a word, and the IRF tool
        that shows how it was made and takes the user's changes back. The IRF itself (its
        extraction, its settings) is the IRF tool's."""
        self.remember("irf", box)
        self._take_tuned()
        running = self.job.busy
        m = self.model
        im.begin_disabled(running)
        draw_sections(self.irf_sections, m, self.form)
        if "irf_from" in self.form.rects:
            self.item_rects["irf_from"] = tuple(self.form.rects["irf_from"])
        if m.irf_confirm:
            im.text_wrapped(tr("Discard the IRF tuned in the IRF tool?"))
            pressed = button_row(
                [
                    {
                        "label": str(tr("Discard")),
                        "key": "irf_discard",
                        "tip": str(tr("Use the source just picked; the tuned IRF is forgotten.")),
                    },
                    {
                        "label": str(tr("Keep")),
                        "key": "irf_keep",
                        "tip": str(tr("Keep the IRF tuned in the IRF tool.")),
                    },
                ],
                remember=self.remember,
            )
            if pressed == "irf_discard":
                m.confirm_irf_from(True)
            elif pressed == "irf_keep":
                m.confirm_irf_from(False)
        im.text_wrapped(m.irf_status())  # the reference fit's chi2 made it longer than the panel
        im.set_item_tooltip(m.irf_status_tooltip())
        if (
            button_row(
                [
                    {
                        "label": str(tr("IRF tool")),
                        "key": "irf_tool",
                        "enabled": m.session.irf_inputs.get(m.session.current_detector) is not None,
                        "tip": str(
                            tr(
                                "Open the IRF in the IRF tool: how it was made, from what, and every "
                                "setting of it. What you compute there comes back here and is fitted."
                            )
                        ),
                    }
                ],
                remember=self.remember,
            )
            == "irf_tool"
        ):
            self.open_in_irf_tool()
        im.end_disabled()
        self._irf_plot()

    def open_in_irf_tool(self) -> bool:
        """Hand the current detector's IRF source (:attr:`engine.MleSession.irf_inputs`) to the IRF
        Estimation tool, which extracts the same IRF and shows how (one implementation for both);
        what the user computes there comes back (``reply``) and is fitted (:meth:`_take_tuned`)."""
        from chisurf.core.plugin import handoff

        session = self.model.session
        det = session.current_detector
        source = session.irf_inputs.get(det)
        if source is None:
            self.model.status_text = str(tr("This IRF was not extracted from a measurement."))
            return False
        if not handoff.available("irf_estimator", "irf_source"):
            self.model.status_text = str(tr("Open Burst MLE inside ChiSurf to open the IRF tool."))
            return False

        def reply(irf, text, inputs=None, _det=det):
            # the tool's draw thread: queued, taken on this window's next frame
            self.__dict__.setdefault("_tuned_pending", {})[_det] = (irf, text, inputs)
            self.request_frame()

        info = session.detectors.get(det, {})
        payload = dict(
            source,
            detector=det,
            origin="Burst MLE",
            reply=reply,
            # the reference fit there uses the polarisation factors the bursts are fitted with
            g_factor=float(info.get("g_factor", 1.0)),
            l1=float(source.get("l1", info.get("l1", 0.0))),
            l2=float(source.get("l2", info.get("l2", 0.0))),
        )
        shift = session.shift_calibration.get(det)
        if shift:
            payload["shifts"] = (shift["shift_vv"], shift["shift_vh"])
            payload["shift_text"] = shift.get("text", "")
        handoff.hand_off("irf_estimator", "irf_source", {"irf_source": payload})
        return True

    def _take_tuned(self) -> None:
        """An IRF the IRF tool sent back: this detector's IRF from now on, and the fit runs again."""
        pending = self.__dict__.get("_tuned_pending")
        if not pending or self.job.busy:
            return
        self._tuned_pending: dict = {}
        for det, (irf, text, inputs) in pending.items():
            self.model.take_tuned_irf(det, irf, text, inputs)

    def _irf_plot(self) -> None:
        """The IRF as loaded and as the fit sees it, VV and VH over the channels of one period,
        zoomed onto the IRF; the IRF range shaded, its edges draggable."""
        session = self.model.session
        raw = np.asarray(session.irf_np.get(session.current_detector, []), dtype=float)
        if raw.size < 2 or not raw.any():
            im.text_wrapped(tr("The IRF is drawn here once the bursts are in."))
            return
        clean = np.asarray(session.irf(), dtype=float)
        half = raw.size // 2
        x = np.arange(half)
        curves = self.model.fit_curves
        if curves is not None and curves.irf_windows:
            lo, hi = curves.irf_windows[0]
        else:
            nonzero = np.flatnonzero(clean[:half] > 0)
            lo, hi = (int(nonzero[0]), int(nonzero[-1]) + 1) if nonzero.size else (0, half)
        peak = float(raw.max())
        floor = peak * 1e-4  # four decades: a model IRF's tails reach 1e-300
        # a plot per detector and binning, zoomed onto the IRF once; the user zooms out from there
        plot_id = f"IRF##irf{session.current_detector}{session.settings.micro_time_binning}"
        if implot.begin_plot(plot_id, (-1, -1)):
            implot.setup_axes("Micro-time channel (bin)", "Counts")
            # the legend in a row over the plot: inside it covered the prompt of the decay
            implot.setup_legend(
                implot.LOCATION_NORTH, implot.LEGEND_FLAGS_OUTSIDE | implot.LEGEND_FLAGS_HORIZONTAL
            )
            implot.setup_axis_scale(implot.AXIS_Y1, implot.SCALE_LOG10)
            implot.setup_axes_limits(
                max(-0.5, lo - 15.5), min(half - 0.5, hi + 30.5), floor, peak * 3.0
            )
            band_x = np.array([lo, hi], dtype=float) - 0.5
            band_y = np.full(2, peak * 3.0)
            implot.set_next_fill_style(IRF_FILL[:3] + (255,), IRF_FILL[3] / 255.0)
            implot.plot_shaded("IRF range##irfr", band_x, band_y, yref=-np.inf)
            for label, values, colour, weight in (
                ("VV as loaded", raw[:half], (150, 150, 150, 255), 1.0),
                ("VH as loaded", raw[half:], (100, 100, 170, 255), 1.0),
                ("VV as fitted", clean[:half], IRF_FILL[:3] + (255,), 2.0),
                ("VH as fitted", clean[half:], (240, 210, 90, 255), 2.0),
            ):
                seg = x[values > floor * 1e-2]
                implot.set_next_line_style(colour, weight)
                implot.plot_line(label, seg, values[seg])
            implot.end_plot()
        im.set_item_tooltip(
            tr(
                "The IRF as extracted (thin) and as the fit convolves with it (thick: its background "
                "level taken off), VV and VH. Its settings are in the IRF tool."
            )
        )

    def _patterns(self, box=None) -> None:
        self.remember("patterns", box)
        running = self.job.busy
        im.text_wrapped(
            tr(
                "Measured IRF files replace the estimate from the non-burst photons for the "
                "detectors they are set for. Buffer files correct a scatter IRF and give the "
                "background of the fit; without them it comes from the photons outside the bursts."
            )
        )
        target = self.model.values_snapshot() if running else self.model
        im.begin_disabled(running)
        draw_sections(self.pattern_sections, target, self.form)
        self._draw_input("irf_measurement")
        self._draw_input("background_measurement")
        pressed = button_row(
            [
                {
                    "label": str(tr("Clear IRF")),
                    "key": "clear_irf_files",
                    "enabled": bool(self.model.irf_file_rows()) and not running,
                    "tip": str(
                        tr(
                            "Forget the measured IRF files; Auto IRF/background estimates the IRF again."
                        )
                    ),
                },
                {
                    "label": str(tr("Clear background")),
                    "key": "clear_bg_files",
                    "enabled": bool(self.model.bg_file_rows()) and not running,
                    "tip": str(
                        tr(
                            "Forget the buffer files; a scatter IRF is then corrected by its flat floor only."
                        )
                    ),
                },
            ],
            remember=self.remember,
        )
        im.end_disabled()
        if pressed == "clear_irf_files":
            self.model.clear_irf_files()
        elif pressed == "clear_bg_files":
            self.model.clear_bg_files()

    def _detectors(self, box=None) -> None:
        self.remember("detectors", box)
        if self.job.busy:
            im.text_wrapped(str(tr("Detector settings are locked while Burst MLE is running.")))
            return
        self.editor.draw()

    def _decay(self, box=None) -> None:
        self.remember("decay", box)
        curves = self.model.fit_curves
        if curves is None:
            im.text_wrapped(
                tr(
                    "No fit yet. Add burst files and press Auto IRF/background: the decay, the model, the IRF and the background of the current file appear here."
                )
            )
            return
        from chisurf.emtk.residual_plot import Residuals

        x, data = curves.x_full, curves.data_full
        half = data.size // 2
        resolved = self.model.session.polarization_resolved()
        if not resolved:
            x, data = x[:half], data[:half]
        top = float(np.max(data)) * 3.0 if data.size and np.max(data) > 0 else 10.0

        def draw_data() -> None:
            # the legend in a row over the plot: inside it covered the prompt of the decay
            implot.setup_legend(
                implot.LOCATION_NORTH, implot.LEGEND_FLAGS_OUTSIDE | implot.LEGEND_FLAGS_HORIZONTAL
            )
            # the ranges first, under the curves: what is fitted, and the IRF the clip keeps
            for colour, label, windows in (
                (FIT_FILL, "Fit window", curves.fit_windows),
                (IRF_FILL, "IRF range", curves.irf_windows),
            ):
                for part, (lo, hi) in enumerate(windows):
                    if not resolved and part > 0:
                        continue
                    if hi <= lo:
                        continue
                    band_x = np.array([lo, hi], dtype=float) - 0.5  # whole channels
                    band_y = np.full(2, top)
                    implot.set_next_fill_style(colour[:3] + (255,), colour[3] / 255.0)
                    implot.plot_shaded(
                        (label if part == 0 else "") + f"##{label}{part}",
                        band_x,
                        band_y,
                        yref=-np.inf,
                    )
            if resolved:
                implot.plot_inf_lines("##VV|VH", np.array([data.size / 2.0 - 0.5]))  # the VH half
            # marker_size, not size (the spec's bar/digital size, which left every marker 4 px)
            implot.plot_scatter("Data (VV|VH)" if resolved else "Data", x, data, marker_size=1.8)
            for lo, hi in curves.fit_windows if resolved else curves.fit_windows[:1]:
                seg = np.arange(lo, hi)
                seg = seg[np.isfinite(curves.model_full[seg]) & (curves.model_full[seg] >= 0.01)]
                # the model where it was fitted; a log axis cannot show the empty part before a tail
                implot.plot_line("Model (fit)", seg, curves.model_full[seg])
            for label, values in (
                ("IRF", curves.irf_full),
                ("Background (fit)", curves.background_full),
            ):
                if values is None:
                    continue
                for lo, hi in (
                    ((0, half), (half, data.size)) if resolved else ((0, half),)
                ):  # each half its own line
                    seg = np.arange(lo, hi)
                    seg = seg[np.isfinite(values[seg]) & (values[seg] >= 0.01)]
                    implot.plot_line(label, seg, values[seg])
            self._drag_ranges(curves, half)
            if implot.is_plot_hovered():
                if self._simple() and self.model.fit_model == engine.TAIL_MODEL:
                    im.set_tooltip(
                        str(
                            tr(
                                "The tail fit range is selected automatically. Switch to Advanced to adjust it."
                            )
                        )
                    )
                else:
                    im.set_tooltip(str(DECAY_TOOLTIP))

        # the weighted residuals in a strip over the decay, one x axis: zoom or pan one and both
        # follow (the shared residual rule: symmetric about zero, zero a thick line)
        res = np.asarray(curves.residuals_full, dtype=float)  # NaN outside the fit windows
        if not resolved:
            res = res[:half]
        chi2r = curves.chi2r
        title = (
            tr("Weighted residuals, χ²ᵣ = {value}").format(value=f"{chi2r:.3f}")
            if np.isfinite(chi2r)
            else tr("Weighted residuals")
        )
        line = im.get_text_line_height_with_spacing()
        w, h = im.get_content_region_avail()
        self._decay_view.draw(
            draw_data,
            [Residuals("w.res.", np.arange(res.size, dtype=float), res)],
            x_extent=(-0.5, data.size - 0.5),
            # the whole decay once per detector and decay length; the user's zoom is kept
            key=(self.model.session.current_detector, data.size),
            size=(w, max(140.0, h - line)),
            x_label="Micro-time channel (VV, then VH)" if resolved else "Micro-time channel",
            y_label="Photons",
            title=str(title),
            log_y=True,
            percentile=99,
            minimum=5,
            wres_tooltip=str(WRES_TOOLTIP),
        )
        im.text(self.model.current_file_text())

    def _drag_ranges(self, curves, half: int) -> None:
        """Lines on the edges of the fit window, in both halves (the VH half has the same window):
        dragging one sets Window start / stop, which the fields show; the fit runs again when the
        line is let go, not on every frame of a drag."""
        if self._simple() and self.model.fit_model == engine.TAIL_MODEL:
            return
        edges = []  # (setting, x of the edge in the VV half, colour)
        if curves.fit_windows:
            lo, hi = curves.fit_windows[0]
            edges += [
                ("micro_time_start", lo - 0.5, FIT_FILL),
                ("micro_time_stop", hi - 0.5, FIT_FILL),
            ]
        self._drag_edges(
            edges, half, DRAG_IDS, halves=2 if self.model.session.polarization_resolved() else 1
        )

    def _drag_edges(self, edges, half: int, first_id: int, halves: int = 2) -> None:
        """Draggable vertical lines at *edges* (``(setting, x in the VV half, colour)``), in both
        halves; a line let go writes its setting (a bin) and the fit runs again."""
        if half <= 0 or self.job.busy:
            return
        pending = self.__dict__.setdefault("_dragging", {})
        for i, (name, x, colour) in enumerate(edges):
            for part, offset in enumerate((0, half)[:halves]):
                key = (name, part) if first_id == DRAG_IDS else (first_id, name, part)  # per plot
                shown = pending.get(key, x) + offset
                line = implot.drag_line_x(
                    first_id + 2 * i + part, float(shown), colour[:3] + (255,), 2.0
                )
                if line.held:
                    pending[key] = float(line.value) - offset
                elif key in pending:
                    # a line sits on a bin edge (x = bin - 0.5): a start is the first bin inside,
                    # Window stop the first bin after; the IRF clip's stop is its last bin
                    edge = int(np.floor(pending.pop(key) + 1.0))
                    edge = max(0, min(half, edge))
                    value = edge - 1 if name == "irf_stop" else edge
                    setattr(self.model, name, value)
                    self.on_used(name)

    def _inspect(self, box=None) -> None:
        bursts = self.model.n_bursts
        if not bursts:
            im.text_wrapped(
                tr("No bursts loaded: add burst files to inspect one burst's decay per detector.")
            )
            return
        draw_sections(self.burst_sections, self.model, self.form)
        data = self.model.inspected_burst()
        if not data:
            im.text_wrapped(tr("The raw photon file of this burst could not be read."))
            return
        if implot.begin_plot("Inspected burst", (-1, -1)):
            implot.setup_axes("Micro-time window (channels, VV then VH)", "Photons")
            for det, hist in data.items():
                # one line per detector, its x the channel index (an array, not a list built each frame)
                implot.plot_line(det, np.arange(hist.size, dtype=float), hist)
            implot.end_plot()
        origin = self.model.inspected_file_name()
        im.text(f"burst {self.model.nav_burst} of {bursts}" + (f" - {origin}" if origin else ""))

    def _results(self, box=None) -> None:
        self.remember("results", box)
        if not self.model.burst_results:
            im.text_wrapped(tr("No lifetime table yet: press Fit bursts."))
            return
        draw_sections(self.tables, self.model, self.form)

    def _sync_editor_read_only(self) -> None:
        """Retain the editor's own policy while locking all of its dialogs during a fit."""
        if self.job.busy:
            if self._editor_read_only_before_job is None:
                self._editor_read_only_before_job = self.editor.read_only
            self.editor.read_only = True
        elif self._editor_read_only_before_job is not None:
            self.editor.read_only = self._editor_read_only_before_job
            self._editor_read_only_before_job = None

    def _render(self) -> None:
        changed = self.job.poll()
        if changed and self.model.session.shift_calibration:
            report = getattr(self, "on_calibrated", None)
            if callable(report):
                try:
                    report()
                except Exception:  # noqa: BLE001 - the fit goes on; the report says what it can
                    pass
        self._fit_if_waiting()
        self._sync_editor_read_only()
        if not self.job.busy:
            self.editor.poll()
            if self.model.detector_editor_data is not None:
                status = self.model.status_text
                self.editor.load_definition(self.model.detector_editor_data)
                self.model.detector_editor_data = None
                self.model.status_text = status
        if (
            changed or self.job.busy or not catalog.ready()
        ):  # the model list is read in the background
            ctx = get_current_context()
            ctx.request_frame_at(ctx.io.now + 0.1)
        w, h = im.get_main_viewport().size
        self.docks.draw((0.0, 0.0, float(w), float(h)))
        frame = (0.0, 0.0, float(w), float(h))
        self._sync_editor_read_only()
        im.begin_disabled(self.editor.read_only)
        self.editor.draw_dialogs(frame)
        im.end_disabled()
        if self.dialog is not None:
            pressed = self._dialog_window.begin(frame)
            result = self.dialog.draw()
            self._dialog_window.end()
            if result:
                self._dialog_done(result)
                self.dialog = None
            elif result is False or pressed == "close":
                self.dialog = None
        if self.help_window.open:
            self.help_window.draw((0.0, 0.0, w, h))
        if self.tour.active:
            self.tour.draw(w, h)

    def animating(self) -> bool:
        """Keep drawing while the model registry is read in the background (the model list and table wait on it)."""
        return super().animating() or not catalog.ready()

    def close(self) -> None:
        self.model.stop()
        if self._editor_read_only_before_job is not None:
            self.editor.read_only = self._editor_read_only_before_job
            self._editor_read_only_before_job = None
        self.editor.close()


def create_app(**kwargs) -> MleNativeApp:
    """Factory named by ``entrypoints.emtk``."""
    from chisurf.emtk.i18n import install

    install()
    return MleNativeApp(**kwargs)


def _receive(app: MleNativeApp, payload: dict, add: str) -> None:
    if app.job.busy:
        raise HandoffRefused("wait for the running Burst MLE job before changing its inputs")
    addresses = payload.get("files") or []
    addresses = [
        read_address(str(a)) for a in (addresses if isinstance(addresses, list) else [addresses])
    ]
    kind = {"add_irf_files": "irf", "add_bg_files": "bg"}.get(add)
    if kind and app.model.new_pattern_files(kind, addresses):
        # read, histogrammed and fitted in the background: a large IRF froze the window
        app.model.status_text = str(tr("Reading the measured files ..."))
        app._queue_job(add, addresses)
        return
    if getattr(app.model, add)(addresses) <= 0:
        raise ValueError(app.model.status_text or "nothing new to add")


def receive_settings(app: MleNativeApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``settings``): restore saved burst-MLE settings, a
    setup row of the Datasets workspace (``payload["settings"]``)."""
    from chisurf.core.plugin.workspace_input import read_address

    address = payload.get("settings")
    if not address:
        raise ValueError("no settings picked")
    path = read_address(str(address))
    app.model.load_settings(path)
    app.editor.model.data = copy.deepcopy(
        {
            "detectors": app.model.session.detectors,
            "windows": {},
            "tttr_reading": {"file_type": app.model.session.file_type},
        }
    )
    app.model.status_text = f"Settings loaded from {path}"


def receive_bursts(app: MleNativeApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``bursts``): add the burst runs ``payload["files"]``
    (runs of measurement containers, ``m000.pto/<run>``) from the Datasets workspace."""
    _receive(app, payload, "add_files")


def receive_irf(app: MleNativeApp, payload: dict) -> None:
    """Hand-off receiver (``irf_measurement``): measured IRF photon streams for the current detector."""
    _receive(app, payload, "add_irf_files")


def receive_background(app: MleNativeApp, payload: dict) -> None:
    """Hand-off receiver (``background_measurement``): measured background photon streams."""
    _receive(app, payload, "add_bg_files")
