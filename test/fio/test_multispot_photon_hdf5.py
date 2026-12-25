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
    if content.count(b"photon_data\0\0") != 1:
        pytest.skip("this tttrlib writes the new HDF5 layout, which cannot be renamed in place")
    multi = tmp_path / "multi.hdf5"
    multi.write_bytes(content.replace(b"photon_data\0\0", b"photon_data3\0"))
    with pytest.raises(ValueError, match="/photon_data3"):
        open_tttr(multi)


@pytest.mark.parametrize(
    "names, groups",
    [
        (b"\0photon_data0\0\0\0\0photon_data12\0\0\0", ["/photon_data0", "/photon_data12"]),
        # new layout: length byte, name, then the address, whose first byte may look like a digit
        (b"\x0cphoton_data0\x31\0\0\x0dphoton_data12\x80\0", ["/photon_data0", "/photon_data12"]),
        (b"\0photon_data\0\0\x0bphoton_data\x31\0\0", []),
    ],
)
def test_group_names_are_found_in_both_hdf5_layouts(tmp_path, names, groups):
    from chisurf.plugins.core.formats.staging import _photon_groups

    file = tmp_path / "names.hdf5"
    file.write_bytes(b"\x89HDF\r\n\x1a\n" + names)
    assert _photon_groups(file) == groups
