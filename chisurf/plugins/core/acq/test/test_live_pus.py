"""SymPhoTime configurations (``.pus``) as acquisition settings.

A .pus is PicoQuant's tagged header (magic PQDEFLT) holding SymPhoTime's defaults under its own
names; the Record tool loads one like a measurement's header: the TCSPC set-up SymPhoTime uses.
The file here mirrors the timeharp PC's PIE.pus (SymPhoTime 64 2.11, MultiHarp 150 8N).
"""

from __future__ import annotations

import struct

from chisurf.plugins.core.acq.live import settings_file


def _tag(ident, typ, value):
    head = ident.encode().ljust(32, b"\0") + struct.pack("<iI", -1, typ)
    if typ == 0x4001FFFF:
        data = value.encode() + b"\0"
        data += b"\0" * (-len(data) % 8)
        return head + struct.pack("<q", len(data)) + data
    if typ == 0x20000008:
        return head + struct.pack("<d", value)
    return head + struct.pack("<q", value)


def write_pus(path):
    i, a, f = 0x10000008, 0x4001FFFF, 0x20000008
    h = b"PQDEFLT\0" + b"1.0.00\0\0"
    h += _tag("CreatorSW_Name", a, "SymPhoTime 64") + _tag("CreatorSW_Version", a, "2.11")
    h += _tag("Default_TCSPC_ResIdx", i, 0)
    h += _tag("MultiHarp_SyncDivider", i, 2) + _tag("MultiHarp_Sync_TrgLevel", i, -250)
    h += _tag("MultiHarp_Sync_Offset", i, 5000)
    for n, (lv, off) in enumerate(((-350, -2900), (-350, -3100), (-500, 300), (-350, -1000)), 1):
        h += _tag(f"MultiHarp_Ch{n}_TrgLevel", i, lv) + _tag(f"MultiHarp_Ch{n}_Offset", i, off)
    h += _tag("TCSPC_LastUsed_SN", a, "0000000") + _tag("SEPIA2_LastUsed_SN", a, "1027040")
    h += _tag("Default_SyncRate", f, 25.0)
    h += _tag("Header_End", 0xFFFF0008, 0)
    path.write_bytes(h)
    return path


def test_a_pus_is_symphotime_s_tcspc_setup(tmp_path):
    doc, missing = settings_file.from_address(str(write_pus(tmp_path / "PIE.pus")))
    assert settings_file.validate(doc) == []
    dev = doc["device"]
    assert (dev["model"], dev["serial"], dev["mode"], dev["binning"]) == (
        "MultiHarp",
        "0000000",
        "T3",
        0,
    )
    assert dev["sync"] == {"divider": 2, "level_mv": -250, "edge": "falling", "offset_ps": 5000}
    # 1-based SymPhoTime channels -> phacq inputs 0..3; the edges are SymPhoTime's
    assert [(c["channel"], c["level_mv"], c["offset_ps"], c["edge"]) for c in dev["inputs"]] == [
        (0, -350, -2900, "rising"),
        (1, -350, -3100, "rising"),
        (2, -500, 300, "rising"),
        (3, -350, -1000, "rising"),
    ]
    assert "edges are SymPhoTime's" in doc["source"]
    assert any(m.startswith("laser (SymPhoTime's pulse rate 25") for m in missing)
    assert "device.mode" not in missing


def test_the_record_tool_loads_a_pus(tmp_path, monkeypatch):
    from chisurf.plugins.core.acq.gui.record_app import RecordModel
    from chisurf.plugins.core.acq.live import devices

    monkeypatch.setattr(devices, "attached_devices", lambda drivers=None: [])
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    assert model.load_settings_path(write_pus(tmp_path / "PIE.pus"))
    assert model.device_values["sync_divider"] == 2
    assert model.device_values["input_offset_ps[2]"] == 300
    assert model.device_values["input_edge[0]"] == 1
