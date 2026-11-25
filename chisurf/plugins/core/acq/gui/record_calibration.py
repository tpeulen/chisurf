"""Calibration mode: measure the reference samples step by step and keep what they give.

The steps are data (``calibration_steps.json``, named by the Calibration entry of
``user_modes.json``); each names an analysis of :mod:`..live.calibration.live_steps`. Measure
records the step's sample for its duration (a normal recording, kept beside the others); when
the run ends its analysis runs on the run's per-channel micro-time histograms and the result
is stored, with the recording's path and the time, in the instrument calibration file
(``<output>/calibration/instrument_calibration.json``) -- the latest result per step.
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


def load_steps(name: str = "calibration_steps.json") -> list[dict]:
    path = HERE / (name or "calibration_steps.json")
    try:
        return list(json.loads(path.read_text(encoding="utf-8")).get("steps") or [])
    except (OSError, ValueError):
        return []


class CalibrationMixin:
    """The Calibration dock's model (mixed into the Record tool's model)."""

    calibration_step = ""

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
                         "result": r.get("summary", "—"),
                         "when": (r.get("time") or "")[:16].replace("T", " "),
                         "selected": s["id"] == (self._selected_step() or {}).get("id")})
        return rows

    def select_calibration_step(self, row: dict) -> None:
        if isinstance(row, dict) and row.get("id"):
            self.calibration_step = row["id"]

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
        started = self.start()
        # the Run panel keeps the user's own name, Stop after and duration
        self.run_name, self.stop_after, self.duration_s = saved
        if not started:
            return False
        self._calibrating = step
        return True

    def calibration_poll(self) -> None:
        """A calibration run that ended: analyse it, store the result."""
        step = getattr(self, "_calibrating", None)
        session = getattr(self, "session", None)
        if step is None or session is None or session.running:
            return
        self._calibrating = None
        from chisurf.plugins.core.acq.live.calibration.live_steps import run_analysis

        snap = session.snapshot() or {}
        info = session.source.info
        exp = session.experiment
        run = {
            "channel_decays": {c: h.copy() for c, h in session._channel_decays.items()},
            "elapsed_s": float(snap.get("received_elapsed_s") or snap.get("elapsed_s") or 0.0),
            "micro_res_ns": float(info.micro_res_s) * 1e9,
            "setup": exp.setup, "donor": exp.donor, "acceptor": exp.acceptor,
        }
        results, summary = run_analysis(step.get("analysis", ""), run, step.get("params"))
        record = {"time": datetime.datetime.now().isoformat(timespec="seconds"),
                  "sample": step.get("sample", ""), "analysis": step.get("analysis", ""),
                  "params": step.get("params") or {}, "summary": summary, "results": results,
                  "recording": str(self.saved_path or ""), "duration_s": run["elapsed_s"]}
        everything = self.calibration_results()
        everything[step["id"]] = record
        path = self._calibration_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(everything, indent=1), encoding="utf-8")
        self.status_text = tr("Calibrated: {step}").format(step=tr(step.get("title", step["id"])))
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


__all__ = ["CALIBRATION_FILE", "CalibrationMixin", "draw_calibration_dock", "load_steps"]
