"""Global PDA over constructs and conditions (``global_pda``, BFF family ``pda_global``).

1. BFF's ``PDAHistogram`` node computes the S1S2 matrix ChiSurf's
   ``Pda2cGaussianDistanceModel`` computes, for the same distance distribution,
   accurate-FRET factors, backgrounds and donor-only fraction.
2. Synthetic burst-wise PDA curves of two constructs in two conditions, made from
   two states: the model search says two, the fit recovers the distances and the
   populations, and the study saves to a ``*.cs.pto`` session that restores.
"""

from __future__ import annotations

import numpy as np
import pytest

bff = pytest.importorskip("IMP.bff")
tttrlib = pytest.importorskip("tttrlib")

pytestmark = pytest.mark.skipif(
    not hasattr(bff, "PDAHistogram") or not bff.PDAHistogram.get_available(),
    reason="IMP.bff has no PDAHistogram node linked with TTTRLib",
)

R0 = 52.0
N_MAX = 60
TRUE_R = {"S234C": (42.0, 62.0), "G227C": (58.0, 38.0)}
TRUE_X = {"apo": (0.7, 0.3), "ATP": (0.25, 0.75)}
SIGMA = 4.0


def _curve(s1s2, ps, name="pda", n_min=10):
    import chisurf.core.data

    pda = {
        "maximum_number_of_photons": N_MAX,
        "minimum_number_of_photons": n_min,
        "minimum_time_window_length": 1e-3,
        "observation_time": 1e-3,
        "segmentation": "time-bins",
        "s1s2": s1s2,
        "ps": ps,
        "shape": s1s2.shape,
        "ndim": 2,
        "size": int(s1s2.size),
        "row_indices": np.indices(s1s2.shape)[0].ravel().tolist(),
        "col_indices": np.indices(s1s2.shape)[1].ravel().tolist(),
    }
    y = s1s2.ravel()
    return chisurf.core.data.DataCurve(name=name, x=np.arange(y.size), y=y,
                                       ey=np.sqrt(np.maximum(y, 1.0)), pda=pda)


def _simulate(construct, condition, rng, windows=20000):
    n = rng.normal(32.0, 9.0, windows).round().astype(int)
    n = n[(n >= 5) & (n <= N_MAX)]
    state = rng.random(n.size) < TRUE_X[condition][1]
    r = rng.normal(np.where(state, TRUE_R[construct][1], TRUE_R[construct][0]), SIGMA)
    green = rng.binomial(n, 1.0 - 1.0 / (1.0 + (np.abs(r) / R0) ** 6))
    s1s2 = np.zeros((N_MAX + 1, N_MAX + 1))
    np.add.at(s1s2, (green, n - green), 1.0)
    ps = np.bincount(n, minlength=N_MAX + 1)[: N_MAX + 1].astype(float)
    return _curve(s1s2, ps / ps.sum(), name=f"{construct} {condition}")


def test_the_node_computes_chisurfs_s1s2_for_one_gaussian_state():
    from chisurf.core.experiments.pda2c.burstwise import apply_accurate_corrections
    from chisurf.core.experiments.pda2c.global_pda import accurate_detection
    from chisurf.core.fitting.fit import Fit
    from chisurf.core.models.pda2c.pdagauss import Pda2cGaussianDistanceModel

    rng = np.random.default_rng(1)
    data = _simulate("S234C", "apo", rng, windows=2000)
    fit = Fit(model_class=Pda2cGaussianDistanceModel, data=data)
    model = fit.model
    factors = dict(alpha=0.07, beta=0.8, gamma=1.3, delta=0.06)
    apply_accurate_corrections(model, **factors, background_green_khz=1.5,
                               background_red_khz=0.8, window_length=1e-3)
    model.fret_parameters.forster_radius = R0
    model.fret_parameters.xDOnly = 0.04
    model.distances._means[0].value = 50.0
    model.distances._sigmas[0].value = 6.0
    model.update()
    expected = np.asarray(model.pda.s1s2, dtype=float).ravel()

    r, p = model.distances.distribution
    node = bff.PDAHistogram("pda")
    node.build_ports()
    node.add_output_port("pda", bff.GraphPort([0.0], False, True))
    node.configure('{"projection": "s1s2"}')
    pn = bff.FitDataset()
    pn.set_values_array(np.ascontiguousarray(np.asarray(data.pda["ps"], dtype=float)))
    node.bind_dataset("photon_numbers", pn)
    node.get_input_port("distance_distribution").value = list(np.ravel(np.column_stack([p, r])))
    values = {"forster_radius": R0, "x_donly": 0.04, "background_ch1": 1.5,
              "background_ch2": 0.8, **accurate_detection(**factors)}
    for key, value in values.items():
        node.get_input_port(key).value = value
    node.update()
    np.testing.assert_allclose(np.asarray(node.get_s1s2()), expected, rtol=1e-9, atol=1e-14)


@pytest.fixture(scope="module")
def study():
    from chisurf.core.experiments.pda2c import global_pda

    rng = np.random.default_rng(11)
    items = [
        global_pda.PdaDataset(_simulate(c, k, rng), c, k, alpha=0.0, beta=1.0, gamma=1.0, delta=0.0)
        for c in TRUE_R for k in TRUE_X
    ]
    starts = {"S234C": [45.0, 60.0, 70.0], "G227C": [60.0, 40.0, 50.0]}
    return global_pda.build(items, forster_radius=R0, max_states=3, donor_only=False,
                            distance_starts=starts)


def test_the_search_finds_two_states_and_the_global_parameters(study, tmp_path):
    from chisurf.core.experiments.pda2c import global_pda
    from chisurf.core.project.project import Project
    from chisurf.core.project.session import restore_session

    assert study.constructs == list(TRUE_R) and study.conditions == list(TRUE_X)
    outcome = global_pda.search(study, simulations=20, seed=3)
    assert outcome["outcome"] == "selected"
    assert outcome["n_states"] == 2
    summary = study.summary()
    for rank, state in enumerate(summary["states"]):
        truth = sorted(range(2), key=lambda s: TRUE_R["S234C"][s])[rank]
        for construct, distance in state["R"].items():
            assert abs(distance - TRUE_R[construct][truth]) < 1.5
        for condition, x in state["x"].items():
            assert abs(x - TRUE_X[condition][truth]) < 0.04

    path = global_pda.save(study, tmp_path / "global.cs.pto")
    restored = restore_session(Project.load(path))
    (fit,) = [f for f in restored.fits if getattr(f.model, "family", "") == "pda_global"]
    problem = fit.model.problem
    assert str(problem.get_active_structure()) == "pda_global.states.2"
    for canonical in ("R.0.0", "R.1.1", "x.1.1", "sigma.0"):
        assert problem.get_parameter(canonical).value == pytest.approx(study.value(canonical))
    assert fit.model.has_dataset("pda_1_1") and fit.model.has_dataset("pn_1_1")
