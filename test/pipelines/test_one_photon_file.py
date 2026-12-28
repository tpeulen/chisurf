"""One photon file, three analyses in one session, and what a project keeps of them.

The file is a simulated FCS measurement (:mod:`test.pipelines.simulated`): the decay must give the
simulated lifetime, the correlation the diffusion coefficient and the number of molecules, the
counting histogram the count rate the correlation says.
"""

from __future__ import annotations

import math
import shutil

import numpy as np
import pytest

pytest.importorskip("IMP.bff")
pytest.importorskip("tttrlib")

import chisurf
from chisurf.core.experiments.bootstrap import ensure_experiments_registered
from test.pipelines.program import Program
from test.pipelines.simulated import Focus, photons, write

FCS_MODEL = "FCS (general: diffusion + bunching/anticorr)"
#: Bin of the counting histogram (us), short beside the diffusion time.
BIN = 10.0


def _reader(experiment: str, name: str):
    ensure_experiments_registered()
    return next(r for r in chisurf.experiment[experiment].readers if str(r.name) == name)


def _correlated(path, folder):
    """The correlator and the merger of the program, up to the file they write."""
    from chisurf.plugins.fcs.fcs_correlator.correlator_model import CorrelatorSettingsModel
    from chisurf.plugins.fcs.fcs_correlator.workflow import FcsWorkflow
    from chisurf.plugins.fcs.fcs_merger.gui.model import MergerModel

    workflow, model, merger = FcsWorkflow(), CorrelatorSettingsModel(), MergerModel()
    workflow.context.detector_settings = {"tttr_reading": {"file_type": "SPC-130"}}
    workflow.set_files([str(path)], False, True)
    model.n_splits, model.channel_a, model.channel_b = 8, "0", "1"
    workflow.apply_to_correlator(model)
    model.correlate_data()
    curves, source = workflow.merger_input(model)
    merger.set_correlations(curves, source, provenance=workflow.merger_provenance(model))
    merger.save(str(folder / "mean.cor"))
    return folder / "mean.cor"


def _all_analyses(folder):
    """Every path from the photon files in *folder*; returns the program and the fits' uids."""
    program = Program()
    tcspc = _reader("TCSPC", "TTTR-file")
    tcspc.reading_routine, tcspc.channel_numbers, tcspc.micro_time_coarsening = (
        "SPC-130",
        [0, 1],
        8,
    )
    irf = program.add_read(tcspc.read(str(folder / "pulse.spc")))
    decay = program.fit(program.add_read(tcspc.read(str(folder / "sample.spc"))), "Lifetime")
    program.api.model_curve_set("convolve.irf", irf, fit_uid=decay)

    curve = _correlated(folder / "sample.spc", folder)
    kristine = _reader("FCS", "Seidel Kristine")
    fcs = program.fit(program.add_read(kristine.read(filename=str(curve))), FCS_MODEL)
    q = program.parameters(fcs)
    q["w_r"].value, q["w_z"].value, q["w_z"].fixed, q["D"].value = Focus.w_r, Focus.w_z, True, 80.0
    member = program.group(fcs).grouped_fits[0]
    member.fit_range = tuple(int(i) for i in np.searchsorted(member.data.x, (2e-3, 50.0)))

    pch_reader = chisurf.experiment["PCH"].readers[0]
    pch_reader.reading_routine, pch_reader.channel_numbers, pch_reader.bin_time_us = (
        "SPC-130",
        [0, 1],
        BIN,
    )
    pch = program.fit(
        program.add_read(pch_reader.read(str(folder / "sample.spc"))),
        chisurf.experiment["PCH"].model_classes[0].name,
    )
    fits = {"decay": decay, "fcs": fcs, "pch": pch}
    for uid in fits.values():
        program.run(uid)
    return program, fits


def _shown(program, uid):
    """What the program shows of a fit: values, error bars, flags, chi2, notes."""
    info = program.info(uid)
    rows = {
        p.name: (p.value, p.error_estimate, bool(p.fixed), bool(p.is_linked))
        for p in program.model(uid).parameters_all
    }
    return rows, (info["chi2r"], info["chi2r_current"], info["notes"])


def _assert_same(a, b):
    assert a[0].keys() == b[0].keys()
    for name, before in a[0].items():
        for v, w in zip(before, b[0][name]):
            same = v == w or (v is not None and w is not None and math.isnan(v) and math.isnan(w))
            assert same or v == pytest.approx(w, rel=1e-12), name
    assert a[1][2] == b[1][2]
    assert a[1][:2] == pytest.approx(b[1][:2], rel=1e-9)


@pytest.fixture(scope="module")
def analysed(tmp_path_factory):
    folder = tmp_path_factory.mktemp("measurement")
    times, rng = photons(3)
    write(folder / "sample.spc", times, rng, Focus.lifetime)
    write(folder / "pulse.spc", np.sort(rng.random(400_000) * 4.0), rng, 0.0)
    program, fits = _all_analyses(folder)
    return folder, program, fits


def test_every_analysis_finds_the_simulated_values(analysed):
    _, program, fits = analysed
    decay, fcs, pch = (program.parameters(fits[k]) for k in ("decay", "fcs", "pch"))
    tau = decay["t0"]
    assert tau.error_estimate < 0.02
    assert abs(tau.value - Focus.lifetime) < 4 * tau.error_estimate
    d, n = fcs["D"], fcs["N"]
    assert abs(d.value - Focus.diffusion) < 4 * d.error_estimate
    assert d.error_estimate < 0.15 * Focus.diffusion
    assert abs(n.value - Focus.molecules) < 4 * n.error_estimate + 0.05
    # peak count rate of a molecule: from the histogram, and from rate and number of the correlation
    peak = Focus.rate / n.value * 2**1.5
    assert pch["eps1"].value / BIN * 1e6 == pytest.approx(peak, rel=0.15)


def test_the_project_keeps_every_analysis_when_its_folder_moves(analysed, tmp_path):
    folder, program, fits = analysed
    before = {k: _shown(program, uid) for k, uid in fits.items()}
    assert program.api.save_project(str(folder / "p.cs.pto")).get("ok")
    moved = tmp_path / "moved"
    shutil.copytree(folder, moved)
    held_back = folder.with_name("held_back")
    folder.rename(held_back)  # nothing may be read from where it was
    try:
        again = Program()
        assert again.api.load_project(str(moved / "p.cs.pto")).get("ok")
        for k, uid in fits.items():
            _assert_same(before[k], _shown(again, uid))
            again.run(uid)  # at the solution already: the fit stays where it is
            for name, row in _shown(again, uid)[0].items():
                value, error = before[k][0][name][:2]
                within = 0.1 * error if error and math.isfinite(error) else 1e-6
                assert row[0] == pytest.approx(value, abs=within), name
    finally:
        held_back.rename(folder)


def test_the_same_steps_give_the_same_numbers(analysed):
    folder, program, fits = analysed
    again, fits_again = _all_analyses(folder)
    for k in fits:
        _assert_same(_shown(program, fits[k]), _shown(again, fits_again[k]))
