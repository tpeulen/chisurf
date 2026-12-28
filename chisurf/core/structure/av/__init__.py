"""Accessible volumes — computed by ``IMP.bff``, presented in ChiSurf's shape.

**This package no longer implements accessible volumes.** The AV computation, the
dye-diffusion field model and the distance metrics all live in ``IMP.bff``; what
is left here is the ChiSurf-facing shape — classes built from a
:class:`chisurf.core.structure.Structure` and a labelling site, exposing the
attribute names the rest of ChiSurf reads.

What went, and why none of it is a loss:

``static.py``
    ``calculate_1_radius`` / ``calculate_3_radius`` were thin **LabelLib**
    wrappers — their native paths had been commented out — so ``IMP.bff``'s C++
    ``AV``/``PathMap`` supersedes them outright.
``functions.py``
    ``density2points``, ``random_distances``, ``split_av_acv``, ``RDAMean``,
    ``RDAMeanE``, ``dRmp``, ``widthRDA`` and ``histogram_rda`` all exist
    upstream. The grid/diffusion half (``assign_diffusion_to_grid*``,
    ``create_quenching_map``, ``create_fret_rate_map``, ``DiffusionIterator``)
    moved to ``IMP.bff.quenching`` with **three defects fixed**: the solver
    swapped its ping-pong buffers only on odd steps and so threw away half the
    evolution (⟨x²⟩/2Dt measured 0.503, now 0.9991); the map builders looped
    ``range(-npm, npm)`` and never wrote the outer slab, which in
    ``assign_diffusion_to_grid_1`` meant **uninitialised memory** read back as a
    diffusion coefficient; and the stencil's outer shell kept population from
    two steps ago, never decaying, in every sum.
``dynamic.py``
    ``simulate_trajectory`` raised ``ImportError`` — its ``fps_.pyx`` had not
    existed for a long time — and ``_quenching_rate_per_frame`` had no caller
    but its own test. The working model is ``IMP.bff.DynamicAccessibleVolume``.
``utils.py``
    ``atoms_in_reach`` served only the LabelLib AV that is gone.

One backend, deliberately. ``IMP.bff`` and LabelLib never agreed — 136 707
points against 151 869 on the same site — so which one ran silently decided
every distance downstream.
"""

from __future__ import annotations

import json
import os

import numpy as np

import chisurf as cs
import chisurf.core.settings
import chisurf.core.support.common
import chisurf.plugins.core.formats as io
import chisurf.plugins.core.formats.structure
import chisurf.plugins.core.formats.structure.coordinates
from chisurf.core.structure.av import radii as _radii
from chisurf.core.support.insertion_code import parse_residue, residue_mask

package_directory = os.path.dirname(__file__)
dye_file = os.path.join(chisurf.core.settings.package_directory, "dye_definition.json")

try:
    dye_definition = json.load(open(dye_file, encoding="utf-8"))
except OSError:
    dye_definition = dict()
    dye_definition["a"] = 0

dye_names = dye_definition.keys()

__all__ = ["BasicAV", "ACV", "DynamicAV", "dye_definition", "dye_names"]


def _compute_av():
    """``IMP.bff.get_av`` (``compute_av`` under its earlier name), imported on first use.

    Lazy on purpose: importing ``IMP`` pulls a large native stack in, and
    ``import chisurf.core.structure`` must stay cheap. The upstream imp.bff
    build moved the builder from the ``IMP.bff.av`` Python subpackage into the
    ``IMP.bff`` C++ surface, which takes one ``(N, 4)`` xyz+radius array.
    """
    from IMP.bff import get_av as compute_av

    return compute_av


def _link_search_stencil(link_search: str) -> int:
    """The ``IMP.bff`` search stencil a link-search name selects ("fps" or "fast")."""
    import IMP.bff

    return int(IMP.bff.av_link_search_stencil(str(link_search)))


def av_defaults() -> dict:
    """The accessible-volume defaults, as ``IMP.bff`` declares them.

    They are FPS's and Olga's own values (FPS's first dye preset, the 0.9 Å
    grid both use for an AV1), and they live once, in IMP.bff's
    ``ProbeAccessibleVolumeDefaults.h``; ChiSurf reads them rather than
    restating them, so an omitted parameter means the same here as at every
    IMP.bff door.
    """
    import IMP.bff

    return {
        "linker_length": IMP.bff.AV_DEFAULT_LINKER_LENGTH,
        "linker_width": IMP.bff.AV_DEFAULT_LINKER_WIDTH,
        "radius1": IMP.bff.AV_DEFAULT_RADIUS1,
        "av3_radii": (
            IMP.bff.AV_DEFAULT_AV3_RADIUS1,
            IMP.bff.AV_DEFAULT_AV3_RADIUS2,
            IMP.bff.AV_DEFAULT_AV3_RADIUS3,
        ),
        "simulation_grid_resolution": IMP.bff.AV_DEFAULT_SIMULATION_GRID_RESOLUTION,
        # How the linker is routed: "fps" (FPS's own search, the 3-voxel cube
        # hop from every node) or "fast" (the hop out of the seed only). The
        # process default: IMP_BFF_AV_LINK_SEARCH, else IMP.bff's "fast"
        # (read here, when the defaults are built, so the variable applies).
        "link_search": str(
            IMP.bff.av_default_link_search()
            if hasattr(IMP.bff, "av_default_link_search")
            else IMP.bff.AV_DEFAULT_LINK_SEARCH
        ),
        # The allowed sphere around the attachment atom, on by default: FPS's
        # 2.25 A at the default width; ``linker_initial_sphere`` is the same
        # sphere in linker widths (FPS's rule, 0.5 W, for any other width).
        "allowed_sphere_radius": float(IMP.bff.AV_DEFAULT_ALLOWED_SPHERE),
        "linker_initial_sphere": float(IMP.bff.AV_DEFAULT_LINKER_INITIAL_SPHERE),
        # The one factor IMP's radii are scaled by as the AV's obstacles,
        # fitted to FPS's (no second radii table; see av/radii.py).
        "radius_scale": float(IMP.bff.AV_DEFAULT_RADIUS_SCALE),
    }


class BasicAV:
    """The accessible volume of a dye at one labelling site.

    Computed by ``IMP.bff``; this class resolves the attachment atom, hands over
    plain arrays, and presents the result under the names ChiSurf reads
    (``density``, ``bounds``, ``points``, ``x0``, ``dg``, ``ng``).

    Examples
    --------
    >>> import chisurf.core.structure
    >>> structure = chisurf.core.structure.Structure('./test/data/atomic_coordinates/pdb_files/hGBP1_closed.pdb')
    >>> av = chisurf.core.structure.av.BasicAV(structure, residue_seq_number=18, atom_name='CB')
    """

    def __init__(
        self,
        structure,
        simulation_grid_resolution: float | None = None,
        allowed_sphere_radius: float | None = None,
        radius1: float | None = None,
        radius2: float | None = None,
        radius3: float | None = None,
        linker_width: float | None = None,
        linker_length: float | None = None,
        simulation_type: str = "AV1",
        chain_identifier: str | None = None,
        residue_name: str | None = None,
        residue_seq_number: int | str | None = None,
        atom_name: str | None = None,
        position_name: str | None = None,
        verbose: bool = False,
        link_search: str | None = None,
        insertion_code: str | None = None,
        **kwargs,
    ):
        # ``None`` is "not chosen": the parameter takes IMP.bff's default
        # (av_defaults), FPS's -- an AV3 its three radii, an AV1 one radius.
        defaults = av_defaults()
        av3 = simulation_type == "AV3"
        if simulation_grid_resolution is None:
            simulation_grid_resolution = defaults["simulation_grid_resolution"]
        if linker_length is None:
            linker_length = defaults["linker_length"]
        if linker_width is None:
            linker_width = defaults["linker_width"]
        if radius1 is None:
            radius1 = defaults["av3_radii"][0] if av3 else defaults["radius1"]
        if radius2 is None:
            radius2 = defaults["av3_radii"][1]
        if radius3 is None:
            radius3 = defaults["av3_radii"][2]
        if link_search is None:
            link_search = defaults["link_search"]
        #: The factor on IMP's radii as the obstacle set (IMP.bff's default).
        self.radius_scale = _radii.radius_scale(kwargs.pop("radius_scale", None))
        #: "fps" (FPS's link search, IMP.bff's default) or "fast" (seed-only).
        self.link_search = str(link_search)
        self.dg = simulation_grid_resolution
        # ``None`` means the caller did not choose: the allowed sphere is on, at
        # FPS's rule for this linker width, LinkerInitialSphere 0.5 x W (2.25 A
        # at the default width, IMP.bff's ``AV_DEFAULT_ALLOWED_SPHERE``). A
        # negative value asks IMP.bff to derive the same.
        if allowed_sphere_radius is None:
            allowed_sphere_radius = defaults["linker_initial_sphere"] * float(linker_width)
        self.allowed_sphere_radius = float(allowed_sphere_radius)

        self.verbose = verbose
        self.position_name = position_name
        self.residue_name = residue_name
        # The residue is number + PDB insertion code (52A); "52A" may also come
        # in one string. "" is the residue without a code.
        if residue_seq_number is not None:
            residue_seq_number, insertion_code = parse_residue(residue_seq_number, insertion_code)
        self.attachment_residue = residue_seq_number
        self.attachment_insertion_code = "" if insertion_code is None else str(insertion_code)
        self.attachment_atom = atom_name

        self.radius1 = radius1
        self.radius2 = radius2
        self.radius3 = radius3
        self.linker_width = linker_width
        self.linker_length = linker_length
        self.simulation_type = simulation_type
        self.structure = structure

        attachment_atom_index = kwargs.get(
            "attachment_atom_index",
            chisurf.plugins.core.formats.structure.coordinates.get_atom_index(
                self.atoms,
                chain_identifier,
                self.attachment_residue,
                self.attachment_atom,
                self.residue_name,
                insertion_code=self.attachment_insertion_code,
            ),
        )

        # AV1 is one sphere, AV3 uses all three radii. Upstream reads the model
        # off the radii rather than off a string, so the string maps here.
        dye_radii = (
            (radius1, radius2, radius3) if self.simulation_type == "AV3" else (radius1, 0.0, 0.0)
        )

        # The attachment residue's own side chain obstructs the site it
        # anchors. Upstream's PDB door strips that residue to its backbone
        # plus the attachment atom (``default_strip_mask``), which is what
        # lets FPS-calibrated linker widths compute a real cloud; the array
        # door has no strip, so the caller applies the same keep-set here.
        # Without it, a CB site walled in by its own side chain plus the
        # half-linker-width inflation returns an empty volume.
        atoms = self.atoms
        backbone = ("N", "CA", "C", "O")
        site = (
            residue_mask(atoms, self.attachment_residue, self.attachment_insertion_code)
            if self.attachment_residue is not None
            else np.zeros(len(atoms), dtype=bool)
        )
        keep = (
            ~site
            | (atoms["atom_name"] == self.attachment_atom)
            | np.isin(atoms["atom_name"], backbone)
        )
        obstacle_atoms = atoms[keep]

        # The upstream door takes one (N, 4) array of x, y, z, radius, and the
        # three dye radii separately.
        xyz = np.ascontiguousarray(obstacle_atoms["xyz"], dtype=np.float64)
        # The source is read off the *unfiltered* atoms: the strip drops side-
        # chain atoms of the site residue, so an index into ``atoms`` is not an
        # index into ``obstacle_atoms`` for an attachment atom past the CB.
        # IMP.bff finds the attachment among the obstacles by its coordinate
        # and drops it from them, as FPS does.
        source_xyz = np.ascontiguousarray(atoms["xyz"][attachment_atom_index], dtype=np.float64)
        # The obstacles are IMP's radii times IMP.bff's one scale, by residue
        # and atom name -- not the radius column the structure was read with,
        # which is whatever its reader chose (the native PDB reader gives
        # element radii). One radius set at every AV door (av/radii.py).
        radii = _radii.obstacle_radii(
            obstacle_atoms["res_name"], obstacle_atoms["atom_name"], self.radius_scale
        )
        atoms_xyzr = np.ascontiguousarray(np.hstack([xyz, radii[:, None]]))

        result = _compute_av()(
            atoms_xyzr,
            source_xyz,
            linker_length=self.linker_length,
            linker_width=self.linker_width,
            r1=dye_radii[0],
            r2=dye_radii[1],
            r3=dye_radii[2],
            grid_resolution=self.dg,
            allowed_sphere_radius=self.allowed_sphere_radius,
            search_stencil=_link_search_stencil(self.link_search),
        )

        ng = int(result.get_ng())
        density = np.ascontiguousarray(result.get_density(), dtype=np.float64).reshape(ng, ng, ng)
        #: The upstream ``IMP.bff.ProbeAccessibleVolume`` this was built from, kept
        #: for the dynamic (quenching/FRET field) model built on first use.
        self._upstream_av = result

        self.x0 = np.asarray(result.attachment_point, dtype=np.float64)
        #: Centre of voxel (0, 0, 0). IMP.bff's lattice is fixed in space, so the
        #: attachment point is generally *not* on a voxel centre and the grid
        #: cannot be rebuilt from ``x0``.
        self._grid_origin = np.asarray(result.get_grid_origin(), dtype=np.float64)
        self._bounds = (density > 0).astype(np.uint8)
        total = density.sum()
        density = density / total if total else density
        #: The unsplit, uniformly-weighted volume. `ACV` re-weights *this* into
        #: `_density`, so re-weighting twice cannot compound.
        self._base_density = density
        self._density = density
        self._points: np.ndarray | None = None

    # -- the grid -----------------------------------------------------------

    @property
    def bounds(self):
        """Binary mask of grid points accessible to the dye (uint8)."""
        return self._bounds

    @property
    def ng(self) -> int:
        """Number of grid points along one edge of the density cube."""
        return self.density.shape[0]

    @property
    def density(self):
        """Normalised density of dye positions on the grid."""
        return self._density

    @property
    def points(self):
        """``(n, 4)`` array of ``(x, y, z, weight)`` sampled from the density."""
        if self._points is None:
            self.update_points()
        return self._points

    @property
    def n_points(self) -> int:
        """Number of points in the cloud."""
        return int(self.points.shape[0])

    @property
    def atoms(self) -> np.ndarray:
        """The atom array of the associated structure."""
        return self.structure.atoms

    def update_points(self) -> None:
        """Recompute the point cloud from the density grid."""
        from IMP.bff import density_to_points

        # The kernel wants the centre of voxel (0, 0, 0): IMP.bff's own, not one
        # rebuilt from the attachment point (that moved the cloud by up to
        # half a voxel, 2026-12-16).
        origin = self._grid_origin
        self._points = np.ascontiguousarray(
            density_to_points(
                np.ascontiguousarray(self.density, dtype=np.float64),
                float(self.dg),
                np.ascontiguousarray(origin, dtype=np.float64),
            ),
            dtype=np.float64,
        )

    def update(self):
        """Recalculate the point cloud from the density grid."""
        self.update_points()

    def save(self, filename: str, mode: str = "xyz", **kwargs):
        """Save the accessible volume as an xyz file or an OpenDX density."""
        if mode == "dx":
            density = kwargs.get("density", self.density)
            d = density / density.max() * 0.5
            ng, dg = self.ng, self.dg
            io.structure.density.write_open_dx(
                filename, d, self._grid_origin, ng, ng, ng, dg, dg, dg
            )
        else:
            p = kwargs.get("points", self.points)
            xyz = np.asarray(p[:, [0, 1, 2]], dtype=np.float64)
            with open(filename + "." + mode, "w", encoding="utf-8") as fp:
                fp.write(f"{len(xyz)}\n{os.path.basename(filename)}\n")
                for x, y, z in xyz:
                    fp.write(f"X {x:.4f} {y:.4f} {z:.4f}\n")

    # -- distances to a second accessible volume ----------------------------
    #
    # `av_pair_statistics` takes a *sample* of pair distances and returns
    # (R_mp, ⟨R_DA⟩, ⟨R_DA⟩_E, σ_R) in one pass — R_mp first — so one sample serves
    # all of them. The seed is fixed on purpose: a reported distance that changes when
    # you ask for it twice is not a reported distance.

    #: Fixed so repeated calls agree. Sampling noise on ⟨R_DA⟩ at this count is
    #: well under 0.1 Å.
    N_DISTANCE_SAMPLES = 50_000
    DISTANCE_SEED = 0

    def _pair_sample(self, av, n_samples: int | None = None, seed: int | None = None):
        from IMP.bff import random_distances

        sample = random_distances(
            np.ascontiguousarray(self.points, dtype=np.float64),
            np.ascontiguousarray(av.points, dtype=np.float64),
            int(self.N_DISTANCE_SAMPLES if n_samples is None else n_samples),
            int(self.DISTANCE_SEED if seed is None else seed),
        )
        return sample[:, 0], sample[:, 1]

    def _pair_statistics(
        self, av, forster_radius: float = 52.0, n_samples: int | None = None, **kwargs
    ):
        from IMP.bff import av_pair_statistics

        return av_pair_statistics(
            np.ascontiguousarray(self.points, dtype=np.float64),
            np.ascontiguousarray(av.points, dtype=np.float64),
            float(forster_radius),
            int(self.N_DISTANCE_SAMPLES if n_samples is None else n_samples),
        )

    def dRmp(self, av) -> float:
        """Distance between the two mean positions, R_mp.

        **Not** ⟨R_DA⟩. ``|⟨r_D⟩ − ⟨r_A⟩|`` is a property of the two clouds and
        cannot be recovered from a sample of pair distances at all, which is why
        it is computed from the centroids here. Measured on 148l
        E15/E90 the two differ by 8 %: 47.65 Å against 51.53 Å.
        """
        from IMP.bff import mean_position_distance

        if not (self.points[:, 3].sum() > 0 and av.points[:, 3].sum() > 0):
            return float("nan")
        # The clouds are (n, 4) — xyz plus weight — and the kernel takes the
        # coordinates and the weights separately.
        return float(
            mean_position_distance(
                self.points[:, :3],
                av.points[:, :3],
                self.points[:, 3],
                av.points[:, 3],
            )
        )

    def dRDA(self, av, **kwargs) -> float:
        """Mean donor–acceptor distance ⟨R_DA⟩ (index 1: index 0 is R_mp)."""
        return float(self._pair_statistics(av, **kwargs)[1])

    def widthRDA(self, av, **kwargs) -> float:
        """Width (weighted standard deviation) of the D–A distance distribution."""
        distances, weights = self._pair_sample(av, **kwargs)
        w_sum = weights.sum()
        if w_sum == 0.0:
            return float("nan")
        mean = float(np.dot(distances, weights) / w_sum)
        variance = float(np.dot((distances - mean) ** 2, weights) / w_sum)
        return float(np.sqrt(max(variance, 0.0)))

    def dRDAE(self, av, forster_radius: float = 52.0, **kwargs) -> float:
        """FRET-averaged distance ⟨R_DA⟩_E."""
        return float(self._pair_statistics(av, forster_radius, **kwargs)[2])

    def pRDA(self, av, rda_axis=None, same_size: bool = True, **kwargs):
        """Distance distribution against a second accessible volume.

        The default axis is ``chisurf.core.fluorescence.rda_axis``, so every
        distribution in the application shares one distance grid. ``p[i]`` is
        the probability of the distances closest to ``axis[i]``: ChiSurf plots,
        averages and fits ``(p, axis)`` as a pair, so the axis holds the bins'
        centres, not their edges.

        With ``same_size=False`` the axis holds the bin edges, as in
        ``np.histogram``, and ``p`` is one element shorter.
        """
        from IMP.bff import histogram_rda

        import chisurf.core.fluorescence

        if rda_axis is None:
            rda_axis = chisurf.core.fluorescence.rda_axis
        axis = np.ascontiguousarray(rda_axis, dtype=np.float64)
        edges = axis
        if same_size:
            middle = 0.5 * (axis[1:] + axis[:-1])
            first = max(0.0, 1.5 * axis[0] - 0.5 * axis[1])
            edges = np.concatenate([[first], middle, [1.5 * axis[-1] - 0.5 * axis[-2]]])
        p = histogram_rda(
            np.ascontiguousarray(self.points, dtype=np.float64),
            np.ascontiguousarray(av.points, dtype=np.float64),
            edges,
        )
        return p, axis

    @property
    def Rmp(self) -> np.ndarray:
        """Mean position of the accessible volume."""
        weights = self.points[:, 3].copy()
        weights /= weights.sum()
        return np.average(self.points[:, [0, 1, 2]], weights=weights, axis=0)

    def __repr__(self) -> str:
        return "%s(%s, n_points=%d)" % (
            type(self).__name__,
            self.position_name or "?",
            len(self.points),
        )


class ACV(BasicAV):
    """An accessible volume split into a free and a *contact* part.

    A dye spends a disproportionate share of its time near the protein surface,
    so a uniform accessible volume over-weights the free region. The contact
    volume — voxels within ``slow_radius`` of a slow centre — is given
    ``contact_volume_trapped_fraction`` of the total weight.

    Examples
    --------
    >>> av = chisurf.core.structure.av.ACV(structure, residue_seq_number=18,
    ...                                    atom_name='CB',
    ...                                    contact_volume_trapped_fraction=0.5)
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._slow_centers = None
        self._slow_radius = None
        self._contact_density = None
        self._contact_volume_trapped_fraction = kwargs.get("contact_volume_trapped_fraction", 0.8)
        self.slow_centers = kwargs.get("slow_centers", "CB")
        self.slow_radius = kwargs.get("slow_radius", 10.0)
        self.update_density()

    @property
    def contact_volume_trapped_fraction(self) -> float:
        """Share of the total weight carried by the contact volume."""
        return self._contact_volume_trapped_fraction

    @contact_volume_trapped_fraction.setter
    def contact_volume_trapped_fraction(self, v: float):
        self._contact_volume_trapped_fraction = float(v)
        self.update_density()

    @property
    def slow_centers(self) -> np.ndarray:
        """Coordinates the contact volume is measured from."""
        return self._slow_centers

    @slow_centers.setter
    def slow_centers(self, v):
        if isinstance(v, str):
            atoms = self.atoms
            selection = (
                np.ones(atoms.shape[0], dtype=bool) if v == "all" else atoms["atom_name"] == v
            )
            v = atoms["xyz"][selection]
        self._slow_centers = np.ascontiguousarray(v, dtype=np.float64)

    @property
    def slow_radius(self) -> np.ndarray:
        """Radius around each slow centre counted as contact."""
        return self._slow_radius

    @slow_radius.setter
    def slow_radius(self, v):
        n = 1 if self._slow_centers is None else self._slow_centers.shape[0]
        if isinstance(v, (int, float)):
            self._slow_radius = np.ones(n, dtype=np.float64) * float(v)
        else:
            self._slow_radius = np.ascontiguousarray(v, dtype=np.float64)

    @property
    def contact_density(self):
        """The contact ("slow") part of the density grid."""
        return self._contact_density

    def update_density(self):
        """Re-split the volume into its free and contact parts."""
        if self._slow_centers is None or self._slow_radius is None:
            return
        from IMP.bff import split_contact_volume_masks

        ng = self.ng
        base = np.ascontiguousarray(self._base_density, dtype=np.float64)
        # Returns two **binary masks** — contact first, free second — not
        # weighted densities, so the base density is what gets partitioned.
        # The kernel wants its radius and centre arrays 2-D.
        contact_mask, free_mask = split_contact_volume_masks(
            base,
            float(self.dg),
            np.ascontiguousarray(self._slow_radius[:, None]),
            np.ascontiguousarray(self._slow_centers),
            np.ascontiguousarray(self.x0[None, :], dtype=np.float64),
        )
        contact = base * contact_mask.reshape(base.shape)
        free = base * free_mask.reshape(base.shape)

        weight = self._contact_volume_trapped_fraction
        contact_sum, free_sum = contact.sum(), free.sum()
        if contact_sum:
            contact = contact / contact_sum * weight
        if free_sum:
            free = free / free_sum * (1.0 - weight)
        self._contact_density = contact.reshape(ng, ng, ng)
        self._density = (free + contact).reshape(ng, ng, ng)
        self._points = None

    def update(self):
        self.update_density()
        self.update_points()


class DynamicAV(BasicAV):
    """An accessible volume carrying mobility, quenching and FRET fields.

    A thin binding of :class:`IMP.bff.DynamicAccessibleVolume` to ChiSurf's
    ``Structure``. The physics — the maps, the explicit solver for
    ``dp/dt = div(D grad p) - k p``, the equilibrium occupancy and the donor
    decay — is upstream's, with the three defects listed in the module
    docstring fixed on the way there.
    """

    def __init__(
        self,
        *args,
        diffusion_coefficient: float = 8.0,
        contact_distance: float = 3.5,
        slow_factor: float = 0.985,
        fluorescence_lifetime: float = 4.0,
        rC_electron_transfer: float = 1.5,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.diffusion_coefficient = diffusion_coefficient
        self.contact_distance = float(contact_distance) + max(
            self.radius1, self.radius2, self.radius3
        )
        self.slow_factor = slow_factor
        self.fluorescence_lifetime = fluorescence_lifetime
        self.rC_electron_transfer = rC_electron_transfer
        self._dynamic = None

    def _atom_view(self):
        """ChiSurf's atom array as an upstream ``ObstacleAtoms`` value."""
        from IMP.bff import ObstacleAtoms

        atoms = self.atoms
        view = ObstacleAtoms()
        view.chains = [str(c) for c in atoms["chain"]]
        view.res_ids = [int(r) for r in atoms["res_id"]]
        view.res_names = [str(r) for r in atoms["res_name"]]
        view.atom_names = [str(a) for a in atoms["atom_name"]]
        view.coords = [float(v) for v in np.asarray(atoms["xyz"]).ravel()]
        return view

    @property
    def dynamic(self):
        """The upstream model object, built on first use."""
        if self._dynamic is None:
            from IMP.bff import DynamicAccessibleVolume

            self._dynamic = DynamicAccessibleVolume(
                self._upstream_av,
                self._atom_view(),
                tau0=self.fluorescence_lifetime,
                probe_radius=min(self.radius1, self.radius2, self.radius3),
                free_diffusion=self.diffusion_coefficient,
                contact_distance=self.contact_distance,
                slow_factor=self.slow_factor,
            )
        return self._dynamic

    @property
    def diffusion_map(self):
        """Per-voxel diffusion coefficient (Å²/ns)."""
        return self.dynamic.get_diffusion_map()

    @property
    def quenching_rate_map(self):
        """Per-voxel decay rate (1/ns): intrinsic plus exponential PET."""
        return self.dynamic.get_quenching_rate_map()

    @property
    def fret_rate_map(self):
        """Per-voxel effective FRET rate, once an acceptor has been set."""
        return self.dynamic.get_fret_rate_map()

    @property
    def rate_map(self):
        """Total decay rate per voxel: quenching, plus FRET if set."""
        return self.dynamic.get_rate_map()

    @property
    def excited_state_map(self):
        """The equilibrium occupancy of the volume."""
        return self.dynamic.get_occupancy()

    def update_diffusion_map(self, **kwargs):
        return self.dynamic.update_diffusion_map(**kwargs)

    def update_quenching_map(self, quencher=None, **kwargs):
        """Build the PET quenching field against the protein.

        The default table is ChiSurf's ``structure.json`` ``Quencher`` block —
        ``{RESIDUE: {ATOM: [rate_constant (1/ns), contact_distance (Å)]}}``.
        The rate is the residue-specific number (Trp 2.8, His 1.2, …) and the
        shared 2.9 Å is the contact radius, mapped onto upstream's
        ``PETParameters``. Upstream's own curated tables
        (``reference_quenchers``, ``amino_acid_quenching_defaults``) are the
        alternative; a caller may also pass a ready ``PETParametersMap``.
        """
        from IMP.bff import PETParameters, PETParametersMap

        if quencher is None:
            quencher = chisurf.core.support.common.quencher
        if not isinstance(quencher, PETParametersMap):
            table = PETParametersMap()
            for res, atoms in quencher.items():
                for _atom, pair in atoms.items():
                    rate_constant, contact_distance = pair
                    table[str(res)] = PETParameters(
                        comp_id=str(res),
                        rate_constant=float(rate_constant),
                        contact_distance=float(contact_distance),
                    )
            quencher = table
        return self.dynamic.update_quenching_map(quencher, rC=self.rC_electron_transfer)

    def update_fret_map(self, acceptor, forster_radius: float = 52.0, **kwargs):
        """Build the FRET field against an acceptor volume.

        The donor's radiative rate comes from ``tau0``. ChiSurf used to read it
        out of the ``foerster_radius`` keyword by a copy-paste slip
        (``kf = kwargs.get('foerster_radius', 1./tau0)``), so passing a Förster
        radius set the radiative rate to it as well.
        """
        return self.dynamic.update_fret_map(
            acceptor.dynamic if isinstance(acceptor, DynamicAV) else acceptor,
            forster_radius=forster_radius,
            **kwargs,
        )

    def update_equilibrium(self, **kwargs):
        """Relax the density to its equilibrium occupancy.

        This is what turns a uniform accessible volume into an *occupancy*: with
        a position-dependent diffusion coefficient the dye dwells where it moves
        slowly, and the stationary distribution is not flat. Upstream needs the
        diffusion field in place before the relaxation runs, so make sure of it.
        """
        self.update_diffusion_map()
        self.dynamic.update_occupancy()
        occupancy = self.excited_state_map
        self._density = occupancy
        self._points = None
        return occupancy

    def get_donor_only_decay(
        self,
        t_max: float | None = None,
        t_step: float = 0.004,
        n_out: int | None = None,
        n_it: int | None = None,
        **kwargs,
    ):
        """Integrate the donor decay on the grid.

        :param t_step: integration step in ns; upstream's default 0.004.
        :param n_it: number of integration steps; ``t_max = n_it * t_step``
            when ``t_max`` is not given (the spell the AV-decay model uses).
        :param n_out: number of reported samples, default enough for ``t_max``.

        :returns: ``(time, fluorescence, density)`` — the time axis in ns, the
            surviving excited-state fraction, and the final density.
        """
        if n_it is not None:
            t_max = n_it * t_step
        if t_max is None:
            t_max = 50.0
        if n_out is None:
            n_out = int(t_max / t_step) + 1
        result = self.dynamic.donor_decay(float(t_max), float(t_step), int(n_out))
        return (
            np.asarray(result.get_time()),
            np.asarray(result.get_fluorescence()),
            np.asarray(result.get_density()),
        )

    @property
    def donor_only_fluorescence(self):
        """``(time, fluorescence)`` of the donor-only decay."""
        time, fluorescence, _density = self.get_donor_only_decay()
        return time, fluorescence
