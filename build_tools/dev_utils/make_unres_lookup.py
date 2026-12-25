"""Regenerate ``unres.npy``, the UNRES side-chain pair-potential lookup table.

Developer tool, not shipped behaviour::

    python -m build_tools.dev_utils.make_unres_lookup

Writes ``chisurf/core/structure/potential/database/unres.npy``: shape
``(20, 20, 400)``, distances 0..20 Å in 0.05 Å steps, kcal/mol, each curve shifted to
zero at the cut-off and symmetric in the two residue types.

The parameters are those of the Gay-Berne-Vorobjev potential of Liwo et al., J. Comput.
Chem. 18 (1997) 849-873, in the CSV files beside the table (rows Cys Met Phe Ile Leu Val
Trp Tyr Ala Gly Thr Ser Gln Asn Glu Asp His Arg Lys Pro, the order of ``res2id``):

- ``centroid_interaction.csv``: the diagonal and lower triangle hold the energies, the upper
  triangle their standard deviations and row 21 those of the diagonal. The energies are the
  ones of the UNRES package (``PARAM/scinter_GBV.parm``, which stores 4 times the value).
- ``centroid_shapes.csv``: sigma in column 0 and r0 in column 2, in Å.
"""

from __future__ import annotations

import pathlib

import numpy as np

DATABASE = pathlib.Path(__file__).resolve().parents[2] / "chisurf/core/structure/potential/database"

#: Upper limit of the tabulated energy in kcal/mol.
E_MAX = 1.6


def pair_energies() -> np.ndarray:
    """Symmetric ``(20, 20)`` matrix of the pair energies in kcal/mol."""
    lower = np.tril(np.loadtxt(DATABASE / "centroid_interaction.csv")[:20])
    return lower + np.tril(lower, -1).T


def pair_potential(r, energy, r0, sigma) -> np.ndarray:
    """Gay-Berne-Vorobjev energy without its angular terms, at most :data:`E_MAX`.

    A negative ``energy`` makes the attractive term repulsive as well, as in the UNRES
    package: the pair repels at every distance.

    Parameters
    ----------
    r : numpy.ndarray
        Distances in Å.
    energy : float
        Pair energy in kcal/mol.
    r0, sigma : float
        Sum of the two r0 and root of the sum of the two sigma squared, in Å.
    """
    with np.errstate(divide="ignore", invalid="ignore"):
        x6 = (r0 / (r - sigma + r0)) ** 6
        e = 4.0 * (abs(energy) * x6**2 - energy * x6)
        if r0 <= sigma:  # short range only: below 0.004 kcal/mol beyond 3.5 Å
            e += 4.0 * abs(energy) * (0.5 * sigma / r) ** 12
    # closer than the pole at sigma - r0 the formula has no meaning
    return np.where(r > sigma - r0, np.minimum(e, E_MAX), E_MAX)


def make_table() -> np.ndarray:
    """The lookup table, ``(20, 20, 400)``, ``float32``."""
    energies = pair_energies()
    shapes = np.loadtxt(DATABASE / "centroid_shapes.csv")
    sigma, r0 = shapes[:, 0], shapes[:, 2]
    r = np.arange(0.0, 20, 0.05)
    table = np.zeros((20, 20, len(r)), dtype=np.float32)
    for i in range(20):
        for j in range(20):
            e = pair_potential(r, energies[i, j], r0[i] + r0[j], np.hypot(sigma[i], sigma[j]))
            table[i, j] = e - e[-1]
    return table


if __name__ == "__main__":
    np.save(DATABASE / "unres.npy", make_table())
    print(f"wrote {DATABASE / 'unres.npy'}")
