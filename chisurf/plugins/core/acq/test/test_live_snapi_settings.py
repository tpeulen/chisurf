"""The MT200 profiles through phacq's snAPI backend (PicoQuant units on Windows), and loading a
settings file in the Record tool: it connects the hardware it names, and the device's thresholds and
shifts stay behind *Advanced*.

snAPI itself is Windows-only, so a fake records the calls phacq makes on it.
"""

from __future__ import annotations

import sys
import types

import pytest

phacq = pytest.importorskip("phacq")
snapi = pytest.importorskip("phacq.snapi")

from chisurf.plugins.core.acq.live import devices, settings_file  # noqa: E402


class _Calls:
    def __init__(self, calls):
        self.calls = calls

    def __getattr__(self, name):
        def call(*args):
            self.calls.append((name, args))
            return True
        return call

    def getCountRates(self):
        return [20_000_000, 1000, 0, 2000, 0]       # sync, then four inputs


class FakeSnapi:
    """A HydraHarp 400 with four inputs, as snAPI shows it after initDevice."""

    def __init__(self):
        self.calls = []
        self.device = _Calls(self.calls)
        self.raw = _Calls(self.calls)
        self.deviceConfig = {"ID": "1032692", "NumChans": 0, "Model": ""}
        self.deviceIDs = ["1032692"]

    def getDeviceIDs(self):
        return True

    def getDevice(self, *dev):
        return True

    def initDevice(self, mode, ref):
        self.deviceConfig = {"ID": "1032692", "NumChans": 4, "Model": "HydraHarp 400",
                             "PartNo": "930021"}
        return True

    def getDeviceConfig(self):
        pass

    def closeDevice(self, allDevices=True):
        pass


@pytest.fixture
def fake(monkeypatch):
    main = types.ModuleType("snAPI.Main")
    main.MeasMode = types.SimpleNamespace(T2=2, T3=3)
    main.RefSource = types.SimpleNamespace(Internal=0, External_10MHZ=1)
    pkg = types.ModuleType("snAPI")
    pkg.Main = main
    monkeypatch.setitem(sys.modules, "snAPI", pkg)
    monkeypatch.setitem(sys.modules, "snAPI.Main", main)
    api = FakeSnapi()
    return api, snapi.SnapiDriver(lambda: api)


def _profile(stem):
    path = next(p for p, _n in settings_file.shipped_profiles() if p.stem == stem)
    return settings_file.load(path)


def test_a_profile_sends_its_thresholds_and_shifts_through_snapi(fake):
    api, driver = fake
    dev = driver.open("")
    dev.phacq_driver = "picoquant"
    notes = settings_file.apply(_profile("mt200_pie"), device=dev)
    assert notes == []
    calls = api.calls
    assert ("setSyncDiv", (4,)) in calls
    assert ("setSyncChannelOffset", (5000,)) in calls             # sync shift
    assert ("setSyncCFD", (350, 10)) in calls                     # sync threshold
    assert ("setInputChannelOffset", (0, 130)) in calls           # input shifts, on their inputs
    assert ("setInputChannelOffset", (2, -40)) in calls
    assert ("setInputCFD", (0, 250, 10)) in calls                 # input thresholds
    assert ("setInputCFD", (2, 250, 10)) in calls
    assert ("setBinning", (5,)) in calls
    s = dev.settings()
    assert s["input_offset_ps[2]"] == -40 and s["sync_offset_ps"] == 5000
    assert dev.information().number_of_channels == 4 and dev.information().base_resolution_ps == 32


def test_loading_settings_connects_the_device_and_keeps_the_form_behind_advanced(
        fake, monkeypatch, tmp_path):
    from chisurf.plugins.core.acq.gui.record_app import RecordModel
    from chisurf.plugins.core.acq.live import laser as laser_mod

    api, driver = fake
    entry = devices.DeviceEntry("picoquant", "1032692", "PicoQuant", "HydraHarp 400")
    monkeypatch.setattr(devices, "find_device", lambda key="", drivers=None: entry)
    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: [entry])

    def open_device(e, mode=None):
        dev = driver.open(e.serial)
        dev.initialize(phacq.MeasurementMode.T3, phacq.ReferenceClock.Internal)
        dev.phacq_driver = "picoquant"
        return dev

    monkeypatch.setattr(devices, "open_device", open_device)
    monkeypatch.setattr(laser_mod, "sepia_available", lambda: (False, "no Sepia II on this PC"))

    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.source_kind = "device"
    assert model.device_form_hidden                     # Advanced is off by default
    model.advanced = True
    assert not model.device_form_hidden
    model.advanced = False

    key = next(k for k, label in model.settings_options()
               if k.startswith("profile:") and "PIE" in label)
    model.settings_address = key
    assert model.load_settings()
    assert model.device is not None                     # connected by loading the file
    assert ("setInputChannelOffset", (2, -40)) in api.calls
    # the file is for the Sepia II: no simulated laser stands in for it
    assert not model.laser_connected
    assert "no Sepia II on this PC" in model.settings_detail


def test_a_file_for_another_unit_connects_nothing_and_says_which(fake, monkeypatch, tmp_path):
    from chisurf.plugins.core.acq.gui.record_app import RecordModel
    from chisurf.plugins.core.acq.live import laser as laser_mod

    other = devices.DeviceEntry("picoquant", "9999999", "PicoQuant", "HydraHarp 400")
    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: [other])
    opened = []
    monkeypatch.setattr(devices, "open_device", lambda e, mode=None: opened.append(e))
    monkeypatch.setattr(laser_mod, "sepia_available", lambda: (False, "none"))
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.source_kind = "device"
    model.settings_address = next(k for k, label in model.settings_options()
                                  if k.startswith("profile:") and "PIE" in label)
    assert model.load_settings()
    assert opened == [] and model.device is None
    # the file's device section is left out: the chooser stays on the attached unit
    assert "for HydraHarp 400 1032692" in model.settings_detail
    assert "9999999 is attached" in model.settings_detail
    assert model.device_index != "picoquant:1032692"
    assert "sync_level_mv" not in model.device_values


def test_the_device_a_section_is_for(monkeypatch):
    units = [devices.DeviceEntry("picoquant", "111", "PicoQuant", "MultiHarp 150"),
             devices.DeviceEntry("picoquant", "1032692", "PicoQuant", "HydraHarp 400"),
             devices.DeviceEntry("bh", "SPC-1", "Becker & Hickl", "SPC-150")]
    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: units)
    assert devices.device_for({"driver": "picoquant", "serial": "1032692"}).serial == "1032692"
    assert devices.device_for({"driver": "picoquant", "model": "HydraHarp 400"}).serial == "1032692"
    assert devices.device_for({"driver": "bh"}).serial == "SPC-1"
    assert devices.device_for({"driver": "picoquant", "serial": "nope"}) is None


def test_choosing_a_profile_loads_it_with_progress(fake, monkeypatch, tmp_path):
    """Picking a settings file in the list loads it at once, in a worker thread, and says what
    it is connecting to."""
    from chisurf.plugins.core.acq.gui.record_app import RecordModel
    from chisurf.plugins.core.acq.live import laser as laser_mod

    api, driver = fake
    entry = devices.DeviceEntry("picoquant", "1032692", "PicoQuant", "HydraHarp 400")
    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: [entry])

    def open_device(e, mode=None):
        dev = driver.open(e.serial)
        dev.initialize(phacq.MeasurementMode.T3, phacq.ReferenceClock.Internal)
        dev.phacq_driver = "picoquant"
        return dev

    monkeypatch.setattr(devices, "open_device", open_device)
    monkeypatch.setattr(laser_mod, "sepia_available", lambda: (False, "none"))
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.source_kind = "device"
    steps = []
    real = model._progress
    model._progress = lambda f, t: (steps.append(t), real(f, t))
    model.settings_address = next(k for k, label in model.settings_options()
                                  if k.startswith("profile:") and "PIE" in label)
    assert model.settings_chosen()
    model.wait_connected(30)
    assert not model.connecting and model.connect_text == ""
    assert model.device is not None
    assert any("Connecting to" in s and "1032692" in s for s in steps)
    assert any("Applying" in s for s in steps)
    # a measurement row is not loaded by picking it
    model.settings_address = "photons:somewhere.ptu"
    assert not model.settings_chosen()


def test_the_last_settings_are_loaded_again_on_start(fake, monkeypatch, tmp_path):
    from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
    from chisurf.plugins.core.acq.live import laser as laser_mod

    api, driver = fake
    entry = devices.DeviceEntry("picoquant", "1032692", "PicoQuant", "HydraHarp 400")
    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: [entry])
    monkeypatch.setattr(devices, "open_device", lambda e, mode=None: (
        lambda d: (d.initialize(phacq.MeasurementMode.T3, phacq.ReferenceClock.Internal),
                   setattr(d, "phacq_driver", "picoquant"), d)[-1])(driver.open(e.serial)))
    monkeypatch.setattr(laser_mod, "sepia_available", lambda: (False, "none"))

    first = RecordApp(RecordModel(output_dir=tmp_path / "rec", realtime=False))
    first.model.source_kind = "device"
    first.model.settings_address = next(k for k, label in first.model.settings_options()
                                        if k.startswith("profile:") and "PIE" in label)
    saved = first.export_settings()
    assert saved["settings_address"].startswith("profile:") and saved["advanced"] is False

    again = RecordApp(RecordModel(output_dir=tmp_path / "rec2", realtime=False))
    again.restore_settings(saved)
    again.model.wait_connected(30)
    assert again.model.device is not None
    from pathlib import Path

    assert again.model.settings_name == Path(saved["settings_address"].split(":", 1)[1]).name

    # a simulation session restores the choice but connects nothing
    sim = RecordApp(RecordModel(output_dir=tmp_path / "rec3", realtime=False))
    sim.restore_settings({**saved, "source_kind": "simulator"})
    assert not sim.model.connecting and sim.model.device is None


def test_loaded_settings_are_saved_at_once(fake, monkeypatch, tmp_path):
    """Not only at a clean close: a killed window must still know what to load next time."""
    from chisurf.emtk import state
    from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
    from chisurf.plugins.core.acq.live import laser as laser_mod

    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: [])
    monkeypatch.setattr(laser_mod, "sepia_available", lambda: (False, "none"))
    saved = {}
    monkeypatch.setattr(state, "save_settings", lambda pid, s: saved.update({pid: s}) or True)
    app = RecordApp(RecordModel(output_dir=tmp_path / "rec", realtime=False))
    app._native_state_id = "acq"
    app.model.source_kind = "device"
    app.model.settings_address = next(k for k, label in app.model.settings_options()
                                      if k.startswith("profile:") and "Standard" in label)
    assert app.model.load_settings()
    app._persist_loaded_settings()
    assert saved["acq"]["settings_address"] == app.model.settings_address
    saved.clear()
    app._persist_loaded_settings()                     # nothing new: not written again
    assert saved == {}


def test_the_ptu_hardware_tags_name_the_cfd_as_symphotime_does(fake):
    api, driver = fake
    dev = driver.open("")
    dev.initialize(phacq.MeasurementMode.T3, phacq.ReferenceClock.Internal)
    dev.apply({"sync_level_mv": 350, "sync_zero_cross_mv": 10, "input_level_mv[2]": 250,
               "binning": 5})
    tags = {(name, index): value for name, value, index in devices.hardware_tags(dev)}
    assert tags[("HWSync_CFDLevel", -1)] == 350 and tags[("HWSync_CFDZeroCross", -1)] == 10
    assert tags[("HWInpChan_CFDLevel", 2)] == 250
    assert ("HWSync_TrgLevel", -1) not in tags              # a CFD is not an edge trigger
    assert tags[("MeasDesc_BinningFactor", -1)] == 32


def test_the_laser_tags_are_symphotime_s(monkeypatch):
    from chisurf.plugins.core.acq.live import laser as laser_mod

    sepia = devices.DeviceEntry("sepia", "sim:", "PicoQuant", "Sepia II")
    monkeypatch.setattr(laser_mod, "_sepia_units", lambda: [sepia])
    backend = laser_mod.SepiaBackend()
    backend.open()
    try:
        tags = laser_mod.ptu_tags(backend, {"heads": [{"slot": 200, "name": "Red"}]})
    finally:
        backend.close()
    assert tags["Sep2_SerialNo"]
    slm = [k for k in tags if k.startswith("Sep2_SLM_")]
    assert any(k.endswith("_FineIntensity") for k in slm)
    assert any(k.endswith("_TriggerIndex") for k in slm)
    assert any(k.endswith("_CW_PulseDisable") for k in slm)
    assert tags["UsrHeadName(0)"] == "Red"


def test_an_indexed_tag_is_written_with_its_index(tmp_path):

    cfg = phacq.FakeConfig()
    cfg.number_of_channels = 2
    cfg.rates_cps = phacq.VectorDouble([20e6, 1e3])
    drv = phacq.FakeDriver()
    drv.add_device(cfg)
    dev = drv.open("")
    dev.initialize(phacq.MeasurementMode.T3, phacq.ReferenceClock.Internal)
    dev._keep_driver = drv
    source = devices.DeviceSource(dev)
    rec = source.make_recorder(tmp_path / "x.ptu", "x",
                               extra={"UsrHeadName(0)": "Blue", "UsrHeadName(1)": "Red",
                                      "Sep2_SLM_300_FineIntensity": 47})
    rec.close()
    tags = settings_file.read_ptu_tags(tmp_path / "x.ptu")
    assert tags["UsrHeadName(0)"] == "Blue" and tags["UsrHeadName(1)"] == "Red"
    assert tags["Sep2_SLM_300_FineIntensity"] == 47


def test_a_file_for_another_unit_is_not_sent_to_the_connected_one(fake, monkeypatch, tmp_path):
    """The MT200 profile loaded with a MultiHarp connected: its HydraHarp levels would silence
    the MultiHarp (no sync), so the device section is not applied and the form keeps the unit's."""
    from chisurf.plugins.core.acq.gui.record_app import RecordModel
    from chisurf.plugins.core.acq.live import laser as laser_mod

    api, driver = fake
    here = devices.DeviceEntry("picoquant", "1032692", "PicoQuant", "HydraHarp 400")
    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: [here])
    monkeypatch.setattr(devices, "find_device", lambda key="", drivers=None: here)
    monkeypatch.setattr(devices, "open_device", lambda e, mode=None: (
        lambda d: (d.initialize(phacq.MeasurementMode.T3, phacq.ReferenceClock.Internal), d)[-1])(
            driver.open(e.serial)))
    monkeypatch.setattr(laser_mod, "sepia_available", lambda: (False, "none"))
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.source_kind = "device"
    assert model.connect_device()
    api.calls.clear()
    doc = settings_file.load(next(p for p, n in settings_file.shipped_profiles()
                                  if "Standard" in n))
    doc["device"] = {**doc["device"], "serial": "5555555", "model": "MultiHarp 150"}
    assert model.adopt_settings(doc, "other.json", [])
    assert not any(name.startswith("set") for name, _ in api.calls), api.calls
    assert "Device settings not applied" in model.settings_detail
    assert model.device_index == "picoquant:1032692"


def test_match_device_is_pure():
    units = [devices.DeviceEntry("picoquant", "0000000", "PicoQuant", "MultiHarp 150")]
    assert devices.match_device({"driver": "picoquant", "serial": "0000000"}, units) is units[0]
    assert devices.match_device({"driver": "picoquant", "serial": "1032692"}, units) is None
    assert devices.match_device({"driver": "picoquant", "model": "multiharp 150"}, units) is units[0]
    assert devices.match_device({"driver": "bh"}, units) is None


def test_on_start_the_profile_of_the_attached_unit_replaces_one_for_another(monkeypatch, tmp_path):
    """The timeharp PC: the MT200 profile is remembered, a MultiHarp 150 is attached. The shipped
    profile for that MultiHarp is chosen, so the operator only presses Start."""
    from chisurf.plugins.core.acq.gui.record_app import RecordModel

    mh = devices.DeviceEntry("picoquant", "1035690", "PicoQuant", "MultiHarp 150")  # the unit's own serial, as both backends list it
    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: [mh])
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.source_kind = "device"
    rows = dict(model.settings_options())
    mt200 = next(k for k, label in rows.items() if "MT200 Standard" in label)
    model.settings_address = mt200
    assert model.choose_settings_for_attached()
    assert model.settings_address.endswith("timeharp_mh150_25mhz.json")
    # the remembered row stays when its own unit is attached
    hh = devices.DeviceEntry("picoquant", "1032692", "PicoQuant", "HydraHarp 400")
    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: [hh])
    model.settings_address = mt200
    assert model.choose_settings_for_attached() and model.settings_address == mt200
    # nothing remembered: the attached unit's profile still loads
    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: [mh])
    model.settings_address = ""
    assert model.choose_settings_for_attached()
    assert model.settings_address.endswith("timeharp_mh150_25mhz.json")
    # a unit no profile is for, nothing remembered: nothing to load
    other = devices.DeviceEntry("bh", "SPC-1", "Becker & Hickl", "SPC-150")
    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: [other])
    model.settings_address = ""
    assert not model.choose_settings_for_attached()


def test_the_chooser_says_when_the_chosen_unit_is_gone(monkeypatch, tmp_path):
    from chisurf.plugins.core.acq.gui.record_app import RecordModel

    mh = devices.DeviceEntry("picoquant", "1035690", "PicoQuant", "MultiHarp 150")  # the unit's own serial, as both backends list it
    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: [mh])
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.device_index = "picoquant:1032692"
    rows = model.device_options()
    assert rows[0] == ("picoquant:1032692", "picoquant:1032692 (not attached)")
    assert ("picoquant:1035690", mh.label) in rows
    model.device_index = mh.key
    assert model.device_options() == [(mh.key, mh.label)]
