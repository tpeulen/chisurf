"""The steps after the burst search on simulated photons: the simulated values come back."""

from __future__ import annotations

import json
import time

import numpy as np
import pytest

from .conftest import search
from .test_burst_paths import command
from .truth import Truth, simulate

#: Two states only, one molecule in the box: what the kinetics steps assume.
TWO_STATES = {
    "excitation": "pie",
    "seconds": 60.0,
    "molecules": 1.0,
    "donor_only": 0.0,
    "acceptor_only": 0.0,
    "seed": 3,
}
#: Exchange rates of the dynamic sample, 1/s.
K12, K21 = 500.0, 1000.0


@pytest.fixture(scope="module")
def static():
    return simulate(Truth(**TWO_STATES))


@pytest.fixture(scope="module")
def dynamic():
    return simulate(Truth(**TWO_STATES, k12=K12, k21=K21))


def searched(photons, folder) -> str:
    folder.mkdir(exist_ok=True)
    (run,) = search([photons.write(folder / "m.ptu")], photons.truth.setup("probe"))
    return run


def columns(run) -> dict:
    from chisurf.core.datastore import column_names
    from chisurf.plugins.core.formats.fluorescence.burst import read_burst_analysis

    table = read_burst_analysis(run, "auto")[0]
    return {name: np.asarray(table[name]) for name in column_names(table)}


def ratio(table) -> np.ndarray:
    """The proximity ratio of every burst."""
    dd, da = (table[f"Number of Photons ({n})"].astype(float) for n in ("G|G", "R|G"))
    return da / (dd + da)


# -- exchange between states ---------------------------------------------------------------------- #
def test_exchange_is_told_from_a_static_mixture(static, dynamic, workspace):
    """Photon-by-photon kinetics gives the simulated rates (500 and 1000 per second) of the dynamic
    sample and next to none of the static one; the burst variance and 2CDE tell the two apart.

    The rates come out up to about 20 % high: two molecules that overlap in a burst look like a
    transition. 40 % leaves room for the noise of 60 s of photons.
    """
    found = {}
    for name, photons in (("static", static), ("dynamic", dynamic)):
        run = searched(photons, workspace / name)
        fit = json.loads(command("burst_gs", run, "--as-json", "--states", "2").stdout)["fit"]
        low, high = (photons.truth.raw_ratio(e) for e in photons.truth.efficiencies)
        assert fit["efficiencies"] == pytest.approx([low, high], abs=0.04)
        command("burst_bva", "compute", run)
        command("burst_2cde", "compute", run)
        table = columns(run)
        # the photons outside the states' own spread
        found[name] = (
            fit["rate_matrix"][1][0],
            fit["rate_matrix"][0][1],
            np.nanmedian(table["SD(Proximity Ratio)"].astype(float)),
            np.nanmedian(table["FRET-2CDE"].astype(float)),
        )
    k12, k21, spread, density = found["dynamic"]
    assert k12 == pytest.approx(K12, rel=0.4) and k21 == pytest.approx(K21, rel=0.4)
    assert max(found["static"][:2]) < 0.1 * K12
    assert spread > 1.2 * found["static"][2]
    assert density > 1.25 * found["static"][3] and found["static"][3] == pytest.approx(10, abs=1.5)


# -- the bursts handed to the other analyses -------------------------------------------------------- #
def test_the_pda_histograms_count_the_photons_of_the_burst_table(static, workspace, monkeypatch):
    """The histogram tool takes the channels and gates of the run: with fixed ones it also counted
    the directly excited acceptor photons (acceptor share 0.72 instead of 0.46)."""
    from chisurf.plugins.burst.pda_histogram.gui import app as pda

    run = searched(static, workspace / "static")
    got: list = []
    monkeypatch.setattr(
        "chisurf.core.plugin.workspace_input.register_result", lambda ds, **kw: got.append(ds)
    )
    app = pda.create_app()
    pda.receive_bursts(app, {"runs": [run]})
    app.compute(app.model.filename)
    end = time.monotonic() + 60
    while app._busy and time.monotonic() < end:
        app._deliver()
        time.sleep(0.02)
    table = columns(run)
    dd, da = (table[f"Number of Photons ({n})"].astype(float).sum() for n in ("G|G", "R|G"))
    assert len(got) == 3  # one per time window
    for curve in got:
        s1s2 = np.asarray(curve.pda["s1s2"], float)
        acceptor, donor = np.indices(s1s2.shape)
        share = (s1s2 * acceptor).sum() / (s1s2 * (acceptor + donor)).sum()
        assert share == pytest.approx(da / (dd + da), abs=0.01)


def test_burst_fcs_gives_the_simulated_diffusion_time(static, workspace):
    """The median over the bursts, for every detector of the setup: w0^2 / 4 D = 0.45 ms."""
    from chisurf.plugins.burst.burst_fcs_correlator.gui.controller import BurstFcsController

    run = searched(static, workspace / "static")
    controller = BurstFcsController()
    try:
        controller.adopt_setup("probe", static.truth.setup("probe")["detectors"])
        controller.add_files([run])
        controller._on_run()
        end = time.monotonic() + 120
        while controller._future is not None and time.monotonic() < end:
            time.sleep(0.02)
            controller.poll()
        curves = controller._curves
    finally:
        controller.close()
    pairs = {c["pair_name"] for c in curves}
    assert pairs == {"G|G_ACF", "R|G_ACF", "R|R_ACF"}
    expected = 0.3**2 / (4.0 * static.truth.diffusion)
    for pair in pairs:
        times = [c["td_mean"] for c in curves if c["pair_name"] == pair]
        assert np.nanmedian(times) == pytest.approx(expected, rel=0.25), pair


def test_a_molecule_that_comes_back_is_in_the_same_state(static, workspace):
    """Recurrence: within 10 ms the same static molecule returns, after seconds any of them."""
    from chisurf.core.fluorescence.burst.recurrence import recurrence_efficiencies

    table = columns(searched(static, workspace / "static"))
    times, e = table["Mean Macro Time (ms)"].astype(float) / 1e3, ratio(table)
    soon, late = (
        np.mean(recurrence_efficiencies(times, e, (0.0, 0.45), window) < 0.5)
        for window in ((0.0, 0.01), (1.0, 5.0))
    )
    assert late == pytest.approx(np.mean(e < 0.5), abs=0.05)
    assert soon > late + 0.2


def test_the_decay_of_a_population_has_its_lifetime(static, workspace):
    """The donor decay of the low and the high FRET bursts: 3 and 1 ns, after the flat background."""
    from chisurf.core.api import dataset_container
    from chisurf.plugins.burst.burst_selection.api.io import write_decay_container

    run = searched(static, workspace / "static")
    e = ratio(columns(run))
    truth = static.truth
    stream = {
        "channels": list(truth.donor),
        "micro_time_ranges": [truth.windows["prompt"]],
    }
    for selected, efficiency in ((e < 0.4, 0.25), (e > 0.65, 0.75)):
        write_decay_container(run, selected, 1024, stream=stream, parameters={})
        decay = list(dataset_container())[-1]
        t, counts = np.asarray(decay.x, float), np.asarray(decay.y, float)
        start, stop = truth.donor_pulse_ns + 0.6, truth.acceptor_pulse_ns - 1.5
        before = counts[t < truth.donor_pulse_ns - 0.7].mean()  # the flat background
        gate = (t > start) & (t < stop)
        clean = counts[gate] - before
        lifetime = (clean * (t[gate] - start)).sum() / clean.sum()
        assert lifetime == pytest.approx(truth.tau_d * (1 - efficiency), rel=0.15)
