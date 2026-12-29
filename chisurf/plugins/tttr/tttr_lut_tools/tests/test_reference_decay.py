"""LUTs from a reference-dye decay: the same table as flat light, for data without one."""

from __future__ import annotations

import numpy as np
import pytest

tttrlib = pytest.importorskip("tttrlib")
if not hasattr(tttrlib, "ReferenceDecayLinearization"):
    pytest.skip("tttrlib without ReferenceDecayLinearization", allow_module_level=True)

from chisurf.plugins.tttr.tttr_lut_tools.api import lut as _lut  # noqa: E402
from chisurf.plugins.tttr.tttr_lut_tools.api import reference  # noqa: E402

DT, PERIOD = 4.069e-3, 13.596  # ns
N = int(PERIOD / DT)
CODES = np.arange(N)
#: a ripple, every 16th code missing, 4 %/ns slower codes along the TAC
WIDTHS = (1 + 0.08 * np.sin(2 * np.pi * CODES / 37.0)) * np.where(CODES % 16 == 7, 0.0, 1.0)
WIDTHS = WIDTHS * N / WIDTHS.sum()


@pytest.fixture(autouse=True)
def _no_active_setup():
    """A setup made here publishes its LUT for every reader; the next test starts without one."""
    from chisurf.plugins.core.formats.lut_context import clear_active_setup_lut

    yield
    clear_active_setup_lut()


def _counts(widths, flat=False, n_photons=3e8, tau=4.0, seed=0):
    rng = np.random.default_rng(seed)
    edges = np.concatenate([[0.0], np.cumsum(widths) * DT])
    if flat:
        return rng.poisson(np.diff(np.clip(edges, 0, PERIOD)) / PERIOD * n_photons).astype(float)
    t = np.linspace(0, PERIOD, 200000, endpoint=False)
    h = t[1] - t[0]
    decay = np.exp(-((t - 3.0) % PERIOD) / tau)
    irf = np.exp(-0.5 * (np.arange(-1200, 1201) * h / 0.08) ** 2)
    dens = np.convolve(
        np.concatenate([decay[-1200:], decay, decay[:1200]]), irf / irf.sum(), "valid"
    )
    dens = 0.99 * dens / (dens.sum() * h) + 0.01 / PERIOD
    cdf = np.concatenate([[0.0], np.cumsum(dens) * h])
    mu = np.diff(np.interp(np.clip(edges, 0, PERIOD), np.concatenate([t, [PERIOD]]), cdf))
    return rng.poisson(mu * n_photons).astype(float)


def test_the_reference_table_has_the_flat_light_format_and_agrees_with_flat_light():
    """Same DNL seen by a flat measurement (Felekyan) and by a dye decay: same widths."""
    decay = _counts(WIDTHS, seed=1)
    table = reference.build_reference_table(decay, DT, PERIOD, 0, N, ntac_required=N, inl_order=0)
    flat = _lut.build_linearization_table(_counts(WIDTHS, flat=True, seed=2), 0, N, N, 0)
    for key in (
        "NTAC_fract",
        "w",
        "f",
        "n_bins",
        "linear_start",
        "linear_stop",
        "ntac_required",
        "noffset",
        "n_mean",
        "total_counts",
    ):
        assert key in table, key
    covered = table["covered"]
    w_ref, w_flat = table["w"], flat["w"] / flat["w"].mean()
    assert np.all(w_ref[covered & (WIDTHS == 0)] == 0) and np.all(w_flat[WIDTHS == 0] == 0)
    # widths of the covered codes agree within the combined Poisson errors
    err = np.hypot(
        table["width_errors"], w_flat / np.sqrt(np.maximum(_counts(WIDTHS, True, seed=2), 1))
    )
    ok = covered & (WIDTHS > 0)
    assert np.mean(((w_ref - w_flat)[ok] / err[ok]) ** 2) < 2.0
    # N bins span one period: the recorded N codes of DT end at N * DT on that axis
    assert table["NTAC_fract"][-1] == pytest.approx(N * DT / (PERIOD / N))
    assert table["bin_width"] == pytest.approx(PERIOD / N)
    assert abs(table["lifetime"] - 4.0) < 0.03


def test_orders_are_reported_side_by_side_and_the_split_gives_a_statistical_error():
    slow = WIDTHS * np.exp(-0.04 * CODES * DT)
    slow *= N / slow.sum()
    table = reference.build_reference_table(
        _counts(slow, seed=3), DT, PERIOD, 0, N, N, inl_order=1, split_repeats=2
    )
    assert abs(table["lifetime"] - 4.0) < 0.05
    assert table["lifetime_order0"] < 3.2  # the trend went into the lifetime
    assert 0 < table["lifetime_split_sd"] < 0.05
    assert "period" in table["note"]


def test_channels_share_one_lifetime():
    tables = reference.build_reference_tables(
        {0: _counts(WIDTHS, seed=4), 8: _counts(WIDTHS, seed=5)},
        DT,
        PERIOD,
        0,
        N,
        N,
        inl_order=0,
        compare_orders=False,
    )
    assert sorted(tables) == [0, 8]
    assert tables[0]["lifetime"] == tables[8]["lifetime"]


def test_windows_follow_the_peak_and_the_range_is_every_counted_code():
    counts = _counts(WIDTHS, seed=6)
    (t0, t1), pre = reference.reference_windows(counts, DT, 0, N)
    peak = int(np.argmax(counts))
    assert t0 > peak and t1 == N and pre is not None and pre[1] < peak
    assert reference.default_usable_range(counts) == (0, N)


def test_the_tool_computes_every_channel_from_a_reference_decay():
    from chisurf.plugins.tttr.tttr_lut_tools.gui.model import LutToolModel

    model = LutToolModel()
    compute = model.ws.compute
    decay = _counts(WIDTHS, seed=7, n_photons=3e7)
    micro = np.repeat(CODES.astype(np.uint16), decay.astype(int))
    compute._micro_all = np.concatenate([micro, micro])
    compute._route_all = np.concatenate(
        [np.zeros(micro.size, np.int8), np.full(micro.size, 8, np.int8)]
    )
    compute.n_bins, compute.available_channels = N, [0, 8]
    compute.code_width_ns, compute.period_ns = DT, PERIOD
    compute.files = compute._loaded_files = ["synthetic"]
    model.source_name = "Reference-dye decay (no flat light)"
    assert model.is_reference
    model.channel = "0"
    compute._select_channel()
    assert (compute.linear_start, compute.linear_stop) == (
        0,
        N,
    )  # every counted code, not a plateau
    assert compute.current_table and compute.current_table["source"] == "reference_decay"
    assert "τ" in compute.info_text() and "order 0" in compute.info_text()
    luts = compute.compute_all_channels()
    assert sorted(luts) == [0, 8] and all(len(v) == N for v in luts.values())


def test_the_cli_writes_a_settings_file_from_a_photon_file(tmp_path, monkeypatch):
    """Files in, settings.tttr.json out; timing from the arguments when the header lacks it."""
    import json

    from click.testing import CliRunner

    from chisurf.plugins.tttr.tttr_lut_tools.api import io as _io
    from chisurf.plugins.tttr.tttr_lut_tools.cli.main import cli

    decay = _counts(WIDTHS, seed=8, n_photons=3e7)
    micro = np.repeat(CODES.astype(np.uint16), decay.astype(int))
    monkeypatch.setattr(
        _io,
        "load_micro_and_routing",
        lambda files, routine=None: (micro, np.zeros(micro.size, np.int8)),
    )
    monkeypatch.setattr(_io, "load_tac_timing", lambda files, routine=None: (DT, 50.0))
    src = tmp_path / "rh110.spc"
    src.write_bytes(b"")
    out = tmp_path / "settings.tttr.json"
    result = CliRunner().invoke(
        cli, ["reference", str(src), "--period", str(PERIOD), "-o", str(out)]
    )
    assert result.exit_code == 0, result.output
    assert "τ" in result.output and "order 0" in result.output
    data = json.loads(out.read_text())
    lut0 = np.asarray(data["channel_luts"]["0"])
    assert list(data["channel_luts"]) == ["0"]
    assert len(lut0) == _lut.infer_n_bins(micro, None) and np.all(np.diff(lut0) >= 0)


def test_the_code_width_of_an_spc_file_is_never_guessed(monkeypatch):
    """The reader fills in macro clock / channels when no ``.set`` file is there."""
    from types import SimpleNamespace

    from chisurf.plugins.tttr.tttr_lut_tools.api import io as _io

    def header(width_ns, macro_ns):
        res = SimpleNamespace(
            micro_time_resolution=width_ns * 1e-9, macro_time_resolution=macro_ns * 1e-9
        )
        monkeypatch.setattr(_io, "_open_raw", lambda f, r=None: SimpleNamespace(header=res))

    header(13.6 / 4096, 13.6)
    assert _io.load_tac_timing(["a.spc"]) == (0.0, 0.0)
    header(0.00305, 13.6)  # from the .set file
    assert _io.load_tac_timing(["a.SPC"]) == (pytest.approx(0.00305), 0.0)
    header(0.004, 50.0)
    assert _io.load_tac_timing(["a.ptu"]) == (pytest.approx(0.004), pytest.approx(50.0))

    header(13.6 / 4096, 13.6)
    monkeypatch.setattr(
        _io, "load_micro_and_routing", lambda files, routine=None: (np.arange(9), np.zeros(9, int))
    )
    with pytest.raises(ValueError, match="code width and the laser period"):
        reference.reference_tables_from_files(["a.spc"])
    with pytest.raises(ValueError, match="record the code width"):
        reference.reference_tables_from_files(["a.spc"], period=13.6)


def _counts_slow_irf(slow_fraction, n_photons=3e8, tau=4.0, seed=0):
    """A decay whose instrument response has a slow exponential tail (1 ns decay)."""
    rng = np.random.default_rng(seed)
    edges = np.concatenate([[0.0], np.cumsum(WIDTHS) * DT])
    t = np.linspace(0, PERIOD, 200000, endpoint=False)
    h = t[1] - t[0]
    lag = np.where(t < PERIOD / 2, t, t - PERIOD)
    irf = np.exp(-0.5 * (lag / 0.08) ** 2) + slow_fraction * np.where(lag > 0, np.exp(-lag), 0.0)
    pulse = np.zeros_like(t)
    pulse[int(3.0 / h)] = 1.0
    decay = np.exp(-t / tau)
    dens = np.real(np.fft.ifft(np.fft.fft(pulse) * np.fft.fft(irf / irf.sum()) * np.fft.fft(decay)))
    dens = 0.99 * dens / (dens.sum() * h) + 0.01 / PERIOD
    cdf = np.concatenate([[0.0], np.cumsum(dens) * h])
    mu = np.diff(np.interp(np.clip(edges, 0, PERIOD), np.concatenate([t, [PERIOD]]), cdf))
    return rng.poisson(mu * n_photons).astype(float)


def test_a_slow_detector_tail_shows_as_a_lifetime_that_moves_with_the_tail_start():
    """2 % of the peak at +1.5 ns: tail-start scan drifts; a clean response does not."""
    kwargs = dict(inl_order=1, compare_orders=False, tail_delay=0.6)
    clean = reference.build_reference_table(
        _counts_slow_irf(0.0, seed=21), DT, PERIOD, 0, N - 344, N, **kwargs
    )
    slow = reference.build_reference_table(
        _counts_slow_irf(0.02 * np.e**1.5, seed=21), DT, PERIOD, 0, N - 344, N, **kwargs
    )

    def drift(t):
        lifetimes = t["lifetime_by_tail_delay"].values()
        return max(lifetimes) - min(lifetimes)

    assert sorted(clean["lifetime_by_tail_delay"]) == [0.6, 1.1, 1.6]
    assert drift(clean) < 0.03
    assert drift(slow) > 0.1
    assert slow["lifetime"] > 4.2  # the slow tail read as a longer lifetime


def test_a_widening_tac_end_is_corrected_not_cut_off():
    """The decay curves up over the last ~300 codes without a LUT: the default fits that end."""
    up = 1 + 0.6 * np.exp(-(N - 1 - CODES) / 100.0)
    widths = WIDTHS * up
    widths = widths * N / widths.sum()
    table = reference.build_reference_table(
        _counts(widths, seed=41), DT, PERIOD, 0, N, N, compare_orders=False, tail_scan=()
    )
    assert abs(table["lifetime"] - 4.0) < 0.03
    truth = widths / widths.mean()
    end = slice(N - 300, N - 2)
    ok = table["covered"][end] & (truth[end] > 0)
    assert np.all(np.abs(table["w"][end][ok] / truth[end][ok] - 1) < 0.05)
    tied = reference.build_reference_table(
        _counts(widths, seed=41),
        DT,
        PERIOD,
        0,
        N,
        N,
        free_end=0.0,
        compare_orders=False,
        tail_scan=(),
    )
    assert tied["lifetime"] < 3.7  # fitted with the rest, the widening pulls the lifetime


def test_a_known_lifetime_is_used_as_given():
    table = reference.build_reference_table(
        _counts(WIDTHS, seed=51),
        DT,
        PERIOD,
        0,
        N,
        N,
        fixed_lifetime=3.7,
        compare_orders=False,
        tail_scan=(),
    )
    assert table["lifetime"] == pytest.approx(3.7)


def test_with_a_known_lifetime_a_wide_width_window_takes_slow_waves_of_the_widths():
    """±4 % waves of 300 codes: the default window leaves them, a wide one takes them."""
    wave = WIDTHS * (1 + 0.04 * np.sin(2 * np.pi * CODES / 300.0))
    wave *= N / wave.sum()
    y = _counts(wave, seed=61) * 20
    err = {}
    for win in (128, 2048):
        t = reference.build_reference_table(
            y,
            DT,
            PERIOD,
            0,
            N,
            N,
            inl_order=1,
            fixed_lifetime=4.0,
            width_window=win,
            compare_orders=False,
            tail_scan=(),
        )
        ok = t["covered"] & (WIDTHS > 0)
        err[win] = np.std((t["w"][ok] / (wave[ok] / wave[ok].mean())) - 1)
    assert err[2048] < 0.6 * err[128]


def test_two_stage_tables_carry_a_smooth_lut_and_a_linearization_table_into_the_setup(tmp_path):
    from chisurf.core.setup_channel_definition import ChannelDefinition
    from chisurf.plugins.tttr.tttr_lut_tools.api import settings as _settings

    tables = reference.build_reference_tables(
        {0: _counts(WIDTHS, seed=71), 8: _counts(WIDTHS, seed=72)},
        DT,
        PERIOD,
        0,
        N,
        N,
        fixed_lifetime=4.0,
        compare_orders=False,
        tail_scan=(),
    )
    t = tables[0]
    assert (
        np.diff(t["NTAC_fract"][: N - 1]).std()
        < np.diff(
            reference.build_reference_tables(
                {0: _counts(WIDTHS, seed=71)},
                DT,
                PERIOD,
                0,
                N,
                N,
                fixed_lifetime=4.0,
                compare_orders=False,
                tail_scan=(),
                two_stage=False,
            )[0]["NTAC_fract"][: N - 1]
        ).std()
    )  # stage 1 is the smooth part
    assert t["lintable"].size == N and t["lintable"].mean() == pytest.approx(1.0, abs=0.01)
    path = _settings.save_settings(
        str(tmp_path / "settings.tttr.json"),
        _settings.build_settings_dict(
            {ch: v["NTAC_fract"] for ch, v in tables.items()},
            channel_dnl={ch: v["lintable"] for ch, v in tables.items()},
        ),
    )
    setup = ChannelDefinition()
    assert setup.assign_settings(path) == [0, 8]
    np.testing.assert_allclose(setup.data["channel_dnl"]["8"], tables[8]["lintable"])
    assert setup.data["apply_lut"] is True
