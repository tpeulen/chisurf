"""Array adapters for the structural energy terms IMP.bff computes.

The kernels are IMP.bff's C++ (``ContactPotentials.h``): Miyazawa-Jernigan contacts, backbone
hydrogen bonds, soft-sphere overlap, the Go well and the site-accessible area. The functions here
only convert ChiSurf's structure arrays (residue look-up table, C-alpha distance matrix,
coordinates) to the arguments those kernels take.
"""

from __future__ import annotations

import math

import numpy as np


def _f64(values) -> np.ndarray:
    return np.ascontiguousarray(values, dtype=np.float64)


def _i32(values) -> np.ndarray:
    return np.ascontiguousarray(values, dtype=np.int32)


def contact_energy(
    residue_lookup: np.ndarray,
    residue_types: np.ndarray,
    ca_dist: np.ndarray,
    xyz: np.ndarray,
    potential: np.ndarray,
    cutoff: float = 6.5,
    c_beta_pos: int = 4,
) -> tuple[int, float]:
    """Miyazawa-Jernigan contact energy between C-beta atoms.

    Parameters
    ----------
    residue_lookup : numpy.ndarray
        ``(n_res, n_columns)`` table of atom indices; ``-1`` where an atom is missing.
    residue_types : numpy.ndarray
        Integer residue type of each residue.
    ca_dist : numpy.ndarray
        ``(n_res, n_res)`` C-alpha distance matrix.
    xyz : numpy.ndarray
        ``(n_atoms, 3)`` coordinates.
    potential : numpy.ndarray
        ``(n_types, n_types)`` contact energies.
    cutoff : float
        C-beta distance below which two residues are in contact.
    c_beta_pos : int
        Column of ``residue_lookup`` that holds the C-beta atom.

    Returns
    -------
    tuple[int, float]
        Number of contacts and their summed energy.
    """
    import IMP.bff

    count, energy = IMP.bff.get_site_contact_energy(
        _f64(xyz).reshape(-1, 3),
        _i32(np.asarray(residue_lookup)[:, c_beta_pos]),
        _i32(residue_types),
        _f64(ca_dist),
        # the C-alpha prefilter: a contact is not possible above this entry
        (cutoff + 2.0 * 1.6) ** 2,
        _f64(potential),
        float(cutoff),
    )
    return int(count), energy


def backbone_hbond_energy(
    residue_lookup: np.ndarray,
    ca_dist: np.ndarray,
    xyz: np.ndarray,
    potential: np.ndarray,
    cutoff_ca2: float,
    cutoff_h2: float,
    bin_width: float = 0.01,
) -> tuple[int, float]:
    """Energy of the backbone hydrogen bonds from a four-channel table (CH, ON, OH, CN).

    Parameters
    ----------
    residue_lookup : numpy.ndarray
        ``(n_res, n_columns)`` table of atom indices, columns N, CA, C, O, CB, H; ``-1`` where an
        atom is missing (proline has no H).
    ca_dist : numpy.ndarray
        ``(n_res, n_res)`` C-alpha distance matrix.
    xyz : numpy.ndarray
        ``(n_atoms, 3)`` coordinates.
    potential : numpy.ndarray
        ``(4, n_bins)`` energies.
    cutoff_ca2, cutoff_h2 : float
        Cutoffs of the C-alpha matrix entry and of the hydrogen-bond distance squared.
    bin_width : float
        Bin width of ``potential``.

    Returns
    -------
    tuple[int, float]
        Number of hydrogen bonds and their summed energy.
    """
    import IMP.bff

    lookup = np.asarray(residue_lookup)
    count, energy = IMP.bff.get_backbone_hbond_energy(
        _f64(xyz).reshape(-1, 3),
        _i32(lookup[:, 0]),
        _i32(lookup[:, 2]),
        _i32(lookup[:, 3]),
        _i32(lookup[:, 5]),
        _f64(ca_dist),
        float(cutoff_ca2),
        _f64(potential),
        float(cutoff_h2),
        float(bin_width),
    )
    return int(count), energy


def clash_energy(
    xyz: np.ndarray,
    vdw: np.ndarray,
    clash_tolerance: float = 2.0,
    covalent_radius: float = 1.5,
) -> float:
    """Soft-sphere overlap energy of all atom pairs further apart than ``covalent_radius``."""
    import IMP.bff

    xyz = _f64(xyz).reshape(-1, 3)
    if xyz.shape[0] < 2:
        return 0.0
    return IMP.bff.get_soft_sphere_overlap_energy(
        xyz, _f64(vdw), float(clash_tolerance), float(covalent_radius)
    )


def go_matrices(
    ca_dist: np.ndarray,
    epsilon: float,
    nn_e_factor: float = 0.1,
    cutoff: float = 6.5,
) -> tuple[np.ndarray, np.ndarray]:
    """Well depths and distances of the Go model from the native C-alpha distances.

    Parameters
    ----------
    ca_dist : numpy.ndarray
        ``(n_res, n_res)`` native C-alpha distance matrix.
    epsilon : float
        Depth of a native well.
    nn_e_factor : float
        Depth of a non-native well as a fraction of ``epsilon``.
    cutoff : float
        Distance below which a residue pair is native.

    Returns
    -------
    tuple[numpy.ndarray, numpy.ndarray]
        Well depths and equilibrium distances, both ``(n_res, n_res)`` and symmetric.
    """
    distances = np.array(ca_dist, dtype=np.float64, copy=True)
    np.fill_diagonal(distances, 0.0)
    # Lennard-Jones truncated at 2.5 sigma: the well integral scales with the distance
    integral = (17.0 / 55.0 + 1.0) * distances
    with np.errstate(divide="ignore"):
        depths = np.where(distances < cutoff, epsilon, nn_e_factor * epsilon) / integral
    np.fill_diagonal(depths, 0.0)
    upper = np.triu_indices(distances.shape[0], 1)
    distances.T[upper] = distances[upper]
    depths.T[upper] = depths[upper]
    return depths, distances


def go_energy(ca_dist: np.ndarray, depths: np.ndarray, distances: np.ndarray) -> float:
    """Truncated Lennard-Jones (6, 12) energy of the Go model; see :func:`go_matrices`."""
    import IMP.bff

    return IMP.bff.get_matrix_lj_well_energy(_f64(ca_dist), _f64(depths), _f64(distances))


def sphere_points(n_sphere: int) -> np.ndarray:
    """``(n_sphere, 3)`` unit vectors on a golden-section spiral."""
    increment = math.pi * (3.0 - math.sqrt(5.0))
    offset = 2.0 / float(n_sphere)
    k = np.arange(n_sphere, dtype=np.float64)
    y = k * offset - 1.0 + offset / 2.0
    r = np.sqrt(np.maximum(0.0, 1.0 - y * y))
    phi = k * increment
    return np.column_stack((np.cos(phi) * r, y, np.sin(phi) * r))


def accessible_area(
    xyz: np.ndarray,
    residue_lookup: np.ndarray,
    ca_dist: np.ndarray,
    directions: np.ndarray,
    probe: float = 1.0,
    radius: float = 2.5,
) -> float:
    """Solvent-accessible area of one representative atom per residue (Shrake-Rupley).

    Parameters
    ----------
    xyz : numpy.ndarray
        ``(n_atoms, 3)`` coordinates.
    residue_lookup : numpy.ndarray
        ``(n_res, n_columns)`` table of atom indices; column 6 holds the representative atom.
    ca_dist : numpy.ndarray
        ``(n_res, n_res)`` C-alpha distance matrix.
    directions : numpy.ndarray
        Test directions, see :func:`sphere_points`.
    probe, radius : float
        Radii of the probe and of every representative atom in Angstrom.

    Returns
    -------
    float
        Accessible area in square Angstrom.
    """
    import IMP.bff

    ca_dist = _f64(ca_dist)
    return IMP.bff.get_site_accessible_area(
        _f64(xyz).reshape(-1, 3),
        _i32(np.asarray(residue_lookup)[: ca_dist.shape[0], 6]),
        ca_dist,
        # residues whose C-alpha entry is above this cannot occlude each other
        (2.0 * (radius + probe)) ** 2,
        _f64(directions).reshape(-1, 3),
        float(probe),
        float(radius),
    )
