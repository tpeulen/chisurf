"""A global fit over different kinds of data: two decays that share a lifetime, and a correlation.

The linked lifetime must be the weighted mean of the two separate ones with the error of that mean,
the correlation must stay what it was on its own, and a project must give all of it back.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

from chisurf.core.data import DataCurve
from chisurf.core.experiments.globalfit.reader import GlobalFitSetup
from test.pipelines.curves import correlation, decay, lifetime_fit
from test.pipelines.program import Program


def _fits(program):
    """The three separate fits, run; and the global fit that takes them in, not run."""
    fits = [
        lifetime_fit(program, decay(n, seed, (1.0, 4.0), background=2.0, name=name))
        for seed, (name, n) in enumerate((("a", 2e5), ("b", 5e5)))
    ]
    fcs = program.fit(
        program.add("FCS", correlation(True)), "FCS (general: diffusion + bunching/anticorr)"
    )
    program.group(fcs).grouped_fits[0].fit_range = (0, 60)
    p = program.parameters(fcs)
    p["w_r"].value, p["w_z"].value, p["w_z"].fixed, p["D"].value = 200.0, 800.0, True, 130.0
    fits.append(fcs)
    for fit in fits:
        program.run(fit)
    dataset = program.add_read(GlobalFitSetup(name="Global-Fit").get_data(name="Global Dataset"))
    together = program.fit(dataset, "Global fit")
    for fit in fits:
        program.api.model_state_set(
            {"selected_candidate_fit": program.group(fit).name}, fit_uid=together
        )
        assert program.api.model_action("add_selected_fit", fit_uid=together)["ok"]
    return fits, together


def _numbers(program, fits):
    found = []
    for fit in fits:
        info = program.info(fit)
        found.append((info["chi2r"], info["chi2r_current"], info["n_points"], info["n_free"]))
    return found


@pytest.fixture(scope="module")
def fitted():
    program = Program()
    fits, together = _fits(program)
    a, b, fcs = fits
    separate = [
        (program.parameters(f)[n].value, program.parameters(f)[n].error_estimate)
        for f, n in ((a, "t0"), (b, "t0"), (fcs, "D"))
    ]
    follower, leader = program.parameters(b)["t0"], program.parameters(a)["t0"]
    answer = program.api.link_parameter(
        follower.unique_identifier, leader.unique_identifier, fit_uid=b
    )
    assert answer["ok"], answer
    info = program.run(together)
    return program, fits, together, separate, info


def test_a_linked_lifetime_is_the_weighted_mean_of_the_separate_ones(fitted):
    program, (a, b, fcs), _, separate, _ = fitted
    (t_a, e_a), (t_b, e_b), (d, e_d) = separate
    w_a, w_b = e_a**-2, e_b**-2
    linked = program.parameters(a)["t0"]
    error = (w_a + w_b) ** -0.5
    assert linked.value == pytest.approx((w_a * t_a + w_b * t_b) / (w_a + w_b), abs=0.2 * error)
    assert linked.error_estimate == pytest.approx(error, rel=0.1)
    assert program.parameters(b)["t0"].value == linked.value
    diffusion = program.parameters(fcs)["D"]
    assert diffusion.value == pytest.approx(d, abs=0.1 * e_d)
    assert diffusion.error_estimate == pytest.approx(e_d, rel=0.15)


def test_the_global_fit_and_its_members_report_their_own_numbers(fitted):
    program, fits, together, _, info = fitted
    members = _numbers(program, fits)
    chi2 = sum(program.group(f).chi2 for f in fits)
    assert all(done is not None and done == pytest.approx(now) for done, now, *_ in members)
    assert info["n_points"] == sum(n for *_, n, _ in members)
    assert info["chi2r"] == pytest.approx(chi2 / (info["n_points"] - info["n_free"] - 1), rel=1e-6)


def test_a_project_gives_the_global_fit_back(fitted, tmp_path):
    program, fits, together, _, _ = fitted
    every = [*fits, together]
    assert program.api.save_project(str(tmp_path / "p.cs.pto"))["ok"]
    again = Program()
    assert again.api.load_project(str(tmp_path / "p.cs.pto"))["ok"]
    assert _numbers(again, every) == [
        pytest.approx(row, rel=1e-9) for row in _numbers(program, every)
    ]
    for fit in fits:
        for name, p in program.parameters(fit).items():
            q = again.parameters(fit)[name]
            assert q.is_linked == p.is_linked
            assert q.value == pytest.approx(p.value, rel=1e-12, nan_ok=True), name
            assert q.error_estimate == pytest.approx(p.error_estimate, rel=1e-9, nan_ok=True)
    # the global fit holds the fits of the session, not copies of them
    held = again.group(together).model.fits
    members = [m for uid in fits for m in again.group(uid).grouped_fits]
    assert len(held) == 3 and all(f is m for f, m in zip(held, members))

    info = again.run(together)
    assert info["chi2r"] == pytest.approx(program.info(together)["chi2r"], rel=1e-6)

    # A fit that is removed leaves the global fit; the other two are fitted on.
    answer = again.api.remove_datasets(
        dataset_uids=[str(d.unique_identifier) for d in again.state.datasets if d.name == "a"]
    )
    assert not answer["ok"] and "is used by fit" in answer["error"]
    assert again.api.remove_fits(fit_uids=[fits[2]])["ok"]
    assert len(again.group(together).model.fits) == 2
    info = again.run(together)
    assert info["n_points"] == sum(n for *_, n, _ in _numbers(again, fits[:2]))


def test_every_curve_of_a_group_is_in_the_global_fit(tmp_path):
    """Of a group of two decays only the one shown was fitted, and nothing said so."""
    program = Program()
    pair = lifetime_fit(
        program, *(decay(1e5, s, (1.0, 4.0), background=1.0, name=f"pair {s}") for s in (0, 1))
    )
    single = lifetime_fit(program, decay(1e5, 2, (1.0, 4.0), background=1.0, name="single"))
    together = program.fit(
        program.add_read(GlobalFitSetup(name="Global-Fit").get_data(name="Global Dataset")),
        "Global fit",
    )
    model = program.group(together).model
    for fit in (pair, single):
        model.selected_candidate_fit = model.candidate_fit_names[0]
        model.add_selected_fit()
    assert model.candidate_fit_names == []
    assert len(model.fits) == 3 and len(set(r["name"] for r in model.local_fit_rows())) == 3
    leader = program.parameters(pair)["t0"].unique_identifier
    for fit, member in ((pair, 1), (single, 0)):
        follower = program.parameters(fit, member)["t0"].unique_identifier
        if not program.parameters(fit, member)["t0"].is_linked:
            assert program.api.link_parameter(follower, leader, fit_uid=fit)["ok"]
    info = program.run(together)
    assert info["n_points"] == 3 * program.info(single)["n_points"]
    assert info["chi2r"] == pytest.approx(1.0, abs=0.15)
    assert program.info(pair)["chi2r"] is not None and program.info(single)["chi2r"] is not None
    tau = program.parameters(single)["t0"]
    assert abs(tau.value - 4.0) < 3.0 * tau.error_estimate < 0.05

    assert program.api.save_project(str(tmp_path / "p.cs.pto"))["ok"]
    again = Program()
    assert again.api.load_project(str(tmp_path / "p.cs.pto"))["ok"]
    assert _numbers(again, [pair, single, together]) == [
        pytest.approx(row, rel=1e-9) for row in _numbers(program, [pair, single, together])
    ]


def test_a_change_in_a_member_outdates_the_global_result(fitted):
    program, (a, b, fcs), together, _, _ = fitted
    before = program.info(together)["chi2r"]
    old = program.group(a).grouped_fits[0].fit_range
    try:
        program.api.set_fit_range(0, 400, fit_uid=a)
        assert before is not None and program.info(together)["chi2r"] is None
        assert program.info(a)["chi2r"] is None
        assert not np.isfinite(program.parameters(a)["t0"].error_estimate)
    finally:
        program.api.set_fit_range(*old, fit_uid=a)
        program.run(together)


def _focus_curve(d, n, noise, rng, name):
    """A solution behind a focus of 250 and 1250 nm, 15 % of the molecules in a triplet of 3 us."""
    lag = np.geomspace(1e-3, 300.0, 120)  # ms
    x = lag * 4.0 * d * 1e-3 / 0.25**2
    g = 1.0 / n / (1.0 + x) / np.sqrt(1.0 + x / 25.0)
    g *= 1.0 + 0.15 / 0.85 * np.exp(-lag / 0.003)
    error = noise * (1.0 + 3.0 * np.exp(-lag / 0.01))
    y = 1.0 + g + rng.normal(0.0, error)
    return DataCurve(x=lag, y=y, ex=np.zeros(lag.size), ey=error, name=name)


def test_a_reference_dye_calibrates_the_focus_of_a_sample():
    """The waist of the dye with a known D, linked: the sample's D and an error with the focus in it."""
    program, rng = Program(), np.random.default_rng(7)
    fits, model = [], "FCS (general: diffusion + bunching/anticorr)"
    for d, n, noise in ((400.0, 2.0, 0.002), (60.0, 1.0, 0.004)):
        fit = program.fit(program.add("FCS", _focus_curve(d, n, noise, rng, f"D {d:g}")), model)
        program.model(fit).bunching.add_bunching()
        program.model(fit).find_parameters()
        fits.append(fit)
    dye, sample = (program.parameters(f) for f in fits)
    dye["D"].value, dye["D"].fixed, dye["w_r"].fixed = 400.0, True, False
    for name in ("w_r", "w_z"):
        uids = sample[name].unique_identifier, dye[name].unique_identifier
        assert program.api.link_parameter(*uids, fit_uid=fits[1])["ok"]
    together = program.fit(
        program.add_read(GlobalFitSetup(name="Global-Fit").get_data(name="Global Dataset")),
        "Global fit",
    )
    chosen = program.group(together).model
    for _ in fits:
        chosen.selected_candidate_fit = chosen.candidate_fit_names[0]
        assert program.api.model_action("add_selected_fit", fit_uid=together)["ok"]
    assert program.run(together)["chi2r"] == pytest.approx(1.0, abs=0.35)

    dye, sample = (program.parameters(f) for f in fits)
    truths = ((sample["D"], 60.0), (dye["w_r"], 250.0), (dye["w_z"], 1250.0))
    for p, truth in truths:
        assert abs(p.value - truth) < 3.5 * p.error_estimate, p.name
    # N counts the molecules that are not dark, as the text at the bunching terms says
    assert sample["N"].value / (1.0 - sample["ba1"].value) == pytest.approx(1.0, abs=0.05)
    joint = sample["D"].error_estimate
    assert 0.5 < joint < 1.4, "24 runs scatter by 0.93"
    for name in ("w_r", "w_z"):
        assert program.api.unlink_parameter(sample[name].unique_identifier, fit_uid=fits[1])["ok"]
        sample[name].fixed = True
    program.run(fits[1])
    alone = program.parameters(fits[1])["D"].error_estimate
    assert alone < 0.8 * joint, "a fixed waist leaves its own error out"
