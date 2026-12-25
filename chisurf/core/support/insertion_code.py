"""PDB insertion codes: residue identity is chain + number + insertion code.

A PDB residue number may carry an *insertion code* (column 27 of an ATOM
record; ``pdbx_PDB_ins_code`` in mmCIF). Residues ``52``, ``52A`` and ``52B``
are three residues that sit between ``52`` and ``53`` -- antibodies and
structures renumbered onto a reference sequence have them. Keyed by number
alone they are one residue, and whatever picks "residue 52" takes whichever
atom comes first.

Conventions shared with IMP.bff and labelizer.org
-------------------------------------------------
* A labelling site (an fps.json ``Positions`` entry) names its code in the
  key ``insertion_code`` (a string; absent or ``""`` = none), the name of
  IMP.bff's ``StructureTable`` column.
* Residue ``52`` means residue 52 **without** an insertion code; ``52A`` is
  the residue with code ``A`` (PyMOL's and IMP.bff's reading).
* A residue is shown as ``52A``; a site without a code reads ``52``, as before.

The atom array
--------------
ChiSurf's atom array is chimol's ``ATOM_DTYPE``, which has no insertion-code
field. A reader that meets a file *with* insertion codes appends one field,
``insertion_code`` (``U1``), with :func:`with_insertion_codes`; a file without
any keeps the array exactly as it was. Read codes through
:func:`insertion_codes`, which answers ``""`` per atom when the field is
absent, never through the field directly.

No heavy imports here: QuEst and the readers import this module.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

import numpy as np

#: The atom-array field and the fps.json key (IMP.bff's StructureTable name).
FIELD = "insertion_code"

__all__ = [
    "FIELD",
    "insertion_codes",
    "with_insertion_codes",
    "has_insertion_codes",
    "parse_residue",
    "residue_label",
    "site_insertion_code",
    "site_residue",
    "residue_mask",
]

_RESIDUE = re.compile(r"^\s*(-?\d+)\s*([A-Za-z]?)\s*$")


def has_insertion_codes(atoms: np.ndarray) -> bool:
    """Whether *atoms* carries the ``insertion_code`` field."""
    names = getattr(getattr(atoms, "dtype", None), "names", None) or ()
    return FIELD in names


def insertion_codes(atoms: np.ndarray) -> np.ndarray:
    """The insertion code of every atom, ``""`` for none.

    Parameters
    ----------
    atoms : numpy.ndarray
        A structured atom array, with or without the ``insertion_code`` field.

    Returns
    -------
    numpy.ndarray
        ``U1`` strings, one per atom; all ``""`` when the field is absent.
    """
    if has_insertion_codes(atoms):
        return np.char.strip(np.asarray(atoms[FIELD]).astype("U1"))
    return np.full(len(atoms), "", dtype="U1")


def with_insertion_codes(atoms: np.ndarray, codes) -> np.ndarray:
    """Return *atoms* with an ``insertion_code`` field holding *codes*.

    Parameters
    ----------
    atoms : numpy.ndarray
        A structured atom array.
    codes : array_like of str
        One code per atom; blanks and ``""`` mean none.

    Returns
    -------
    numpy.ndarray
        *atoms* itself (the same object) when every code is blank, so a file
        without insertion codes reads exactly as before; otherwise a copy with
        the field appended (or overwritten, when it is already there).
    """
    if codes is None:
        return atoms
    codes = np.char.strip(np.asarray(list(codes), dtype=str).astype("U1"))
    if len(codes) != len(atoms):
        raise ValueError(f"{len(codes)} insertion codes for {len(atoms)} atoms")
    if has_insertion_codes(atoms):
        atoms[FIELD] = codes
        return atoms
    if not np.any(codes != ""):
        return atoms
    names, fields = atoms.dtype.names, atoms.dtype.fields
    assert names is not None and fields is not None  # a structured array
    descr = [(name, fields[name][0]) for name in names]
    out = np.zeros(len(atoms), dtype=np.dtype(descr + [(FIELD, "U1")]))
    for name in names:
        out[name] = atoms[name]
    out[FIELD] = codes
    return out


def parse_residue(value: Any, insertion_code: Any = None) -> tuple[int, str]:
    """Split a residue given as ``52``, ``"52"`` or ``"52A"`` into number and code.

    Parameters
    ----------
    value : int or str
        The residue number, optionally with its insertion code appended.
    insertion_code : str, optional
        An explicit code. It wins over a code written into *value*; ``None``
        and ``""`` take the one in *value* (or none).

    Returns
    -------
    tuple of (int, str)
        The number and the code, ``""`` for none.

    Raises
    ------
    ValueError
        For anything that is not a number with an optional one-letter code.
    """
    code = "" if insertion_code is None else str(insertion_code).strip()
    if isinstance(value, (int, np.integer)):
        return int(value), code
    if isinstance(value, (float, np.floating)) and float(value).is_integer():
        return int(value), code
    match = _RESIDUE.match(str(value))
    if match is None:
        raise ValueError(
            f"{value!r} is not a residue: a number with an optional insertion code (52, 52A)"
        )
    return int(match.group(1)), code or match.group(2).upper()


def residue_label(res_id: Any, insertion_code: Any = "") -> str:
    """The residue as people write it: ``52``, ``52A``."""
    code = "" if insertion_code is None else str(insertion_code).strip()
    return f"{int(res_id)}{code}"


def site_insertion_code(position: Mapping[str, Any] | None) -> str:
    """The ``insertion_code`` of an fps.json position, ``""`` when it has none."""
    if not position:
        return ""
    value = position.get(FIELD)
    return "" if value is None else str(value).strip()


def site_residue(position: Mapping[str, Any], default: int = 0) -> tuple[int, str]:
    """``(residue_seq_number, insertion_code)`` of an fps.json position.

    ``residue_seq_number`` may itself be written ``"52A"``; an explicit
    ``insertion_code`` key wins.
    """
    value = position.get("residue_seq_number", default)
    if value is None:
        value = default
    return parse_residue(value, site_insertion_code(position))


def residue_mask(
    atoms: np.ndarray,
    res_id: int,
    insertion_code: str | None = "",
    chain: str | None = None,
) -> np.ndarray:
    """Atoms of residue *res_id* + *insertion_code* (and *chain*, when given).

    ``insertion_code`` ``""``/``None`` is the residue **without** a code, so in a
    structure with 52 and 52A, residue 52 no longer also picks 52A's atoms. In a
    structure without insertion codes this is ``res_id == number`` exactly.
    """
    mask = np.asarray(atoms["res_id"]) == int(res_id)
    code = "" if insertion_code is None else str(insertion_code).strip()
    if code or has_insertion_codes(atoms):
        mask &= insertion_codes(atoms) == code
    if chain:
        mask &= np.asarray(atoms["chain"]) == chain
    return mask
