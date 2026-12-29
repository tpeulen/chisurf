"""The ATOM lines ChiSurf writes have the columns of the PDB format."""

import numpy as np
import pytest

from chisurf.core.support.pdb_line import atom_line, atom_name_field
from chisurf.plugins.core.formats.structure import coordinates


@pytest.mark.parametrize(
    "name, element, field",
    [
        ("CA", "C", " CA "),
        ("CA", "CA", "CA  "),
        ("N", "N", " N  "),
        ("OXT", "O", " OXT"),
        ("HG21", "H", "HG21"),
        ("ZN", "ZN", "ZN  "),
        ("C1'", "C", " C1'"),
        ("CB", "", " CB "),
    ],
)
def test_the_element_ends_in_column_14(name, element, field):
    assert atom_name_field(name, element) == field


def table():
    atoms = np.zeros(2, dtype=coordinates.atom_dtype)
    for row, (name, element) in zip(atoms, (("CA", "C"), ("CA", "CA"))):
        row["atom_id"], row["atom_name"], row["element"] = 7, name, element
        row["res_name"], row["chain"], row["res_id"] = "ALA", "AB", 12
        row["xyz"], row["bfactor"] = (1.5, -2.25, 103.125), 20.5
    return atoms


def test_every_field_stands_in_its_columns():
    line = atom_line(table()[0], (1.5, -2.25, 103.125), 20.5, "A")
    assert line[:6] == "ATOM  " and line[6:11] == "    7"
    assert line[12:16] == " CA " and line[17:20] == "ALA" and line[21] == "A"
    assert line[22:26] == "  12" and line[26] == "A"
    assert [float(line[a : a + 8]) for a in (30, 38, 46)] == [1.5, -2.25, 103.125]
    assert float(line[60:66]) == 20.5 and line[76:78] == " C" and line[80] == "\n"


def test_a_written_file_is_read_with_the_same_names(tmp_path):
    path = tmp_path / "two.pdb"
    coordinates.write_pdb(str(path), table())
    lines = [line for line in path.read_text().splitlines() if line.startswith("ATOM")]
    assert [line[12:16] for line in lines] == [" CA ", "CA  "]
    again = coordinates.read(str(path))
    assert [str(n).strip() for n in again["atom_name"]] == ["CA", "CA"]
    assert [str(e).strip().upper() for e in again["element"]] == ["C", "CA"]
