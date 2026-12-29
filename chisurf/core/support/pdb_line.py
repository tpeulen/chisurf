"""One ATOM line of a PDB file, for every writer of ChiSurf."""

from __future__ import annotations


def atom_name_field(name: str, element: str = "") -> str:
    """Columns 13 to 16: the element symbol ends in column 14, as the format asks.

    ``CA`` of a residue is ``" CA "``, calcium is ``"CA  "``; a name of four characters
    fills the field. A reader that looks for ``" CA "`` finds no C-alpha in ``"  CA"``.
    """
    name, element = str(name).strip()[:4], str(element).strip()
    if len(name) == 4 or (len(element) == 2 and name.upper().startswith(element.upper())):
        return f"{name:<4}"
    return f" {name:<3}"


def atom_line(atom, xyz, bfactor: float = 0.0, insertion_code: str = "") -> str:
    """The ATOM line of one row of an atom table, with its line end.

    The chain is cut to its first character: PDB has one column for it, and a longer id
    (ordinary in mmCIF) would move every column behind it.
    """
    element = str(atom["element"]).strip()
    return "%-6s%5d %4s%1s%3s %1.1s%4d%1.1s   %8.3f%8.3f%8.3f%6.2f%6.2f          %2s%2s\n" % (
        "ATOM ",
        atom["atom_id"],
        atom_name_field(atom["atom_name"], element),
        " ",
        atom["res_name"],
        atom["chain"],
        atom["res_id"],
        insertion_code or " ",
        xyz[0],
        xyz[1],
        xyz[2],
        0.0,
        bfactor,
        element,
        "  ",
    )
