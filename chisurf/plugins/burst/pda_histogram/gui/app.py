"""PDA histograms: photon streams (with their recorded bursts) in, S1S2 histograms for fitting out.

The tool has no input list: it is opened on data, from a dataset's *Open in…* (photon streams, burst
runs, Burst IDs) or from ndX's *Send selection to → PDA*. Under the *Bursts* line and *Compute S1S2
histograms* sits the PDA reader's settings form (colours, detector rows, segmentation, photon-number
window, time windows) over a :class:`~chisurf.core.experiments.pda2c.Pda2cReader`; its file list (drop
files, tick entries) is shown in advanced mode only. Nothing is computed until the user presses
*Compute S1S2 histograms*. Every time window becomes a dataset of the PDA experiment in the Datasets
workspace, which the *Analysis* tab fits.

Photons already in the workspace come with what was done to them: their measurement container
records the burst runs searched on them and the Burst IDs exported from those runs (ndX), each with
its provenance. The *Bursts* chooser lists that processing (:func:`~chisurf.plugins.burst.burst_ids_input.associated_bursts`)
and takes the newest Burst IDs, else the newest burst run; only a stream with no burst processing is
read whole. Burst IDs (``burst_ids``) and burst runs (``bursts``) handed over directly are chosen as given.
"""

from __future__ import annotations

import logging
import queue
import threading
from typing import Any

import numpy as np
from emtk.i18n import tr

from chisurf.emtk.reader_settings import ReaderSettingsApp

_log = logging.getLogger(__name__)


def _new_reader() -> Any:
    """A PDA reader of the PDA experiment, with the reader's defaults."""
    import chisurf as cs
    from chisurf.core.experiments import types as experiment_types
    from chisurf.core.experiments.bootstrap import ensure_experiments_registered
    from chisurf.core.experiments.pda2c import Pda2cReader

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
    # Nothing is read before the user has set the analysis up and presses Compute.
    reader.auto_load = False
    return reader


class PdaHistogramApp(ReaderSettingsApp):
    """The PDA reader's form as a tool: *Compute S1S2 histograms* puts them into the workspace."""

    def __init__(self, reader: Any = None) -> None:
        super().__init__(reader if reader is not None else _new_reader())
        #: ``{stream: [(first, stop), ...]}`` from Burst IDs, ``None`` when whole streams are read.
        self.burst_slices: dict | None = None
        self.selection_label = ""
        #: The photon streams (or burst runs, Burst IDs) handed over, and the burst processing their
        #: containers record (``associated_bursts``); ``choice`` indexes :attr:`bursts_options`.
        #: (Not ``sources``: those are the reader form's declared file inputs.)
        self.handed_over: list[str] = []
        self.choices: list[dict] = []
        self.choice = 0
        self._queued: list[str] = []
        self._results: queue.Queue = queue.Queue()
        self._busy = False
        self.load_files = self.compute
        self._make_inputs_help_and_tour()

    def _make_inputs_help_and_tour(self) -> None:
        """The Compute row, the ``?`` help and the guided tour.

        The tool has no input list: it is opened on data, from a dataset's *Open in…* (photon
        streams, burst runs, Burst IDs) or from ndX's *Send selection to → PDA*. The reader's
        file list (drop files, tick entries) is an advanced control.
        """
        import json
        from pathlib import Path

        from emtk.view_form import FormState

        from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow

        gui = Path(__file__).resolve().parent
        self._rects: dict = {}
        self.action_spec = json.loads((gui / "pda_histogram.view.json").read_text(encoding="utf-8"))
        self.action_form = FormState()
        # The reader's spec without its file list: shown only in advanced mode.
        self.simple_spec = {
            **self.spec,
            "sections": [s for s in self.spec.get("sections", []) if s.get("title") != "Files"],
        }
        self.help_window = EmTkHelpWindow(
            title="PDA histograms — Help",
            resource=gui / "help.md",
            owner=self,
            on_start_guide=lambda: self.tour.start(),
        )
        self.tour = EmTkGuidedTour(
            steps=gui / "guide.json",
            owner=self,
            wait_for_controls=True,
            get_target_rect=lambda key: self.item_rects.get(key),
        )
        previous = self.form.on_used

        def used(name: str) -> None:
            previous(name)
            self.tour.notify_used(name.split(".", 1)[-1])
            self.tour.notify_used(name)

        self.form.on_used = used
        self.action_form.on_used = self.tour.notify_used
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
        """Queue *files* (ticked) and, with Burst IDs, the photon intervals that count.

        What this tool queued before is replaced; entries the user dropped on the list stay.
        """
        reader = self.model
        reader.files[:] = [row for row in reader.files if row["path"] not in self._queued]
        known = {row["path"] for row in reader.files}
        for path in files:
            if str(path) not in known:
                reader.files.append({"use": True, "path": str(path)})
        self._queued = [str(path) for path in files]
        self.burst_slices = dict(burst_slices) if burst_slices else None
        self.selection_label = label
        n = sum(len(v) for v in (burst_slices or {}).values())
        self.say(
            f"{n} bursts of {label} ready: check the settings, then Compute S1S2 histograms."
            if burst_slices
            else f"{len(files)} photon stream(s) ready: check the settings, then "
            "Compute S1S2 histograms."
        )

    @property
    def bursts_options(self) -> list[str]:
        """The *Bursts* chooser's entries: the whole streams, then :attr:`choices`."""
        return ["Whole photon streams (no burst selection)"] + [c["label"] for c in self.choices]

    def offer(self, addresses, prefer=None) -> None:
        """Take *addresses* (photon streams, burst runs or Burst IDs) with the burst processing their
        containers record, and choose *prefer* (one address, or several read together), else the
        newest processing: per measurement, its newest Burst IDs, else its newest burst run."""
        from chisurf.plugins.burst.burst_ids_input import associated_bursts
        from chisurf.plugins.core.formats.address import container_of

        self.handed_over = [str(a) for a in addresses]
        choices: list[dict] = []
        seen: set = set()
        newest: dict = {}
        for address in self.handed_over:
            for choice in associated_bursts(address):
                if choice["address"] not in seen:
                    seen.add(choice["address"])
                    choices.append(choice)
                    newest.setdefault(str(container_of(choice["address"])), choice["address"])
        if len(newest) > 1:
            # Entries of several measurements read alike ("Burst run: ..."): name the measurement.
            from pathlib import Path

            paths = {k: Path(k) for k in newest}
            stems = [p.stem for p in paths.values()]
            names = {
                k: p.stem if stems.count(p.stem) == 1 else f"{p.parent.name}/{p.stem}"
                for k, p in paths.items()
            }
            choices = [
                {**c, "label": f"{names[str(container_of(c['address']))]}: {c['label']}"}
                for c in choices
            ]
        together = list(prefer) if isinstance(prefer, (list, tuple)) and len(prefer) > 1 else None
        if together is None and len(newest) > 1:
            together = list(newest.values())
        if together:
            # Several measurements (or several selections) are read as one population.
            places = {str(container_of(a)) for a in together}
            choices.insert(
                0,
                {
                    "kind": "together",
                    "addresses": together,
                    "label": f"Newest bursts of {len(places)} measurements"
                    if prefer is None
                    else f"Burst IDs: {len(together)} selections of {len(places)} measurement(s)",
                    "tooltip": "Read together:\n" + "\n".join(together),
                },
            )
            prefer = None
        elif isinstance(prefer, (list, tuple)):
            prefer = prefer[0] if prefer else None
        self.choices = choices
        wanted = [i for i, c in enumerate(choices) if prefer and c.get("address") == str(prefer)]
        self.choice = (wanted[0] + 1) if wanted else (1 if choices else 0)
        if not choices or (prefer and not wanted):
            # A plain file (no container), or something handed over the container does not list.
            self.choice = 0
        # Whole streams of a container are its photon members, not a burst run or a selection.
        self._streams = [a for a in self.handed_over if a not in seen] or [
            str(container_of(a) or a) for a in self.handed_over
        ]
        self.apply_choice()

    def _runs_of(self, addresses) -> list[str]:
        """The burst runs of *addresses*: a run itself, or the run Burst IDs were chosen from."""
        from chisurf.plugins.burst.burst_ids_input import selection_payload

        kinds = {c.get("address"): c["kind"] for c in self.choices}
        runs: list[str] = []
        for address in addresses:
            if kinds.get(address, "burst_ids") != "burst_ids":
                runs.append(address)
                continue
            try:
                runs += selection_payload([address])["runs"]
            except Exception:  # noqa: BLE001 - unreadable Burst IDs are named where they are read
                _log.debug("no burst run for %s", address, exc_info=True)
        return runs

    def _take_run_setup(self, runs) -> str:
        """Fill the detector rows from the setup the burst search of *runs* recorded; its name.

        The rows otherwise hold the setup used last, or fixed channels without gates: of a PIE or
        ALEX measurement the directly excited acceptor photons then count as FRET. The rows stay
        as they are when the runs record no detectors, and the user can still change them.
        """
        from chisurf.plugins.burst.workspace_io import run_setup

        model = self._sections_model()
        setup = next((s for s in map(run_setup, runs) if s.get("detectors")), None)
        if model is None or setup is None:
            return ""
        name = str(setup.get("name") or setup.get("setup_name") or "burst run")
        if name in model.setups and model.setups[name].get("detectors") != setup["detectors"]:
            name = f"{name} (burst run)"  # the saved setup was changed after the search
        model.setups[name] = setup
        model.setup = name
        return name

    def _only_given_streams(self, slices: dict) -> dict:
        """*slices* of the photon streams handed over, when streams (not their bursts) were handed."""
        given = {s for s in getattr(self, "_streams", []) if s in self.handed_over}
        kept = {k: v for k, v in slices.items() if k in given}
        return kept or slices

    def apply_choice(self) -> None:
        """Queue what the *Bursts* chooser names."""
        from chisurf.plugins.burst.burst_ids_input import entry_slices, selection_payload

        if self.choice <= 0 or self.choice > len(self.choices):
            self.take_files(getattr(self, "_streams", self.handed_over))
            return
        choice = self.choices[self.choice - 1]
        addresses = choice.get("addresses") or [choice["address"]]
        self._take_run_setup(self._runs_of(addresses))
        if choice["kind"] == "together":
            slices: dict = {}
            for address in choice["addresses"]:
                entry = next(
                    (c for c in self.choices if c.get("address") == address),
                    {"kind": "burst_ids", "address": address},
                )
                try:
                    for stream, pairs in entry_slices(entry).items():
                        slices.setdefault(stream, []).extend(map(tuple, pairs))
                except Exception as exc:  # noqa: BLE001 - one unreadable entry is named, the rest read
                    _log.warning("Bursts of %s are left out: %s", address, exc)
            slices = self._only_given_streams(slices)
            self.take_files(list(slices), slices, choice["label"])
        elif choice["kind"] == "burst_ids":
            given = selection_payload([choice["address"]])
            slices = self._only_given_streams(given["burst_slices"])
            self.take_files(list(slices), slices, given["selection"])
        else:
            run = choice["address"].rsplit("/", 1)[-1]
            self.take_files([choice["address"]], None, run)
            self.say(
                f"The bursts of the burst run {run} are ready: check the settings, then Compute "
                "S1S2 histograms."
            )

    def load_example(self) -> None:
        """*Load example*: a simulated burst run with two FRET levels, handed over as data is."""
        from chisurf.core.api import dataset_objects
        from chisurf.plugins.burst.example_data import burst_run

        try:
            uid = burst_run()["datasets"][0]
            run = next(str(d.address) for d in dataset_objects() if d.unique_identifier == uid)
        except Exception as exc:  # noqa: BLE001 - said in the window, never raised into the frame
            _log.exception("the PDA histogram example could not be made")
            self.say(f"The example could not be made: {exc}")
            return
        self.offer([run], prefer=run)
        self.tour.notify_used("load_example")

    def _draw_bursts_choice(self) -> None:
        """The *Bursts* chooser: whole streams, or the burst processing recorded for them."""
        from emtk import im

        im.text(tr("Bursts"))
        im.same_line()
        changed, index = im.combo("##bursts", self.choice, self.bursts_options)
        tooltip = tr(
            "Which photons enter the histograms. Listed are the Burst IDs exported from ndX "
            "and the burst runs recorded in the measurement container of the chosen photons, "
            "newest first; the whole streams only when nothing was processed."
        )
        if not self.handed_over:
            tooltip += "\n\n" + self.data_hint
        elif 0 < self.choice <= len(self.choices):
            tooltip += "\n\n" + self.choices[self.choice - 1]["tooltip"]
        im.set_item_tooltip(tooltip)
        self._remember("bursts")
        if changed and index != self.choice:
            self.choice = index
            self.apply_choice()

    # -- the Compute row ------------------------------------------------------------------ #
    @property
    def has_data(self) -> bool:
        """Whether photons were handed over (or, in advanced mode, dropped on the file list)."""
        return bool(self.handed_over or self.model.files)

    @property
    def data_hint(self) -> str:
        """Where the data comes from, shown while nothing was handed over."""
        return tr(
            "Open this tool on data: right-click photons, a burst run or Burst IDs in the "
            "Datasets and choose Open in… → PDA histograms, or in ndX use Send selection to → PDA."
        )

    @property
    def status_text(self) -> str:
        """The line under the Compute button."""
        model = self._sections_model()
        return str(getattr(model, "status", "") or "")

    def enabled(self, name: str) -> bool:
        """*Compute* needs ticked photons and no computation running."""
        if name == "compute_histograms":
            model = self._sections_model()
            return not self._busy and bool(model is not None and model.checked_paths())
        return True

    def compute_histograms(self) -> None:
        """Compute the S1S2 histograms of the chosen bursts (the file list's own *Load*)."""
        model = self._sections_model()
        if model is not None:
            model.load()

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
        if not any(np.any(c.pda["s1s2"]) for c in curves if getattr(c, "pda", None)):
            self.say(
                "The histograms are empty: no photons in the channels and windows of the "
                "detector rows. Check the setup under Advanced."
            )
            return
        self.say(f"{len(curves)} PDA histogram(s) added to the Datasets: fit them in Analysis.")

    # -- the frame --------------------------------------------------------------------------- #
    @property
    def item_rects(self) -> dict:
        """Every named control of the window (the guided tour points at them)."""
        rects = dict(self.action_form.rects)
        rects.update(self.form.rects)
        for (
            key,
            rect,
        ) in self.form.rects.items():  # the reader's sections: ``pda_files.load`` -> ``load``
            rects.setdefault(key.split(".", 1)[-1], rect)
        rects.update(self._rects)
        return rects

    def _remember(self, name: str) -> None:
        from emtk import im

        rect = im.get_item_rect()
        if rect is not None:
            self._rects[name] = tuple(rect)

    def _draw_example_button(self) -> None:
        from chisurf.plugins.emtk_layout import action_button

        if action_button("example"):
            self.load_example()
        self._remember("load_example")

    def _render(self) -> None:
        """Help, Guide and Advanced, the Bursts chooser, Compute, then the reader's settings."""
        from emtk import im
        from emtk.view_form import draw_form

        from chisurf.emtk.advanced import advanced_mode, draw_toggle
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
        im.same_line()
        self._draw_example_button()
        im.same_line()
        draw_toggle()
        self._remember("advanced")
        im.separator()
        if self.handed_over:
            self._draw_bursts_choice()
        self.action_form.rects.clear()
        draw_form(self.action_spec, self, self.action_form)
        im.separator()
        draw_form(self.spec if advanced_mode() else self.simple_spec, self.model, self.form)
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


def _addresses(value) -> list[str]:
    """The read addresses of a hand-off field (one address or a list)."""
    from chisurf.core.plugin.workspace_input import read_address

    values = value if isinstance(value, list) else ([value] if value else [])
    return [read_address(str(v)) for v in values]


def receive_photons(app: PdaHistogramApp, payload: dict) -> None:
    """Hand-off receiver (``photons``): the photon streams ``payload["files"]`` with the burst runs and
    Burst IDs their containers record; the newest of those is chosen."""
    app.offer(_addresses(payload.get("files")))


def receive_bursts(app: PdaHistogramApp, payload: dict) -> None:
    """Hand-off receiver (``bursts``): the bursts of the burst run ``payload["runs"]``."""
    runs = _addresses(payload.get("runs"))
    app.offer(runs, prefer=runs[0] if runs else None)


def receive_burst_ids(app: PdaHistogramApp, payload: dict) -> None:
    """Hand-off receiver (``burst_ids``, sent by ndX with the selection's provenance): only the
    exported bursts' photons enter the histograms; several selections are read together."""
    ids = _addresses(payload["ids"])
    app.offer(ids, prefer=ids)


__all__ = [
    "PdaHistogramApp",
    "create_app",
    "make_app",
    "receive_burst_ids",
    "receive_bursts",
    "receive_photons",
]
