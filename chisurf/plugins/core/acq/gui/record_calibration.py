"""Calibration mode: measure the reference samples step by step and keep what they give.

The steps are data (``calibration_steps.json``, named by the Calibration entry of
``user_modes.json``); each names an analysis of :mod:`..live.calibration.live_steps`. Measure
records the step's sample for its duration (a normal recording, kept beside the others); when
the run ends its analysis runs on the run's per-channel micro-time histograms and the result
is stored, with the recording's path and the time, in the instrument calibration file
(``<output>/calibration/instrument_calibration.json``) -- the latest result per step.

Routine references (``routine: true`` steps: dark counts, buffer, the reference dye) are the
daily check of a mode with ``requires_references`` (Simple): each is a button; a result counts
for ``max_age_h`` and is checked against the step's ``spec``. Start of a real measurement waits
for all of them in spec -- "All OK" -- unless the user overrides (logged). Every routine result is
appended to ``<output>/calibration/reference_history.jsonl`` and its recording kept beside the
others, for whoever services the instrument.
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Any

from emtk import im
from emtk.i18n import tr

HERE = Path(__file__).resolve().parent
CALIBRATION_FILE = "instrument_calibration.json"
HISTORY_FILE = "reference_history.jsonl"


def load_steps(name: str = "calibration_steps.json") -> list[dict]:
    path = HERE / (name or "calibration_steps.json")
    try:
        return list(json.loads(path.read_text(encoding="utf-8")).get("steps") or [])
    except (OSError, ValueError):
        return []


class CalibrationMixin:
    """The Calibration dock's model (mixed into the Record tool's model)."""

    calibration_step = ""
    #: override of the routine references: real measurements without them (until restart)
    references_override = False
    #: the gate on the simulator too (screenshots, tests); a real device is always gated
    references_for_simulator = False

    # -- the steps and their results ---------------------------------------------------------
    def calibration_steps(self) -> list[dict]:
        return load_steps(getattr(self.ui, "calibration", "") or "calibration_steps.json")

    def _calibration_path(self) -> Path:
        return Path(self.output_dir) / "calibration" / CALIBRATION_FILE

    def calibration_results(self) -> dict:
        try:
            return json.loads(self._calibration_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _selected_step(self) -> dict | None:
        steps = self.calibration_steps()
        if not steps:
            return None
        return next((s for s in steps if s.get("id") == self.calibration_step), steps[0])

    def calibration_rows(self) -> list[dict]:
        results = self.calibration_results()
        rows = []
        for s in self.calibration_steps():
            r = results.get(s["id"]) or {}
            rows.append({"id": s["id"], "step": tr(s.get("title", s["id"])),
                         "result": ("✗ " + "; ".join(r["failures"])) if r.get("failures")
                         else r.get("summary", "—"),
                         "when": (r.get("time") or "")[:16].replace("T", " "),
                         "selected": s["id"] == (self._selected_step() or {}).get("id")})
        return rows

    def select_calibration_step(self, row: dict) -> None:
        if isinstance(row, dict) and row.get("id"):
            self.calibration_step = row["id"]

    # -- routine references (Simple mode's daily check) ----------------------------------------
    def routine_steps(self) -> list[dict]:
        return [s for s in self.calibration_steps() if s.get("routine")]

    def reference_state(self, step: dict) -> tuple[str, str]:
        """``ok`` (in spec, recent), ``fail`` (out of spec), ``due`` (none or too old), with
        what the user reads."""
        r = self.calibration_results().get(step["id"]) or {}
        if not r:
            return "due", tr("Not measured yet")
        try:
            age_h = (datetime.datetime.now()
                     - datetime.datetime.fromisoformat(r["time"])).total_seconds() / 3600.0
        except (KeyError, ValueError):
            age_h = float("inf")
        if age_h > float(step.get("max_age_h", 24)):
            return "due", tr("Measured {when}; due again").format(when=r.get("time", "")[:16].replace("T", " "))
        if r.get("failures"):
            return "fail", "; ".join(r["failures"])
        return "ok", r.get("summary", "")

    @property
    def references_required(self) -> bool:
        return bool(getattr(self.ui, "requires_references", False)) and (
            getattr(self, "source_kind", "") == "device" or self.references_for_simulator)

    @property
    def references_ok(self) -> bool:
        return all(self.reference_state(s)[0] == "ok" for s in self.routine_steps())

    @property
    def references_hidden(self) -> bool:
        return not getattr(self.ui, "requires_references", False) or not self.routine_steps()

    def references_block_start(self) -> bool:
        return (self.references_required and not self.references_ok and not self.references_override
                and getattr(self, "_calibrating", None) is None)

    def reference_verdict(self) -> tuple[str, str]:
        """(``ok``|``fail``|``due``, the line above the buttons)."""
        states = [(s, *self.reference_state(s)) for s in self.routine_steps()]
        failed = [(s, why) for s, st, why in states if st == "fail"]
        if failed:
            return "fail", tr("Out of spec — call service: {what}").format(
                what=", ".join(tr(s.get("title", s["id"])) for s, _ in failed))
        due = [s for s, st, _ in states if st == "due"]
        if due:
            return "due", tr("Measure the references first")
        return "ok", tr("All OK — the instrument is in spec")

    def measure_reference(self, step_id: str) -> bool:
        self.calibration_step = step_id
        return self.calibration_measure()

    def override_references(self) -> None:
        """Measure without today's references: allowed, and written down."""
        self.references_override = True
        self._append_history({"time": datetime.datetime.now().isoformat(timespec="seconds"),
                              "override": True, "verdict": self.reference_verdict()[1]})
        self.status_text = tr("References overridden")
        self.status_detail = tr("Measurements are allowed without in-spec references; noted in the log.")

    def _append_history(self, entry: dict) -> None:
        path = self._calibration_path().with_name(HISTORY_FILE)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry) + "\n")
        except OSError:
            pass

    # -- measuring -----------------------------------------------------------------------------
    def calibration_measure(self) -> bool:
        """Record the selected step's sample for its duration; analysed when the run ends."""
        step = self._selected_step()
        if step is None or self.running:
            return False
        self.calibration_step = step["id"]
        durations = getattr(self, "_calibration_durations", {})
        saved = (self.run_name, self.stop_after, self.duration_s)
        self.stop_after = True
        self.duration_s = float(durations.get(step["id"], step.get("duration_s", 60)))
        self.run_name = f"calibration_{step['id']}_{{date}}"
        if self.laser_connected:
            if step.get("laser", True):
                if not self.laser_applied:
                    self.apply_laser_program()
                if not self._emission_on:
                    self.laser_emission_on()
            else:   # uncorrelated light, dark counts: no laser
                self.laser_off()
        self._calibrating = step   # before Start: it lets the reference run past the gate
        started = self.start()
        # the Run panel keeps the user's own name, Stop after and duration
        self.run_name, self.stop_after, self.duration_s = saved
        if not started:
            self._calibrating = None
            return False
        return True

    def calibration_poll(self) -> None:
        """A calibration run that ended: analyse it, store the result."""
        step = getattr(self, "_calibrating", None)
        session = getattr(self, "session", None)
        if step is None or session is None or session.running:
            return
        self._calibrating = None
        from chisurf.plugins.core.acq.live.calibration.live_steps import check_spec, run_analyses

        snap = session.snapshot() or {}
        info = session.source.info
        exp = session.experiment
        run = {
            "channel_decays": {c: h.copy() for c, h in session._channel_decays.items()},
            "elapsed_s": float(snap.get("received_elapsed_s") or snap.get("elapsed_s") or 0.0),
            "micro_res_ns": float(info.micro_res_s) * 1e9,
            "setup": exp.setup, "donor": exp.donor, "acceptor": exp.acceptor,
        }
        names = step.get("analyses") or step.get("analysis", "")
        results, summary = run_analyses(names, run, step.get("params"))
        failures = check_spec(results, step.get("spec"))
        if isinstance(names, str):   # one analysis: its results as they always were
            results = results.get(names, {})
        record = {"time": datetime.datetime.now().isoformat(timespec="seconds"),
                  "sample": step.get("sample", ""), "analysis": names,
                  "params": step.get("params") or {}, "summary": summary, "results": results,
                  "spec": step.get("spec") or {}, "failures": failures,
                  "recording": str(self.saved_path or ""), "duration_s": run["elapsed_s"]}
        everything = self.calibration_results()
        everything[step["id"]] = record
        path = self._calibration_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(everything, indent=1), encoding="utf-8")
        if step.get("routine"):
            self._append_history({"step": step["id"], **{k: v for k, v in record.items()
                                                         if k != "results"}})
        title = tr(step.get("title", step["id"]))
        if failures:
            self.status_text = tr("Out of spec: {step} -- call service").format(step=title)
            self.status_detail = "; ".join(failures)
        else:
            self.status_text = tr("Calibrated: {step}").format(step=title)
            self.status_detail = summary


def draw_calibration_dock(app, model, width: float) -> None:
    """The steps as a table (step, result, when), then the selected step: its sample and
    instruction (the rest in the tooltip), the duration, Measure."""
    from emtk.widgets.data_table import TableBinding, draw_table

    state = app.form
    spec = {"type": "custom", "key": "data_table", "options": {
        "source": "calibration_rows", "fit_rows": True, "selection_note": False,
        "activated_call": "select_calibration_step", "selected_call": "select_calibration_step",
        "highlight_attr": "selected",
        "columns": [{"key": "step", "title": "Step", "width": 200},
                    {"key": "result", "title": "Result", "width": 320},
                    {"key": "when", "title": "Measured", "width": 120}]}}
    binding = state.tables.get("calibration_rows")
    if binding is None:
        binding = state.tables["calibration_rows"] = TableBinding(spec, model)
    draw_table(binding, "calibration_rows", width=width)
    step = model._selected_step()
    if step is None:
        im.text_disabled(tr("No calibration steps (calibration_steps.json)."))
        return
    im.separator()
    im.text(tr(step.get("title", step["id"])))
    im.text_disabled(tr(step.get("sample", "")))
    im.set_item_tooltip(tr(step.get("description", "")))
    im.text_wrapped(tr(step.get("instruction", "")))
    im.set_item_tooltip(tr(step.get("description", "")))
    durations = model.__dict__.setdefault("_calibration_durations", {})
    im.set_next_item_width(90.0)
    changed, value = im.input_float(tr("s##calib_duration"),
                                    float(durations.get(step["id"], step.get("duration_s", 60))))
    if changed and value > 0:
        durations[step["id"]] = value   # this session only; the JSON file keeps its default
    im.same_line()
    can = not model.running
    if not can:
        im.begin_disabled()
    if im.button(tr("Measure") + "##calibration_measure", role="success"):
        model.calibration_measure()
    state.rects["calibration_measure"] = im.get_item_rect()
    if not can:
        im.end_disabled()
    im.set_item_tooltip(tr("Record the sample for the step's time; its result is stored when "
                           "the run ends (laser: {laser}).").format(
                               laser=tr("on") if step.get("laser", True) else tr("off")))
    result = (model.calibration_results().get(step["id"]) or {})
    if result:
        im.text_disabled(result.get("summary", ""))
        im.set_item_tooltip(json.dumps(
            {k: v for k, v in result.items() if k != "results"}, indent=1)[:1500])


def draw_reference_buttons(app, model, width: float) -> None:
    """Simple mode's daily references: the verdict, one button per routine step (its state
    in its colour, its last result in the tooltip), and Override."""
    level, verdict = model.reference_verdict()
    colour = {"ok": (0.30, 0.80, 0.40, 1.0), "fail": (0.95, 0.30, 0.30, 1.0),
              "due": (0.95, 0.70, 0.20, 1.0)}[level]
    im.text_colored(colour, ("● " if level != "fail" else "▲ ") + verdict)
    im.set_item_tooltip(tr("Dark counts, buffer and the reference dye, measured within a day and "
                           "in spec, let real measurements start. Out of spec: call service -- "
                           "the reference recordings and calibration/reference_history.jsonl "
                           "are kept for inspection."))
    running = model.running
    measuring = getattr(model, "_calibrating", None)
    for k, step in enumerate(model.routine_steps()):
        state, why = model.reference_state(step)
        mark = {"ok": "✓", "fail": "✗", "due": "○"}[state]
        if measuring is not None and measuring.get("id") == step["id"]:
            mark = "…"
        if k:
            im.same_line()
        if running:
            im.begin_disabled()
        role = {"ok": None, "fail": "danger", "due": "primary"}[state]
        label = tr(step.get("button") or step.get("title", step["id"]))
        if im.button(f"{mark} {label}##ref_{step['id']}", role=role):
            model.measure_reference(step["id"])
        app.form.rects[f"ref_{step['id']}"] = im.get_item_rect()
        if running:
            im.end_disabled()
        im.set_item_tooltip(f"{tr(step.get('title', step['id']))}: {tr(step.get('instruction', ''))}\n{tr(step.get('sample', ''))} · "
                            f"{float(step.get('duration_s', 60)):g} s\n\n{why}")
    if level != "ok":
        im.same_line()
        if model.references_override:
            im.text_disabled(tr("overridden"))
        else:
            if im.small_button(tr("Override") + "##ref_override", role="warning"):
                model.override_references()
            app.form.rects["ref_override"] = im.get_item_rect()
            im.set_item_tooltip(tr("Measure without in-spec references. Allowed, and written to "
                                   "the reference log."))


__all__ = ["CALIBRATION_FILE", "HISTORY_FILE", "CalibrationMixin", "draw_calibration_dock",
           "draw_reference_buttons", "load_steps"]
