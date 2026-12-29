"""Guided alignment panel: the operator's side of :mod:`chisurf.plugins.core.acq.live.alignment.guided`.

The procedure runs in a worker thread and talks to the person only through this panel's
:class:`GuidedAlignmentModel` (an ``Operator``): one plain instruction at a time, a confirmation
button when it asks for something, and, while a manual knob is to be turned, a big meter
(0..100 % of the best seen, the best marked) with one word of advice: TURN, BACK, STOP or
OTHER KNOB?. The person never decides what to do next; the panel does.

The layout is the AutoForm spec ``guided_alignment.view.json``; the steps strip, the instruction,
the meter and the log are custom draws. The procedure itself comes from the caller
(``run_procedure(operator) -> report``), so the panel runs the same on the instrument and on the
digital twin (rvzingle ``rvz_twin``: ``python -m rvz_twin guided``).

Run standalone against the twin::

    python -m chisurf.plugins.core.acq.gui.guided_alignment --twin
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Callable

from emtk import im
from emtk.app import ImApp
from emtk.i18n import tr
from emtk.view_form import FormState, draw_sections

from chisurf.emtk.plot_ink import ink
from chisurf.emtk.status_colours import STATUS
from chisurf.plugins.core.acq.live.alignment.guided import KnobTask, Operator

HERE = Path(__file__).resolve().parent
SECTIONS = json.loads((HERE / "guided_alignment.view.json").read_text(encoding="utf-8"))["sections"]

STEPS = ("preflight", "signal", "motors", "detectors", "verify")
STEP_LABELS = {
    "preflight": "Motors check",
    "signal": "Signal",
    "motors": "Automatic alignment",
    "detectors": "Detectors",
    "verify": "Result",
}
ADVICE_STATUS = {"TURN": "note", "BACK": "warn", "STOP": "ok", "OTHER KNOB?": "error"}
ADVICE_TEXT = {
    "TURN": "keep turning, slowly",
    "BACK": "worse: turn the other way",
    "STOP": "best position: stop and press the green button",
    "OTHER KNOB?": "nothing changes: is it the right knob?",
}


class Aborted(RuntimeError):
    pass


class GuidedAlignmentModel(Operator):
    """the panel's state, and the Operator the procedure talks to (from its worker thread)"""

    def __init__(self, run_procedure: Callable[[Operator], dict] | None = None):
        self.run_procedure = run_procedure
        self.lock = threading.Lock()
        self.log: list[tuple[str, str]] = []
        self.status = {s: "todo" for s in STEPS}
        self.instruction = tr(
            "Put a drop of the calibration dye on a cover slip, then press Start alignment."
        )
        self.instruction_kind = "do"
        self.question: tuple | None = None  # (text, options) while the procedure waits for a click
        self.task: KnobTask | None = None  # a knob to turn, while the meter runs
        self.meter: dict | None = None
        self.report: dict | None = None
        self.running = False
        self._answer: str | None = None
        self._wake = threading.Event()
        self._abort = False
        self._thread: threading.Thread | None = None
        self.on_change: Callable[[], None] | None = None

    # -- the operator protocol (worker thread) -------------------------------------------------
    def _changed(self):
        if self.on_change:
            self.on_change()

    def _check_abort(self):
        if self._abort:
            raise Aborted("stopped by the operator")

    def say(self, text, kind="info"):
        with self.lock:
            self.log.append((kind, text))
            head = text.split(":", 1)[0]
            if head in self.status:
                self.status[head] = "ok" if kind == "ok" else "fail"
                nxt = [s for s in STEPS if self.status[s] == "todo"]
                if nxt and kind == "ok":
                    self.status[nxt[0]] = "running"
            if kind in ("do", "fail", "warn"):
                self.instruction, self.instruction_kind = text, kind
        self._changed()
        self._check_abort()

    def _wait(self, poll=None):
        while True:
            if self._wake.wait(0.05 if poll else 0.2):
                self._wake.clear()
                return
            self._check_abort()
            if poll:
                poll()

    def ask(self, text, options=("OK",)):
        with self.lock:
            self.question, self._answer = (text, tuple(options)), None
            self.instruction, self.instruction_kind = text, "do"
        self._changed()
        self._wait()
        self._check_abort()
        with self.lock:
            a, self.question = self._answer or options[0], None
        return a

    def adjust(self, task, meter):
        with self.lock:
            self.task, self.meter, self._answer = task, None, None
            self.instruction = tr(
                "Turn knob {k} ({w}) slowly, a little at a time, and watch the meter."
            ).format(k=task.knob, w=task.where)
            self.instruction_kind = "do"
        self._changed()
        try:
            while True:
                m = meter()  # one reading (it measures for its dwell)
                with self.lock:
                    self.meter = m
                    answer = self._answer
                self._changed()
                self._check_abort()
                if answer in ("done", "stuck"):
                    return answer
        finally:
            with self.lock:
                self.task, self.meter = None, None

    # -- buttons (GUI thread) ------------------------------------------------------------------
    def enabled(self, action):
        if action == "start":
            return not self.running and self.run_procedure is not None
        if action == "answer_ok":
            return self.question is not None
        if action in ("knob_done", "knob_stuck"):
            return self.task is not None
        if action == "abort":
            return self.running
        return True

    def start(self):
        if self.running or self.run_procedure is None:
            return
        self.log.clear()
        self.status = {s: "todo" for s in STEPS}
        self.status[STEPS[0]] = "running"
        self.report, self._abort, self.running = None, False, True

        def work():
            try:
                self.report = self.run_procedure(self)
                ok = bool(self.report and self.report.get("ok"))
                self.instruction = (
                    tr("Aligned. The instrument is ready to measure.") if ok else self.instruction
                )
                self.instruction_kind = "ok" if ok else "fail"
            except Aborted:
                self.instruction, self.instruction_kind = (
                    tr("Stopped. Press Start alignment to run it again."),
                    "warn",
                )
            except Exception as e:  # noqa: BLE001  shown, never swallowed
                self.instruction, self.instruction_kind = (
                    tr("Internal error: {e}. Call service.").format(e=e),
                    "fail",
                )
            finally:
                self.running, self.task, self.question = False, None, None
                self._changed()

        self._thread = threading.Thread(target=work, name="guided-alignment", daemon=True)
        self._thread.start()

    def _reply(self, a):
        with self.lock:
            self._answer = a
        self._wake.set()

    def answer_ok(self):
        self._reply(self.question[1][0] if self.question else "OK")

    def knob_done(self):
        self._reply("done")

    def knob_stuck(self):
        self._reply("stuck")

    def abort(self):
        self._abort = True
        self._wake.set()


class GuidedAlignmentPanel(ImApp):
    window_title = "ChiSurf Guided Alignment"
    window_size = (760, 720)

    def __init__(self, model: GuidedAlignmentModel | None = None) -> None:
        self.model = model or GuidedAlignmentModel()
        self.model.on_change = self.request_frame
        self.form = FormState()
        self.form.custom["steps"] = self._draw_steps
        self.form.custom["instruction"] = self._draw_instruction
        self.form.custom["meter"] = self._draw_meter
        self.form.custom["log"] = self._draw_log
        super().__init__(gui=self._render, continuous=False)

    def _render(self) -> None:
        vp = im.get_main_viewport()
        im.set_next_window_pos(vp.pos, im.Cond.ALWAYS)
        im.set_next_window_size(vp.size, im.Cond.ALWAYS)
        flags = (
            im.WindowFlags.NO_DECORATION | im.WindowFlags.NO_MOVE | im.WindowFlags.NO_SAVED_SETTINGS
        )
        if im.begin(tr("Guided alignment") + "##panel", None, flags):
            draw_sections(SECTIONS, self.model, self.form)
        im.end()
        if self.model.running:
            self.request_frame()

    def _draw_steps(self, section, model, state, width) -> None:
        for i, s in enumerate(STEPS):
            st = model.status[s]
            colour = {
                "ok": STATUS["ok"],
                "fail": STATUS["error"],
                "running": STATUS["running"],
            }.get(st, STATUS["info"])
            mark = {"ok": "✔", "fail": "✘", "running": "▶"}.get(st, "○")
            if i:
                im.same_line()
                im.text_disabled("›")
                im.same_line()
            im.text_colored(colour, f"{mark} {tr(STEP_LABELS[s])}")

    def _draw_instruction(self, section, model, state, width) -> None:
        colour = {"ok": STATUS["ok"], "fail": STATUS["error"], "warn": STATUS["warn"]}.get(
            model.instruction_kind
        ) or ink()
        im.set_window_font_scale(1.6)
        im.push_style_color(im.Col.TEXT, colour)
        im.text_wrapped(model.instruction)
        im.pop_style_color()
        im.set_window_font_scale(1.0)

    def _draw_meter(self, section, model, state, width) -> None:
        m, task = model.meter, model.task
        if task is None:
            if model.running:
                im.progress_bar(-time.monotonic() * 0.6, (width, 10.0))
            return
        im.text(tr("Knob {k}").format(k=task.knob))
        if not m:
            im.text_disabled(tr("measuring ..."))
            return
        adv = m["advice"]
        im.progress_bar(
            max(0.0, min(1.0, m["percent"] / 100.0)), (width, 54.0), f"{m['percent']:.0f} %"
        )
        im.set_window_font_scale(2.0)
        im.text_colored(STATUS[ADVICE_STATUS.get(adv, "info")], tr(adv))
        im.set_window_font_scale(1.0)
        im.same_line()
        im.text(tr(ADVICE_TEXT.get(adv, "")))

    def _draw_log(self, section, model, state, width) -> None:
        im.separator()
        for kind, text in model.log[-12:]:
            colour = {"ok": STATUS["ok"], "fail": STATUS["error"], "warn": STATUS["warn"]}.get(
                kind, STATUS["info"]
            )
            im.text_colored(colour, text)


def make_app(model: GuidedAlignmentModel | None = None) -> GuidedAlignmentPanel:
    from chisurf.emtk.i18n import install

    install()
    return GuidedAlignmentPanel(model)


def twin_procedure(config: dict | None = None, scenario: str | None = None, realtime: float = 4.0):
    """the procedure on the rvzingle digital twin (rvz_twin must be importable), with a misaligned instrument"""
    from rvz_twin.acq import alignment as AL
    from rvz_twin.core.guided_study import Bench, scenarios

    from chisurf.plugins.core.acq.live.alignment.guided import GuidedAlignment, Instrument

    bench = Bench(config)
    bench.acceptance()
    sc = next((s for s in scenarios() if scenario and scenario in s.name), scenarios()[0])

    def run(op):
        bench.prepare(sc)
        ph = bench.stream(sc.seed + 1000, sc.sample, sc.conc_scale, sc.laser_on)
        if realtime:  # watchable: the twin's photons at `realtime` x real time
            read = ph.read
            ph.read = lambda dt: (time.sleep(dt / realtime), read(dt))[1]
        inst = Instrument(bench.axes, ph, bench.reference, power_monitor=bench._monitor(ph))
        return GuidedAlignment(inst, op, bench.knobs).run(AL.default_procedure(bench.axes))

    return run, bench


def main(argv=None) -> int:
    import argparse

    from emtk.native import NativeHost

    ap = argparse.ArgumentParser(description="Guided alignment panel")
    ap.add_argument("--twin", action="store_true", help="run on the rvzingle digital twin")
    ap.add_argument("--scenario", default=None, help="twin scenario name (part of it)")
    a = ap.parse_args(argv)
    run = None
    if a.twin:
        run, _ = twin_procedure(scenario=a.scenario)
    app = make_app(GuidedAlignmentModel(run))
    host = NativeHost(app, title=GuidedAlignmentPanel.window_title)
    try:
        host.run()
    finally:
        host.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
