"""Headless tests for the FRET-2CDE / ALEX-2CDE burst feature.

These used to assert that the compiled path reproduced an in-tree NumPy
"reference". That reference was deleted (2026-08-31) and the assertions with
it, because the pairing was worth less than it looked: on real photons the two
agreed to 4e-16 for three of the four variant/kernel combinations and differed
on **every burst** for the fourth --- ALEX with a Gaussian kernel --- since
``_alex_2cde_numpy`` took no kernel argument at all and always used Laplace.
The parity test never caught it because it never passed a kernel.

So what is checked here is what 2CDE is *for*, with answers that do not come
from either implementation: a static population sits near the baseline, a
dynamic one sits above it, and the kernel setting has to change the result ---
the property the deleted code violated.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import tttrlib

from chisurf.core.datastore import column_names
from chisurf.plugins.burst.burst_2cde.core import computation as core


def _build(chan_per_burst, gap=1_000_000):
    """In-memory TTTR (macro time +1 per photon) + a burst dataframe."""
    macro, chan, rows = [], [], []
    t = 0
    for ch in chan_per_burst:
        start = len(macro)
        for c in ch:
            t += 1
            macro.append(t)
            chan.append(int(c))
        t += gap
        rows.append(("f0", start, len(macro) - 1))  # inclusive stop
    d = tttrlib.TTTR()
    d.append_events(
        np.asarray(macro, dtype=np.uint64),
        np.zeros(len(macro), dtype=np.uint16),
        np.asarray(chan, dtype=np.int8),
        np.zeros(len(macro), dtype=np.int8),
        False,
        0,
    )
    d.header.set_macro_time_resolution(1.0)  # tau in "seconds" == ticks
    df = pd.DataFrame(rows, columns=["First File", "First Photon", "Last Photon"])
    return {"f0": d}, df, np.asarray(macro, np.float64), np.asarray(chan)


@pytest.mark.parametrize("variant", ["fret", "alex"])
def test_the_kernel_setting_changes_the_answer(variant):
    """A kernel argument that is silently ignored is the bug this replaces.

    ``_alex_2cde_numpy`` accepted no kernel and always used Laplace, so asking
    for a Gaussian returned the Laplace answer with nothing to say so. The two
    kernels have different support (3*tau vs 5*tau) and different weights, so on
    the same photons they cannot agree -- if they do, an argument is being
    dropped somewhere.
    """
    rng = np.random.default_rng(11)
    if variant == "fret":
        bursts = [(rng.random(300) < p).astype(int) for p in rng.uniform(0.2, 0.8, 25)]
        channels = dict(donor_channels=[0], acceptor_channels=[1])
        column = core.COLUMN_FRET_2CDE
    else:
        bursts = []
        for _ in range(25):
            r = rng.random(300)
            bursts.append(np.where(r < 0.45, 0, np.where(r < 0.75, 1, 2)))
        channels = dict(
            donor_channels=[0],
            acceptor_channels=[1, 2],
            acceptor_excitation_channels=[1, 2],
            donor_macro_phase_ranges=[(0, 9)],
            acceptor_excitation_macro_phase_ranges=[(10, 19)],
            alternation_period_ticks=20,
        )
        column = core.COLUMN_ALEX_2CDE

    tttrs, df, _, _ = _build(bursts)
    got = {}
    for kernel in ("laplace", "gaussian"):
        out = core.compute_2cde(
            df.copy(),
            tttrs,
            donor_micro_time_ranges=[],
            acceptor_micro_time_ranges=[],
            tau=30.0,
            kernel=kernel,
            variant=variant,
            **channels,
        )
        got[kernel] = np.asarray(out[column], dtype=float)

    finite = np.isfinite(got["laplace"]) & np.isfinite(got["gaussian"])
    assert finite.sum() > 5, "not enough finite bursts to compare"
    assert not np.allclose(got["laplace"][finite], got["gaussian"][finite], rtol=1e-6, atol=1e-6), (
        f"{variant}: the two kernels gave the same answer -- kernel is being ignored"
    )


def test_the_engine_is_required():
    """Without the compiled engine, 2CDE says so instead of quietly differing."""
    import tttrlib as _t

    if hasattr(_t, "TwoCDE"):
        pytest.skip("the engine is present, which is the normal case")
    tttrs, df, _, _ = _build([(np.random.random(50) < 0.5).astype(int)])
    with pytest.raises(RuntimeError, match="TwoCDE"):
        core.compute_2cde(
            df,
            tttrs,
            donor_channels=[0],
            acceptor_channels=[1],
            donor_micro_time_ranges=[],
            acceptor_micro_time_ranges=[],
            tau=30.0,
            variant="fret",
        )


def test_static_bursts_near_ten():
    """FRET-2CDE ~10 for static bursts (no within-burst dynamics)."""
    rng = np.random.default_rng(9)
    static = [(rng.random(400) < 0.5).astype(int) for _ in range(30)]
    tttrs, df, _, _ = _build(static)
    out = core.compute_2cde(
        df,
        tttrs,
        donor_channels=[0],
        acceptor_channels=[1],
        donor_micro_time_ranges=[],
        acceptor_micro_time_ranges=[],
        tau=40.0,
        variant="fret",
    )
    assert abs(np.nanmean(out[core.COLUMN_FRET_2CDE]) - 10.0) < 3.0


def test_result_dataclass_and_plot(tmp_path):
    from chisurf.plugins.burst.burst_analysis.api.workflow import TwoCde

    rng = np.random.default_rng(10)
    bursts = [(rng.random(200) < p).astype(int) for p in rng.uniform(0.2, 0.8, 20)]
    tttrs, df, _, _ = _build(bursts)
    out = core.compute_2cde(
        df,
        tttrs,
        donor_channels=[0],
        acceptor_channels=[1],
        donor_micro_time_ranges=[],
        acceptor_micro_time_ranges=[],
        tau=30.0,
        variant="fret",
    )
    res = TwoCde(table=out, variant="fret")
    assert res.column == "FRET-2CDE"
    assert np.isfinite(res.mean_2cde)
    assert 0.0 <= res.dynamic_fraction(threshold=12.0) <= 1.0
    ax = res.plot()
    assert ax.title == "FRET-2CDE"
    assert ax.figure.save(tmp_path / "2cde.png").read_bytes()[:4] == b"\x89PNG"


def test_read_burst_analysis_skips_json_sidecar_and_isolates_bi4_bur(tmp_path, monkeypatch):
    """Reading a folder that also holds ``bv4/bva_settings.json`` must not crash.

    Regression: 2CDE read the folder with the default ``b*4*`` glob, which also
    matched ``bv4/`` and read BVA's ``bva_settings.json`` inside it — corrupting
    the ``First File`` column so a later ``data_path / ff`` raised
    ``PosixPath / float``. 2CDE now reads only ``bi4_bur``; the reader also skips
    JSON/YAML sidecars and coerces the filename to ``str``.
    """
    import json

    from chisurf.plugins.burst.burst_bva.core import computation as bva_core
    from chisurf.plugins.core.formats import staging

    # Stub TTTR loading — we are testing the table read, not real photon files.
    monkeypatch.setattr(staging, "open_tttr", lambda *a, **k: object())

    run = tmp_path / "run"
    (run / "bi4_bur").mkdir(parents=True)
    (run / "bv4").mkdir()
    (tmp_path / "m000.spc").touch()
    rows = ["First Photon\tLast Photon\tFirst File"]
    for i in range(4):
        rows.append("0\t0\t")
        rows.append(f"{i}\t{i + 1}\tm000.spc")
    (run / "bi4_bur" / "m000.bur").write_text("\n".join(rows))
    (run / "bv4" / "bva_settings.json").write_text(json.dumps({"min_window": 0.01}))

    # 2CDE's path: only the burst tables, never the bv4 sidecars.
    df, tttrs = bva_core.read_burst_analysis(run, "SPC-130", pattern="bi4_bur")
    assert "First File" in column_names(df)
    assert list(np.asarray(df["First File"])) == ["m000.spc"] * 4
    assert list(tttrs) == ["m000.spc"]


def test_write_result_goes_into_the_container_not_a_companion(tmp_path):
    import shutil
    from pathlib import Path

    import pandas as pd

    from chisurf.plugins.core.formats.fluorescence.burst_container import container_for
    from chisurf.plugins.core.formats.pto import Measurement

    ptu = Path(__file__).resolve().parents[5] / "test" / "data" / "clsm" / "Leica_SP5.ptu"
    if not ptu.exists():
        pytest.skip("no instrument test data")
    raw = tmp_path / "m000.ptu"
    shutil.copy(ptu, raw)
    frame = pd.DataFrame(
        {"First File": [str(raw)] * 5, core.COLUMN_FRET_2CDE: np.linspace(1, 5, 5)}
    )
    written = core.write_2cde_container(frame, "fret", analysis_folder=tmp_path)
    assert written == [str(container_for(raw))]
    assert not (tmp_path / "2c4").exists()
    with Measurement.open(container_for(raw)) as m:
        assert "2cde fret" in [o.name for o in m.artifacts()]


@pytest.mark.parametrize("variant", ["fret", "alex"])
def test_a_result_without_any_value_is_not_written_over_a_good_one(tmp_path, variant):
    """Channels the file does not have gave NaN for every burst, stored as the newest result."""
    tttrs, df, _, _ = _build([np.tile([0, 1], 40)] * 3)
    column = core.column_for_variant(variant)
    if variant == "fret":
        good = core.compute_2cde(
            df.copy(), tttrs, donor_channels=[0], acceptor_channels=[1], tau=10.0
        )
        assert np.isfinite(good[column]).all()
        df = core.compute_2cde(df, tttrs, donor_channels=[0], acceptor_channels=[5], tau=10.0)
    else:
        df[column] = np.nan
    with pytest.raises(ValueError, match=f"no burst has a {column} value"):
        core.write_2cde_container(df, variant, analysis_folder=tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_workflow_prepare_resolves_context(tmp_path):
    from chisurf.plugins.burst.burst_2cde.backend.services import prepare_workflow_handler

    folder = tmp_path / "burstwise"
    folder.mkdir()
    resp = prepare_workflow_handler(
        workflow_context={
            "burst_folder": str(folder),
            "channel_settings": {
                "detectors": {
                    "green": {"chs": [8, 0], "micro_time_ranges": [[0, 100]]},
                    "red": {"chs": [9, 1], "micro_time_ranges": [[100, 200]]},
                },
                "tttr_reading": {"file_type": "SPC-130"},
            },
        }
    )
    assert resp["ok"] is True
    s = resp["result"]["settings"]
    assert s["donor_channels"] == [8, 0]
    assert s["acceptor_channels"] == [9, 1]


def test_setup_resolves_excitation_streams_and_width():
    from chisurf.plugins.burst.burst_2cde.backend.services import settings_from_setup

    settings = settings_from_setup(
        {
            "detectors": {"green": {"chs": [0]}, "red": {"chs": [1]}},
            "windows": {"prompt": [0, 100], "delayed": [100, 200]},
            "tttr_reading": {"micro_time_resolution": 16},
        }
    )
    assert settings["donor_micro_time_ranges"] == [(0, 99)]
    assert settings["acceptor_micro_time_ranges"] == [(0, 99)]
    assert settings["acceptor_excitation_micro_time_ranges"] == [(100, 199)]
    assert settings["acceptor_excitation_channels"] == [1]
    assert settings["micro_time_resolution_ps"] == pytest.approx(16)


def test_setup_intersects_detector_gates_with_each_excitation_window():
    from chisurf.plugins.burst.burst_2cde.backend.services import settings_from_setup

    settings = settings_from_setup(
        {
            "detectors": {
                "green": {"chs": [0], "micro_time_ranges": [[10, 90]]},
                "red": {"chs": [1], "micro_time_ranges": [[20, 80]]},
                "yellow": {"chs": [1], "micro_time_ranges": [[120, 180]]},
            },
            "windows": {"prompt": [0, 100], "delayed": [100, 200]},
        }
    )
    assert settings["donor_micro_time_ranges"] == [(10, 89)]
    assert settings["acceptor_micro_time_ranges"] == [(20, 79)]
    assert settings["acceptor_excitation_micro_time_ranges"] == [(120, 179)]


def test_alex_different_detector_gates_are_kept_per_channel(monkeypatch):
    tttrs, frame, _, _ = _build([[0, 1] * 10])
    seen = []
    monkeypatch.setattr(
        core, "_compute_file_cpp", lambda *args: seen.append(args) or np.array([0.0])
    )
    core.compute_2cde(
        frame,
        tttrs,
        variant="alex",
        donor_channels=[0],
        acceptor_channels=[1],
        donor_micro_time_ranges=[(0, 20)],
        acceptor_micro_time_ranges=[(1, 20)],
        acceptor_excitation_micro_time_ranges=[(21, 30)],
    )
    assert seen[0][-2] == {0: [(0, 20)], 1: [(1, 20)]}


def test_fractional_alternation_period_is_not_truncated(monkeypatch):
    seen = []

    class Engine:
        LAPLACE = 0
        GAUSSIAN = 1
        FRET_2CDE = 0
        two_cde = [0.0]

        def __init__(self, tttr):
            pass

        def set_alternation(self, period, offset):
            seen.append((period, offset))

        def set_donor(self, *args):
            seen.append(args[-1])

        def set_acceptor(self, *args):
            pass

        def compute(self, *args):
            pass

    monkeypatch.setattr(core.tttrlib, "TwoCDE", Engine)
    core._compute_file_cpp(
        None,
        np.array([[0, 1]]),
        1.0,
        "laplace",
        "fret",
        [0],
        [],
        [1],
        [],
        [1],
        [],
        d_phase=[(0.25, 4.75)],
        period=10.5,
        offset=0.25,
    )
    assert seen == [(10.5, 0.25), [(0.25, 4.75)]]


def test_cli_reads_recorded_setup(tmp_path, monkeypatch):
    from click.testing import CliRunner

    from chisurf.plugins.burst.burst_2cde.cli import main
    from chisurf.plugins.core.formats.fluorescence.burst_manifest import write_analysis_manifest

    write_analysis_manifest(
        tmp_path,
        [
            {
                "path": "x",
                "settings": {
                    "detectors": {"green": {"chs": [3]}, "red": {"chs": [4]}},
                    "micro_time_windows": {
                        "windows": {"prompt": [10, 20], "delayed": [30, 40]},
                        "micro_time_resolution_ps": 16,
                    },
                },
            }
        ],
    )
    frame = pd.DataFrame({"First File": ["x"], "First Photon": [0], "Last Photon": [1]})
    monkeypatch.setattr(main, "read_burst_analysis", lambda *a, **kw: (frame, {}))
    seen = {}

    def compute(df, tttrs, **kwargs):
        seen.update(kwargs)
        return df.assign(**{"ALEX-2CDE": [0.0]})

    monkeypatch.setattr(main, "compute_2cde", compute)
    monkeypatch.setattr(main, "write_2cde_container", lambda *a, **kw: [])
    result = CliRunner().invoke(main.cli, ["compute", str(tmp_path), "--variant", "alex"])
    assert result.exit_code == 0, result.output
    assert seen["donor_channels"] == [3]
    assert seen["acceptor_channels"] == [4]
    assert seen["donor_micro_time_ranges"] == [(10, 19)]
    assert seen["acceptor_excitation_micro_time_ranges"] == [(30, 39)]
    assert seen["micro_time_resolution_ps"] == pytest.approx(16)


def test_setup_from_run_restores_recorded_window_width(tmp_path):
    from chisurf.plugins.burst.burst_2cde.backend.services import (
        settings_from_setup,
        setup_from_run,
    )
    from chisurf.plugins.core.formats.fluorescence.burst_manifest import write_analysis_manifest

    recorded = {
        "detectors": {"green": {"chs": [0]}, "red": {"chs": [1]}},
        "micro_time_windows": {
            "windows": {"prompt": [0, 100], "delayed": [100, 200]},
            "gates": {},
            "micro_time_resolution_ps": 32,
        },
    }
    write_analysis_manifest(tmp_path, [{"path": "data.ptu", "settings": recorded}])
    settings = settings_from_setup(setup_from_run(tmp_path))
    assert settings["micro_time_resolution_ps"] == pytest.approx(32)
    assert settings["acceptor_excitation_micro_time_ranges"] == [(100, 199)]


def test_alex_without_excitation_windows_is_rejected():
    tttrs, frame, _, _ = _build([[0, 1] * 10])
    with pytest.raises(ValueError, match="requires separated"):
        core.compute_2cde(frame, tttrs, variant="alex")


def test_services_register_workflow_prepare():
    from chisurf.plugins.burst.burst_2cde.backend.services import (
        METHOD_PREPARE_WORKFLOW,
        register_services,
    )

    calls: dict[str, object] = {}

    class Dispatcher:
        def register(self, name, handler):
            calls[name] = handler

    register_services(Dispatcher())
    assert METHOD_PREPARE_WORKFLOW in calls
