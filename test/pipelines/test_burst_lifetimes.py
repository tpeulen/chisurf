"""Burst lifetimes from the measurement and its calibration files: polarised PIE with a buffer, a
water (IRF) and a reference-dye measurement, through the Burst Analysis window."""

from __future__ import annotations

import dataclasses
import time

import numpy as np

from chisurf.plugins.core.formats.fluorescence.burst import read_burst_analysis

from .truth import Truth, simulate

#: species of the simulation: the two FRET states, then the donor-only molecules
LIFETIMES_NS = {0: 3.0, 1: 1.0, 2: 4.0}
TRUTH = Truth(
    excitation="pie",
    polarised=True,
    seconds=20.0,
    molecules=1.0,
    brightness=660.0,
    g_green=1.15,
    g_red=0.9,
    seed=5,
)


def calibration_files(folder) -> list:
    """Buffer, water and a fast-rotating dye without scattered light, on the same instrument."""
    dark = dataclasses.replace(TRUTH, molecules=0.01, brightness=1e-3, seconds=5.0)
    dye = dataclasses.replace(
        TRUTH,
        efficiencies=(),
        weights=(),
        donor_only=0.5,
        acceptor_only=0.5,
        molecules=20.0,
        brightness=220.0,
        rho=0.2,
        rho_a=0.2,
        scatter_khz=0.0,
        seconds=5.0,
    )
    return [
        simulate(dark).write(folder / "buffer.ptu"),
        simulate(dataclasses.replace(dark, scatter_khz=40.0)).write(folder / "water_irf.ptu"),
        simulate(dye).write(folder / "Rh110_ref.ptu"),
    ]


def test_lifetimes_with_irf_buffer_and_reference_dye(hub, workspace):
    photons = simulate(TRUTH)
    sample = photons.write(workspace / "data" / "sample_dsDNA.ptu")
    window = hub(TRUTH, advanced=True)
    app = window.app
    app.select("data")
    data = app.ensure_child("data")
    data.source.auto_import = False
    data.source.add_paths([sample, *calibration_files(workspace / "data")])
    end = time.monotonic() + 90
    while (data.job.busy or not app.context.calibration) and time.monotonic() < end:
        time.sleep(0.05)
        data.poll_calibration()
        window.driver.draw(1)
    assert [p.name for p in app.context.raw_files] == ["sample_dsDNA.ptu"]
    g_factor = app.context.channel_settings["detectors"]["G|G"]["g_factor"]
    assert abs(g_factor / TRUTH.g_green - 1) < 0.05

    app.select("selection")
    window.driver.draw(2)
    window.next()
    (run,) = window.runs
    mle = window.open("mle")
    mle.fit_bursts(force=True)
    window.settle(240.0)

    table = read_burst_analysis(run, "auto")[0]
    first, last = (np.asarray(table[f"{n} Photon"], int) for n in ("First", "Last"))
    rows = [r for r in mle.model.burst_results if r["Detector"] == "G|G"]
    assert len(rows) == first.size
    tau = np.array([float(r.get("Tau (G|G)", np.nan)) for r in rows])

    green = photons.stream == 0  # donor photons after the donor laser, background apart
    for species, expected in LIFETIMES_NS.items():
        value = weight = 0.0
        for burst, (a, b) in enumerate(zip(first, last)):
            kind = photons.species[a : b + 1][green[a : b + 1]]
            if kind.size >= 20 and np.mean(kind == species) > 0.98 and np.isfinite(tau[burst]):
                value += tau[burst] * kind.size
                weight += kind.size
        assert weight > 3000
        assert abs(value / weight / expected - 1) < 0.05
