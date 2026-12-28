"""Leaving a burst pipeline in the middle and coming back, and the way through ndX and back."""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pytest

from .conftest import search, split
from .runs import bursts, results


# -- close, reopen, stop, repeat ----------------------------------------------------------------- #
def test_a_window_reopened_in_the_middle_goes_on_with_the_same_bursts(hub, pie, workspace):
    window = hub(pie.truth, advanced=True)
    (run,) = window.search(split(pie, workspace / "data", 1))
    status = window.open("mle").model.status_text  # fitted ahead, stored by Next
    assert "Written into 1 container" in status and "(Next)" not in status
    window.open("variance")
    window.open("mle").fit_bursts(force=True)
    window.settle()
    lifetimes = len(window["mle"].model.burst_results)
    assert lifetimes and {"bva", "sva", "mle G|G"} <= results(run)
    state = json.loads(json.dumps(window.app.export_settings()))
    before = results(run)
    window.app.close()

    again = hub(pie.truth, advanced=True)
    again.app.restore_settings(state)
    again.settle()
    assert again.runs == [run] and results(run) == before
    assert not again.app.search_outdated()
    # the steps after the search read the same bursts
    again.open("variance")
    analysis = next(iter(again["variance"].model.result["bva"].values()))
    assert analysis.sd.size == bursts(run)
    h2mm = again.open("h2mm")
    h2mm.model.max_states, h2mm.model.restarts = 2, 1
    h2mm.run()
    again.settle()
    # (H2MM leaves out the few bursts without a photon pair in the FRET channels)
    assert 0.98 * bursts(run) < h2mm.model.result.n_bursts <= bursts(run)
    # and a new search replaces them
    (second,) = again.search(min_photons=100)
    assert second != run and 0 < bursts(second) < bursts(run)


def test_a_stopped_fit_leaves_no_result(hub, pie, workspace):
    window = hub(pie.truth, advanced=True)
    (run,) = window.search(split(pie, workspace / "data", 1))
    h2mm = window.open("h2mm")
    h2mm.model.max_states, h2mm.model.restarts = 6, 8
    before = results(run)
    h2mm.run()
    window.driver.draw(2)
    h2mm.stop()
    window.settle()
    assert h2mm.model.result is None, h2mm.model.status_text
    assert not h2mm.job.busy and results(run) == before
    h2mm.model.max_states, h2mm.model.restarts = 2, 1
    h2mm.run()  # the stop belongs to that fit alone
    window.settle()
    assert h2mm.model.result is not None, h2mm.model.status_text


def test_the_same_search_twice_gives_the_same_bursts(hub, pie, workspace):
    """In the window, again in the window, and through Python."""
    window = hub(pie.truth, advanced=False)
    (file,) = split(pie, workspace / "data", 1)
    (first,) = window.search([file])
    count = bursts(first)
    (other,) = search([pie.write(workspace / "other.ptu")], pie.truth.setup("probe"))
    assert np.array_equal(_pairs(other), _pairs(first))
    (second,) = window.search()
    assert bursts(second) == count
    assert {"bva", "sva", "2cde fret", "background"} <= results(second)


# -- through ndX and back --------------------------------------------------------------------------- #
@pytest.fixture
def ndx():
    from chisurf.plugins.ndxplorer.gui.app import make_app

    app = make_app(session_autosave=False)
    yield app
    app.close()


def test_a_population_gated_in_ndx_goes_to_the_next_analysis(run, ndx, monkeypatch):
    """ndX opens the run with the counts of the burst table; its gate leaves the container as Burst
    IDs, and the PDA tool and burst FCS receive exactly those bursts of that run."""
    from chisurf.core.plugin import handoff
    from chisurf.plugins.burst.pda_histogram.gui import app as pda
    from chisurf.plugins.emtk_test_input import Driver
    from chisurf.plugins.ndxplorer.gui.app import receive_path
    from chisurf.plugins.ndxplorer.selection_provenance import persist_burst_selection

    receive_path(ndx, {"path": run})
    driver, end = Driver(ndx, (1000, 700)), time.monotonic() + 60
    while not ndx.model.has_data and time.monotonic() < end:
        driver.draw(1)
        time.sleep(0.05)
    assert ndx.model.has_data, ndx.model.error
    source = ndx.model.source
    assert source.size == bursts(run)
    names = list(ndx.model.parameter_names)
    column = "Number of Photons (R|G)"
    values = np.asarray(source.store[column], float)

    middle = float(np.median(values))
    ndx.model.gates.add_interval(names.index(column), column, middle, float(values.max()))
    kept = values >= middle
    assert np.array_equal(ndx.model._keep_mask(), kept)

    sent = []
    monkeypatch.setattr(handoff, "available", lambda *_: True)
    monkeypatch.setattr(
        handoff, "hand_off", lambda plugin, kind, payload, **_: sent.append((plugin, kind, payload))
    )
    artifact = persist_burst_selection(ndx)
    slices = {str(Path(run).parent): _pairs(run)[kept].tolist()}
    selections = ndx.model.gates.selections()
    ndx.send_selection_opener("pda", selections, slices, artifact)
    ndx.send_selection_opener("fcs_burstwise", selections, slices, artifact)
    (_, _, to_pda), (_, _, to_fcs) = sent

    tool = pda.create_app()
    pda.receive_burst_ids(tool, to_pda)
    (received,) = tool.burst_slices.values()
    assert sorted(map(tuple, received)) == sorted(map(tuple, _pairs(run)[kept].tolist()))
    assert tool.model.channels == [[0], [1]]  # and the run's own detectors with them
    assert to_fcs["files"] == [run]
    (ranges,) = to_fcs["ranges"].values()
    assert sorted(map(tuple, ranges)) == sorted(map(tuple, _pairs(run)[kept].tolist()))


def _pairs(run) -> np.ndarray:
    from chisurf.plugins.core.formats.fluorescence.burst import read_burst_analysis

    table = read_burst_analysis(run, "auto")[0]
    return np.stack([np.asarray(table[f"{n} Photon"], int) for n in ("First", "Last")], axis=1)
