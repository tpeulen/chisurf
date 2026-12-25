"""The live burst search is chosen: max-tree by default, the sliding window an option."""

import json
from pathlib import Path

import numpy as np
import pytest
import tttrlib

from chisurf.core.fluorescence.burst import tttrlib_search
from chisurf.plugins.core.acq.live import settings_file
from chisurf.plugins.core.acq.live.lifetime import lifetime_analyzer
from chisurf.plugins.core.acq.live.setups import (
    BURST_ALGORITHMS,
    BurstParameters,
    Experiment,
    burst_algorithms,
    default_setup,
)

live = pytest.mark.skipif(len(burst_algorithms()) < 2, reason="tttrlib without live block searches")
DT, RES = 40e-9, 80e-12


def photons(seconds=10.0, seed=1):
    rng = np.random.default_rng(seed)
    t = [rng.uniform(0, seconds, rng.poisson(7e3 * seconds))]
    centres = rng.uniform(0.1, seconds - 0.1, int(4 * seconds))
    t += [rng.normal(c, 4e-4, rng.integers(60, 150)) for c in centres]
    macro = np.sort(np.concatenate(t) / DT).astype(np.uint64)
    return (
        macro,
        rng.integers(0, 500, len(macro)).astype(np.uint16),
        rng.choice([0, 1, 2, 3], len(macro)).astype(np.int32),
        centres,
    )


@live
@pytest.mark.parametrize("algorithm", list(BURST_ALGORITHMS))
def test_every_choice_finds_the_transits(algorithm):
    macro, micro, ch, centres = photons()
    exp = Experiment(default_setup("pie", 500), "pie", BurstParameters(30, 10, 5e-4, algorithm))
    a = exp.analyzer(DT, RES, 500)
    for i in np.array_split(np.arange(len(macro)), 50):
        a.push_np(macro[i], micro[i], ch[i])
    a.flush()
    at = a.table()["Mean Macro Time (ms)"] * 1e-3
    # CUSUM itself finds 84-88 % of these transits, in blocks as over the whole stream
    least = 0.75 if algorithm == "cusum_sprt" else 0.9
    assert np.mean([np.abs(at - c).min() < 2e-3 for c in centres]) > least


@live
def test_the_lifetime_analyzer_takes_the_same_bursts():
    macro, micro, ch, _ = photons()
    setup, burst = default_setup("pie", 500), BurstParameters(algorithm="maxtree")
    a = Experiment(setup, "pie", burst).analyzer(DT, RES, 500)
    det = list(setup["detectors"])
    b = lifetime_analyzer(
        setup, "pie", burst, macro_clock_s=DT, micro_res_s=RES, donor=det[0], acceptor=det[1]
    )
    for x in (a, b):
        x.push_np(macro, micro, ch)
        x.flush()
    assert a.burst_count() == b.burst_count() > 20


def make_model():
    from chisurf.plugins.core.acq.gui.record_app import RecordModel

    return RecordModel()


def test_the_model_offers_what_tttrlib_runs_and_defaults_to_the_first():
    m = make_model()
    assert [a for a, _ in m.burst_algorithm_options()] == list(burst_algorithms())
    assert m.burst_parameters().algorithm == burst_algorithms()[0]
    m.burst_algorithm = "unknown"
    assert m.burst_parameters().algorithm == "sliding_window"


@live
def test_fields_follow_the_choice_and_a_run_takes_the_change():
    m = make_model()
    assert m.burst_parameters().algorithm == "maxtree"
    assert m.burst_significance_shown and not m.burst_window_shown
    m.burst_algorithm = "sliding_window"
    assert m.burst_window_shown and not m.burst_significance_shown

    from chisurf.plugins.core.acq.live.session import RecordSession
    from chisurf.plugins.core.acq.live.sources import SimulatedPieSource

    source = SimulatedPieSource()
    s = RecordSession(source, m.make_experiment(source.info.n_micro), duration_s=1.0)
    s.set_burst_search(40, 10, 1e-3, algorithm="maxtree", min_significance=5.0)
    assert s._pending_burst.burst == BurstParameters(40, 10, 1e-3, "maxtree", 5.0)
    s._restart_analysis(s._pending_burst)
    assert s.analyzer.has_block_search()


def test_settings_files_keep_the_choice_and_old_ones_do_not_change_it():
    m = make_model()
    m.burst_algorithm, m.burst_significance = "sliding_window", 7.5
    m._form_from({"experiment": {"burst": {"min_photons": 25, "window_photons": 2}}})
    assert (m.burst_algorithm, m.min_photons) == ("sliding_window", 25)
    m._form_from({"experiment": {"burst": {"algorithm": "cusum_sprt", "min_significance": 5}}})
    assert (m.burst_algorithm, m.burst_significance) == ("cusum_sprt", 5.0)


def test_provenance_names_the_search():
    assert BurstParameters(30, 10, 1e-3).record() == {
        "algorithm": "sliding_window",
        "min_photons": 30,
        "window_photons": 10,
        "window_time_s": 1e-3,
    }
    r = BurstParameters(30, algorithm="maxtree").record()
    assert r["algorithm"] == "maxtree"
    assert r["min_significance"] == 6.0 and r["block_s"] == 0.5 and "window_photons" not in r
    # the parameters left at tttrlib's default too: a later version may have another default
    assert set(tttrlib_search.defaults("maxtree")) <= set(r)


def test_labels_match_the_registry():
    assert set(BURST_ALGORITHMS) <= set(tttrlib.TTTR.burst_search_algorithms())
    spec = json.loads(
        (Path(settings_file.__file__).parents[1] / "gui/record.view.json").read_text("utf-8")
    )
    assert "burst_algorithm" in json.dumps(spec)
