"""The simulated mixture: four blobs, four lifetimes, one field, two channels.

The test set the whole detect-then-fit split is aimed at. It is a *simulation*,
so the answer is known — which is the only way to tell a segmentation that found
four objects from one that found four things, and a fit that recovered a
lifetime from one that returned a number.

Two PTUs: the scan, and the IRF measurement that belongs to it (a simulated
scatterer through the same optics, the same two channels and the same
micro-time axis, so the fit is not handed a noiseless IRF against noisy data).

They are **generated, not committed**. The simulator is seeded, so the files are
reproducible — which is what a test set has to be — and generating them keeps
two megabytes of binary out of the history and, more usefully, keeps the fixture
and the code that makes it from drifting apart: it is the *same* generator the
tools' guided tour calls, so a demo that stops working fails here first.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("tttrlib")

from chisurf.plugins.microscopy.spot_finder.demo import DEMO_BLOBS, truth_table

#: What was simulated: (ix, iy, tau). The image is indexed (row=iy, col=ix).
BLOBS = DEMO_BLOBS
_TRUTH = truth_table()
N_PIXEL = _TRUTH["n_pixel"]
N_MICRO = _TRUTH["n_micro"]
DT = _TRUTH["dt"]


@pytest.fixture(scope="session")
def demo_files(tmp_path_factory):
    """Generate the test set once per session, into a scratch directory."""
    from chisurf.core.fluorescence.imaging.simulate import have_simulator
    from chisurf.plugins.microscopy.spot_finder.demo import IRF_FILENAME, make_demo

    if not have_simulator():
        pytest.skip("tttrlib was built without the photon simulator")
    sample = make_demo(tmp_path_factory.mktemp("mixture"))
    return sample, sample.with_name(IRF_FILENAME)


@pytest.fixture(scope="module")
def scan(demo_files):
    """Return the sample scan, reconstructed the way the scanner wrote it."""
    import tttrlib

    from chisurf.core.fluorescence.imaging.simulate import clsm_from_scan

    sample, _irf = demo_files
    tttr = tttrlib.TTTR(str(sample))
    return tttr, clsm_from_scan(tttr, N_PIXEL)


@pytest.fixture(scope="module")
def intensity(scan):
    _tttr, clsm = scan
    return np.asarray(clsm.intensity).sum(axis=0).astype(float)


def test_the_scan_reopens_with_both_detection_channels(scan):
    """A VV/VH estimator needs two channels, and a written file must keep them."""
    tttr, clsm = scan
    channels = sorted(set(np.asarray(tttr.routing_channels).tolist()))

    assert 0 in channels and 1 in channels, channels
    image = np.asarray(clsm.intensity)
    assert image.shape[-2:] == (N_PIXEL, N_PIXEL)
    assert image.sum() > 0, (
        "the image is empty: the markers did not survive, or it was "
        "reconstructed without the scanner's own marker settings"
    )


def test_the_two_channels_carry_different_decays(scan):
    """Anisotropy is what makes VV and VH two measurements rather than one twice."""
    tttr, _clsm = scan
    channels = np.asarray(tttr.routing_channels)
    micro = np.asarray(tttr.micro_times)

    vv = micro[channels == 0]
    vh = micro[channels == 1]

    assert vv.size > 1000 and vh.size > 1000
    # Different populations, not the same curve twice: the parallel channel
    # collects more, and their mean arrival times differ.
    assert vv.size != vh.size
    assert abs(float(vv.mean()) - float(vh.mean())) > 0.1


def test_the_standard_workflow_finds_every_blob(intensity):
    """Segmentation, judged against the truth rather than against a count."""
    from chisurf.core.roi import regionprops
    from chisurf.plugins.microscopy.spot_finder.core.spots import detect_labels
    from chisurf.plugins.microscopy.spot_finder.core.workflow import (
        STANDARD,
        request_from_workflow,
    )

    settings = request_from_workflow(STANDARD).settings
    settings.clear_border = False
    labels, _extra = detect_labels(intensity, settings)

    assert labels.max() == len(BLOBS), (
        f"found {labels.max()} regions for {len(BLOBS)} simulated blobs"
    )

    found = np.asarray([p.centroid for p in regionprops(labels, intensity)])
    for ix, iy, _tau in BLOBS:
        distance = np.hypot(found[:, 0] - iy, found[:, 1] - ix).min()
        assert distance < 2.0, f"nothing within 2 px of the blob at ({iy}, {ix})"


def test_the_region_fit_recovers_each_blob_s_lifetime(scan, intensity, demo_files):
    """The claim the whole pipeline exists to support, end to end.

    Detect the regions, hand them to the fit, and check the lifetimes against
    what was simulated — per blob, not on average. An average would pass for a
    fit that recovered one lifetime and assigned it to everything.
    """
    import tttrlib

    from chisurf.core.datastore import column_names, column_values
    from chisurf.plugins.microscopy.region_mle.core import (
        RegionMleSettings,
        build_irf_vv_vh,
        fit_regions,
    )
    from chisurf.plugins.microscopy.spot_finder.core.spots import detect_labels
    from chisurf.plugins.microscopy.spot_finder.core.workflow import (
        STANDARD,
        request_from_workflow,
    )

    tttr, clsm = scan
    detect = request_from_workflow(STANDARD).settings
    detect.clear_border = False
    labels, _extra = detect_labels(intensity, detect)

    irf_tttr = tttrlib.TTTR(str(demo_files[1]))
    irf_full, background = build_irf_vv_vh(
        irf_tttr,
        detector_chs=[0, 1],
        micro_time_range=(0, N_MICRO),
        micro_time_binning=1,
    )

    settings = RegionMleSettings(
        detector_chs=[0, 1],
        micro_time_range=(0, N_MICRO),
        micro_time_binning=1,
        irf=irf_full,
        background=background,
        regions=labels,
        min_photons=100,
        tau=2.0,
        fix_r0=True,
        fix_rho=True,
        p2s_twoIstar=True,
    )
    result = fit_regions(tttr, settings, clsm=clsm, dt=DT, period=N_MICRO * DT)

    assert result.n_molecules == len(BLOBS)

    table = result.dataframe
    names = column_names(table)
    taus = np.asarray(column_values(table, names.index("tau")), dtype=float)
    rows = np.stack(
        [
            np.asarray(column_values(table, names.index("centroid_row")), dtype=float),
            np.asarray(column_values(table, names.index("centroid_col")), dtype=float),
        ],
        axis=1,
    )

    fitted = {
        name: np.asarray(column_values(table, names.index(name)), dtype=float)
        for name in ("r_experimental", "2I*", "n_photons_total")
    }
    # Pair each fitted region with the blob it sits on, so the comparison is
    # per object rather than against a sorted list that could line up by luck.
    #
    # The tolerances are the errors at 60 000 photons, measured over thirty seeds: 0.5 % of a
    # lifetime (0.8 % for 3.6 ns) and 0.003 to 0.005 of an anisotropy. The IRF is cut
    # at 8 % of its maximum, which makes the lifetime of the two short ones 1 % longer.
    r0, rho = _TRUTH["r0"], _TRUTH["rho"]
    for ix, iy, tau in BLOBS:
        index = int(np.argmin(np.hypot(rows[:, 0] - iy, rows[:, 1] - ix)))
        assert taus[index] == pytest.approx(tau, rel=0.03), (
            f"blob at ({iy}, {ix}) was simulated with tau={tau} ns and fitted "
            f"as {taus[index]:.3f} ns"
        )
        assert fitted["r_experimental"][index] == pytest.approx(r0 / (1 + tau / rho), abs=0.015)
        assert 0.4 < fitted["2I*"][index] < 1.7
        assert fitted["n_photons_total"][index] == pytest.approx(60000, rel=0.02)


@pytest.mark.parametrize("rho", [0.0, 1.0, 20.0])
def test_a_simulated_blob_has_the_light_of_many_dyes(rho):
    """Every blob has the VV/VH ratio of its anisotropy, wherever it is and whatever its number.

    One molecule with one random direction gave ratios from 0.08 to 27.
    """
    from chisurf.core.fluorescence.imaging.simulate import (
        Blob,
        have_simulator,
        simulate_molecule_mixture,
    )

    if not have_simulator():
        pytest.skip("tttrlib was built without the photon simulator")
    tau, r0, places = 2.0, 0.38, ((4, 4), (12, 4), (4, 12), (12, 12))
    scan = simulate_molecule_mixture(
        [Blob(x, y, tau, r0=r0, rho=rho, brightness=9000.0) for x, y in places],
        n_pixel=16,
        dwell=2.0,
        psf_w0=0.5,
        seed=3,
    )
    vv, vh = (_channel_image(scan.tttr, 16, channel) for channel in (0, 1))
    r_true = r0 if rho == 0 else r0 / (1 + tau / rho)
    for x, y in places:
        box = (slice(y - 3, y + 4), slice(x - 3, x + 4))
        a, b = vv[box].sum(), vh[box].sum()
        assert a + b > 20000
        assert (a - b) / (a + 2 * b) == pytest.approx(r_true, abs=0.02)
    # and the sum that does not depend on the rotation decays with the lifetime
    photons = np.asarray(scan.tttr.event_types) == 0
    channel = np.asarray(scan.tttr.routing_channels)[photons]
    micro = np.asarray(scan.tttr.micro_times)[photons] * scan.dt
    counts = [np.histogram(micro[channel == c], 128, (0, 8.192))[0] for c in (0, 1)]
    total = (counts[0] + 2 * counts[1]).astype(float)
    t = (np.arange(128) + 0.5) * scan.dt
    late = slice(25, 120)  # behind the IRF
    slope = np.polyfit(t[late], np.log(total[late]), 1, w=np.sqrt(total[late]))[0]
    assert -1.0 / slope == pytest.approx(tau, rel=0.02)


def _channel_image(tttr, n_pixel, channel):
    """The photons of one detector in every pixel of a simulated scan."""
    from chisurf.core.fluorescence.imaging.simulate import clsm_from_scan

    return np.asarray(clsm_from_scan(tttr, n_pixel, [channel]).intensity).sum(axis=0).astype(int)


def test_the_lifetimes_are_told_apart(scan, intensity, demo_files):
    """Recovering four lifetimes means ordering them, not landing near a mean."""
    import tttrlib

    from chisurf.core.datastore import column_names, column_values
    from chisurf.plugins.microscopy.region_mle.core import (
        RegionMleSettings,
        build_irf_vv_vh,
        fit_regions,
    )
    from chisurf.plugins.microscopy.spot_finder.core.spots import detect_labels
    from chisurf.plugins.microscopy.spot_finder.core.workflow import (
        STANDARD,
        request_from_workflow,
    )

    tttr, clsm = scan
    detect = request_from_workflow(STANDARD).settings
    detect.clear_border = False
    labels, _extra = detect_labels(intensity, detect)
    irf_full, background = build_irf_vv_vh(
        tttrlib.TTTR(str(demo_files[1])),
        detector_chs=[0, 1],
        micro_time_range=(0, N_MICRO),
        micro_time_binning=1,
    )
    result = fit_regions(
        tttr,
        RegionMleSettings(
            detector_chs=[0, 1],
            micro_time_range=(0, N_MICRO),
            micro_time_binning=1,
            irf=irf_full,
            background=background,
            regions=labels,
            min_photons=100,
            tau=2.0,
            fix_r0=True,
            fix_rho=True,
            p2s_twoIstar=True,
        ),
        clsm=clsm,
        dt=DT,
        period=N_MICRO * DT,
    )

    names = column_names(result.dataframe)
    taus = np.sort(np.asarray(column_values(result.dataframe, names.index("tau")), dtype=float))
    truth = np.sort(np.asarray([b[2] for b in BLOBS]))

    # The shortest fitted lifetime belongs to the shortest simulated one, and so
    # on up: a fit that collapsed everything onto one value would fail here
    # while still passing a per-blob tolerance test on the middle two.
    assert np.all(np.diff(taus) > 0.1), f"lifetimes not resolved: {taus}"
    np.testing.assert_allclose(taus, truth, rtol=0.12)
