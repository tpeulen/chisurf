"""The forward model of test/benchmarks/benchmark_quenching_posterior.py runs and has the right limits.

The benchmark is run by hand only, so it went on using names and arguments that
IMP.bff no longer has.
"""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("IMP.bff")
pytest.importorskip("IMP.atom")  # the benchmark reads its structure with it


@pytest.fixture(scope="module")
def benchmark():
    path = Path(__file__).parents[1] / "benchmarks" / "benchmark_quenching_posterior.py"
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_forward_model_has_the_known_limits(benchmark):
    import IMP.bff

    atoms = benchmark.load_atoms(IMP.bff.get_example_path(benchmark.STRUCTURE))
    sites = {s["residue"]: benchmark.Site(atoms, s, 2.5) for s in benchmark.SITES}
    free = np.exp(-sites[53].time / benchmark.TAU0)

    # without quenching the donor decays with its own lifetime, wherever it moves
    unquenched = sites[124].decay([1e-9, 1.5, 8.0, 0.985])
    np.testing.assert_allclose(unquenched, free, atol=1e-4)

    # TRP126 is in contact with a dye at 124; at 53 there is one CYS and nothing else
    near, bare = (sites[r].decay(benchmark.TRUTH) for r in (124, 53))
    assert np.all(near[1:] < bare[1:]) and np.all(bare[1:] < free[1:])

    # the counts of the truth are the best description of themselves
    data = sites[124].counts(benchmark.TRUTH)
    here = benchmark.log_posterior(benchmark.TRUTH, [sites[124]], [data])
    there = benchmark.log_posterior(benchmark.TRUTH * [3.0, 1, 1, 1], [sites[124]], [data])
    assert np.isfinite(here) and here > there
