"""PRD-161 step 1: PDA reads ChiSurf's own data -- photon streams and burst runs of a .pto.

Real data (BH SPC-132, single-molecule DNA): one burst search writes a run into the container and a
legacy .bur beside a copy of the vendor file. PDA from the run equals PDA from the .bur's photon
intervals on the vendor file (the .bur is read by the independent legacy parser); a container's
stream read whole equals the vendor file read whole.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("tttrlib")
pytest.importorskip("mmfdb")

DATA = Path(__file__).resolve().parents[2] / "chisurf/plugins/burst/burst_selection/tests"
SPC = DATA / "data" / "bh_spc132_sm_dna" / "m000.spc"


def make_measurement(root: Path):
    """A container with a real burst run, the same search as a .bur, and a lone vendor copy."""
    sys.path.insert(0, str(DATA))
    from test_api import real_data_settings

    from chisurf.core.datastore import store_from_rows
    from chisurf.plugins.burst.burst_selection.api.models import AnalysisRequest
    from chisurf.plugins.burst.burst_selection.api.selection import analyze_file, analyze_request
    from chisurf.plugins.core.formats.fluorescence.burst import write_dataframe_to_bur
    from chisurf.plugins.core.formats.fluorescence.burst_tree import list_runs
    from chisurf.plugins.core.tttr_to_pto.api import convert

    shutil.copy(SPC, root / "m000.spc")
    pto = convert(root / "m000.spc")
    settings = real_data_settings()
    settings.photon_filter.filter_active = True
    analyze_request(AnalysisRequest(files=[str(pto)], settings=settings))
    found = analyze_file(root / "m000.spc", settings=settings)
    bur = root / "folder" / "m000.bur"
    bur.parent.mkdir()
    write_dataframe_to_bur(store_from_rows(found.dataframes[str(root / "m000.spc")]), bur)
    alone = root / "alone" / "a" / "b"
    alone.mkdir(parents=True)
    shutil.copy(SPC, alone / "m000.spc")  # no burst folder within reach
    return pto, list_runs(pto)[-1], bur, alone / "m000.spc"


@pytest.fixture(scope="module")
def measured(tmp_path_factory):
    if not SPC.is_file():
        pytest.skip("BH SPC-132 fixture absent")
    return make_measurement(tmp_path_factory.mktemp("pda"))


def _reader():
    from chisurf.core.experiments.pda2c import Pda2cReader

    return Pda2cReader(
        channels=([0, 8], [1, 9]),
        micro_time_ranges=[(0, 4095)],
        reading_routine="SPC-130",
        minimum_number_of_photons=10,
        maximum_number_of_photons=200,
    )


def _s1s2(group):
    return np.asarray(group[0].pda["s1s2"])


def test_a_burst_run_reads_exactly_the_bursts_of_the_bur_table(measured):
    from chisurf.core.experiments.pda2c.inputs import burst_run_slices, read_bur_bursts

    pto, run, bur, vendor = measured
    _names, starts, stops = read_bur_bursts(bur)
    legacy = [(int(a), int(b)) for a, b in zip(starts, stops)]
    ((stream, ranges),) = burst_run_slices(pto, run).items()
    assert stream == f"{pto}/m000.spc" and ranges == legacy and len(ranges) > 10
    from_run = _s1s2(_reader().read(f"{pto}/{run}"))
    from_table = _s1s2(_reader().read([str(vendor)], burst_slices={str(vendor): legacy}))
    assert from_run.sum() > 0 and np.array_equal(from_run, from_table)


def test_a_container_stream_read_whole_is_the_vendor_file_read_whole(measured):
    pto, _run, _bur, vendor = measured
    whole = _s1s2(_reader().read(f"{pto}/m000.spc"))
    assert whole.sum() > 0 and np.array_equal(whole, _s1s2(_reader().read(str(vendor))))
    assert np.array_equal(whole, _s1s2(_reader().read(str(pto))))  # a container: its streams


@pytest.mark.parametrize(
    "inputs,reason",
    [
        (lambda p, r: [f"{p}/{r}", f"{p}/m000.spc"], "not both"),
        (lambda p, r: [f"{p}/nothing"], "neither a photon stream nor a burst run"),
        (lambda p, r: [f"{p.parent}/missing.pto"], "No such container"),
    ],
)
def test_ambiguous_or_missing_inputs_are_refused(measured, inputs, reason):
    from chisurf.core.experiments.pda2c.inputs import PdaInputError, resolve_inputs

    pto, run, _bur, _vendor = measured
    with pytest.raises(PdaInputError, match=reason):
        resolve_inputs(inputs(pto, run))


def test_a_legacy_burst_folder_imported_through_formats_feeds_pda_with_the_same_bursts(tmp_path):
    """A real Seidel-era folder (BH SPC-132, 10 files, .mti) imported by the formats plugin: its
    TTTR files are found through the .mti, the tree becomes one named run, and PDA from that run
    equals PDA from the legacy .bur tables read directly."""
    from chisurf.core.experiments.pda2c.inputs import read_bur_bursts
    from chisurf.plugins.core.formats.burst_folders.gui.view_model import BurstwiseImportViewModel
    from chisurf.plugins.core.formats.fluorescence.burst_tree import list_runs

    data = SPC.parent
    tree = data / "burstwise_All 0.1000#15"
    if not tree.is_dir():
        pytest.skip("legacy burstwise fixture absent")
    model = BurstwiseImportViewModel()
    model.scan(tree)
    assert model.missing_sources() == []  # found through the .mti
    (pto,) = model.convert(out_dir=tmp_path).containers
    assert tree.name in list_runs(pto)  # one run per analysis tree
    from_run = _s1s2(_reader().read(f"{pto}/{tree.name}"))
    slices: dict = {}
    for bur in sorted((tree / "bi4_bur").glob("*.bur")):
        found = read_bur_bursts(bur)
        if found is None:
            continue
        for name, start, stop in zip(*found):
            slices.setdefault(str(data / Path(str(name)).name), []).append((int(start), int(stop)))
    from_tables = _s1s2(_reader().read(sorted(slices), burst_slices=slices))
    assert from_run.sum() > 1000 and np.array_equal(from_run, from_tables)
