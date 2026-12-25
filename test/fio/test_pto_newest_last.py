"""The result written last is the one a reopened container gives for its name.

A reopened container lists its objects by their place in the file, and a new object may be put
into a free gap in front of an older one of the same name.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from chisurf.plugins.core.formats.pto import Measurement

SPC = (
    Path(__file__).parents[2]
    / "chisurf/plugins/burst/burst_selection/tests/data/bh_spc132_sm_dna/m000.spc"
)
pytestmark = pytest.mark.skipif(not SPC.is_file(), reason="no BH SPC test data")


def _newest_read(path) -> dict[str, int]:
    with Measurement.open(path) as m:
        return {
            "table": int(np.asarray(m.get_store(m._f.find("table"))["v"])[0]),
            "blob": int(bytes(m._f.read(m._f.find("blob")))[:2]),
            "description": int(m.metadata().split("repeat")[1][:2]),
        }


@pytest.mark.parametrize("seed", range(4))
def test_the_result_written_last_is_read(tmp_path, seed):
    source = tmp_path / "m.spc"
    source.write_bytes(SPC.read_bytes()[:4000])
    created = Measurement.create(source)
    path = created.path
    created.close()
    rng = np.random.default_rng(seed)
    for k in range(8):
        # sizes that change leave gaps, and results that fit into them
        rows, letters, setting = (int(rng.integers(3, n)) for n in (3000, 4000, 6))
        with Measurement.open(path, writable=True) as m:
            m.put_table(
                "table",
                {"v": np.full(rows, float(k))},
                artifact_kind="table_export",
                operation_type="analysis",
                row_grain="burst",
                parameters={"setting": setting % 2},
                reserve=0,
            )
            m.put_blob(
                "blob",
                f"{k:02d}{'.' * letters}".encode(),
                artifact_kind="json_summary",
                data_format="json",
            )
            m.put_metadata(
                {"flr_sample": {"sample_description": f"repeat{k:02d} {'.' * (letters // 5)}"}}
            )
        assert _newest_read(path) == {"table": k, "blob": k, "description": k}
