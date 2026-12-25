"""Guided alignment: the procedure's decisions (fake instrument) and the panel (headless emtk).

The full procedure against a simulated instrument (firmware, mechanics, light path, photons) is tested in the
rvzingle digital twin (cad/twin, rvz_twin/core/guided_study.py); here only what needs no twin.
"""

from __future__ import annotations

import time

import numpy as np
import pytest

from chisurf.plugins.core.acq.live.alignment.guided import (
    GuidedAlignment,
    Instrument,
    KnobTask,
    Meter,
    Operator,
)

SIZE = (760, 720)


class FakePhotons:
    """count rates from a function of a knob position, Poisson noise; no motors"""

    def __init__(self, rate_of, rng=None):
        self.rate_of, self.seconds = rate_of, 0.0
        self.rng = rng or np.random.default_rng(0)

    def read(self, dt):
        self.seconds += dt
        rates = self.rate_of()
        ch = np.concatenate(
            [np.full(self.rng.poisson(r * dt), i) for i, r in enumerate(rates)]
        ).astype(int)
        return {
            "channel": ch,
            "macro": np.sort(self.rng.integers(0, int(dt * 1e8), len(ch))),
            "macro_ns": 10.0,
        }


class Knob:
    def __init__(self, x=0.0):
        self.x = x


def test_meter_leads_a_person_to_the_top():
    knob = Knob(-0.4)
    ph = FakePhotons(lambda: [20e3 * np.exp(-((knob.x / 0.25) ** 2)) + 300, 300, 300, 300])
    meter = Meter(Instrument({}, ph), ("s_short",), dwell=0.3)
    d, reads = 0.04, 0
    while reads < 80:
        m = meter()
        reads += 1
        if m["advice"] == "STOP":
            break
        if m["advice"] == "BACK":
            d = -d
        knob.x += d
    assert m["advice"] == "STOP"
    assert abs(knob.x) < 0.15  # within 30 % of the width of the peak: > 70 % of the top


def test_meter_says_other_knob_when_nothing_changes():
    ph = FakePhotons(lambda: [10e3, 300, 300, 300])
    meter = Meter(Instrument({}, ph), ("s_short",), dwell=0.3)
    advice = [meter()["advice"] for _ in range(12)]
    assert "OTHER KNOB?" in advice or "STOP" in advice


class Silent(Operator):
    def __init__(self, answer=None):
        self.said = []
        self.answer = answer

    def say(self, text, kind="info"):
        self.said.append((kind, text))

    def ask(self, text, options=("OK",)):
        return self.answer if self.answer in options else options[0]

    def adjust(self, task, meter):
        return "stuck"


def test_no_signal_is_diagnosed_not_aligned():
    ph = FakePhotons(lambda: [400, 400, 400, 400])  # dark counts only
    inst = Instrument({}, ph, {"dark_hz": 1200.0, "power_uw": 2.0}, power_monitor=lambda: 2.0)
    rep = GuidedAlignment(inst, Silent("No"), {}).run([])  # the operator says the dye is not on
    assert not rep["ok"]
    assert "no dye signal" in rep["steps"][-1]["message"]
    rep = GuidedAlignment(inst, Silent("Yes"), {}).run(
        []
    )  # it is on: the motors search (here: none)
    assert not rep["ok"]
    msgs = [st["message"] for st in rep["steps"]]
    assert any("no signal found by the motors" in m for m in msgs)
    assert rep["steps"][-1]["name"] == "restore"  # a failed search leaves the motors as they were


def test_laser_off_is_named():
    ph = FakePhotons(lambda: [300, 300, 300, 300])
    inst = Instrument({}, ph, {"dark_hz": 1200.0, "power_uw": 2.0}, power_monitor=lambda: 0.0)
    rep = GuidedAlignment(inst, Silent(), {}).run([])
    assert not rep["ok"] and "laser is off" in rep["steps"][-1]["message"]


# --- the panel ----------------------------------------------------------------------------------------------------
@pytest.fixture
def env(tmp_path, monkeypatch):
    from chisurf.plugins.microscopy.imaging_emtk.testing import hermetic_env

    hermetic_env(tmp_path, monkeypatch)
    return tmp_path


def test_panel_runs_a_procedure_with_a_question_and_a_knob(env):
    from chisurf.plugins.core.acq.gui.guided_alignment import (
        GuidedAlignmentModel,
        GuidedAlignmentPanel,
    )
    from chisurf.plugins.microscopy.imaging_emtk.testing import Driver

    seen = {}

    def procedure(op):
        op.say("preflight: motors ready", "ok")
        seen["ask"] = op.ask("Put the dye on.", ("OK",))
        n = iter(range(1000))
        seen["adjust"] = op.adjust(
            KnobTask("S1-X", "detector cube S1", ("s_short",)),
            lambda: (
                time.sleep(0.01),
                {"value": 1.0, "best": 1.0, "percent": 100.0 - next(n) % 3, "advice": "STOP"},
            )[1],
        )
        op.say("verify: PASS", "ok")
        return {"ok": True, "steps": []}

    model = GuidedAlignmentModel(procedure)
    app = GuidedAlignmentPanel(model)
    ui = Driver(app, SIZE)
    ui.draw(2)
    assert model.enabled("start") and not model.enabled("knob_done")
    ui.click("start")
    t0 = time.time()
    while model.question is None and time.time() - t0 < 5:
        ui.draw(1)
    assert "Put the dye on." in " ".join(ui.strings())
    ui.click("answer_ok")
    t0 = time.time()
    while model.meter is None and time.time() - t0 < 5:
        ui.draw(1)
    ui.draw(2)
    strings = " ".join(ui.strings())
    assert "S1-X" in strings and "STOP" in strings
    ui.click("knob_done")
    t0 = time.time()
    while model.running and time.time() - t0 < 5:
        ui.draw(1)
    assert seen == {"ask": "OK", "adjust": "done"}
    assert model.report["ok"] and model.instruction_kind == "ok"
    app.close() if hasattr(app, "close") else None
