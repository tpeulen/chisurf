"""PDA histograms: photon streams and exported Burst IDs in, S1S2 histograms for fitting out.

The window is the PDA reader's own settings form (colours, detector rows, segmentation, photon-number
window, time windows, file list) over a :class:`~chisurf.core.experiments.pda2c.Pda2cReader`; nothing is
computed until the user presses *Load* (the file list's button). Every time window becomes a dataset of
the PDA experiment in the Datasets workspace, which the *Analysis* tab fits.

Burst IDs (``burst_ids`` hand-off) restrict the reader to the exported bursts' photon intervals; photon
streams (``photons``) are read whole, or burst-wise when a burst analysis sits beside them.
"""

from __future__ import annotations

import logging
import queue
import threading
from typing import Any

from chisurf.emtk.reader_settings import ReaderSettingsApp

_log = logging.getLogger(__name__)


def _new_reader() -> Any:
    """A PDA reader of the PDA experiment, with the reader's defaults."""
    from chisurf.core.experiments import types as experiment_types
    from chisurf.core.experiments.bootstrap import ensure_experiments_registered
    from chisurf.core.experiments.pda2c import Pda2cReader

    import chisurf as cs

    try:
        ensure_experiments_registered()
        experiment = cs.experiment.get("PDA") or experiment_types.get("pda")
    except Exception:  # noqa: BLE001 - a bare session: the type registry has it
        experiment = experiment_types.get("pda")
    reader = Pda2cReader(
        channels=[[0, 3], [1, 2]],
        micro_time_ranges=[[1, 16000], [1, 16000]],
        record_provenance=False,
    )
    reader.experiment = experiment
    # Nothing is read before the user has set the analysis up and presses Load.
    reader.auto_load = False
    return reader


class PdaHistogramApp(ReaderSettingsApp):
    """The PDA reader's form as a tool: its *Load* computes the histograms into the workspace."""

    def __init__(self, reader: Any = None) -> None:
        super().__init__(reader if reader is not None else _new_reader())
        #: ``{stream: [(first, stop), ...]}`` from Burst IDs, ``None`` when whole streams are read.
        self.burst_slices: dict | None = None
        self.selection_label = ""
        self._results: queue.Queue = queue.Queue()
        self._busy = False
        self.load_files = self.compute
        self._make_inputs_help_and_tour()

    def _make_inputs_help_and_tour(self) -> None:
        """The Input sections of the two hand-offs, the ``?`` help and the guided tour."""
        from pathlib import Path

        from emtk.view_form import FormState

        from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
        from chisurf.plugins.burst.workspace_io import NamedWorkspaceInput, input_spec

        plugin = Path(__file__).resolve().parents[1]
        gui = plugin / "gui"
        self._rects: dict = {}
        titles = {"burst_ids": "Input: Burst IDs", "photons": "Input: photon streams"}
        self.inputs = {key: NamedWorkspaceInput("pda_histogram", key, app=self) for key in titles}
        self.input_specs = {key: input_spec(plugin / "manifest.json", key, title=title)
                            for key, title in titles.items()}
        for spec in self.input_specs.values():
            for section in spec.get("sections", []):
                for part in section.get("sections", []):
                    if (part.get("options") or {}).get("source") == "workspace_input_rows":
                        part["options"]["height"] = 80
        self.input_forms = {key: FormState() for key in titles}
        self.help_window = EmTkHelpWindow(title="PDA histograms — Help", resource=gui / "help.md",
                                          owner=self, on_start_guide=lambda: self.tour.start())
        self.tour = EmTkGuidedTour(steps=gui / "guide.json", owner=self, wait_for_controls=True,
                                   get_target_rect=lambda key: self.item_rects.get(key))
        previous = self.form.on_used

        def used(name: str) -> None:
            previous(name)
            self.tour.notify_used(name.split(".", 1)[-1])
            self.tour.notify_used(name)

        self.form.on_used = used
        for key, form in self.input_forms.items():
            form.on_used = lambda name, key=key: self.tour.notify_used(f"{key}.{name}")
        # The reader's sections (detector rows, time windows, file list) draw on forms of their own.
        sections = next((h.__self__ for h in self.drop_handlers if hasattr(h, "__self__")), None)
        for form in getattr(sections, "forms", {}).values():
            form.on_used = self.tour.notify_used

    # -- input -------------------------------------------------------------------------- #
    def _sections_model(self) -> Any:
        """The bound form model (its ``status`` is the line under the file list)."""
        handler = next((h for h in self.drop_handlers if hasattr(h, "__self__")), None)
        return handler.__self__.model if handler is not None else None

    def say(self, text: str) -> None:
        """Show *text* under the file list."""
        model = self._sections_model()
        if model is not None:
            model.status = text
        self.request_frame()

    def take_files(self, files, burst_slices=None, label: str = "") -> None:
        """Queue *files* (ticked) and, with Burst IDs, the photon intervals that count."""
        reader = self.model
        known = {row["path"] for row in reader.files}
        for path in files:
            if str(path) not in known:
                reader.files.append({"use": True, "path": str(path)})
        self.burst_slices = dict(burst_slices) if burst_slices else None
        self.selection_label = label
        n = sum(len(v) for v in (burst_slices or {}).values())
        self.say(f"{n} bursts of {label} ready: set up the PDA, then Load." if burst_slices
                 else f"{len(files)} photon stream(s) ready: set up the PDA, then Load.")

    # -- computing ---------------------------------------------------------------------- #
    def compute(self, filename: str) -> None:
        """Read *filename* with the reader on a worker; the datasets join the workspace in the next frame."""
        if self._busy:
            self.say("Still computing; wait for it to finish.")
            return
        self._busy = True
        reader, slices = self.model, self.burst_slices
        self.say("Computing S1S2 histograms…")

        def work() -> None:
            try:
                kwargs = {"burst_slices": slices} if slices else {}
                self._results.put((reader.get_data(filename=filename, **kwargs), None))
            except Exception as exc:  # noqa: BLE001 - said under the file list
                _log.exception("PDA histogram computation failed")
                self._results.put((None, exc))

        threading.Thread(target=work, name="pda-histogram", daemon=True).start()

    def _deliver(self) -> None:
        """Put a finished computation into the workspace (on the UI thread)."""
        from chisurf.core.plugin.workspace_input import register_result

        try:
            group, error = self._results.get_nowait()
        except queue.Empty:
            return
        self._busy = False
        if error is not None:
            self.say(f"Could not compute: {getattr(error, 'args', [str(error)])[-1]}")
            return
        curves = list(group) if hasattr(group, "__iter__") else [group]
        for curve in curves:
            curve.data_kind = "histogram"
            if self.selection_label:
                curve.name = f"{curve.name} ({self.selection_label})"
            register_result(curve, kind="histogram", name=str(curve.name))
        self.say(f"{len(curves)} PDA histogram(s) added to the Datasets: fit them in Analysis.")

    # -- the frame --------------------------------------------------------------------------- #
    @property
    def item_rects(self) -> dict:
        """Every named control of the window (the guided tour points at them)."""
        rects = {}
        for key, form in self.input_forms.items():  # ``burst_ids.workspace_input_rows``, ...
            rects.update({f"{key}.{name}": rect for name, rect in form.rects.items()})
        rects.update(self.form.rects)
        for key, rect in self.form.rects.items():  # the reader's sections: ``pda_files.load`` -> ``load``
            rects.setdefault(key.split(".", 1)[-1], rect)
        rects.update(self._rects)
        return rects

    def _remember(self, name: str) -> None:
        from emtk import im

        rect = im.get_item_rect()
        if rect is not None:
            self._rects[name] = tuple(rect)

    def _render(self) -> None:
        """Help and Guide, the two Inputs (Burst IDs, photon streams), then the reader's form."""
        from emtk import im
        from emtk.view_form import draw_form

        from chisurf.plugins.emtk_layout import action_button

        self._deliver()
        viewport = im.get_main_viewport()
        box = (*viewport.pos, *viewport.size)
        flags = im.WindowFlags.NO_TITLE_BAR | im.WindowFlags.NO_MOVE | im.WindowFlags.NO_RESIZE
        self.form.rects.clear()
        im.begin("##pda-histogram", box, flags=flags)
        im.begin_child("##pda-histogram-form")
        if action_button("help"):
            self.help_window.show()
        self._remember("help")
        im.same_line()
        if action_button("guide"):
            self.tour.start()
        self._remember("guide")
        im.separator()
        for key, spec in self.input_specs.items():
            form = self.input_forms[key]
            form.rects.clear()
            im.push_id(key)
            draw_form(spec, self.inputs[key], form)
            im.pop_id()
        draw_form(self.spec, self.model, self.form)
        im.end_child()
        im.end()
        self.help_window.draw(box)
        self.tour.draw(*viewport.size)

    def animating(self) -> bool:
        """Keep drawing while a computation runs, so its result is delivered."""
        return self._busy or super().animating()


def create_app(**_kwargs) -> PdaHistogramApp:
    """Factory named by ``entrypoints.emtk``."""
    from chisurf.emtk.i18n import install

    install()
    return PdaHistogramApp()


make_app = create_app


def receive_photons(app: PdaHistogramApp, payload: dict) -> None:
    """Hand-off receiver (``photons``): queue the photon streams ``payload["files"]``."""
    from chisurf.core.plugin.workspace_input import read_address

    files = payload.get("files") or []
    files = [read_address(str(f)) for f in (files if isinstance(files, list) else [files])]
    app.take_files(files)


def receive_burst_ids(app: PdaHistogramApp, payload: dict) -> None:
    """Hand-off receiver (``burst_ids``): only the exported bursts' photons enter the histograms."""
    from chisurf.plugins.burst.burst_ids_input import selection_payload

    given = selection_payload(payload["ids"])
    app.take_files(list(given["burst_slices"]), given["burst_slices"], given["selection"])


__all__ = ["PdaHistogramApp", "create_app", "make_app", "receive_burst_ids", "receive_photons"]
