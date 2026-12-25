"""The Sepia II backend drives the oscillator module (SOM 828) where phacq has it.

phacq's Windows backend (``phacq.sepia2lib``, PicoQuant's Sepia2_Lib) gives the unit's
oscillator as ``som_*`` settings; the backend reads them as :class:`OscillatorState` and a
program's oscillator (base frequency, divider, sequencer) goes to them. A stub device with the
timeharp PC's programme (50 MHz int. C / 2 = 25 MHz, output 1 -> SLM in slot 200) stands in.
"""

from __future__ import annotations

import pytest

from chisurf.plugins.core.acq.live import laser as laser_mod

MODES = [
    "ext. rising",
    "ext. falling",
    "80.00 MHz (int. A)",
    "64.00 MHz (int. B)",
    "50.00 MHz (int. C)",
]


class _Info:
    model, serial_number = "Sepia II", "1027040"


class StubSepia:
    def __init__(self):
        self.values = {
            "slot[0]": 200,
            "frequency_index[0]": 7,
            "pulse_mode[0]": 1,
            "intensity_permille[0]": 950,
            "head_type[0]": 2,
            "soft_lock": 1,
            "som_slot": 100,
            "som_freq_trig_mode": 4,
            "som_divider": 2,
            "som_presync": 0,
            "som_masksync": 1,
            "som_output_enable": 1,
            "som_sync_enable": 1,
            "som_sync_inverse": 1,
            "som_trigger_level_mv": 500,
        }
        self.values.update({f"som_burst_length_{k}": int(k == 1) for k in range(1, 9)})
        self.applied = []

    def settings(self):
        return dict(self.values)

    def schema(self):
        return {"channels": 1}

    def information(self):
        return _Info()

    def mode_labels(self):
        return list(MODES)

    def apply(self, values):
        self.applied.append(dict(values))
        self.values.update(values)

    def close(self):
        pass


@pytest.fixture
def sepia(monkeypatch):
    pytest.importorskip("phacq")
    backend = laser_mod.SepiaBackend()
    backend.device, backend._slots, backend._open = StubSepia(), [200], True
    return backend


def _mhz_of(label):
    import re

    m = re.search(r"([0-9.]+)\s*MHz", label)
    return float(m.group(1)) if m else 0.0


@pytest.fixture(autouse=True)
def _mhz(monkeypatch):
    # phacq.sepia2lib exists in Windows builds only; its label parser is all the backend uses
    import sys
    import types

    try:
        import phacq.sepia2lib  # noqa: F401
    except Exception:  # noqa: BLE001
        monkeypatch.setitem(sys.modules, "phacq.sepia2lib", types.SimpleNamespace(mhz_of=_mhz_of))


def test_the_oscillator_is_read_from_the_unit(sepia):
    st = sepia.state()
    osc = st.oscillator
    assert osc is not None and osc.slot == 100
    assert osc.base_hz == pytest.approx(50e6) and osc.divider == 2
    assert osc.pulse_rate_hz == pytest.approx(25e6)
    assert osc.burst_lengths[:2] == [1, 0] and osc.output_enabled[0] and osc.sync_inverse
    assert osc.trigger_mode == "50.00 MHz (int. C)"
    assert st.heads[0].output == 0  # SLM 200 on output 1 (triggered)
    assert [hz for hz, _ in sepia.oscillator_modes()][2:] == [80e6, 64e6, 50e6]
    assert sepia.capture()["repetition_rate_hz"] == pytest.approx(25e6)


def test_a_program_s_oscillator_goes_to_the_unit(sepia):
    sepia.set_oscillator(
        base_hz=80e6,
        divider=4,
        burst_lengths=[2, 1, 0, 0, 0, 0, 0, 0],
        output_enabled=[True, True] + [False] * 6,
        sync_enabled=[True] + [False] * 7,
        sync_inverse=False,
    )
    v = sepia.device.values
    assert (v["som_freq_trig_mode"], v["som_divider"]) == (2, 4)
    assert (v["som_burst_length_1"], v["som_burst_length_2"]) == (2, 1)
    assert (v["som_output_enable"], v["som_sync_enable"], v["som_sync_inverse"]) == (3, 1, 0)
    assert sepia.state().oscillator.pulse_rate_hz == pytest.approx(20e6)


def test_a_rate_the_unit_has_not_is_refused_and_switches_off(sepia):
    sepia.device.values["soft_lock"] = 0
    with pytest.raises(laser_mod.LaserError, match="no base oscillator of 33"):
        sepia.set_oscillator(base_hz=33e6)
    assert sepia.device.values["soft_lock"] == 1  # outputs switched off


def test_a_head_is_switched_by_its_output(sepia):
    sepia.set_head(200, enabled=False)
    assert sepia.device.values["som_output_enable"] == 0
    sepia.set_head(200, enabled=True)
    assert sepia.device.values["som_output_enable"] == 1


def test_the_native_driver_alone_still_refuses_an_oscillator(sepia):
    for k in [k for k in sepia.device.values if k.startswith("som_")]:
        del sepia.device.values[k]
    assert sepia.state().oscillator is None
    with pytest.raises(laser_mod.LaserError, match="Sepia2_Lib"):
        sepia.set_oscillator(divider=4)


def test_a_settings_file_sets_the_sync_mask_too(sepia):
    """A unit that powered up with another sync mask gives a sync on every n-th sequence only
    (TimeHarp PC: 8.33 MHz at 25 MHz pulses); the file's mask and pre-sync are applied."""
    sepia.device.values.update({"som_masksync": 3, "som_presync": 2})
    sepia.apply({"oscillator": {"divider": 2, "pre_sync": 0, "sync_mask": 1}})
    assert sepia.device.values["som_masksync"] == 1 and sepia.device.values["som_presync"] == 0
    assert sepia.state().oscillator.sync_mask == 1


def test_the_timeharp_profile_names_the_sync_mask():
    import json
    from pathlib import Path

    doc = json.loads(
        (Path(laser_mod.__file__).parents[1] / "profiles" / "timeharp_mh150_25mhz.json").read_text(
            encoding="utf-8"
        )
    )
    osc = doc["laser"]["oscillator"]
    rec = doc["laser"]["som_recorded"]
    assert (osc["pre_sync"], osc["sync_mask"]) == (rec["presync"], rec["masksync"])


def test_the_sequence_is_written_even_when_the_unit_reports_it(sepia):
    """The SOM 828 ignores a sequence equal to the one it reports (a stale sequence after a
    power-up stays): another one goes first, then the one asked for."""
    sepia.device.applied.clear()
    sepia.set_oscillator(burst_lengths=[1, 0, 0, 0, 0, 0, 0, 0])
    firsts = [a["som_burst_length_1"] for a in sepia.device.applied if "som_burst_length_1" in a]
    assert firsts[0] != 1 and firsts[-1] == 1
    assert sepia.device.values["som_burst_length_1"] == 1
