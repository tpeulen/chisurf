"""A Photon-HDF5 file with one photon group per spot is named, not opened as an empty stream."""

from __future__ import annotations

import pathlib

import pytest

SPC = (
    pathlib.Path(__file__).parents[2]
    / "chisurf/plugins/burst/burst_selection/tests/data/bh_spc132_sm_dna/m000.spc"
)


def test_the_groups_of_a_multispot_file_are_named(tmp_path):
    import tttrlib

    from chisurf.plugins.core.formats.staging import open_tttr

    single = tmp_path / "single.hdf5"
    assert tttrlib.TTTR(str(SPC), "SPC-130")[:1000].write(str(single), "PHOTON-HDF5")
    assert len(open_tttr(single)) == 1000
    # the name of the group in the root's name heap, which pads it to 16 bytes
    content = single.read_bytes()
    assert content.count(b"photon_data\0\0") == 1
    multi = tmp_path / "multi.hdf5"
    multi.write_bytes(content.replace(b"photon_data\0\0", b"photon_data3\0"))
    with pytest.raises(ValueError, match="/photon_data3"):
        open_tttr(multi)
