"""Headless tests for per-pixel N&B + phasor imaging (core + AutoForm tools).

The N&B moment math and HDF5 round-trip run with no data. The phasor and
view-model "run" paths are data-gated on a real TTTR imaging file.
"""

from __future__ import annotations

import os
import pathlib
import tempfile

import numpy as np
import pytest

from chisurf.core.datastore import column_names, numeric_column, row_count

_DATA = pathlib.Path(os.environ.get("TTTRLIB_DATA", pathlib.Path.home() / "dev" / "tttr-data"))
_HT3 = str(_DATA / "imaging" / "pq" / "ht3" / "pq_ht3_clsm.ht3")
_needs_data = pytest.mark.skipif(
    not pathlib.Path(_HT3).is_file(), reason="TTTR imaging test data not present"
)


def test_clsm_intensity_prefers_full_width_counts():
    """The u16 compatibility accessor wraps bright pixels; prefer the u32 API."""
    from chisurf.core.fluorescence.imaging import clsm_intensity_counts

    class Image:
        def get_intensity(self):
            return np.asarray([[4464]], dtype=np.uint16)  # 70,000 wrapped to 16 bits

        def get_intensity_u32(self):
            return np.asarray([[70000]], dtype=np.uint32)

    result = clsm_intensity_counts(Image())
    assert result.dtype == np.float64
    assert result.item() == 70000


def test_mean_micro_time_replaces_below_threshold_sentinels(monkeypatch):
    """tttrlib's -1 no-data sentinel is the imaging contract's zero pixel."""
    from types import SimpleNamespace

    from chisurf.core.fluorescence.imaging import pixel_maps

    class CLSM:
        shape = (2, 1, 2)

        def get_intensity(self):
            return np.asarray([[[3, 1]]], dtype=np.uint16)

        def get_mean_micro_time(self, _tttr, _resolution, _minimum, stack_frames):
            if stack_frames:
                return np.asarray([[[2.5, -1.0]]])
            return np.asarray([[[2.5, -1.0]], [[1.5, -1.0]]])

    monkeypatch.setattr(pixel_maps, "cached_clsm", lambda *_args: CLSM())
    monkeypatch.setattr(
        pixel_maps,
        "get_tttr",
        lambda _path: SimpleNamespace(header=SimpleNamespace(micro_time_resolution=1e-9)),
    )
    result = pixel_maps._window_maps(
        ("sample.ptu", [0], [], [], [], "mean_micro_time", {"n_ph_min": 2}, [], None, None)
    )
    np.testing.assert_array_equal(result["mean_micro_time"], [[2.5, 0.0]])
    np.testing.assert_array_equal(result["mt_frames"][:, 0, 1], [0.0, 0.0])


# --- core N&B math (no data) ----------------------------------------------
def test_nb_maps_poisson_recovers_unit_brightness():
    """Pure-Poisson frames have apparent brightness B≈1 (epsilon≈0), N≈mean²/var."""
    from chisurf.core.fluorescence.imaging import nb_maps

    rng = np.random.default_rng(0)
    stack = rng.poisson(lam=25.0, size=(400, 6, 6)).astype(float)
    m = nb_maps(stack)
    assert abs(float(np.mean(m["mean"])) - 25.0) < 1.0
    assert abs(float(np.mean(m["B"])) - 1.0) < 0.05
    assert abs(float(np.mean(m["epsilon"]))) < 0.05
    assert np.all(np.isfinite(m["N"]))


def test_nb_maps_bright_species_has_excess_brightness():
    """A super-Poissonian signal (bright molecules) gives B>1 (epsilon>0)."""
    from chisurf.core.fluorescence.imaging import nb_maps

    rng = np.random.default_rng(1)
    # Each frame: a few bright molecules of brightness eps -> variance = eps*mean extra.
    eps = 5.0
    counts = (
        rng.poisson(lam=4.0, size=(500, 4, 4)) * eps
    )  # scaled counts -> var = eps²·λ, mean = eps·λ
    m = nb_maps(counts.astype(float))
    assert float(np.mean(m["B"])) > 1.5  # clearly super-Poissonian
    assert float(np.mean(m["epsilon"])) > 0.0


def test_nb_maps_single_frame_is_safe():
    """A single frame has undefined variance -> zeros, no crash."""
    from chisurf.core.fluorescence.imaging import nb_maps

    m = nb_maps(np.ones((5, 5)))
    assert m["variance"].shape == (5, 5)
    assert np.all(m["variance"] == 0.0)


def test_maps_to_table_hdf5_roundtrip_and_ndxplorer():
    """maps_to_table -> imaging HDF5 round-trips and loads via ndxplorer."""
    from chisurf.core.fluorescence.imaging import (
        maps_to_table,
        nb_maps,
        read_imaging_table,
        write_imaging_hdf5,
    )

    rng = np.random.default_rng(2)
    m = nb_maps(rng.poisson(10.0, size=(50, 8, 8)).astype(float))
    df = maps_to_table(m)
    # Standard imaging layout (matches pixel-wise MLE): Y pixel, X pixel, Pixel Number.
    assert column_names(df)[:3] == ["Y pixel", "X pixel", "Pixel Number"]
    assert row_count(df) == 64
    path = os.path.join(tempfile.gettempdir(), "chisurf_nb_roundtrip.h5")
    write_imaging_hdf5(df, path)
    back = read_imaging_table(path)
    assert row_count(back) == 64 and "B" in column_names(back)
    pytest.importorskip("ndxplorer")
    from ndxplorer.io import reader as ndx_reader

    ds = ndx_reader.read_mfd_hdf5([path])
    assert ds is not None


def test_add_maps_to_hdf5_enriches_existing_table_and_keeps_source():
    """N&B / phasor add columns to an existing results table, preserving source."""
    from chisurf.core.fluorescence.imaging import (
        add_maps_to_hdf5,
        intensity_maps,
        maps_to_table,
        read_imaging_source,
        read_imaging_table,
        write_imaging_hdf5,
    )

    rng = np.random.default_rng(3)
    stack = rng.poisson(12.0, size=(30, 5, 5)).astype(float)
    # Base "imaging HDF5" (intensity + source back-reference).
    path = os.path.join(tempfile.gettempdir(), "chisurf_enrich.h5")
    write_imaging_hdf5(maps_to_table(intensity_maps(stack)), path, source="/data/raw.ht3")
    assert read_imaging_source(path) == "/data/raw.ht3"

    # Enrich with N&B fields -> columns grow, rows unchanged, source preserved.
    from chisurf.core.fluorescence.imaging import nb_maps

    m = nb_maps(stack)
    added = add_maps_to_hdf5(path, {k: m[k] for k in ("N", "B", "epsilon")})
    assert set(added) == {"N", "B", "epsilon"}
    df = read_imaging_table(path)
    assert {"intensity", "N", "B", "epsilon"}.issubset(column_names(df))
    assert row_count(df) == 25
    assert read_imaging_source(path) == "/data/raw.ht3"


# --- phasor core (data-gated) ---------------------------------------------
@_needs_data
def test_phasor_maps_land_on_universal_circle():
    """Per-pixel phasor coordinates of real FLIM data fall on the universal circle."""
    import tttrlib

    from chisurf.core.fluorescence.imaging import build_clsm, phasor_maps

    tttr = tttrlib.TTTR(_HT3)
    clsm = build_clsm(tttr, channels=[0])
    maps = phasor_maps(clsm, tttr, frequency=-1.0, n_ph_min=5)
    g, s, n = maps["g"], maps["s"], maps["n_photons"]
    assert g.shape == s.shape and g.ndim == 2
    valid = n > 0
    inside = (g[valid] ** 2 + s[valid] ** 2) <= 1.05
    assert float(np.mean(inside)) > 0.7  # most valid pixels on/within the circle


# --- mean micro-time core (data-gated) ------------------------------------
@_needs_data
def test_mean_micro_time_window_kind_is_positive_ns():
    """The ``mean_micro_time`` window kind yields a per-pixel arrival-time map (ns)."""
    from chisurf.core.fluorescence.imaging import compute_windows

    windows = {"green": {"chs": [0], "ch_p": [], "ch_s": [], "micro_time_ranges": []}}
    results = compute_windows(_HT3, windows, "mean_micro_time", {"n_ph_min": 2})
    wm = results["green"]
    mt, intensity = wm["mean_micro_time"], wm["intensity"]
    assert mt.shape == intensity.shape and mt.ndim == 2
    bright = mt[intensity >= 2]
    # nanosecond-scale, finite, and non-negative on pixels with enough photons.
    assert np.all(np.isfinite(mt))
    assert float(np.nanmax(mt)) < 1e3
    assert float(np.mean(bright > 0)) > 0.5


# --- AutoForm view-models render + run (data-gated for run) ---------------
def test_view_models_declare_their_view_spec():
    """All imaging tools declare a view spec (view.json resolves)."""
    from chisurf.plugins.microscopy.img_pixel_intensity.gui.view_model import (
        IntensityViewModel,
    )
    from chisurf.plugins.microscopy.img_pixel_micro_time.gui.view_model import (
        MicroTimeViewModel,
    )
    from chisurf.plugins.microscopy.img_pixel_nb.gui.view_model import NBViewModel
    from chisurf.plugins.microscopy.img_pixel_phasor.gui.view_model import (
        PhasorImgViewModel,
    )

    for vm in (IntensityViewModel(), NBViewModel(), MicroTimeViewModel(), PhasorImgViewModel()):
        assert vm.view_spec().sections


@_needs_data
def test_phasor_frames_movie_is_a_gs_stack():
    """The phasor movie source is unstacked per-frame ``g``/``s`` (n,y,x) stacks."""
    from chisurf.plugins.microscopy.img_pixel_phasor.gui.view_model import (
        PhasorImgViewModel,
    )

    vm = PhasorImgViewModel()
    vm.detectors = {"green": {"chs": [0], "ch_p": [], "ch_s": [], "micro_time_ranges": []}}
    vm.display_window = "green"
    vm.filename = _HT3
    assert vm.g_frames() is None  # gated until compute (no UI-thread build pre-Run)
    vm.compute()  # warms the movie caches on the (here inline) compute thread
    g, s = vm.g_frames(), vm.s_frames()
    assert g is not None and s is not None
    assert g.ndim == 3 and g.shape[0] > 1 and g.shape == s.shape
    # NaN where a frame has too few photons, never tttrlib's marker (-1, -1)
    assert np.array_equal(np.isnan(g), np.isnan(s)) and np.isfinite(g).any()
    assert not np.any((g == -1.0) & (s == -1.0))
    # the phasor-plot movie source: one density per frame, same frame count.
    dens = vm.phasor_histogram_frames(bins=64)
    assert dens is not None and dens.shape == (g.shape[0], 64, 64)
    assert float(dens.max()) > 0.0


@_needs_data
def test_mean_micro_time_frames_movie_is_a_stack():
    """The mean-micro-time movie source is an unstacked per-frame (n,y,x) ns stack."""
    from chisurf.plugins.microscopy.img_pixel_micro_time.gui.view_model import (
        MicroTimeViewModel,
    )

    vm = MicroTimeViewModel()
    vm.detectors = {"green": {"chs": [0], "ch_p": [], "ch_s": [], "micro_time_ranges": []}}
    vm.display_window = "green"
    vm.filename = _HT3
    assert vm.mean_micro_time_frames() is None  # gated until compute
    vm.compute()  # warms the movie cache on the (here inline) compute thread
    frames = vm.mean_micro_time_frames()
    assert frames is not None and frames.ndim == 3 and frames.shape[0] > 1
    assert np.all(np.isfinite(frames)) and float(frames.max()) < 1e3


@_needs_data
def test_clsm_draw_opens_imaging_hdf5_via_backref():
    """CLSM Draw resolves an imaging HDF5 back to its source photon data."""
    import tttrlib

    from chisurf.core.fluorescence.imaging import (
        build_clsm,
        intensity_maps,
        maps_to_table,
        write_imaging_hdf5,
    )
    from chisurf.plugins.microscopy.clsm.gui.view_model import ClsmViewModel

    clsm = build_clsm(tttrlib.TTTR(_HT3), channels=[0])
    path = os.path.join(tempfile.gettempdir(), "chisurf_clsm_backref.h5")
    write_imaging_hdf5(maps_to_table(intensity_maps(clsm.get_intensity())), path, source=_HT3)

    vm = ClsmViewModel()
    vm.load_file(path)  # must resolve the .h5 to the source TTTR
    assert vm.filename == _HT3


@_needs_data
def test_nb_per_window_uses_setup_and_mfd_names():
    """N&B computes every setup window; intensity columns use ndxplorer MFD names."""
    from chisurf.plugins.microscopy.img_pixel_nb.gui.view_model import NBViewModel

    vm = NBViewModel()
    vm.apply_setup_settings(
        {
            "detectors": {
                "green": {"chs": [0, 3], "micro_time_ranges": [(0, 2048)]},
                "red": {"chs": [1, 2], "micro_time_ranges": [(2048, 4095)]},
            }
        }
    )
    assert vm.window_names() == ["green", "red"]
    vm.filename = _HT3
    vm.run()
    cols = set(vm._columns)
    # N&B writes only its per-window outputs; intensity/count columns are owned
    # by the Intensity tool (so N&B never clobbers them):
    assert "N (green)" in cols and "B (red)" in cols and "epsilon (green)" in cols
    assert not any("kHz" in c or c.startswith("N") and c.endswith("-all") for c in cols)


@_needs_data
def test_intensity_reproduces_columns_removed_from_mle():
    """Every intensity column the MLE stopped emitting is produced by Intensity."""
    from chisurf.plugins.microscopy.img_pixel_intensity.gui.view_model import (
        IntensityViewModel,
    )

    vm = IntensityViewModel()
    vm.apply_setup_settings(
        {
            "detectors": {
                "G|G": {"chs": [0, 1], "ch_p": [0], "ch_s": [1], "micro_time_ranges": []},
            }
        }
    )
    vm.filename = _HT3
    vm.run()
    cols = set(vm._columns)
    # the exact per-detector columns the pixel-MLE used to write:
    removed = {"G|G Count Rate (KHz)", "Number of Photons", "Ng-p-all", "Ng-s-all", "Ng-all"}
    assert removed <= cols, f"missing from Intensity: {removed - cols}"
    # plus the ndxplorer-MFD name so equations compute derived values:
    assert "S_G|G (kHz)" in cols
    # p + s = all (polarization-resolved counts are consistent):
    import numpy as np

    assert np.allclose(vm._columns["Ng-all"], vm._columns["Ng-p-all"] + vm._columns["Ng-s-all"])


def test_shift_wrap_is_circular():
    """shift_wrap rolls with wrap-around (no counts lost), like the microtime shifter."""
    import numpy as np

    from chisurf.core.fluorescence.imaging import shift_wrap

    a = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    assert np.allclose(shift_wrap(a, 2), [4.0, 5.0, 1.0, 2.0, 3.0])  # tail wraps to front
    assert abs(shift_wrap(a, 2).sum() - a.sum()) < 1e-9  # circular → total preserved
    assert abs(shift_wrap(a, -1).sum() - a.sum()) < 1e-9


@_needs_data
def test_prepare_irf_splits_vv_vh_and_normalizes_to_unity():
    """IRF prep splits VV/VH, background-corrects, normalizes each to unit area."""
    from chisurf.core.fluorescence.imaging import prepare_irf

    prepared = prepare_irf([_HT3], ch_p=[0], ch_s=[1], n_channels=4096)
    vv, vh = prepared["vv"], prepared["vh"]
    assert vv.min() >= 0.0 and vh.min() >= 0.0  # background-corrected (non-negative)
    assert abs(vv.sum() - 1.0) < 1e-6  # VV normalized to unity
    assert abs(vh.sum() - 1.0) < 1e-6  # VH normalized to unity (independently)


@_needs_data
def test_calibration_view_model_decay_and_conv_range():
    """The IRF & BG view-model builds a decay for the selected detector + conv range."""
    from chisurf.plugins.microscopy.img_calibration.gui.view_model import (
        CalibrationViewModel,
    )

    vm = CalibrationViewModel()
    vm.apply_setup_settings({"detectors": {"green": {"chs": [0]}, "red": {"chs": [1]}}})
    vm.apply_pipeline_context({"source": _HT3})
    assert vm.window_names() == ["green", "red"] and vm.display_detector == "green"
    assert vm.needs_histograms()  # not binned yet (bg thread does it in the GUI)
    vm.ensure_histograms()  # bin (blocking) for the headless test
    decay = vm.decay_data()
    assert decay is not None and len(decay["data"]) > 0
    # drag-set the conv range + per-polarization BG, then publish
    vm.set_conv_range(100, 2000)
    vm.sel_bg_vv = 3.0
    vm.sel_bg_vh = 1.5
    published = {}
    vm.publish = lambda cal: published.update(cal)
    vm.apply()
    assert published["green"]["conv_start"] == 100
    assert published["green"]["conv_stop"] == 2000
    assert published["green"]["bg_vv"] == 3.0 and published["green"]["bg_vh"] == 1.5


@_needs_data
def test_calibration_bg_subtracts_and_changes_signature():
    """The IRF & BG step feeds per-detector background into the intensity compute."""
    import numpy as np

    from chisurf.plugins.microscopy.img_pixel_intensity.gui.view_model import (
        IntensityViewModel,
    )

    det = {"detectors": {"green": {"chs": [0], "ch_p": [0], "ch_s": [], "micro_time_ranges": []}}}
    vm = IntensityViewModel()
    vm.apply_setup_settings(det)
    vm.filename = _HT3
    vm.run()
    before = float(np.nanmean(vm._columns["green Count Rate (KHz)"]))
    sig = vm._signature()

    # per-polarization backgrounds; the total (VV+VH) feeds the intensity subtraction
    vm.apply_calibration({"green": {"irf": [], "bg_vv": before, "bg_vh": 1.0}})
    assert vm._signature() != sig and vm.needs_recompute()
    vm.run()
    after = float(np.nanmean(vm._columns["green Count Rate (KHz)"]))
    assert after < before  # background subtracted (clipped at 0)


@_needs_data
def test_recompute_only_on_change_with_progress():
    """run() reports progress (ending at 1.0) and skips recompute when unchanged."""
    from chisurf.plugins.microscopy.img_pixel_nb.gui.view_model import NBViewModel

    vm = NBViewModel()
    vm.filename = _HT3
    calls = []
    vm.run(progress=lambda f, t: calls.append(f))
    assert vm._columns and calls and calls[-1] == 1.0
    # Inputs unchanged → no recompute, no progress ticks.
    assert not vm.needs_recompute()
    calls2 = []
    vm.run(progress=lambda f, t: calls2.append(f))
    assert calls2 == []


@_needs_data
def test_nb_and_phasor_tools_run():
    """The N&B and phasor tools compute finite maps from a real file."""
    from chisurf.plugins.microscopy.img_pixel_nb.gui.view_model import NBViewModel
    from chisurf.plugins.microscopy.img_pixel_phasor.gui.view_model import (
        PhasorImgViewModel,
    )

    nb = NBViewModel()
    nb.filename = _HT3
    nb.run()  # no setup -> single "ch0" fallback window
    assert nb.n_map() is not None and np.all(np.isfinite(nb.b_map()))
    # per-window columns written to the standard HDF5 (MFD-named intensity)
    assert any(c.startswith("N (") for c in nb._columns)

    ph = PhasorImgViewModel()
    ph.filename, ph.n_ph_min = _HT3, 3
    ph.run()
    assert ph.g_map() is not None and ph.s_map() is not None
    hist = ph.phasor_histogram_map()  # 2-D (g, s) density
    assert hist is not None and hist.ndim == 2


# ── merging into an existing imaging file ────────────────────────────────


def test_add_maps_preserves_columns_of_a_columnar_file():
    """Regression: merging must not discard the analysis already in the file.

    ``add_maps_to_hdf5`` rewrites the per-pixel table, so it first reads what is
    there. It used to turn *any* read failure into "there was no table" and
    rewrite with only the new maps — silently, reporting success. A file in the
    columnar layout (one 1-D dataset per column, which the companion viewer's
    fast path reads and which the storage migration produces) is exactly such a
    file, so an expensive lifetime fit vanished when N&B was run over it.
    """
    import tttrlib

    from chisurf.core.datastore import store_from_arrays
    from chisurf.core.fluorescence.imaging.pixel_maps import add_maps_to_hdf5

    ny, nx = 4, 4
    yy, xx = np.indices((ny, nx))
    store = store_from_arrays(
        {
            "X pixel": xx.ravel().astype("int32"),
            "Y pixel": yy.ravel().astype("int32"),
            "Tau": np.full(ny * nx, 2.5),
        }
    )
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "img.h5")
        tttrlib.write_hdf5_table(path, store, "/", 0)

        added = add_maps_to_hdf5(path, {"N": np.full((ny, nx), 7.0)})
        assert added == ["N"]

        from chisurf.core.fluorescence.imaging.pixel_maps import read_imaging_table

        back = read_imaging_table(path)
        assert "Tau" in column_names(back), "the lifetime map was discarded by the merge"
        assert "N" in column_names(back)
        np.testing.assert_allclose(numeric_column(back, "Tau"), 2.5)
        np.testing.assert_allclose(numeric_column(back, "N"), 7.0)


def test_add_maps_refuses_an_unreadable_file_rather_than_overwriting():
    """A file that exists but cannot be read stops the merge.

    Rewriting it would destroy whatever it holds, and "unreadable" is not
    evidence that it holds nothing.
    """
    from chisurf.core.fluorescence.imaging.pixel_maps import add_maps_to_hdf5

    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "junk.h5")
        with open(path, "wb") as fh:
            fh.write(b"not an HDF5 file at all")
        before = os.path.getsize(path)
        with pytest.raises(OSError):
            add_maps_to_hdf5(path, {"N": np.zeros((2, 2))})
        assert os.path.getsize(path) == before, "the unreadable file was overwritten"


def test_add_maps_still_creates_a_missing_file():
    """An absent file is genuinely "nothing there" and is created from the maps."""
    from chisurf.core.fluorescence.imaging.pixel_maps import (
        add_maps_to_hdf5,
        read_imaging_table,
    )

    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "new.h5")
        assert add_maps_to_hdf5(path, {"N": np.zeros((2, 2))}) == ["N"]
        assert "N" in column_names(read_imaging_table(path))


def test_imaging_gates_carry_width_and_convert_for_each_source():
    from types import SimpleNamespace

    from chisurf.core.fluorescence.imaging.pixel_maps import ranges_for_data, windows_from_payload

    setup = {
        "tttr_reading": {"micro_time_resolution": 8.0},
        "detectors": {"green": {"chs": [0], "micro_time_ranges": [[8, 20]]}},
    }
    window = windows_from_payload(setup)["green"]
    assert window["micro_time_resolution_ps"] == pytest.approx(8.0)
    fine = SimpleNamespace(header=SimpleNamespace(micro_time_resolution=8e-12))
    coarse = SimpleNamespace(header=SimpleNamespace(micro_time_resolution=16e-12))
    assert ranges_for_data(
        window["micro_time_ranges"], window["micro_time_resolution_ps"], fine
    ) == [[8, 20]]
    assert ranges_for_data(
        window["micro_time_ranges"], window["micro_time_resolution_ps"], coarse
    ) == [[4, 10]]


def test_a_long_scan_does_not_fill_the_memory():
    """93 frames of 512 x 512 px: the movies stay small, and no image is kept once tttrlib holds
    40 bytes per pixel of every frame in it. All imaging steps together took 5 GB before."""
    from pathlib import Path

    from chisurf.core.fluorescence.imaging import pixel_maps

    scan = str(Path(__file__).resolve().parents[1] / "data/clsm/Leica_SP8.ptu")
    pixel_maps.clear_imaging_cache()
    try:
        window = (scan, [0, 1], [], [], [(0, 4095)])
        maps = pixel_maps._window_maps((*window, "intensity", {}, [], 0.0, None))
        assert maps["frames"].shape == (93, 512, 512) and maps["frames"].dtype == np.uint8
        assert np.array_equal(maps["frames"].sum(axis=0), maps["n_par"])
        pixel_maps.cached_clsm(scan, [2])  # another image: only the newest is kept
        assert [key[1] for key in pixel_maps._CLSM_CACHE] == [(2,)]
        maps = pixel_maps._window_maps((*window, "mean_micro_time", {}, [], 0.0, None))
        assert maps["mt_frames"].dtype == np.float32 and maps["mt_frames"].max() > 0
        assert (scan, (0, 1), ((0, 4095),)) not in pixel_maps._CLSM_CACHE
    finally:
        pixel_maps.clear_imaging_cache()


def test_the_images_of_a_scan_are_built_one_after_the_other(monkeypatch):
    """Total, VV and VH of a window are three images; each of a long scan is 0.4 GB and more. The
    one before is let go when the next is built, also when the cache made room only afterwards."""
    import weakref

    from chisurf.core.fluorescence.imaging import pixel_maps

    alive = weakref.WeakSet()
    counts = []

    class Image:
        n_frames, n_lines, n_pixel = shape = (30, 1000, 1000)  # a second one is over the limit

        def __init__(self, channels):
            counts.append(len(alive))
            alive.add(self)
            self.channels = channels

        def get_intensity_u32(self):
            return np.full((2, 3, 3), sum(self.channels), dtype=np.uint32)

        def get_line_duration(self, _frame, _line):
            return 1.0

    monkeypatch.setattr(pixel_maps, "get_tttr", lambda _name: None)
    monkeypatch.setattr(pixel_maps, "build_clsm_windowed", lambda _t, chs, _mtr: Image(chs))
    pixel_maps.clear_imaging_cache()
    try:
        payload = ("scan", [1, 2], [1], [2], [], "intensity", {}, [], 0.0, None)
        maps = pixel_maps._window_maps(payload)
    finally:
        pixel_maps.clear_imaging_cache()
    assert counts == [0, 0, 0]
    assert (maps["frames"][0, 0, 0], maps["n_par"][0, 0], maps["n_perp"][0, 0]) == (3, 2.0, 4.0)
    assert maps["n_par"].dtype == np.float64


@pytest.mark.parametrize("kind", ["mean_micro_time", "phasor"])
def test_the_frames_of_a_long_scan_are_computed_in_blocks(kind, monkeypatch):
    """The same numbers as in one go, whatever the size of the block; the image that other tools
    share is not the one that is cropped."""
    from pathlib import Path

    from chisurf.core.fluorescence.imaging import pixel_maps

    scan = str(Path(__file__).resolve().parents[1] / "data/clsm/Leica_SP8.ptu")
    payload = (scan, [0, 1], [], [], [(0, 4095)], kind, {"n_ph_min": 2}, [], 0.0, None)
    pixel_maps.clear_imaging_cache()
    try:
        monkeypatch.setattr(pixel_maps, "_BLOCK_PIXELS", 93 * 512 * 512)
        whole = pixel_maps._window_maps(payload)
        monkeypatch.setattr(pixel_maps, "_BLOCK_PIXELS", 40 * 512 * 512)  # 40, 40 and 13 frames
        blocks = pixel_maps._window_maps(payload)
        assert not pixel_maps._CLSM_CACHE
    finally:
        pixel_maps.clear_imaging_cache()
    names = ["mt_frames"] if kind == "mean_micro_time" else ["g_frames", "s_frames"]
    for name in names:
        assert blocks[name].shape == (93, 512, 512) and blocks[name].dtype == np.float32
        assert blocks[name].nbytes < 93 * 512 * 512, "a scan's empty pixels are not kept"
        last = blocks[name][-1]
        assert np.nanmax(last) > np.nanmin(last), "the last, shorter block is filled"
        assert np.array_equal(blocks[name], whole[name], equal_nan=True)


def test_every_kind_of_map_holds_the_same_count_movie():
    """Four imaging steps of one window: one array of frames, not four with the same numbers."""
    from pathlib import Path

    from chisurf.core.fluorescence.imaging import pixel_maps

    scan = str(Path(__file__).resolve().parents[1] / "data/clsm/Leica_SP8.ptu")
    windows = {"G": {"chs": [0]}, "R": {"chs": [1]}}
    try:
        kinds = [
            pixel_maps.compute_windows(scan, windows, kind, {}) for kind in ("intensity", "nb")
        ]
    finally:
        pixel_maps.clear_imaging_cache()
    for name in windows:
        assert kinds[0][name]["frames"] is kinds[1][name]["frames"]
    assert not np.array_equal(kinds[0]["G"]["frames"], kinds[0]["R"]["frames"])
