"""A repeated analysis: every reader takes the result written last.

Runs of one analysis with other settings are kept beside each other under one name. The burst
table joined the oldest of them while the burst cleanup read the newest.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from chisurf.core.fluorescence.burst.table import read_burst_table
from chisurf.core.fluorescence.burst.variance import stored_run
from chisurf.plugins.burst.burst_selection.api.models import AnalysisRequest, AnalysisSettings
from chisurf.plugins.burst.burst_selection.api.selection import analyze_request
from chisurf.plugins.core.formats.analysis_path import read_tables, split_container_path
from chisurf.plugins.core.formats.fluorescence.burst_container import write_burst_artifact
from chisurf.plugins.core.formats.pto import Measurement

SPC = Path(__file__).resolve().parent / "data" / "bh_spc132_sm_dna" / "m000.spc"
pytestmark = pytest.mark.skipif(not SPC.is_file(), reason="no BH SPC test data")


@pytest.fixture
def run(tmp_path) -> str:
    source = tmp_path / SPC.name
    source.write_bytes(SPC.read_bytes())
    settings = AnalysisSettings()
    settings.output_formats = ["pto"]
    result = analyze_request(AnalysisRequest(files=[str(source)], settings=settings))
    return result.output_paths["output_folder"]


def _write(run: str, value: float, setting: int) -> None:
    """One repeat of the analysis *sva*, whose only column says which repeat it is."""
    container, member = split_container_path(run)
    n = next(iter(read_burst_table(run).values())).size
    write_burst_artifact(
        run,
        {"repeat": np.full(n, float(value))},
        name=f"{member}/sva",
        artifact_kind="burst_table",
        operation_type="burst_variance_analysis",
        parameters={"setting": setting},
    )


def _read_everywhere(run: str) -> dict[str, float]:
    container, member = split_container_path(run)
    assert container is not None
    with Measurement.open(container) as m:
        by_name = m.get_store(f"{member}/sva")
        first = np.asarray(by_name["repeat"])[0]
    return {
        "burst table": read_burst_table(run)["repeat"][0],
        "cleanup": stored_run("sva", run)[0]["repeat"][0],
        "run tables": np.asarray(read_tables(run)["sva"]["repeat"])[0],
        "by name": first,
    }


@pytest.mark.parametrize(
    "repeats, newest",
    [
        ([(1.0, 1), (2.0, 2)], 2.0),
        ([(1.0, 1), (2.0, 2), (3.0, 3)], 3.0),
        # back to the first settings: that result is rewritten and is the newest again
        ([(1.0, 1), (2.0, 2), (4.0, 1)], 4.0),
    ],
    ids=["other settings", "twice", "back to the first settings"],
)
def test_every_reader_takes_the_newest_result(run, repeats, newest):
    for value, setting in repeats:
        _write(run, value, setting)
    read = _read_everywhere(run)
    assert read == dict.fromkeys(read, newest)


def test_what_was_derived_from_a_rewritten_result_keeps_its_parent(run):
    container, member = split_container_path(run)
    name = f"{member}/sva"
    _write(run, 1.0, 1)
    with Measurement.open(container, writable=True) as m:
        first = m._resolve(name)
        artifact_id = m.tag(first, "_mmfdb_artifact.artifact_id")
        m.put_table(
            "from sva",
            {"y": np.arange(3.0)},
            artifact_kind="processed_data",
            operation_type="burst_filtering",
            row_grain="burst",
            derived_from=first,
        )
    _write(run, 2.0, 2)
    _write(run, 3.0, 1)
    with Measurement.open(container) as m:
        newest = m._resolve(name)
        assert m.parents(m._resolve("from sva")) == [newest]
        assert m.tag(newest, "_mmfdb_artifact.artifact_id") == artifact_id
        assert m.lineage("from sva")[-1]["uid"] in m.instrument_uids
        assert sum(o.name == name for o in m.artifacts()) == 2, "one result per setting"
        assert not m.verify()
