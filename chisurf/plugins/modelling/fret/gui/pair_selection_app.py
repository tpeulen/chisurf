"""The native pair selection window: which FRET pairs to measure to tell the conformations of a trajectory apart.

The run is :func:`..core.pair_run.run_pair_selection`; this file is the session around it (a worker thread, the rows
of the table) and the window: the fields declared in ``pair_selection.view.json``, three file rows, a results table
(``data_table``) and a decay plot. The shell (dialogs, Help, guided tour) is the shared :class:`chisurf.emtk.card_shell.CardShell`.
"""

from __future__ import annotations

import json
import os
import queue
import threading
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from emtk import im, implot
from emtk.docking import DockManager, Region, Split
from emtk.i18n import tr
from emtk.view_form import FormState, draw_form

from chisurf.emtk.card_shell import CardShell
from chisurf.plugins.emtk_layout import (
    LabelColumn,
    action_caption,
    action_tooltip,
    labelled,
    layout_spec,
    tool_header,
)

from ..core.pair_run import PairParams, PairResult, missing_trajectory, run_pair_selection

HERE = Path(__file__).resolve().parent
RES = HERE / "resources" / "pair_selection"
SPEC = HERE / "pair_selection.view.json"
TRAJ_FILTER = "Trajectories (*.dcd *.xtc *.trr *.h5 *.nc *.pdb);;All files (*)"
TOP_FILTER = "PDB files (*.pdb);;All files (*)"
FPS_FILTER = "JSON-Files (*.fps.json *.json);;All files (*)"
EXPORT_FILTER = "Text files (*.txt);;All files (*)"
TOPOLOGY_SUFFIXES = (".pdb", ".ent", ".cif")

#: ``(key, caption, attr, dialog title, filters, tooltip, browse tooltip, placeholder)`` of the file rows, in order.
PATH_ROWS = (
    (
        "trajectory",
        "Trajectory",
        "trajectory",
        "Open Trajectory",
        TRAJ_FILTER,
        "The trajectory to select pairs from, picked in the Input section above.",
        "Choose the trajectory file.",
        "Pick a trajectory in the Input section",
    ),
    (
        "topology",
        "Topology (optional)",
        "topology",
        "Open Topology",
        TOP_FILTER,
        "The PDB that names the atoms; a DCD stores coordinates only, so it needs one.",
        "Choose the topology PDB.",
        "PDB naming the atoms (needed for a DCD)",
    ),
    (
        "fps_json",
        "FPS JSON (optional)",
        "fps_json",
        "Open FPS JSON",
        FPS_FILTER,
        "Labelling positions and distances: when given they are the candidate sites and pairs "
        "(the residue fields are then not used).",
        "Choose the FPS JSON file.",
        "Candidate pairs from an fps.json (optional)",
    ),
)

#: The example's settings: every fifth of the 894 frames, so that a run takes seconds.
EXAMPLE = {
    "chain": "A",
    "residues": "8,36,44,60,69,86,119,132,150",
    "atom": "CB",
    "r0": 52.0,
    "err": 0.06,
    "max_pairs": 6,
    "stride": 5,
}

RESULT_TABLE = {
    "sections": [
        {
            "type": "custom",
            "key": "data_table",
            "description": "The chosen pairs in the order they were added, with the mean RMSD after each.",
            "options": {
                "source": "result_rows",
                "height": 190,
                "row_key": "number",
                "columns": [
                    {
                        "key": "number",
                        "title": "#",
                        "width": 50,
                        "description": "Order in which the pair was added.",
                    },
                    {
                        "key": "pair",
                        "title": "Pair",
                        "description": "The two residues: chain:name+number - chain:name+number.",
                    },
                    {
                        "key": "rmsd",
                        "title": "<<RMSD>> (Å)",
                        "width": 120,
                        "format": "%.2f",
                        "description": "Mean RMSD between the conformations the pairs chosen so far cannot distinguish.",
                    },
                ],
            },
        }
    ]
}


@dataclass
class PairSession(PairParams):
    """The fields of the window (a form reads and writes them by name) and the run behind the Run button."""

    def __post_init__(self) -> None:
        self.result: PairResult | None = None
        self.rows: list[dict] = []
        self.running = False
        self.status = ""
        self.status_error = False
        self._queue: queue.SimpleQueue = queue.SimpleQueue()
        self._thread: threading.Thread | None = None
        self.on_change = lambda: None
        self.on_message = lambda title, text: None

    # form hooks
    def enabled(self, name: str) -> bool:
        if self.running:
            return False
        has_fps = bool(self.fps_json.strip()) and os.path.isfile(self.fps_json.strip())
        if name in ("chain", "residues", "atom"):
            return not has_fps
        if name == "use_av":
            return has_fps
        if name in ("av_samples", "av_max_points"):
            return has_fps and self.use_av
        return True

    def params(self) -> PairParams:
        return PairParams(**{k: getattr(self, k) for k in asdict(PairParams())})

    def say(self, text: str, error: bool = False) -> None:
        self.status, self.status_error = text, error
        self.on_change()

    # run
    def start(self) -> bool:
        """Run the selection on a worker (the table is emptied first)."""
        if self.running:
            return False
        self.result, self.rows = None, []
        self.running = True
        self.say("Running the pair selection...")
        params = self.params()
        self._thread = threading.Thread(
            target=self._work, args=(params,), daemon=True, name="pair-selection"
        )
        self._thread.start()
        return True

    def _work(self, params: PairParams) -> None:
        try:
            result = run_pair_selection(params)
        except Exception as exc:  # noqa: BLE001 - shown in the window
            self._queue.put(("error", str(exc)))
        else:
            self._queue.put(("done", result))
        self.on_change()

    def poll(self) -> bool:
        """Take the finished run, if any; True when the window must be redrawn."""
        changed = False
        while True:
            try:
                kind, payload = self._queue.get_nowait()
            except queue.Empty:
                return changed
            changed = True
            self.running = False
            if kind == "error":
                self.say(f"FRET pair selection failed: {payload}", True)
                self.on_message("FRET pair selection failed", payload)
            else:
                self.result = payload
                self.rows = [
                    {"number": n, "pair": pair, "rmsd": rmsd} for n, pair, rmsd in payload.rows()
                ]
                self.say(" ".join([f"{len(self.rows)} pairs chosen."] + list(payload.notes)))
                for text in payload.warnings:
                    self.on_message("AV backend unavailable", text)

    def wait(self, timeout: float = 120.0) -> bool:
        """Block until the run is over (tests); False on a timeout."""
        thread = self._thread
        if thread is not None:
            thread.join(timeout)
        self.poll()
        return not self.running

    def export(self, path: str) -> bool:
        if self.result is None:
            self.say("Nothing to export: run the selection first.", True)
            return False
        self.result.export(path)
        self.say(f"Exported {len(self.rows)} pairs to {path}")
        return True

    def export_settings(self) -> dict:
        return asdict(self.params())

    def restore_settings(self, settings: dict) -> None:
        for key, default in asdict(PairParams()).items():
            if key in settings and isinstance(settings[key], type(default)):
                setattr(self, key, settings[key])


class _View:
    """What the results table reads."""

    def __init__(self, session: PairSession) -> None:
        self.session = session

    @property
    def result_rows(self):
        from chisurf.emtk.card_shell import Rows

        rows = Rows(self.session.rows)
        rows.revision = id(self.session.result)
        return rows

    def enabled(self, name: str) -> bool:
        return True


class PairSelectionCard(CardShell):
    """The pair selection window."""

    def __init__(self, session: PairSession | None = None) -> None:
        self.session = session or PairSession()
        spec = json.loads(SPEC.read_text(encoding="utf-8"))
        _spin(spec["sections"])
        self.spec = layout_spec(spec)
        self.labels = LabelColumn()
        super().__init__("Optimal FRET Pair Selection", RES, "pairs")
        self.view = _View(self.session)
        self.form = FormState(on_used=self.used)
        self.form.custom["pair_paths"] = self._draw_paths
        self.result_form = FormState(on_used=self.used)
        self.session.on_change = self.request_frame
        self.session.on_message = self.notify

    def build_docks(self) -> DockManager:
        docks = DockManager(Split("h", 0.52, Region("inputs"), Region("results")))
        docks.add_window("inputs", "Selection", self._draw_inputs, dock="inputs", closable=False)
        docks.add_window("results", "Results", self._draw_results, dock="results", closable=False)
        return docks

    # -- actions --------------------------------------------------------------------------------------------- #
    def set_path(self, attr: str, path: str) -> None:
        setattr(self.session, attr, str(path))
        self.used(attr)
        self.used(f"{attr}_browse")  # the tour's await steps name the button
        # The first tour card is naturally placed beside the trajectory row.  In
        # this two-dock layout that puts its navigation buttons over the results
        # table, whose input wins the click.  Once the awaited browse action is
        # complete, move the card to unused input-pane space so Next remains a
        # real, clickable tour control.
        if attr == "trajectory" and self.tour.active and self.tour.step_idx == 1:
            self.tour.card_offset = (-520.0, 320.0)
        self.session.say("")

    def load_example(self) -> bool:
        """The shipped trajectory of T4 lysozyme with nine candidate sites (:data:`EXAMPLE`)."""
        from chisurf.plugins.traj.demo_data import example_paths

        try:
            trajectory, topology = example_paths()
        except FileNotFoundError as exc:
            self.session.say(str(exc), True)
            return False
        self.session.restore_settings(
            {"trajectory": str(trajectory), "topology": str(topology), "fps_json": "", **EXAMPLE}
        )
        self.session.say(tr("Example loaded: T4 lysozyme, 9 candidate sites. Press Run selection."))
        self.used("load_example")
        return True

    def run(self) -> None:
        if self.session.start():
            self.used("run")

    def export(self) -> None:
        if self.session.result is None:
            self.session.say("Nothing to export: run the selection first.", True)
            return
        directory = os.path.dirname(self.session.trajectory) if self.session.trajectory else ""
        self.save_file(
            "Export pair selection",
            EXPORT_FILTER,
            self._export,
            filename="pair_selection.txt",
            directory=directory,
        )

    def _export(self, path: str) -> None:
        self.session.export(str(path))
        self.used("export")

    def before_frame(self) -> None:
        if self.session.poll():
            self.status, self.status_error = self.session.status, self.session.status_error
        self.status, self.status_error = self.session.status, self.session.status_error

    def animating(self) -> bool:
        return super().animating() or self.session.running

    def next_frame_in(self):
        return 0.1 if self.session.running else super().next_frame_in()

    def label_column(self) -> float:
        if not self.labels.ready:
            captions = [r[1] for r in PATH_ROWS] + [
                s["label"] for s in labelled(self.spec["sections"])
            ]
            self.labels.measure(captions)
            self.labels.pad(self.spec["sections"])
        return self.labels.x

    def _draw_paths(self, section, model, state, width) -> None:
        label_w = self.label_column()
        for row in PATH_ROWS:
            key, caption, attr, _title, _filters, tip, _browse_tip, hint = row
            im.align_text_to_frame_padding()
            im.text(caption)
            im.same_line(label_w)
            im.set_next_item_width(max(80.0, width - label_w))
            im.input_text(
                f"##{key}",
                getattr(self.session, attr) or "",
                hint=hint,
                flags=im.InputTextFlags.READ_ONLY,
                elide_start=True,
            )
            im.set_item_tooltip(tip)
            self.remember(key)

    def _draw_inputs(self, box) -> None:
        s = self.session
        tool_header(
            self,
            example=self.load_example,
            example_tip=tr("A simulated motion of T4 lysozyme and nine sites to choose from."),
            enabled=not s.running,
        )
        missing = missing_trajectory(s.params())
        pressed = self.toolbar(
            [
                {
                    "label": "Run selection",
                    "key": "run",
                    "enabled": not s.running and not missing,
                    "tip": missing
                    or "Compute the efficiencies and choose the most informative pairs.",
                },
                {
                    "label": action_caption("export"),
                    "key": "export",
                    "enabled": s.result is not None and not s.running,
                    "tip": action_tooltip(
                        "export", "Write the chosen pairs and their <<RMSD>> to a text file."
                    )
                    if s.result is not None
                    else "Press Run selection first.",
                },
            ]
        )
        {
            None: lambda: None,
            "run": self.run,
            "export": self.export,
        }[pressed]()
        if s.running:
            im.text_disabled(tr("Working..."))
            self.remember("working")
        elif missing:
            im.text_wrapped(tr(missing))
        self.status_line()
        im.separator()
        # The Input section is a form of its own: drawn before (not inside) the main form.
        if getattr(self, "files_input", None) is None:
            from chisurf.plugins.curve_input import CurveInput

            #: The trajectory, its topology and an FPS plan come from the Datasets workspace.
            self.files_input = CurveInput(
                "fret_docking", self, name="pair_inputs", title="", height=72.0
            )
        im.begin_disabled(s.running)
        rects: dict = {}
        self.files_input.draw(rects, on_used=lambda _k: self.used("pair_inputs"))
        im.end_disabled()
        self.form.rects.clear()
        self.label_column()
        draw_form(self.spec, s, self.form)
        self.item_rects.update(self.form.rects)
        if rects:
            self.item_rects["pair_inputs"] = rects.get("workspace_input_rows") or next(
                iter(rects.values())
            )

    def _draw_results(self, box) -> None:
        s = self.session
        self.result_form.rects.clear()
        if not s.rows:
            im.text_wrapped(tr("No result yet: choose a trajectory and press Run selection."))
            self.remember("empty_results")
        draw_form(RESULT_TABLE, self.view, self.result_form)
        self.item_rects.update(self.result_form.rects)
        if s.result is not None and implot.begin_plot("##pairdecay", (-1, -1)):
            implot.setup_axes("Pairs added", "<<RMSD>> (Å)")
            decay = np.asarray(s.result.decay, dtype=float)
            implot.set_next_line_style((31, 119, 180, 255), 2.0)
            implot.plot_line("<<RMSD>>", np.arange(1, len(decay) + 1, dtype=float), decay)
            # inside the plot: after end_plot() the last item is the legend
            self.remember("decay_plot", (*implot.get_plot_pos(), *implot.get_plot_size()))
            implot.end_plot()
            im.set_item_tooltip(
                tr(
                    "The mean RMSD against the number of pairs chosen: how fast the conformations become distinguishable."
                )
            )

    def export_settings(self) -> dict:
        return self.session.export_settings()

    def restore_settings(self, settings: dict) -> None:
        if isinstance(settings, dict):
            self.session.restore_settings(settings)


def _spin(sections) -> None:
    for section in sections:
        if (
            section.get("type") == "value"
            and section.get("kind") in ("int", "float")
            and not section.get("read_only")
        ):
            section["style"] = "spin"
            section.setdefault("step", 1)
        _spin(section.get("sections", []))


def make_app(session: PairSession | None = None) -> PairSelectionCard:
    """The pair selection window."""
    from chisurf.emtk.i18n import install

    install()
    return PairSelectionCard(session)


__all__ = ["PairSelectionCard", "PairSession", "make_app"]
