"""Synthetic confocal (CLSM) molecule images for testing and demos.

Builds a raster-scanned CLSM image of immobile single molecules with known
fluorescence lifetimes using tttrlib's photon simulator (``SimEngine`` /
``SimScanner``): each molecule is a bright immobile fluorophore whose micro-time
decay is a mono-exponential convolved with a Gaussian IRF.  The returned
:class:`SimulatedImage` bundles the photon stream, the reconstructed
``CLSMImage`` and the ground truth, so the molecule-wise MLE pipeline (or an
image browser) can be exercised end-to-end headlessly and checked against the
lifetimes that went in.

tttrlib is imported lazily; :func:`have_simulator` reports whether the simulator
build is present so callers/tests can skip cleanly.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from typing import Any

import numpy as np

# Re-exported so importers of this module keep their name; the check itself is
# shared, because four copies of "is the simulator there?" is four places for the
# answer to differ.
from chisurf.core.fluorescence.simulation import have_simulator  # noqa: F401


@dataclasses.dataclass
class Molecule:
    """A single simulated molecule.

    Parameters
    ----------
    ix, iy : int
        Pixel coordinates of the molecule in the image grid.
    tau : float
        Mono-exponential fluorescence lifetime (ns).
    """

    ix: int
    iy: int
    tau: float


@dataclasses.dataclass
class SimulatedImage:
    """A simulated CLSM molecule image with ground truth.

    Attributes
    ----------
    tttr : tttrlib.TTTR
        The marker-annotated photon stream.
    clsm : tttrlib.CLSMImage
        The reconstructed confocal image (filled on channel 0).
    molecules : list of Molecule
        The ground-truth molecules (positions + lifetimes) that were simulated.
    irf : numpy.ndarray
        The Gaussian IRF kernel (length ``n_micro``) used both to convolve the
        simulated decays and — via :meth:`vv_vh_irf` — to fit them.
    n_pixel : int
        Image side length (pixels).
    pixel_size : float
        Pixel size (µm).
    n_micro : int
        Number of micro-time channels.
    dt : float
        Micro-time channel width (ns).
    laser_period : float
        Excitation period (ns).
    """

    tttr: Any
    clsm: Any
    molecules: list[Molecule]
    irf: np.ndarray
    n_pixel: int
    pixel_size: float
    n_micro: int
    dt: float
    laser_period: float

    def vv_vh_irf(self) -> np.ndarray:
        """Return the area-normalised IRF in VV/VH layout (``2 * n_micro``)."""
        norm = self.irf / self.irf.sum() if self.irf.sum() > 0 else self.irf
        return np.concatenate([norm, norm])

    @property
    def intensity(self) -> np.ndarray:
        """The 2-D total-intensity image (sum over frames)."""
        return np.asarray(self.clsm.intensity).sum(axis=0)

    @property
    def true_taus(self) -> list[float]:
        """Ground-truth lifetimes in molecule order."""
        return [m.tau for m in self.molecules]


def _coerce_molecules(molecules) -> list[Molecule]:
    out: list[Molecule] = []
    for m in molecules:
        if isinstance(m, Molecule):
            out.append(m)
        elif isinstance(m, dict):
            out.append(Molecule(int(m["ix"]), int(m["iy"]), float(m["tau"])))
        else:  # (ix, iy, tau) tuple
            ix, iy, tau = m
            out.append(Molecule(int(ix), int(iy), float(tau)))
    return out


def simulate_clsm_molecules(
    molecules: Sequence,
    *,
    n_pixel: int = 32,
    pixel_size: float = 0.5,
    n_micro: int = 256,
    dt: float = 0.032,
    irf_center: float = 10.0,
    irf_sigma: float = 1.6,
    brightness: float = 3000.0,
    dwell: float = 0.12,
    psf_w0: float = 0.3,
) -> SimulatedImage:
    """Simulate a raster-scanned CLSM image of immobile molecules.

    Parameters
    ----------
    molecules : sequence
        The molecules to place, each a :class:`Molecule`, a ``{"ix","iy","tau"}``
        mapping, or an ``(ix, iy, tau)`` tuple.  Molecules sharing a lifetime
        share a simulated species.
    n_pixel : int, optional
        Image side length (pixels).
    pixel_size : float, optional
        Pixel size (µm).
    n_micro : int, optional
        Number of micro-time channels.
    dt : float, optional
        Micro-time channel width (ns); the excitation period is ``n_micro * dt``.
    irf_center, irf_sigma : float, optional
        Centre and width (micro-time channels) of the Gaussian IRF convolved into
        every decay (and used for fitting via :meth:`SimulatedImage.vv_vh_irf`).
    brightness : float, optional
        Per-molecule peak brightness (simulator ``q``).
    dwell : float, optional
        Per-pixel dwell time (simulator macro-time units).
    psf_w0 : float, optional
        Lateral ``1/e²`` radius of the excitation PSF (µm).

    Returns
    -------
    SimulatedImage

    Raises
    ------
    RuntimeError
        If tttrlib's photon simulator is unavailable (see :func:`have_simulator`).
    """
    import tttrlib

    if not hasattr(tttrlib, "SimEngine"):
        raise RuntimeError("tttrlib was built without the photon simulator (SimEngine)")

    mols = _coerce_molecules(molecules)
    taus = sorted({m.tau for m in mols})
    laser_period = n_micro * dt
    irf = _gaussian_irf(n_micro, irf_center, irf_sigma)

    sample = tttrlib.SimSystem()
    for tau in taus:
        sample.add_species(_lifetime_species(tttrlib, tau, irf, dt, [float(brightness)]))
    n_sp = len(taus)
    sample.set_rate_matrices([0.0] * n_sp * n_sp, [0.0] * n_sp * n_sp)
    sample.set_background([0.0])
    for m in mols:
        sample.add_fluorophore(m.ix * pixel_size, m.iy * pixel_size, 0.0, taus.index(m.tau), False)

    tttr, clsm = _run_scan(
        tttrlib,
        sample,
        n_channels=1,
        n_pixel=n_pixel,
        pixel_size=pixel_size,
        n_micro=n_micro,
        dt=dt,
        dwell=dwell,
        psf_w0=psf_w0,
        fill_channels=[0],
    )
    return SimulatedImage(
        tttr=tttr,
        clsm=clsm,
        molecules=mols,
        irf=irf,
        n_pixel=n_pixel,
        pixel_size=pixel_size,
        n_micro=n_micro,
        dt=dt,
        laser_period=laser_period,
    )


@dataclasses.dataclass
class Blob:
    """One simulated object in a mixture, with the truth it was made from.

    Parameters
    ----------
    ix, iy : int
        Pixel coordinates in the scan grid.
    tau : float
        Fluorescence lifetime (ns).
    r0 : float
        Fundamental anisotropy, from -0.2 to 0.4. Non-zero is what makes the
        VV and VH channels differ at all — with ``r0 = 0`` the two decays
        are the same curve and a VV/VH fit has nothing to work with.
    rho : float
        Rotational correlation time (ns). ``0`` stands for a dye that does not
        rotate while it is excited: the anisotropy stays at ``r0``.
    brightness : float
        Emission rate, the mean of the two channels (simulator ``q``). The
        anisotropy shares it between them and leaves the sum as it is.
    """

    ix: int
    iy: int
    tau: float
    r0: float = 0.38
    rho: float = 0.0
    brightness: float = 3000.0


@dataclasses.dataclass
class SimulatedMixture:
    """A polarisation-resolved CLSM scan of blobs with different lifetimes.

    The test set the segmentation and the region-wise fit are both aimed at:
    one field, several objects, each with its *own* lifetime, and photons split
    over a VV and a VH detector so a VV/VH estimator has the
    two channels it expects.

    Attributes
    ----------
    tttr : tttrlib.TTTR
        The marker-annotated photon stream, two routing channels.
    clsm : tttrlib.CLSMImage
        The reconstructed image, filled on both channels.
    blobs : list of Blob
        Ground truth, in the order the blobs were placed.
    irf : numpy.ndarray
        The IRF pattern each decay was convolved with (length ``n_micro``).
    n_pixel, n_micro : int
    dt, laser_period : float
    """

    tttr: Any
    clsm: Any
    blobs: list
    irf: np.ndarray
    n_pixel: int
    pixel_size: float
    n_micro: int
    dt: float
    laser_period: float

    def vv_vh_irf(self) -> np.ndarray:
        """Return the area-normalised IRF in VV/VH layout (``2 * n_micro``)."""
        norm = self.irf / self.irf.sum() if self.irf.sum() > 0 else self.irf
        return np.concatenate([norm, norm])

    @property
    def intensity(self) -> np.ndarray:
        """Total-intensity image over both channels and every frame."""
        return np.asarray(self.clsm.intensity).sum(axis=0)

    @property
    def true_taus(self) -> list:
        """Ground-truth lifetimes, in blob order."""
        return [b.tau for b in self.blobs]


def simulate_molecule_mixture(
    blobs: Sequence,
    *,
    n_pixel: int = 48,
    pixel_size: float = 0.5,
    n_micro: int = 128,
    dt: float = 0.064,
    irf_center: float = 10.0,
    irf_sigma: float = 1.5,
    dwell: float = 0.12,
    psf_w0: float = 0.3,
    seed: int = 1,
) -> SimulatedMixture:
    """Simulate a field of blobs with different lifetimes, VV/VH resolved.

    Each blob becomes its own species, so lifetimes need not be shared and the
    ground truth is per object rather than per field. Photons land in two
    routing channels — ``0`` parallel, ``1`` perpendicular. Each blob stands for
    many dyes that point in all directions: the anisotropy
    ``r(t) = r0·exp(-t/rho)`` gives the channels their decays and their shares of
    the photons (:func:`_polarised_species`).

    Parameters
    ----------
    blobs : sequence
        :class:`Blob` instances, ``{"ix","iy","tau",…}`` mappings, or
        ``(ix, iy, tau)`` tuples.
    n_pixel : int
        Scan grid side.
    pixel_size : float
        Pixel size (µm).
    n_micro : int
        Micro-time channels per detector.
    dt : float
        Micro-time channel width (ns); the excitation period is ``n_micro * dt``.
    irf_center, irf_sigma : float
        Centre and width of the Gaussian IRF, in micro-time channels.
    dwell : float
        Per-pixel dwell (macro-time units).
    psf_w0 : float
        Excitation PSF ``1/e²`` radius (µm).
    seed : int
        Simulator seed. **Set, not left to chance**: a test set that differs
        between runs cannot be a fixture, and a fit that recovers the truth
        only sometimes is not evidence of anything.

    Returns
    -------
    SimulatedMixture

    Raises
    ------
    RuntimeError
        If tttrlib was built without the photon simulator.
    """
    import tttrlib

    if not hasattr(tttrlib, "SimEngine"):
        raise RuntimeError("tttrlib was built without the photon simulator (SimEngine)")

    items = _coerce_blobs(blobs)
    laser_period = n_micro * dt
    irf = _gaussian_irf(n_micro, irf_center, irf_sigma)

    sample = tttrlib.SimSystem()
    index = 0
    for blob in items:
        # Species of its own for every blob, so two blobs may share a lifetime without
        # sharing an identity — and so the truth is per object.
        for species in _polarised_species(tttrlib, blob, irf, dt):
            sample.add_species(species)
            sample.add_fluorophore(blob.ix * pixel_size, blob.iy * pixel_size, 0.0, index, False)
            index += 1

    sample.set_rate_matrices([0.0] * index * index, [0.0] * index * index)
    sample.set_background([0.0, 0.0])

    tttr, clsm = _run_scan(
        tttrlib,
        sample,
        n_channels=2,
        n_pixel=n_pixel,
        pixel_size=pixel_size,
        n_micro=n_micro,
        dt=dt,
        dwell=dwell,
        psf_w0=psf_w0,
        fill_channels=[0, 1],
        seed=int(seed),
    )
    return SimulatedMixture(
        tttr=tttr,
        clsm=clsm,
        blobs=items,
        irf=irf,
        n_pixel=n_pixel,
        pixel_size=pixel_size,
        n_micro=n_micro,
        dt=dt,
        laser_period=laser_period,
    )


def simulate_irf_measurement(
    *,
    n_pixel: int = 16,
    pixel_size: float = 0.5,
    n_micro: int = 128,
    dt: float = 0.064,
    irf_center: float = 10.0,
    irf_sigma: float = 1.5,
    dwell: float = 0.4,
    psf_w0: float = 0.3,
    brightness: float = 6000.0,
    seed: int = 2,
) -> SimulatedMixture:
    """Simulate the IRF measurement that belongs to a mixture.

    A scatterer, which is what an IRF measurement is: the same optics and the
    same detectors, with a lifetime short enough that what comes back is the
    instrument response and not a decay. Simulated rather than synthesised so
    it carries the same Poisson noise, the same two channels and the same
    micro-time axis as the sample it will be fitted against — an analytic IRF
    is noiseless, and a fit given a noiseless IRF and noisy data is being
    handed an advantage no measurement provides.

    Parameters
    ----------
    n_pixel, pixel_size, n_micro, dt, irf_center, irf_sigma, dwell, psf_w0 : ...
        As for :func:`simulate_molecule_mixture`; keep the micro-time axis and
        the optics identical to the sample's or the fit is comparing two
        different instruments.
    brightness : float
        Emission rate of the scatterer.
    seed : int
        Simulator seed; different from the sample's, or the two measurements
        share their noise.

    Returns
    -------
    SimulatedMixture
        With one central "blob" whose lifetime is negligible.
    """
    scatterer = Blob(ix=n_pixel // 2, iy=n_pixel // 2, tau=0.001, r0=0.0, brightness=brightness)
    return simulate_molecule_mixture(
        [scatterer],
        n_pixel=n_pixel,
        pixel_size=pixel_size,
        n_micro=n_micro,
        dt=dt,
        irf_center=irf_center,
        irf_sigma=irf_sigma,
        dwell=dwell,
        psf_w0=psf_w0,
        seed=seed,
    )


def clsm_from_scan(tttr, n_pixel: int, channels=(0, 1)):
    """Rebuild the scanned image from a stream that came back off disk.

    The marker layout is the scanner's, not something a reader can infer: the
    simulator writes frame/line/pixel markers on specific channels, and
    ``CLSMImage``'s auto-detection does not find them in a written PTU — it
    returns a ``(1, 0)`` image and zero photons, which looks like an empty
    measurement rather than a misread one. Reconstructing through the same
    settings the scan used is the whole fix, and it belongs here so that a
    fixture and the code that made it cannot drift apart.

    Parameters
    ----------
    tttr : tttrlib.TTTR
        The stream, freshly opened from a file or still in memory.
    n_pixel : int
        Scan grid side, as simulated.
    channels : sequence of int
        Routing channels to fill.

    Returns
    -------
    tttrlib.CLSMImage
    """
    import tttrlib

    clsm = tttrlib.CLSMImage(
        tttr_data=tttr,
        marker_frame_start=[4],
        marker_line_start=1,
        marker_line_stop=2,
        n_pixel_per_line=int(n_pixel),
        use_pixel_markers=True,
        marker_pixel=8,
        settings={"n_lines": int(n_pixel)},
    )
    clsm.fill(tttr, channels=list(channels))
    return clsm


def clsm_from_file(tttr, path, channels=(0, 1)):
    """Reconstruct a stream using declared scanner metadata when available.

    The simulated raster producer writes its marker convention and square grid
    in the adjacent JSON sidecar. Only that recognized producer selects the
    explicit scanner; ordinary measurements retain tttrlib auto-detection.

    Parameters
    ----------
    tttr : tttrlib.TTTR
        The stream opened from *path*.
    path : str or pathlib.Path
        Measurement path; the scanner declaration is in its ``.json`` sidecar.
    channels : sequence of int
        Routing channels to fill.

    Returns
    -------
    tttrlib.CLSMImage
        Image reconstructed and filled from the actual stream.

    Raises
    ------
    ValueError
        A recognized simulated raster declares an invalid scan grid.
    """
    import json
    import pathlib

    import tttrlib

    sidecar = pathlib.Path(path).with_suffix(".json")
    layout = {}
    try:
        payload = json.loads(sidecar.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            layout = payload.get("scan_layout", {})
    except (OSError, ValueError):
        pass
    if isinstance(layout, dict) and layout.get("kind") == "chisurf-simulated-raster":
        pixels = layout.get("n_pixel_per_line")
        if isinstance(pixels, bool) or not isinstance(pixels, int) or pixels <= 0:
            raise ValueError("The simulated scanner grid must be a positive integer.")
        return clsm_from_scan(tttr, pixels, channels=channels)
    return tttrlib.CLSMImage(tttr, channels=list(channels), fill=True)


def write_mixture_ptu(sim, path) -> str:
    """Write a simulated scan out as a PTU.

    PTU because it is what the writer supports for a stream built in memory:
    the PTO writer has no header support for one, so the ordinary route to a
    container is a vendor file first and ``Measurement.create`` after. See
    ``okf/references/known-issues.md``.

    Parameters
    ----------
    sim : SimulatedMixture
        The simulated scan to persist.
    path : str or pathlib.Path
        Where to write it.

    Returns
    -------
    str
        The path written.

    Raises
    ------
    ValueError
        If the scan uses more micro-time channels than a PTU holds (32768).
    OSError
        If the file could not be written completely.
    """
    import pathlib

    from chisurf.plugins.core.formats.staging import save_tttr

    target = pathlib.Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    # A reconstructed array stream can carry placeholder metadata; the
    # simulation declares its microtime width in ns and the header uses seconds.
    sim.tttr.header.set_number_of_micro_time_channels(int(sim.n_micro))
    sim.tttr.header.set_micro_time_resolution(float(sim.dt) * 1e-9)
    save_tttr(sim.tttr, target, "PTU")
    return str(target)


def _coerce_blobs(blobs) -> list:
    """Return *blobs* as :class:`Blob` instances."""
    out = []
    for item in blobs:
        if isinstance(item, Blob):
            out.append(item)
        elif isinstance(item, dict):
            out.append(Blob(**item))
        else:
            ix, iy, tau = item
            out.append(Blob(int(ix), int(iy), float(tau)))
    return out


@dataclasses.dataclass
class DiffusionScan:
    """A raster scan of a freely diffusing population, with its ground truth.

    Attributes
    ----------
    images : numpy.ndarray
        ``(n_frames, n_pixel, n_pixel)`` photon counts per pixel.
    diffusion_coefficient : float
        The ``D`` that was simulated, in um^2/s.
    pixel_time, line_time, frame_time : float
        Scanner timing in **seconds**, as the correlation model needs it.
    pixel_size, w_r, w_z : float
        Geometry in um.
    n_photons : int
        Photons in the scan (markers excluded).
    """

    images: np.ndarray
    diffusion_coefficient: float
    pixel_time: float
    line_time: float
    frame_time: float
    pixel_size: float
    w_r: float
    w_z: float
    n_photons: int = 0

    def to_dict(self) -> dict:
        """Return the ground truth as JSON-compatible values."""
        return {
            "diffusion_coefficient": float(self.diffusion_coefficient),
            "pixel_time": float(self.pixel_time),
            "line_time": float(self.line_time),
            "frame_time": float(self.frame_time),
            "pixel_size": float(self.pixel_size),
            "w_r": float(self.w_r),
            "w_z": float(self.w_z),
            "shape": [int(v) for v in self.images.shape],
            "n_photons": int(self.n_photons),
        }


def simulate_clsm_diffusion(
    diffusion_coefficient: float = 1.0,
    *,
    n_pixel: int = 64,
    n_frames: int = 30,
    pixel_size: float = 0.05,
    pixel_time: float = 2e-05,
    w_r: float = 0.25,
    w_z: float = 1.0,
    n_molecules: float = 400.0,
    brightness: float = 2e06,
    box_xy: float = 0.0,
    box_z: float = 4.0,
    windows_per_pixel: int = 1,
    seed: int = 1,
    flow: Any = None,
    barrier: Any = None,
    n_lines: int | None = None,
) -> DiffusionScan:
    """Raster-scan a freely **diffusing** population, for RICS and friends.

    The companion to :func:`simulate_clsm_molecules`, which places *immobile*
    emitters at known pixels for lifetime imaging. This one is the opposite
    experiment: no molecule has a fixed position, and the observable is how far
    the sample decorrelates between one pixel and the next -- which is exactly
    what raster image correlation spectroscopy measures.

    Three things have to be right for the scan to carry a diffusion
    coefficient at all, and each of them is silently wrong in the obvious
    implementation:

    **Real seconds, not scanner units.** The integrator step is set to
    ``pixel_time / windows_per_pixel``, so the beam spends the dwell on each
    pixel *and* a molecule takes a Brownian step of ``sqrt(2 D dt)`` over the
    same interval. An immobile simulation does not care what the time unit
    means; a diffusing one is nothing but the time unit.

    **Mobile molecules.** ``add_fluorophore`` takes ``mobile=False`` by
    default, and an immobile molecule ignores ``D`` entirely -- the images then
    come out **bit-identical** for every diffusion coefficient, which looks like
    a working simulation until you compare two of them.

    **An open volume.** A fixed set of emitters diffuses out of the box and
    dies, so the concentration falls through the acquisition and the sample is
    not stationary -- the one assumption every correlation analysis makes. A
    population (surface-flux injection) is replenished at the boundary and
    stays stationary.

    Neighbouring pixels and lines
    -----------------------------
    The excitation of each molecule is evaluated at its offset **from the
    current beam position**, so a molecule sitting in a neighbouring pixel -- or
    in a line that has not been scanned yet -- is excited exactly as the
    point-spread function says it should be. That is not a detail: with a 250 nm
    waist and 50 nm pixels, **92 % of the excitation comes from beyond one
    pixel** and 48 % from beyond three, so a simulation that only lit the pixel
    under the beam would be wrong by more than it was right. Contributions fall
    to 0.6 % beyond eight pixels, which is why a grid four waists wide is ample.

    .. warning::

       Do **not** enable the simulator's ``per_molecule_skip`` ("coasting")
       optimisation for a scan. It decides a molecule is too far from the focus
       to matter and fast-forwards it, which is sound for a *stationary* focus
       and wrong here: the beam moves **to** the molecule, so the molecules it
       skips are precisely the ones about to be scanned. Measured on this
       simulation it loses 91 % of the photons (11.9 to 1.1 counts per pixel)
       and shifts the fast/slow correlation asymmetry from 0.91 to 0.77.

    Parameters
    ----------
    diffusion_coefficient : float
        ``D`` in um^2/s.
    n_pixel : int
        Image side length in pixels (square).
    n_frames : int
        Number of frames scanned.
    pixel_size : float
        Pixel size in um. It should sample the waist several times over.
    pixel_time : float
        Pixel dwell in **seconds**.
    w_r, w_z : float
        Lateral and axial ``1/e^2`` waists of the focus in um.
    n_molecules : float
        Expected number of molecules in the box (not in the focus).
    brightness : float
        Peak photon rate of one molecule at the focus centre, per second.
    box_xy : float
        Box radius in um; ``0`` picks a radius comfortably beyond the scanned
        field, which it must be, or molecules cannot enter from outside it.
    box_z : float
        Axial box extent in um.
    windows_per_pixel : int
        Integrator steps per pixel. ``1`` samples diffusion at the pixel rate,
        which is all the scan can resolve; raise it only to check that the
        answer does not depend on it.
    seed : int
        Random seed.
    flow : tttrlib.SimVectorGrid or dict or None, optional
        A flow field for advective transport. ``None`` (default) disables flow.
        Pass a :class:`tttrlib.SimVectorGrid` directly, or a dict with keys
        ``type`` (``"uniform"``, ``"poiseuille"``, ``"rotation"``) and
        velocity parameters in **µm/s** (internal conversion to the simulator's
        macro-time unit is automatic).
    barrier : tttrlib.SimGrid or numpy.ndarray or None, optional
        An occlusion mask (0 = unobstructed, 1 = fully blocked). ``None``
        disables barriers. Pass a :class:`tttrlib.SimGrid` directly, or a 2-D
        ``(nz, ny)`` or 3-D ``(nz, ny, nx)`` numpy array. A 2-D mask is
        extruded along x. The barrier is sampled at the simulation box
        resolution.
    n_lines : int or None, optional
        Number of scan lines per frame. ``None`` (default) matches *n_pixel*.
        Pass ``1`` for a single-line kymograph.

    Returns
    -------
    DiffusionScan

    Raises
    ------
    RuntimeError
        If tttrlib's photon simulator is unavailable.
    ValueError
        If a setting cannot produce a usable scan.
    """
    import tttrlib

    if not hasattr(tttrlib, "SimEngine"):
        raise RuntimeError("tttrlib was built without the photon simulator (SimEngine)")
    if diffusion_coefficient < 0.0:
        raise ValueError("the diffusion coefficient cannot be negative")
    if pixel_time <= 0.0:
        raise ValueError("the pixel dwell must be a positive number of seconds")
    windows_per_pixel = max(int(windows_per_pixel), 1)

    scanned = n_pixel * pixel_size
    if box_xy <= 0.0:
        # The focus must be able to see molecules that were never scanned, so
        # the box has to reach past the corner of the field plus a few waists.
        box_xy = 0.5 * scanned * np.sqrt(2.0) + 4.0 * w_r
    window_dt = float(pixel_time) / windows_per_pixel

    sample = tttrlib.SimSystem()
    species = tttrlib.SimSpecies()
    species.D = float(diffusion_coefficient)
    species.q = tttrlib.VectorDouble([float(brightness)])
    species.r0 = 0.0
    sample.add_species(species)
    sample.set_background([0.0])
    sample.set_box(float(box_xy), float(box_z))
    sample.set_population(0, float(n_molecules))

    settings = tttrlib.SimIntegrator()
    settings.dt = window_dt
    settings.n_channels = 1
    settings.n_ph_max = 10**12
    settings.seed_diffusion = int(seed)
    settings.seed_emission = int(seed) + 1
    # Reject molecules outside the focus bounding box before interpolating the
    # grid. Safe, and worth about a factor of two: the excitation is evaluated
    # at the molecule's offset *from the beam*, and a 3D Gaussian has 0.6 % of
    # its weight beyond 1.6 waists.
    settings.fast_grid_bbox = True

    # The grid is indexed relative to the beam, so its extent has to cover the
    # focus and nothing else -- sizing it to the box (the obvious mistake) builds
    # a grid ~9x wider than any molecule can be seen from, at no benefit.
    grid_extent_xy = 4.0 * w_r
    grid_extent_z = min(4.0 * w_z, box_z)
    # --- flow field ----------------------------------------------------------------
    # Both of these must be set BEFORE the engine is built. SimEngine takes the
    # SimSystem by value and moves it into itself, so anything set on `sample`
    # afterwards lands on a copy the engine never sees -- the simulation then runs with
    # no flow and no barrier while every call still succeeds and every number still
    # looks plausible. It only shows up as an ICS/STICS correlation peak that stubbornly
    # refuses to move off zero lag.
    if flow is not None:
        if isinstance(flow, dict):
            _dt = window_dt
            flow = _build_flow_grid(tttrlib, flow, box_xy, box_z, _dt)
        sample.set_flow_field(flow)

    # --- occlusion barrier ---------------------------------------------------------
    if barrier is not None:
        if not isinstance(barrier, tttrlib.SimGrid):
            barrier = _build_occlusion_grid(tttrlib, barrier, box_xy, box_z, window_dt)
        sample.set_occlusion(barrier)

    engine = tttrlib.SimEngine(
        sample,
        tttrlib.SimGrid.gaussian3d(w_r, w_z, grid_extent_xy, grid_extent_z, 0.05, 1.0),
        tttrlib.VectorSimGrid([]),
        settings,
    )

    _n_lines = n_pixel if n_lines is None else int(n_lines)
    scanner = tttrlib.SimScanner.uniform(
        n_pixel,
        _n_lines,
        float(pixel_time),
        pixel_size,
        pixel_size,
        -0.5 * scanned,
        -0.5 * scanned,
        tttrlib.SimMarkerConfig(),
        False,
    )
    for _ in range(int(n_frames)):
        engine.run_scan(scanner)

    # Markers outnumber photons in a scan (one per pixel, plus line and frame
    # markers), so binning the raw record stream would make an image that is
    # mostly scanner bookkeeping. Event type 0 is a photon.
    event_type = np.asarray(engine.event_type())
    windows = np.asarray(engine.macro_window(), dtype=np.int64)[event_type == 0]

    per_frame = n_pixel * _n_lines * windows_per_pixel
    total = per_frame * int(n_frames)
    windows = windows[(windows >= 0) & (windows < total)]
    counts = np.bincount(windows // windows_per_pixel, minlength=n_pixel * _n_lines * int(n_frames))
    images = counts.astype(float).reshape(int(n_frames), _n_lines, n_pixel)

    line_time = n_pixel * float(pixel_time)
    return DiffusionScan(
        images=images,
        diffusion_coefficient=float(diffusion_coefficient),
        pixel_time=float(pixel_time),
        line_time=line_time,
        frame_time=_n_lines * line_time,
        pixel_size=float(pixel_size),
        w_r=float(w_r),
        w_z=float(w_z),
        n_photons=int(windows.size),
    )


# ---------------------------------------------------------------------------
# Shared simulator helpers
# ---------------------------------------------------------------------------
def _gaussian_irf(n_micro: int, center: float, sigma: float) -> np.ndarray:
    """Return an area-normalised Gaussian IRF kernel of length *n_micro*.

    The axis is micro-time *bins* rather than nanoseconds; the shared pulse is
    unit-agnostic, so centre and width are simply given in the same units.
    """
    from chisurf.core.fluorescence.tcspc.irf import FWHM_TO_SIGMA, synthetic_irf

    return synthetic_irf(
        np.arange(int(n_micro), dtype=float),
        float(center),
        float(sigma) / FWHM_TO_SIGMA,
        norm=True,
    )


def _quantise(values: np.ndarray, n_levels: int) -> tuple[np.ndarray, np.ndarray]:
    """Snap *values* onto equally spaced levels spanning their range.

    Every value takes the **nearest** level, so the quantisation error is at
    most half a step and has no systematic sign — flooring into a bin and then
    emitting the bin's upper edge would round every value up, by a full level
    at the bottom of the range.

    Parameters
    ----------
    values : numpy.ndarray
        Samples to quantise; must be non-empty and finite.
    n_levels : int
        Number of levels in the grid.

    Returns
    -------
    levels : numpy.ndarray
        The ``n_levels`` levels, from ``values.min()`` to ``values.max()``
        (widened by a small epsilon when the samples are all equal).
    index : numpy.ndarray
        Index of the nearest level for each value, shaped like *values*.
    """
    lo = float(np.min(values))
    hi = float(max(np.max(values), lo + 1e-6))
    levels = np.linspace(lo, hi, n_levels)
    index = np.abs(np.asarray(values)[..., None] - levels).argmin(axis=-1)
    return levels, index


def _polarised_species(tttrlib, blob: Blob, irf: np.ndarray, dt: float) -> list:
    """Return the two species that stand for *blob*: one emits only VV light, one only VH light.

    The polarisation is a *state* with a decay of its own, as in the burst
    simulation (``polarized_spectra`` of ``chisurf/core/fluorescence/burst/simulate.py``)::

        VV(t) = exp(-t/tau)·(1 + 2·r(t))    VH(t) = exp(-t/tau)·(1 - r(t))

    ``SimSpecies.r0`` is not used: with it, the simulator gives every molecule one random
    direction for the whole scan, and one molecule per place then has any VV/VH ratio.
    See ``okf/references/simengine-species-encoding.md``.
    """
    from chisurf.core.fluorescence.decay import synthetic_decay

    tau, r0 = float(blob.tau), float(blob.r0)
    # exp(-t/tau)·exp(-t/rho) is again an exponential
    mixed = tau if blob.rho <= 0 else 1.0 / (1.0 / tau + 1.0 / float(blob.rho))
    decays = [
        synthetic_decay(
            int(irf.size),
            [tau, mixed],
            amplitudes=[1.0, share * r0],
            bin_width=float(dt),
            irf=irf,
            period=irf.size * float(dt),
            normalize=False,
            allow_rise_terms=True,
        )
        for share in (2.0, -1.0)
    ]
    total = sum(float(decay.sum()) for decay in decays)
    out = []
    for channel, decay in enumerate(decays):
        species = tttrlib.SimSpecies()
        species.D = species.r0 = species.D_rot = 0.0
        q = [0.0, 0.0]
        q[channel] = 2.0 * float(blob.brightness) * float(decay.sum()) / total
        species.q = tttrlib.VectorDouble(q)
        species.decay = tttrlib.SimDecay.from_pattern((decay / decay.sum()).tolist(), dt, 0.0)
        out.append(species)
    return out


def _lifetime_species(tttrlib, tau: float, irf: np.ndarray, dt: float, q):
    """Build an immobile ``SimSpecies`` with a mono-exponential decay + IRF.

    The decay pattern comes from the single canonical generator
    ``chisurf.core.fluorescence.decay.synthetic_decay`` (rather than a local
    exp/convolve), so all simulators share one decay model. The micro-time window is
    the laser period: a photon emitted later is counted in the next one.
    """
    from chisurf.core.fluorescence.decay import synthetic_decay

    pattern = synthetic_decay(
        int(irf.size), float(tau), bin_width=float(dt), irf=irf, period=irf.size * float(dt)
    )
    species = tttrlib.SimSpecies()
    species.D = 0.0
    species.q = tttrlib.VectorDouble([float(v) for v in q])
    species.r0 = 0.0
    species.decay = tttrlib.SimDecay.from_pattern(pattern.tolist(), dt, 0.0)
    return species


def _run_scan(
    tttrlib,
    sample,
    *,
    n_channels,
    n_pixel,
    pixel_size,
    n_micro,
    dt,
    dwell,
    psf_w0,
    fill_channels,
    window_dt: float = 0.01,
    seed: int | None = None,
):
    """Raster-scan *sample* and reconstruct a filled ``CLSMImage``.

    ``window_dt`` is the integrator step, in the same time unit as *dwell*: the
    scanner spends ``round(dwell / window_dt)`` windows on each pixel (at least
    one), and that is also the interval over which a mobile molecule takes one
    Brownian step. It therefore sets **both** the macro-time scale and the
    diffusion granularity, which is why it cannot stay hard-coded once the
    sample moves — see :func:`simulate_clsm_diffusion`.
    """
    excitation = tttrlib.SimGrid.gaussian3d(psf_w0, 1.0, 0.8, 1.0, 0.04, 1.0)
    integrator = tttrlib.SimIntegrator()
    integrator.dt = float(window_dt)
    integrator.n_channels = int(n_channels)
    integrator.n_ph_max = 10**9
    integrator.n_microtime_channels = n_micro
    integrator.microtime_resolution = dt
    integrator.laser_period = n_micro * dt
    if seed is not None:
        # Without this the scan is unseeded, which is why the older fixtures
        # could not be stored: a test set that differs between runs is not a
        # fixture, and a fit that recovers the truth only sometimes is not
        # evidence.
        integrator.seed_diffusion = int(seed)
        integrator.seed_emission = int(seed) + 1
    engine = tttrlib.SimEngine(sample, excitation, tttrlib.VectorSimGrid([]), integrator)
    engine.run_scan(
        tttrlib.SimScanner.uniform(
            n_pixel,
            n_pixel,
            dwell,
            pixel_size,
            pixel_size,
            0.0,
            0.0,
            tttrlib.SimMarkerConfig(),
            False,
        )
    )
    # Macro timestamps count laser periods (the sync clock of a real T3 file),
    # micro timestamps dt-ns bins. The engine reports integration windows of
    # window_dt seconds plus each event's offset inside its window; a header
    # that called the window the macro clock declared a 100 Hz "laser", and
    # every reader that derives the period from it (the phasor's automatic
    # frequency, the excitation period) got a degenerate answer from a file
    # whose image reconstructed fine.
    period_s = float(n_micro) * float(dt) * 1e-9
    seconds = np.asarray(engine.macro_window(), np.float64) * float(window_dt) + np.asarray(
        engine.arrival_time(), np.float64
    )
    ticks = np.maximum.accumulate(np.floor(seconds / period_s).astype(np.uint64))
    tttr = tttrlib.TTTR(
        ticks,
        np.asarray(engine.micro_time(), np.uint16),
        np.asarray(engine.channel(), np.int8),
        np.asarray(engine.event_type(), np.int8),
    )
    tttr.header.set_macro_time_resolution(period_s)
    tttr.header.set_micro_time_resolution(float(dt) * 1e-9)
    tttr.header.set_number_of_micro_time_channels(int(n_micro))
    declare_scan_header(tttr, n_pixel)
    clsm = tttrlib.CLSMImage(
        tttr_data=tttr,
        marker_frame_start=[4],
        marker_line_start=1,
        marker_line_stop=2,
        n_pixel_per_line=n_pixel,
        use_pixel_markers=True,
        marker_pixel=8,
        settings={"n_lines": n_pixel},
    )
    clsm.fill(tttr, channels=list(fill_channels))
    return tttr, clsm


def declare_scan_header(tttr, n_pixel: int) -> None:
    """Write the simulated raster's geometry and markers into the stream header.

    The scanner writes line-start, line-stop and frame markers on routing
    channels 1, 2 and 4 (plus a pixel marker on 8, which a reader need not
    use: the dwell is uniform). A reader that is not told so auto-detects from
    the ``ImgHdr_*`` tags of the file, and without them a written scan
    reconstructs to an empty ``0x0`` image in every imaging step. The tags use
    the PicoQuant index encoding (routing channel ``2**(index - 1)``), which
    ``CLSMImage`` decodes for a PTU and the PTO container keeps.

    Parameters
    ----------
    tttr : tttrlib.TTTR
        The simulated stream; its header is updated in place.
    n_pixel : int
        Side of the square scan grid (pixels per line and lines per frame).
    """
    header = tttr.header
    for name, value in (
        ("ImgHdr_Dimensions", 3),
        ("ImgHdr_Ident", 1),
        ("ImgHdr_PixX", int(n_pixel)),
        ("ImgHdr_PixY", int(n_pixel)),
        ("ImgHdr_LineStart", 1),
        ("ImgHdr_LineStop", 2),
        ("ImgHdr_Frame", 3),
        ("ImgHdr_MaxFrames", 1),
    ):
        header.set_int_tag(name, value)


# ---------------------------------------------------------------------------
# Load image/lifetime maps + simulate from maps
# ---------------------------------------------------------------------------
def load_image_map(path: str, collapse=np.sum) -> np.ndarray:
    """Load a 2-D intensity or lifetime map from ``.npy``/``.npz`` or an image.

    ``.npy``/``.npz`` load with numpy (first array of an ``.npz``); ``.tif`` and
    other image formats load through :mod:`chisurf.plugins.core.formats.image`. A 3-D stack
    ``(frame, y, x)`` is reduced over its frames by *collapse*: the sum for an intensity,
    the mean for a lifetime. A colour image (3 or 4 values per pixel) gives its first colour.
    """
    p = str(path)
    low = p.lower()
    if low.endswith(".npy"):
        arr = np.load(p)
    elif low.endswith(".npz"):
        with np.load(p) as data:
            arr = data[list(data.keys())[0]]
    else:
        from chisurf.plugins.core.formats.image import imread

        arr = imread(p)
    arr = np.asarray(arr, dtype=float)
    if arr.ndim == 3:
        colour = arr.shape[-1] in (3, 4) and arr.shape[0] > 4
        arr = arr[..., 0] if colour else collapse(arr, axis=0)
    if arr.ndim != 2:
        raise ValueError(f"expected a 2-D map, got shape {arr.shape} from {p}")
    return arr


def simulate_clsm_from_maps(
    intensity: np.ndarray,
    lifetime,
    *,
    pixel_size: float = 0.5,
    n_micro: int = 256,
    dt: float = 0.032,
    irf_center: float = 10.0,
    irf_sigma: float = 1.6,
    brightness_scale: float = 2000.0,
    n_lifetime_levels: int = 12,
    n_intensity_levels: int = 8,
    dwell: float = 0.05,
    psf_w0: float = 0.3,
) -> SimulatedImage:
    """Simulate a CLSM image from an intensity image + per-detector lifetime map(s).

    Each pixel emits photons at a rate set by *intensity* and with a mono-
    exponential decay set by the *lifetime* map of each detector.  Pixel
    intensities and lifetimes are quantised (``n_intensity_levels`` ×
    ``n_lifetime_levels`` per detector) into ``SimSpecies``, and one immobile
    fluorophore is placed per non-empty (pixel, detector); detector ``d``'s
    species emit only into routing channel ``d``.  Both quantisation axes span
    the observed range of their map and snap each pixel to the *nearest* level,
    so the emitted brightness is unbiased and the dimmest lit pixel keeps its
    ratio to the brightest one.

    Parameters
    ----------
    intensity : numpy.ndarray
        2-D relative brightness per pixel (``(H, W)``); scaled to
        ``brightness_scale`` at its maximum.
    lifetime : numpy.ndarray or sequence of numpy.ndarray
        A single 2-D lifetime map (ns) shared by one detector, or one map per
        detector channel (each ``(H, W)`` matching *intensity*).
    pixel_size, n_micro, dt, irf_center, irf_sigma, dwell, psf_w0 : float/int
        Acquisition parameters (see :func:`simulate_clsm_molecules`).
    brightness_scale : float, optional
        Peak per-pixel brightness (the brightest pixel's ``q``).
    n_lifetime_levels, n_intensity_levels : int, optional
        Quantisation levels for the lifetime and intensity axes.

    Returns
    -------
    SimulatedImage
        With ``molecules=[]`` (the emitters are per-pixel, not discrete).

    Raises
    ------
    RuntimeError
        If tttrlib's photon simulator is unavailable.
    ValueError
        If a lifetime map's shape does not match *intensity*.
    """
    import tttrlib

    if not hasattr(tttrlib, "SimEngine"):
        raise RuntimeError("tttrlib was built without the photon simulator (SimEngine)")

    intensity = np.asarray(intensity, dtype=float)
    if intensity.ndim != 2:
        raise ValueError(f"intensity must be 2-D, got {intensity.shape}")
    maps = (
        [np.asarray(lifetime, dtype=float)]
        if np.ndim(lifetime) == 2
        else [np.asarray(m, dtype=float) for m in lifetime]
    )
    for m in maps:
        if m.shape != intensity.shape:
            raise ValueError(f"lifetime map shape {m.shape} != intensity {intensity.shape}")
    n_det = len(maps)
    h, w = intensity.shape
    n_pixel = max(h, w)

    inorm = intensity / intensity.max() if intensity.max() > 0 else intensity
    irf = _gaussian_irf(n_micro, irf_center, irf_sigma)

    # Quantisation grids for lifetime (per map) and intensity: both axes span
    # the observed range and snap to the nearest level (see :func:`_quantise`).
    all_tau = (
        np.concatenate([m[(np.isfinite(m)) & (m > 0)].ravel() for m in maps])
        if any(np.isfinite(m).any() for m in maps)
        else np.array([1.0])
    )
    life_levels, _ = _quantise(all_tau, n_lifetime_levels)
    lit = inorm[inorm > 0]
    level_norm, index_lit = _quantise(lit if lit.size else np.array([1.0]), n_intensity_levels)
    bright_levels = level_norm * brightness_scale
    # Map the flat "lit pixel" indices back onto the image grid.
    bright_index = np.zeros(inorm.shape, dtype=int)
    bright_index[inorm > 0] = index_lit if lit.size else 0

    # One species per (detector, lifetime level, intensity level).
    sample = tttrlib.SimSystem()
    species_index: dict[tuple[int, int, int], int] = {}
    for d in range(n_det):
        for li, tau in enumerate(life_levels):
            for bi, bright in enumerate(bright_levels):
                q = [0.0] * n_det
                q[d] = float(bright)
                species_index[(d, li, bi)] = len(species_index)
                sample.add_species(_lifetime_species(tttrlib, float(tau), irf, dt, q))
    n_sp = len(species_index)
    sample.set_rate_matrices([0.0] * n_sp * n_sp, [0.0] * n_sp * n_sp)
    sample.set_background([0.0] * n_det)

    for iy in range(h):
        for ix in range(w):
            if inorm[iy, ix] <= 0:
                continue
            bi = int(bright_index[iy, ix])
            for d, tmap in enumerate(maps):
                tau = tmap[iy, ix]
                if not np.isfinite(tau) or tau <= 0:
                    continue
                li = int(np.argmin(np.abs(life_levels - tau)))
                sp = species_index[(d, li, bi)]
                sample.add_fluorophore(ix * pixel_size, iy * pixel_size, 0.0, sp, False)

    tttr, clsm = _run_scan(
        tttrlib,
        sample,
        n_channels=n_det,
        n_pixel=n_pixel,
        pixel_size=pixel_size,
        n_micro=n_micro,
        dt=dt,
        dwell=dwell,
        psf_w0=psf_w0,
        fill_channels=list(range(n_det)),
    )
    return SimulatedImage(
        tttr=tttr,
        clsm=clsm,
        molecules=[],
        irf=irf,
        n_pixel=n_pixel,
        pixel_size=pixel_size,
        n_micro=n_micro,
        dt=dt,
        laser_period=n_micro * dt,
    )


def _build_flow_grid(
    tttrlib,
    config: dict,
    box_xy: float,
    box_z: float,
    window_dt: float,
) -> Any:
    """Build a :class:`tttrlib.SimVectorGrid` from a user-facing config dict.

    Velocities in *config* are in **µm/s** and are used as-is. This scan sets
    ``SimIntegrator.dt`` to the pixel dwell *in seconds* and the diffusion coefficient in
    µm²/s, so the simulator's macro-time unit **is** the second and a velocity in µm/s is
    already in the units the engine wants. The engine multiplies by ``dt`` itself when it
    advances a molecule.

    Converting here as well (multiplying by ``window_dt``) scales the field down by ~1e-5
    and the flow silently vanishes: every call still succeeds, the images still look
    right, and the only symptom is a STICS correlation peak that never leaves zero lag.

    The dict must have a ``type`` key (``"uniform"``, ``"poiseuille"``, ``"rotation"``).
    """
    ftype = config["type"]
    scale = 1.0  # µm/s is already the engine's unit here; see above
    if ftype == "uniform":
        return tttrlib.SimVectorGrid.uniform(
            float(config.get("vx", 0.0)) * scale,
            float(config.get("vy", 0.0)) * scale,
            float(config.get("vz", 0.0)) * scale,
        )
    elif ftype == "poiseuille":
        vmax = float(config.get("vmax", 1.0)) * scale
        radius = float(config.get("radius", box_xy))
        axis = config.get("axis", "x")
        ax_map = {"x": 0, "y": 1, "z": 2}
        ax = ax_map.get(axis, 0)
        extent_xy = float(config.get("extent_xy", box_xy))
        extent_z = float(config.get("extent_z", box_z))
        spacing = float(config.get("spacing", 0.2))
        return tttrlib.SimVectorGrid.poiseuille(
            vmax,
            radius,
            ax,
            extent_xy,
            extent_z,
            spacing,
        )
    elif ftype == "rotation":
        omega = float(config.get("omega", 1.0)) * scale
        axis = config.get("axis", "x")
        ax_map = {"x": 0, "y": 1, "z": 2}
        ax = ax_map.get(axis, 0)
        extent_xy = float(config.get("extent_xy", box_xy))
        extent_z = float(config.get("extent_z", box_z))
        spacing = float(config.get("spacing", 0.2))
        return tttrlib.SimVectorGrid.rotation(
            omega,
            ax,
            extent_xy,
            extent_z,
            spacing,
        )
    raise ValueError(f"unknown flow type: {ftype!r} (expected uniform/poiseuille/rotation)")


def _build_occlusion_grid(
    tttrlib,
    mask: np.ndarray,
    box_xy: float,
    box_z: float,
    window_dt: float,
) -> Any:
    """Build a :class:`tttrlib.SimGrid` occlusion mask from a numpy array.

    A 2-D mask ``(nz, ny)`` is extruded along x.  A 3-D mask ``(nz, ny, nx)``
    is used directly.  Values should be ``≥ 0`` (0 = fully open, 1 = fully
    blocking).  The grid is centred on the simulation box.
    """
    mask = np.asarray(mask, dtype=float)
    if mask.ndim == 2:
        nz, ny = mask.shape
        nx = ny
        arr = np.broadcast_to(mask[:, :, None], (nz, ny, nx))
    elif mask.ndim == 3:
        nz, ny, nx = mask.shape
        arr = mask
    else:
        raise ValueError(f"occlusion mask must be 2D or 3D, got shape {mask.shape}")

    dx = 2.0 * box_xy / nx
    dy = 2.0 * box_xy / ny
    dz = 2.0 * box_z / nz
    grid = tttrlib.SimGrid(nx, ny, nz, dx, dy, dz, -box_xy, -box_xy, -box_z)
    grid.data = tttrlib.VectorDouble(arr.ravel(order="C").tolist())
    return grid
