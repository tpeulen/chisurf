"""A labelling site is found by identity, or it is not found.

A site is three editable strings -- chain, residue number, atom name -- and
nothing validates a loaded ``fps.json`` against the structure. The lookup
therefore has to say "no" when a site does not exist: resolving a miss to *the
resseq-th atom of the file* attaches the dye to an unrelated atom and hands back
a plausible, entirely wrong accessible volume (RF-379).
"""

from __future__ import annotations

import logging
import pathlib

import numpy as np
import pytest

from ..core.av import compute_avs_for_structure

_PDB_148L = (
    pathlib.Path(__file__).resolve().parents[5]
    / "test"
    / "data"
    / "atomic_coordinates"
    / "pdb_files"
    / "148l.pdb"
)


def _site(chain, resseq, atom_name):
    """The volume at one site of T4 lysozyme (sole chain ``E``, residues 1-162)."""
    if not _PDB_148L.is_file():
        pytest.skip(f"missing test structure {_PDB_148L}")
    position = {"chain_identifier": chain, "residue_seq_number": resseq, "atom_name": atom_name}
    return compute_avs_for_structure({"site": position}, str(_PDB_148L))["site"]


def test_existing_atom_resolves_by_identity():
    """A site that exists is placed on its own atom's coordinates."""
    lines = [
        line
        for line in _PDB_148L.read_text(encoding="utf-8").splitlines()
        if line.startswith("ATOM") and line[21:26] == "E  18" and line[12:16] == " CA "
    ]
    assert len(lines) == 1
    xyz = [float(lines[0][30:38]), float(lines[0][38:46]), float(lines[0][46:54])]
    av = _site("E", 18, "CA")
    assert av.has_volume
    np.testing.assert_allclose(av.attachment_point, xyz, atol=1e-4)


@pytest.mark.parametrize(
    "chain, resseq, atom_name",
    [
        ("E", 134, "CG"),  # ALA 134 has no CG
        ("E", 18, "SD"),  # residue exists, atom does not
        ("A", 18, "CB"),  # chain does not exist
        ("E", 300, "CA"),  # past the end of a 162-residue protein
        ("E", 500, "CA"),  # past the end of the atom array as well
    ],
)
def test_missing_site_has_no_volume_and_is_named(caplog, chain, resseq, atom_name):
    """An unresolvable site is a miss, and the log says which."""
    with caplog.at_level(logging.WARNING):
        assert not _site(chain, resseq, atom_name).has_volume
    assert f"{chain}:{resseq}:{atom_name}" in caplog.text
