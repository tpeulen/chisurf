"""Accessible volumes for the FRET plugin: a labelling plan's positions.

A plan (``fps.json``) and a structure go to ``IMP.bff.get_avs_for_structure``
as they are, and every field of a position is read there: the site, the dye,
what is stripped, the radii, the link search, the contact volume. ChiSurf keeps
no list of these fields, because a field missing from such a list changes
nothing and nobody notices. A field without an effect on the volume, a
misspelled one for example, is named once in the log.

What is here is the application's part: the record the rest of the plugin works
with, the array door for a caller without a structure file, and the obstacle
array of a file.
"""

from __future__ import annotations

import json
import logging
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

from chisurf.core.support.insertion_code import residue_label, site_residue

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Result container
# ---------------------------------------------------------------------------


@dataclass
class AccessibleVolume:
    """Represents the 3D positional distribution of a dye label."""

    points: np.ndarray  # (N, 4) float64 — xyz + weight
    density: np.ndarray  # (nx, ny, nz) float32 — 3D voxel density
    grid_origin: np.ndarray  # (3,) float64
    grid_step: float
    grid_shape: tuple[int, int, int]
    attachment_point: np.ndarray  # (3,) float64
    position_name: str = ""
    params: dict = field(default_factory=dict)

    @property
    def n_points(self) -> int:
        return self.points.shape[0] if self.points.ndim == 2 else 0

    @property
    def mean_position(self) -> np.ndarray:
        if self.n_points == 0:
            return self.attachment_point.copy()
        w = self.points[:, 3]
        if w.sum() == 0:
            return self.attachment_point.copy()
        return np.average(self.points[:, :3], axis=0, weights=w)

    @property
    def has_volume(self) -> bool:
        return self.n_points > 0


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def _active_backend_name() -> str:
    """Name of the accessible-volume backend in use.

    Returns
    -------
    str
        Always ``"imp.bff"``. There used to be two -- LabelLib on Windows,
        IMP.bff elsewhere -- and there is one now, because ``IMP.bff.labellib``
        *is* LabelLib's interface: the same names, the same argument order, the
        same grids. Keeping a switch between a library and its own API was
        keeping two ways to be wrong.
    """
    return "imp.bff"


def select_backend(name: str) -> None:
    """Choose the accessible-volume backend.

    Parameters
    ----------
    name : str
        ``"auto"`` or ``"imp-bff"``; ``"labellib"`` is accepted and means the
        same thing (see :func:`_active_backend_name`).

    Raises
    ------
    ValueError
        For any other name.
    """
    if name not in ("auto", "imp-bff", "imp.bff", "labellib"):
        raise ValueError(f"Unknown backend name: '{name}'")


def _volume(result, position_name: str = "", params: dict | None = None) -> AccessibleVolume:
    """An ``IMP.bff.ProbeAccessibleVolume`` as this plugin's record."""
    ng = int(result.ng)
    if ng == 0:
        # the site is not in the structure, or the position has no volume
        return AccessibleVolume(
            points=np.zeros((0, 4), dtype=np.float64),
            density=np.zeros((1, 1, 1), dtype=np.float32),
            grid_origin=np.zeros(3),
            grid_step=float(result.grid_step),
            grid_shape=(1, 1, 1),
            attachment_point=np.zeros(3),
            position_name=position_name,
            params=params or {},
        )
    return AccessibleVolume(
        points=np.asarray(result.points, dtype=np.float64).reshape(-1, 4),
        density=np.ascontiguousarray(np.asarray(result.get_density(), dtype=np.float32)).reshape(
            (ng, ng, ng)
        ),
        grid_origin=np.asarray(result.get_grid_origin(), dtype=np.float64),
        grid_step=float(result.grid_step),
        grid_shape=(ng, ng, ng),
        attachment_point=np.asarray(result.attachment_point, dtype=np.float64),
        position_name=position_name,
        params=params or {},
    )


def compute_av(
    atoms: np.ndarray,
    source_xyz: np.ndarray,
    linker_length: float,
    linker_width: float,
    radii: tuple[float, float, float],
    disc_step: float | None = None,
    allowed_sphere_radius: float | None = None,
    link_search: str | None = None,
) -> AccessibleVolume:
    """Compute one accessible volume from arrays, for a caller without a structure file.

    A position of a labelling plan goes through :func:`compute_avs_for_structure`,
    which applies all of its fields.

    Parameters
    ----------
    atoms : numpy.ndarray
        ``(N, 4)`` of x, y, z and van der Waals radius -- the obstacles.
    source_xyz : numpy.ndarray
        ``(3,)`` attachment point.
    linker_length, linker_width : float
        The linker, Angstrom.
    radii : tuple of float
        The dye's three radii; a zero second or third radius means AV1.
    disc_step : float, optional
        Grid resolution, Angstrom; ``None`` takes IMP.bff's default
        (``AV_DEFAULT_SIMULATION_GRID_RESOLUTION``, FPS's and Olga's 0.9).
    allowed_sphere_radius : float, optional
        Around the attachment point the linker ignores obstacles, Angstrom;
        ``None`` is FPS's rule for this linker, ``0.5 * linker_width``.
    link_search : str, optional
        ``"fps"`` or ``"fast"``; ``None`` takes IMP.bff's default.

    Returns
    -------
    AccessibleVolume
        The volume, empty (``has_volume`` false) when the search found no
        reachable space -- which is an answer, not an error.
    """
    import IMP.bff as bff

    r1, r2, r3 = (float(r) for r in radii)
    if disc_step is None:
        disc_step = bff.AV_DEFAULT_SIMULATION_GRID_RESOLUTION
    if allowed_sphere_radius is None:
        allowed_sphere_radius = bff.av_derived_allowed_sphere_radius(float(linker_width))
    return _volume(
        bff.get_av(
            np.ascontiguousarray(np.asarray(atoms, dtype=np.float64)[:, :4]),
            np.ascontiguousarray(np.asarray(source_xyz, dtype=np.float64)[:3]),
            linker_length=float(linker_length),
            linker_width=float(linker_width),
            r1=r1,
            r2=r2,
            r3=r3,
            grid_resolution=float(disc_step),
            allowed_sphere_radius=float(allowed_sphere_radius),
            search_stencil=int(
                bff.av_link_search_stencil(link_search or bff.av_default_link_search())
            ),
        )
    )


#: Fields already named in the log, so that a screening says it once.
_NAMED: set[str] = set()


def name_unused_fields(positions: Mapping[str, dict]) -> list[str]:
    """Name the fields of a plan that have no effect on its accessible volumes.

    IMP.bff knows which these are: it reads the others. Each field is logged
    once per session, with the number of positions that declare it.

    Parameters
    ----------
    positions : mapping
        The ``Positions`` section of a plan.

    Returns
    -------
    list of str
        The fields named now, sorted; empty when there was nothing new.
    """
    import IMP.bff as bff

    unused = Counter(
        name
        for position in positions.values()
        for name in bff.get_av_position_unused_fields(json.dumps(position))
    )
    new = sorted(set(unused) - _NAMED)
    if new:
        _NAMED.update(new)
        logger.warning(
            "The labelling plan declares fields without an effect on the accessible volumes: %s",
            ", ".join(f"{name} ({unused[name]} of {len(positions)} positions)" for name in new),
        )
    return new


def _structure_files(pdb_path: str | Sequence[str]) -> list[str]:
    """One path, a list of them, or the comma-separated spelling, as a list."""
    if isinstance(pdb_path, (list, tuple)):
        return [str(p) for p in pdb_path]
    return [p.strip() for p in str(pdb_path).split(",") if p.strip()]


def compute_avs_for_structure(
    positions: Mapping[str, dict],
    pdb_path: str | Sequence[str],
    disc_step: float | None = None,
) -> dict[str, AccessibleVolume]:
    """Compute the accessible volumes of all positions of a labelling plan.

    Parameters
    ----------
    positions : mapping
        The ``Positions`` section of the fps.json, every field as declared.
    pdb_path : str or sequence of str
        The structure, or one file per rigid body: a position's ``body_id``
        says which (the first, when there is no such file).
    disc_step : float, optional
        A grid resolution for all positions, Angstrom, in place of the declared
        ones.

    Returns
    -------
    dict
        One volume per position. It is empty where the site is not in the
        structure or the position has no volume (``simulation_type`` XYZ, ATOM
        or R1).
    """
    import IMP.bff as bff

    name_unused_fields(positions)
    plan = {}
    for name, position in positions.items():
        number, code = site_residue(position)  # "52A" may come in one string
        plan[name] = dict(position, residue_seq_number=number)
        if code:
            plan[name]["insertion_code"] = code
        if disc_step:
            plan[name]["simulation_grid_resolution"] = float(disc_step)
    volumes = bff.get_avs_for_structure(json.dumps(plan), json.dumps(_structure_files(pdb_path)))
    avs = {}
    for name, position in positions.items():
        avs[name] = _volume(volumes[name], position_name=name, params=position)
        if int(volumes[name].ng) == 0:
            logger.warning(
                "Position '%s': no accessible volume, %s:%s:%s (%s) is not in %s",
                name,
                position.get("chain_identifier", ""),
                residue_label(*site_residue(position)),
                position.get("atom_name", "CA"),
                position.get("simulation_type", "AV1"),
                pdb_path,
            )
    return avs


# ---------------------------------------------------------------------------
# Helper: the structure as an obstacle array
# ---------------------------------------------------------------------------


def load_structure_with_vdw(pdb_path: str) -> np.ndarray:
    """Load a PDB as the obstacle array the array door takes.

    Parameters
    ----------
    pdb_path : str
        The structure.

    Returns
    -------
    numpy.ndarray
        ``(N, 4)`` of x, y, z and obstacle radius: IMP's radius times
        ``AV_DEFAULT_RADIUS_SCALE``, the one radius set of every AV door.
    """
    from chisurf.core.structure.av.radii import obstacle_xyzr

    return obstacle_xyzr(pdb_path)
