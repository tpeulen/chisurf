"""PDB insertion codes: residue 52A is its own residue, between 52 and 53.

The fixture is four alanines numbered 52, 52A, 52B and 53, 12 A apart along x,
so an accessible volume on the wrong residue is off by at least 12 A. Before
insertion codes were read, every lookup of "residue 52" took the first match,
and a labelling site on 52A computed its volume on 52.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from chisurf.core.support.insertion_code import (
    insertion_codes,
    parse_residue,
    residue_label,
    residue_mask,
    site_residue,
)
from chisurf.plugins.core.formats.structure import coordinates

#: (number, insertion code) of the fixture's residues, in file order.
RESIDUES = [(52, ""), (52, "A"), (52, "B"), (53, "")]
SPACING = 12.0
CB_OFFSET = np.array([2.0, -0.8, 1.2])


def _pdb_text(residues=RESIDUES) -> str:
    lines, serial = [], 1
    backbone = [
        ("N", "N", (0.0, 0.0, 0.0)),
        ("CA", "C", (1.46, 0.0, 0.0)),
        ("C", "C", (2.0, 1.42, 0.0)),
        ("O", "O", (1.3, 2.4, 0.0)),
        ("CB", "C", tuple(CB_OFFSET)),
    ]
    for k, (number, code) in enumerate(residues):
        for name, element, (dx, dy, dz) in backbone:
            lines.append(
                "ATOM  %5d  %-3s ALA A%4d%1s   %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                % (serial, name, number, code or " ", SPACING * k + dx, dy, dz, element)
            )
            serial += 1
    lines.append("END")
    return "\n".join(lines) + "\n"


def _cb(k: int) -> np.ndarray:
    """The CB of the k-th residue of the fixture."""
    return np.array([SPACING * k, 0.0, 0.0]) + CB_OFFSET


@pytest.fixture
def icode_pdb(tmp_path):
    path = tmp_path / "icode.pdb"
    path.write_text(_pdb_text())
    return str(path)


@pytest.fixture
def plain_pdb(tmp_path):
    path = tmp_path / "plain.pdb"
    path.write_text(_pdb_text([(51, ""), (52, ""), (53, ""), (54, "")]))
    return str(path)


# -- residue values ------------------------------------------------------------


def test_a_residue_is_written_number_and_code():
    assert parse_residue(52) == (52, "")
    assert parse_residue("52") == (52, "")
    assert parse_residue("52A") == (52, "A")
    assert parse_residue(" 52a ") == (52, "A")
    assert parse_residue("-3B") == (-3, "B")
    assert parse_residue(52, "A") == (52, "A")
    assert parse_residue("52B", "A") == (52, "A")  # the explicit code wins
    assert residue_label(52, "A") == "52A"
    assert residue_label(52, "") == "52"
    with pytest.raises(ValueError):
        parse_residue("52AB")
    assert site_residue({"residue_seq_number": 52, "insertion_code": "A"}) == (52, "A")
    assert site_residue({"residue_seq_number": 52}) == (52, "")
    assert site_residue({"residue_seq_number": "52B"}) == (52, "B")


# -- readers and writer --------------------------------------------------------


@pytest.mark.parametrize("radii", ["charmm", "vdw"])
def test_the_readers_keep_the_insertion_code(icode_pdb, radii):
    atoms = coordinates.read_coordinates(icode_pdb, radii=radii)
    codes = insertion_codes(atoms)
    assert list(codes[::5]) == ["", "A", "B", ""]
    assert list(atoms["res_id"][::5]) == [52, 52, 52, 53]


def test_the_string_reader_keeps_the_insertion_code(icode_pdb):
    atoms = coordinates.parse_string_pdb(open(icode_pdb).read(), verbose=False)
    assert list(insertion_codes(atoms)[::5]) == ["", "A", "B", ""]


@pytest.mark.parametrize("radii", ["charmm", "vdw"])
def test_a_file_without_insertion_codes_reads_as_before(plain_pdb, radii):
    """No code in the file, no field in the array: the dtype is chimol's own."""
    atoms = coordinates.read_coordinates(plain_pdb, radii=radii)
    assert atoms.dtype == coordinates.atom_dtype
    assert list(insertion_codes(atoms)) == [""] * len(atoms)


def test_write_pdb_writes_column_27(icode_pdb, tmp_path):
    atoms = coordinates.read_coordinates(icode_pdb, radii="vdw")
    out = tmp_path / "out.pdb"
    coordinates.write_pdb(str(out), atoms)
    records = [line for line in out.read_text().splitlines() if line.startswith("ATOM")]
    assert [line[22:27] for line in records[::5]] == ["  52 ", "  52A", "  52B", "  53 "]
    again = coordinates.read_coordinates(str(out), radii="vdw")
    assert list(insertion_codes(again)) == list(insertion_codes(atoms))


# -- picking atoms -------------------------------------------------------------


def test_residue_52_is_not_52a(icode_pdb):
    atoms = coordinates.read_coordinates(icode_pdb, radii="vdw")
    find = coordinates.find_atom_index
    assert find(atoms, "A", 52, "CB", None) == 4
    assert find(atoms, "A", 52, "CB", None, insertion_code="A") == 9
    assert find(atoms, "A", "52B", "CB", None) == 14
    assert find(atoms, "A", 53, "CB", None) == 19
    assert residue_mask(atoms, 52, "").sum() == 5
    assert residue_mask(atoms, 52, "A").sum() == 5


def test_selection_and_topology_see_four_residues(icode_pdb):
    from chisurf.core.structure.selection import select
    from chisurf.core.structure.topology import Topology

    atoms = coordinates.read_coordinates(icode_pdb, radii="vdw")
    assert list(select(atoms, "resSeq 52 and icode A")) == [5, 6, 7, 8, 9]
    assert list(select(atoms, "resSeq 52 and icode ''")) == [0, 1, 2, 3, 4]
    assert list(select(atoms, "resid 2")) == [10, 11, 12, 13, 14]
    topology = Topology(atoms)
    assert topology.n_residues == 4
    assert [r.label for r in topology.residues] == ["52", "52A", "52B", "53"]


# -- accessible volumes on 52A ---------------------------------------------------


def _closest_cb(point) -> int:
    return int(np.argmin([np.linalg.norm(np.asarray(point) - _cb(k)) for k in range(4)]))


def test_basic_av_is_placed_on_52a(icode_pdb):
    import chisurf.core.structure as structure
    import chisurf.core.structure.av as av

    s = structure.Structure(icode_pdb)
    for kwargs, k in (
        ({"residue_seq_number": 52}, 0),
        ({"residue_seq_number": 52, "insertion_code": "A"}, 1),
        ({"residue_seq_number": "52B"}, 2),
    ):
        volume = av.BasicAV(s, chain_identifier="A", atom_name="CB", **kwargs)
        np.testing.assert_allclose(volume.x0, _cb(k), atol=1e-4)
        assert _closest_cb(volume.points[:, :3].mean(axis=0)) == k


def test_fps_json_site_on_52a_gets_52as_volume(icode_pdb):
    """The modelling plugin's AV door reads ``insertion_code`` from the position."""
    from chisurf.plugins.modelling.fret.core.av import compute_avs_for_structure

    positions = {
        "A52": {"chain_identifier": "A", "residue_seq_number": 52, "atom_name": "CB"},
        "A52A": {
            "chain_identifier": "A",
            "residue_seq_number": 52,
            "insertion_code": "A",
            "atom_name": "CB",
        },
        "written": {"chain_identifier": "A", "residue_seq_number": "52A", "atom_name": "CB"},
    }
    avs = compute_avs_for_structure(positions, icode_pdb)
    np.testing.assert_allclose(avs["A52"].attachment_point, _cb(0), atol=1e-4)
    np.testing.assert_allclose(avs["A52A"].attachment_point, _cb(1), atol=1e-4)
    np.testing.assert_allclose(avs["written"].attachment_point, _cb(1), atol=1e-4)
    assert _closest_cb(avs["A52A"].mean_position) == 1


def test_quest_av_is_placed_on_52a(icode_pdb):
    from chisurf.plugins.quenching_estimator.core.av import AV
    from chisurf.plugins.quenching_estimator.core.structure import Structure

    s = Structure(icode_pdb)
    volume = AV(s, residue_seq_number=52, insertion_code="A", atom_name="CB", chain_identifier="A")
    assert volume.attachment_insertion_code == "A"
    assert _closest_cb(volume.x0) == 1
    volume = AV(s, residue_seq_number=52, atom_name="CB", chain_identifier="A")
    assert _closest_cb(volume.x0) == 0


# -- fps.json --------------------------------------------------------------------


def _fps(tmp_path, positions) -> str:
    path = tmp_path / "in.fps.json"
    path.write_text(json.dumps({"Positions": positions, "Distances": {}}, indent=2))
    return str(path)


def _round_trip(src: str, dst: str) -> None:
    from chisurf.plugins.modelling.fret.core import io

    positions, distances, _, _ = io.read_fps_json(src)
    io.write_fps_json(dst, json.dumps(positions), json.dumps(distances), "{}", "{}", False)


def test_fps_json_without_insertion_codes_round_trips_byte_identically(tmp_path):
    src = _fps(
        tmp_path,
        {
            "A52": {"chain_identifier": "A", "residue_seq_number": 52, "atom_name": "CB"},
            "A53": {"chain_identifier": "A", "residue_seq_number": 53, "atom_name": "CB"},
        },
    )
    first, second = str(tmp_path / "first.fps.json"), str(tmp_path / "second.fps.json")
    _round_trip(src, first)
    _round_trip(first, second)
    assert open(first, "rb").read() == open(second, "rb").read()
    assert b"insertion_code" not in open(first, "rb").read()


def test_fps_json_keeps_the_insertion_code(tmp_path):
    src = _fps(
        tmp_path,
        {
            "A52A": {
                "chain_identifier": "A",
                "residue_seq_number": 52,
                "insertion_code": "A",
                "atom_name": "CB",
            }
        },
    )
    out = str(tmp_path / "out.fps.json")
    _round_trip(src, out)
    assert json.load(open(out))["Positions"]["A52A"]["insertion_code"] == "A"


def test_quest_sites_write_the_code_only_where_there_is_one():
    from chisurf.plugins.quenching_estimator.core.fps_json import normalize_to_fps_positions
    from chisurf.plugins.quenching_estimator.core.scan import site_project

    positions = normalize_to_fps_positions(
        [{"chain": "A", "residue": 52}, {"chain": "A", "residue": "52A"}], {}
    )["Positions"]
    # "52A" is the old name of residue 52, chain A; 52A gets labelizer's key
    assert sorted(positions) == ["52A", "A52A"]
    assert "insertion_code" not in positions["52A"]
    assert positions["A52A"]["insertion_code"] == "A"
    assert positions["A52A"]["residue_seq_number"] == 52

    site = site_project({}, positions["A52A"])
    assert site["attachment"] == {"chain": "A", "residue": 52, "atom": "CB", "insertion_code": "A"}
    assert "insertion_code" not in site_project({}, positions["52A"])["attachment"]


def test_quest_window_lists_and_picks_52a(icode_pdb):
    """The QuEst window's residue list shows 52A and picking it writes the code."""
    import chisurf.core.structure as structure
    from chisurf.plugins.quenching_estimator.gui.app import pick_site, residues
    from chisurf.plugins.quenching_estimator.gui.form_model import ProjectFormModel

    class Session:
        def __init__(self):
            self.model = ProjectFormModel()
            self.structure = structure.Structure(icode_pdb)
            self.said = ""

        def backbone(self):
            return True

        def say(self, text):
            self.said = text

    session = Session()
    assert residues(session) == [
        ("A", 52, "ALA"),
        ("A", 52, "ALA", "A"),
        ("A", 52, "ALA", "B"),
        ("A", 53, "ALA"),
    ]
    assert pick_site(session, "donor", "A", 52, "A") == "Selected donor: A:52A"
    attachment = session.model.project["attachment"]
    assert (attachment["residue"], attachment["insertion_code"]) == (52, "A")
    # a typed residue number is the residue without a code
    session.model.attachment_residue = 53
    assert "insertion_code" not in session.model.project["attachment"]
    pick_site(session, "donor", "A", 52)
    assert "insertion_code" not in session.model.project["attachment"]
