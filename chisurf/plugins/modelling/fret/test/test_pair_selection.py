"""Unit tests for Phase 4: OLGA pair selection."""

import os
import pathlib
import tempfile

import numpy as np
import pytest

from ..core.pair_selection import write_pair_selection_report


def test_write_report_row0_is_initial_rmsd():
    """Verify the first row of the report contains the correct placeholder and initial RMSD."""
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
        path = f.name
    try:
        write_pair_selection_report(["A", "B"], np.array([5.0, 4.0]), 10.0, path)
        with open(path) as f:
            lines = f.read().splitlines()
        assert lines[0] == "#\tPair_added\t<<RMSD>>/A"
        assert lines[1] == "0\t--\t10.0000"
        assert lines[2] == "1\tA\t5.0000"
        assert lines[3] == "2\tB\t4.0000"
    finally:
        os.unlink(path)


def test_a_trajectory_is_evaluated_frame_by_frame(tmp_path):
    """One efficiency per frame; the same coordinates give the same number."""
    from chisurf.core.structure import trajectory_data as md

    from ..core.evaluate import evaluate_trajectory
    from ..evaluators import FretEfficiencyEvaluator

    pdb = (
        pathlib.Path(__file__).resolve().parents[5]
        / "test/data/atomic_coordinates/pdb_files/148l.pdb"
    )
    frame = md.load(str(pdb))
    dcd = tmp_path / "148l.dcd"
    md.join([frame, frame, frame]).save_dcd(str(dcd))
    dye = {
        "chain_identifier": "E",
        "atom_name": "CB",
        "linker_length": 20.0,
        "linker_width": 1.0,
        "radius1": 3.0,
        "simulation_grid_resolution": 2.0,
        "simulation_type": "AV1",
    }
    positions = {
        "D": {**dye, "residue_seq_number": 44},
        "A": {**dye, "residue_seq_number": 119},
    }
    storage = evaluate_trajectory(
        str(pdb), str(dcd), positions, [FretEfficiencyEvaluator("D_A", "D", "A", 52.0)]
    )
    effs = np.asarray(storage.results["D_A"], dtype=float)
    assert effs.shape == (3,) and len(storage.filenames) == 3
    assert np.all((effs > 0.0) & (effs < 1.0))
    np.testing.assert_allclose(effs, effs[0], rtol=1e-3)


def test_the_chi_squared_tail_weight_is_right_for_odd_degrees_of_freedom():
    """``Q(nu/2, chi2/2)`` must match the incomplete gamma for *every* ``ndof``.

    The half-integer branch of the hand-ported expansion ran one term short.
    Boost, which Olga copies, loops ``for (n = 2; n < a; ++n)`` with ``a`` a
    half-integer; the port wrote ``range(2, int(a))``, and ``int(2.5)`` is 2, so
    the loop did nothing where Boost does one iteration. That made the weight
    too small for *every odd* ``ndof`` -- and ``ndof`` is the number of pairs
    chosen so far, so it is odd on every other greedy step.

    Checked against :func:`scipy.special.gammaincc`, which is the same function,
    rather than against a stored expectation: a stored number would have been
    generated from the broken code.
    """
    from scipy.special import gammaincc

    from chisurf.plugins.modelling.fret.core.olga_greedy import _chisq_rt_cdf

    chisq = np.concatenate([[0.0], np.linspace(1e-9, 300.0, 500)])
    for ndof in list(range(1, 40)) + [101, 201, 401]:
        got = np.asarray(_chisq_rt_cdf(chisq, ndof), dtype=float)
        expected = gammaincc(0.5 * ndof, 0.5 * chisq)
        np.testing.assert_allclose(got, expected, rtol=1e-10, atol=1e-12, err_msg=f"ndof={ndof}")

    # The specific value the defect was found on: the broken expansion returned
    # 0.3903934 here, which is not a rounding error but very nearly half.
    assert float(_chisq_rt_cdf(np.array([3.008]), 5)[0]) == pytest.approx(0.6987524, abs=1e-7)


def test_a_zero_chi_squared_weighs_one():
    """The diagonal is always zero, and ``Q(a, 0) = 1``.

    The half-integer series divides by ``sqrt(pi * x)``, so the diagonal would
    be a division by zero on every single call if it were not handled.
    """
    from chisurf.plugins.modelling.fret.core.olga_greedy import _chisq_rt_cdf

    for ndof in range(1, 12):
        assert float(_chisq_rt_cdf(np.zeros(1), ndof)[0]) == 1.0


def test_the_weight_does_not_modify_the_chi_squared_it_is_given():
    """Scaling ``chisq`` by a half in place would corrupt the accumulator.

    The greedy loop accumulates chi-squared across steps and passes that same
    array in on every one, so an in-place scale silently halves the state -- the
    selection still looks plausible and the decay curve stops decaying.
    """
    from chisurf.plugins.modelling.fret.core.olga_greedy import _chisq_rt_cdf

    chi2 = np.linspace(0.0, 40.0, 64).reshape(8, 8)
    before = chi2.copy()
    _chisq_rt_cdf(chi2, 5)
    np.testing.assert_array_equal(chi2, before)


def test_the_selector_is_bffs_and_is_tested_there():
    """The chunked candidate scoring this used to pin is not here any more.

    `select_informative_pairs` is `IMP.bff`'s and is C++; the chunking was an
    internal of the Python implementation it replaced, so a test that reached
    into `_best_pair_all_candidates` was testing a library through an
    application. It is covered upstream by `test/restraints/test_pair_selection.py`
    and `test/restraints/test_greedy_olga_ab.py`, the second of which is an
    A/B against the original.

    What is worth asserting on this side is that the plugin reaches it and
    gets an answer of the right shape.
    """
    from chisurf.plugins.modelling.fret.core.olga_greedy import (
        select_informative_pairs,
    )

    rng = np.random.default_rng(11)
    n, m = 17, 40
    effs = rng.uniform(0.05, 0.95, (n, m))
    # (n, n): the selector scores how well a pair separates every pair of
    # structures, so it wants the RMSD matrix, not a vector to a reference.
    rmsds = rng.uniform(0.5, 20.0, (n, n))
    rmsds = (rmsds + rmsds.T) / 2
    np.fill_diagonal(rmsds, 0.0)

    order, precision = select_informative_pairs(effs, rmsds, 0.06, 5)
    assert len(order) == 5
    assert len(precision) == len(order)
    # No pair twice, which is what `unique_only` defaults to.
    assert len(set(int(i) for i in order)) == len(order)
    # Every index names a column of `effs`.
    assert all(0 <= int(i) < m for i in order)
