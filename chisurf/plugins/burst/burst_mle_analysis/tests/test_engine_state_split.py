"""Split by H2MM state in the engine (what the native Burst Analysis step 8 runs).

The H2MM photon table is written here for the in-repository BH sample: within every burst of ``m000`` the first half
of the photons is state 0 and the second half state 1. ``MleSession.run_batch`` with ``split_by_state`` must then give
``Tau S0 (G|G)`` / ``Tau S1 (G|G)`` beside ``Tau (G|G)`` and a pooled lifetime per state and detector, and write
both into the run of the bursts.
"""

from __future__ import annotations

import shutil

import numpy as np
import pytest

from chisurf.core.datastore import column_names, numeric_column, row_count, store_from_arrays
from chisurf.plugins.burst.burst_mle_analysis import engine
from chisurf.plugins.core.formats.fluorescence.burst_container import write_burst_artifact
from chisurf.plugins.core.formats.pto import Measurement

from .conftest import CHANNEL_SETTINGS, PTO_RUN, pack_bursts


@pytest.fixture(scope="module")
def split_session(sample_copy, tmp_path_factory):
    folder = tmp_path_factory.mktemp("split") / "data"
    shutil.copytree(sample_copy, folder)
    containers = pack_bursts(folder)
    session = engine.MleSession()
    session.set_detectors(CHANNEL_SETTINGS["detectors"], CHANNEL_SETTINGS["file_type"])
    session.add_burst_files(containers)
    table = session.df_bursts
    stems = [
        str(v).replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0] for v in table["First File"]
    ]
    first, last = numeric_column(table, "First Photon"), numeric_column(table, "Last Photon")
    photon, state = [], []
    for stem, a, b in zip(stems, first, last):
        if stem != "m000" or not np.isfinite(a) or b <= a:
            continue
        idx = np.arange(int(a), int(b) + 1)
        half = idx.size // 2
        photon.append(idx)
        state.append(np.r_[np.zeros(half, dtype=int), np.ones(idx.size - half, dtype=int)])
    photon, state = np.concatenate(photon), np.concatenate(state)
    write_burst_artifact(
        containers[0],
        store_from_arrays({"Photon": photon, "State": state}),
        name=f"{PTO_RUN}/h2mm states",
        artifact_kind="state_trajectory",
        operation_type="photon_hmm",
        row_grain="photon",
    )
    for det in ("G|G", "R|G"):
        session.current_detector = det
        session.auto_extract()
    session.split_by_state = True
    session.run_batch(max_workers=2)
    return session, containers


def test_the_batch_has_a_column_block_per_state(split_session):
    session, _ = split_session
    assert session.n_states == 2
    keys = set().union(*(r.keys() for r in session.burst_results))
    for column in ("Tau (G|G)", "Tau S0 (G|G)", "Tau S1 (G|G)", "Tau S0 (R|G)"):
        assert column in keys, column
    m000 = [r for r in session.burst_results if "m000" in str(r["First File"])]
    fitted = [r["Tau S0 (G|G)"] for r in m000 if np.isfinite(r.get("Tau S0 (G|G)", np.nan))]
    assert fitted, "no state of m000 was fitted"


def test_each_state_has_a_pooled_lifetime(split_session):
    session, _ = split_session
    rows = session.state_lifetimes
    assert {(r["Detector"], r["State"]) for r in rows} == {
        ("G|G", 0),
        ("G|G", 1),
        ("R|G", 0),
        ("R|G", 1),
    }
    green = {r["State"]: r for r in rows if r["Detector"] == "G|G"}
    assert green[0]["Photons"] > 1000 and green[1]["Photons"] > 1000
    assert 0.1 < green[0]["Tau"] < 10.0 and 0.1 < green[1]["Tau"] < 10.0


def test_export_writes_state_columns_and_the_state_table(split_session):
    session, containers = split_session
    assert sorted(session.export_results()) == sorted(containers)
    with Measurement.open(containers[0], writable=False) as m:
        columns = column_names(m.get_store(f"{PTO_RUN}/mle G|G"))
        assert "Tau S0 (G|G)" in columns and "Tau S1 (G|G)" in columns
        assert row_count(m.get_store(f"{PTO_RUN}/mle state lifetimes")) == 4


def test_without_an_h2mm_run_the_split_says_why(split_session):
    session, containers = split_session
    other = engine.MleSession()
    other.set_detectors(CHANNEL_SETTINGS["detectors"], CHANNEL_SETTINGS["file_type"])
    other.add_burst_files(containers[1:2])
    arrays, n_states, message = other.state_arrays_by_measurement()
    assert (arrays, n_states) == ({}, 0)
    assert message == "Split by state: m001.pto has no H2MM run of these bursts."


def test_the_states_come_from_the_h2mm_run_of_the_fitted_bursts(tmp_path, sample_copy):
    """Two burst searches of one measurement, each with its H2MM run: the newest was taken for both."""
    from chisurf.plugins.burst.burst_selection.api.io import write_container
    from chisurf.plugins.core.formats.fluorescence.burst import read_bur_file
    from chisurf.plugins.core.formats.fluorescence.burst_states import container_state_array

    folder = tmp_path / "data"
    shutil.copytree(sample_copy, folder)
    raw = folder / "m000.spc"
    bursts = read_bur_file(next(folder.rglob("m000.bur")))
    for run, state in (("first", 0), ("second", 1)):
        container = write_container(raw, bursts, parameters={"run": run}, run=run)
        write_burst_artifact(
            f"{container}/{run}",
            store_from_arrays({"Photon": np.arange(10), "State": np.full(10, state)}),
            name=f"h2mm of {run}/h2mm states",
            artifact_kind="state_trajectory",
            operation_type="photon_hmm",
            row_grain="photon",
        )
    write_container(raw, bursts, parameters={"run": "third"}, run="third")
    for run, state in (("first", 0), ("second", 1)):
        states, n_states = container_state_array(f"{container}/{run}", 12)
        assert (n_states, list(states)) == (state + 1, [state] * 10 + [-1, -1])
    # the newest search has no H2MM run
    assert container_state_array(container, 12) == (None, 0)
