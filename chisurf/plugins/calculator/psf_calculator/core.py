"""Point-spread-function model behind the PSF calculator.

The optics live in tttrlib (``CLSMSuperRes.psf_volume``); this module holds the
parameters, caches results and reports what was computed.
"""

from __future__ import annotations

import pathlib

import numpy as np

_VIEW_JSON = pathlib.Path(__file__).with_name("psf_calculator.view.json")


class PSFModel:
    """Parameters of a point-spread function, and the volume they produce."""

    #: aperture quadrature per quality setting. The vectorial integral is the
    #: expensive part, so the preview trades accuracy for interactivity.
    N_THETA = {"preview": 60, "full": 300}

    def view_spec(self):
        """Resolve AutoForm's view spec from the authored view.json."""
        from chisurf.core.dataspec import load_view_spec

        return load_view_spec(_VIEW_JSON)

    def __init__(self):
        self.na = 1.4
        self.n_immersion = 1.518
        self.wavelength_nm = 520.0
        self.model = "vectorial"
        self.polarization = "circular"
        self.angle_deg = 0.0
        self.nxy = 48
        self.nz = 21
        self.pixel_size_nm = 30.0
        self.z_step_nm = 100.0
        self.quality = "preview"
        self.threshold = 0.02
        self.gamma = 0.6
        self.colormap = "magma"
        self.show_polarization = True

        self._volume = None
        self._key = None

    # -- the parameters that change the physics, as a cache key --------------
    def _compute_key(self):
        return (
            self.na,
            self.n_immersion,
            self.wavelength_nm,
            self.model,
            self.polarization,
            self.angle_deg,
            self.nxy,
            self.nz,
            self.pixel_size_nm,
            self.z_step_nm,
            self.quality,
        )

    @property
    def is_stale(self) -> bool:
        """True when the parameters have moved since the last computation."""
        return self._key != self._compute_key()

    @property
    def volume(self):
        """The last computed ``(nz, ny, nx)`` volume, or None."""
        return self._volume

    def compute(self):
        """Compute the volume. Slow for the vectorial model -- run off-thread."""
        import tttrlib

        key = self._compute_key()
        volume = tttrlib.CLSMSuperRes.psf_volume(
            (int(self.nz), int(self.nxy), int(self.nxy)),
            na=float(self.na),
            wavelength_nm=float(self.wavelength_nm),
            pixel_size_nm=float(self.pixel_size_nm),
            z_step_nm=float(self.z_step_nm),
            n_immersion=float(self.n_immersion),
            polarization=self.polarization,
            angle_deg=float(self.angle_deg),
            model=self.model,
            n_theta=self.N_THETA.get(self.quality, 120),
        )
        self._volume, self._key = volume, key
        return volume

    def polarization_segments(self, n_ring: int = 12, radius_frac: float = 0.38):
        """The pupil polarization state, as line segments for the 3-D overlay.

        Drawn on a ring above the focus, one stroke per sampled pupil point,
        each along the local electric-field direction. It answers the question
        the volume alone cannot: *which* state produced this focus.

        Returns ``(n, 2, 3)`` in voxel coordinates, or None when the model has
        no polarization (the scalar and Gaussian models ignore it).
        """
        import numpy as np

        if self._volume is None or self.model != "vectorial":
            return None

        nz, ny, nx = self._volume.shape
        r = radius_frac * min(nx, ny)
        cx, cy = nx / 2.0, ny / 2.0
        z = nz * 0.92  # a plane above the focus
        half = 0.10 * min(nx, ny)

        phi = np.linspace(0.0, 2.0 * np.pi, n_ring, endpoint=False)
        px, py = cx + r * np.cos(phi), cy + r * np.sin(phi)

        pol = self.polarization
        if pol in ("x", "y", "linear"):
            angle = {"x": 0.0, "y": np.pi / 2.0}.get(pol, np.deg2rad(self.angle_deg))
            ux, uy = np.full_like(phi, np.cos(angle)), np.full_like(phi, np.sin(angle))
        elif pol == "radial":
            ux, uy = np.cos(phi), np.sin(phi)
        elif pol == "azimuthal":
            ux, uy = -np.sin(phi), np.cos(phi)
        else:
            # circular and unpolarized have no fixed direction; show the ring
            # itself, which is what "no preferred axis" looks like
            ux, uy = -np.sin(phi), np.cos(phi)

        seg = np.empty((len(phi), 2, 3))
        seg[:, 0, 0], seg[:, 0, 1] = px - half * ux, py - half * uy
        seg[:, 1, 0], seg[:, 1, 1] = px + half * ux, py + half * uy
        seg[:, :, 2] = z
        return seg

    # -- export --------------------------------------------------------------
    def save(self, path) -> pathlib.Path:
        """Write the computed volume to ``path``; the suffix picks the format.

        ``.npy`` keeps full float precision and nothing else; ``.tif``/``.tiff``
        writes an ImageJ-readable stack carrying the voxel size, so the file
        opens with a correct scale bar instead of counting pixels.

        Parameters
        ----------
        path : str or pathlib.Path
            Destination. A missing or unknown suffix is treated as ``.npy``.

        Returns
        -------
        pathlib.Path
            The path actually written.

        Raises
        ------
        RuntimeError
            If no volume has been computed yet.
        """
        if self._volume is None:
            raise RuntimeError("No PSF has been computed yet.")
        path = pathlib.Path(path)
        if path.suffix.lower() in (".tif", ".tiff"):
            return self._save_tiff(path)
        if path.suffix.lower() != ".npy":
            path = path.with_suffix(".npy")
        np.save(path, self._volume)
        return path

    def _save_tiff(self, path: pathlib.Path) -> pathlib.Path:
        """Write an ImageJ hyperstack with the voxel size in its metadata."""
        from chisurf.plugins.core.formats.image import imwrite

        # ImageJ reads x/y spacing from the TIFF resolution tags (in
        # ``unit`` per pixel, hence the reciprocal) and z from the
        # description. Micrometres, because that is what ImageJ calls "micron".
        px_um = float(self.pixel_size_nm) / 1000.0
        z_um = float(self.z_step_nm) / 1000.0
        imwrite(
            path,
            np.asarray(self._volume, dtype=np.float32),
            axes="ZYX",
            resolution=(1.0 / px_um, 1.0 / px_um),
            metadata={"spacing": z_um, "unit": "um"},
        )
        return path

    def export_basename(self) -> str:
        """A filename that records the optics, so exports do not collide."""
        pol = str(self.polarization).lower().replace(" ", "-")
        return (
            f"psf_{self.model}_NA{self.na:g}_n{self.n_immersion:g}_{self.wavelength_nm:g}nm_{pol}"
        )

    # -- reporting -----------------------------------------------------------
    def summary_text(self) -> str:
        """Peak position and the measured widths, for the info panel."""
        if self._volume is None:
            return "Not computed yet."
        vol = self._volume
        nz, ny, nx = vol.shape
        lateral = self._fwhm(vol[nz // 2][ny // 2], self.pixel_size_nm)
        axial = self._fwhm(vol[:, ny // 2, nx // 2], self.z_step_nm)
        scalar = 0.51 * self.wavelength_nm / self.na
        # The info section renders markdown, where a lone newline is a space --
        # a list keeps the numbers on separate lines.
        return (
            f"- volume **{nz} x {ny} x {nx}** "
            f"({self.pixel_size_nm:.0f} nm px, {self.z_step_nm:.0f} nm z)\n"
            f"- lateral FWHM **{lateral:.0f} nm**\n"
            f"- axial FWHM **{axial:.0f} nm**\n"
            f"- scalar 0.51 λ/NA = {scalar:.0f} nm "
            f"(lateral / scalar = {lateral / scalar:.2f})" + self.known_error()
        )

    def known_error(self) -> str:
        """What tttrlib computes wrongly for the chosen optics, as a line of the summary."""
        if self.model == "vectorial" and self.polarization == "radial":
            return (
                "\n- **Radial is too narrow here:** the longitudinal field counts double. "
                "At NA 1.4 the lateral FWHM is about 241 nm, not 181 nm."
            )
        if self.model == "gaussian":
            return (
                "\n- **The Gaussian is about 4 x too short along z.** Its lateral profile is right."
            )
        return ""

    @staticmethod
    def _fwhm(profile, step_nm) -> float:
        """Full width at half maximum of a 1-D profile, in nanometres."""
        profile = np.asarray(profile, dtype=float)
        if profile.max() <= 0:
            return float("nan")
        half = profile.max() / 2.0
        above = np.nonzero(profile >= half)[0]
        if above.size < 2:
            return float("nan")
        first, last = int(above[0]), int(above[-1])

        # Counting samples above half-max quantizes the width to the sampling
        # step and always understates it -- at 30 nm pixels an Airy PSF came out
        # 150 nm wide whatever the grid size, a fixed 21 % below 0.51 lambda/NA.
        # Interpolate each crossing to where the profile actually passes half.
        def _crossing(inside: int, outside: int) -> float:
            """Fractional index where the segment inside->outside crosses half."""
            if outside < 0 or outside >= profile.size:
                return float(inside)  # profile leaves the frame
            span = profile[inside] - profile[outside]
            if span <= 0:
                return float(inside)
            return inside + (profile[inside] - half) / span * (outside - inside)

        left = _crossing(first, first - 1)
        right = _crossing(last, last + 1)
        return float((right - left) * step_nm)
