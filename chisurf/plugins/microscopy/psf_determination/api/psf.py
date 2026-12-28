"""Pure PSF computation functions extracted from PSFDeterminationWidget.

All functions are free of Qt dependencies and can be called from headless
contexts (CLI, tests, RPC services).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from chisurf.core.math.numerics import least_squares

if TYPE_CHECKING:
    pass


def load_stack(path: str) -> np.ndarray:
    """Read an image stack from *path* into a ``(z, y, x)`` ``float32`` array.

    Reads multi-page TIFFs as a 3-D volume (the usual bead-scan format). A 2-D
    image becomes a 1-slice stack, as does a photon image (a confocal scan of beads,
    ``.ptu`` and the other photon streams), summed over its frames and channels.

    Parameters
    ----------
    path:
        Path to a TIFF image/volume or a photon image.

    Returns
    -------
    numpy.ndarray
        3-D array with axes ``(z, y, x)``.
    """
    from chisurf.core.fluorescence.imaging import is_photon_stream, load_image_stack

    if is_photon_stream(path):
        # a recorded scan of beads (a photon image): its frames and channels summed, one slice
        arr = load_image_stack(path).data.sum(axis=(0, 1))
    else:
        from chisurf.plugins.core.formats.image import read_labelled

        arr, _ = read_labelled(path)
    arr = np.asarray(arr, dtype=np.float32)
    if arr.ndim == 2:
        arr = arr[np.newaxis, ...]
    if arr.ndim != 3:
        raise ValueError(f"Expected a 2D or 3D image stack, got shape {arr.shape}.")
    return np.ascontiguousarray(arr)


def gaussian_3d(coords: np.ndarray, params: np.ndarray | list) -> np.ndarray:
    """Evaluate a 3-D Gaussian at *coords*.

    Parameters
    ----------
    coords:
        Array of shape ``(N, 3)`` with columns ``[z, y, x]``.
    params:
        Sequence ``[z_c, y_c, x_c, sigma_z, sigma_y, sigma_x, amplitude, offset]``.

    Returns
    -------
    numpy.ndarray
        Shape ``(N,)`` — Gaussian values at each coordinate.
    """
    z_c, y_c, x_c, sigma_z, sigma_y, sigma_x, amplitude, offset = params
    z, y, x = coords[:, 0], coords[:, 1], coords[:, 2]
    exponent = -0.5 * (
        ((z - z_c) / sigma_z) ** 2 + ((y - y_c) / sigma_y) ** 2 + ((x - x_c) / sigma_x) ** 2
    )
    return amplitude * np.exp(exponent) + offset


def is_planar(stack: np.ndarray, roi_z: int) -> bool:
    """Whether *stack* is a plane rather than a z-stack: thinner than the z-ROI (a 2-D image, a
    confocal scan of beads, or a few slices). Its beads are found and fitted laterally; the
    axial width is not measured (a 3-D fit along one slice would report its bound)."""
    return int(stack.shape[0]) < int(roi_z)


def extract_roi(
    stack: np.ndarray,
    z0: int,
    y0: int,
    x0: int,
    roi_xy: int,
    roi_z: int,
) -> tuple[np.ndarray | None, tuple[int, ...] | None]:
    """Extract a 3-D ROI centred at ``(z0, y0, x0)``.

    Parameters
    ----------
    stack:
        3-D image stack with axes ``(z, y, x)``.
    z0, y0, x0:
        Centre position in stack coordinates.
    roi_xy:
        Size of the ROI in x and y (pixels; an even size takes one more).
    roi_z:
        Size of the ROI in z (slices; an even size takes one more).

    Returns
    -------
    roi:
        Extracted 3-D sub-array, or ``None`` if out of bounds.
    bounds:
        ``(z_min, z_max, y_min, y_max, x_min, x_max)`` in stack coordinates,
        or ``None`` if out of bounds.
    """
    nz, ny, nx = stack.shape
    half_xy = roi_xy // 2
    half_z = roi_z // 2

    z_min, z_max = z0 - half_z, z0 + half_z + 1
    if is_planar(stack, roi_z):
        z_min, z_max = 0, nz  # a plane: the ROI is the bead's patch in every slice there is
    y_min, y_max = y0 - half_xy, y0 + half_xy + 1
    x_min, x_max = x0 - half_xy, x0 + half_xy + 1

    if z_min < 0 or z_max > nz or y_min < 0 or y_max > ny or x_min < 0 or x_max > nx:
        return None, None

    roi = stack[z_min:z_max, y_min:y_max, x_min:x_max].copy()
    return roi, (z_min, z_max, y_min, y_max, x_min, x_max)


def fit_3d_gaussian(roi: np.ndarray) -> dict:
    """Fit a 3-D Gaussian to *roi*.

    Parameters
    ----------
    roi:
        3-D array ``(nz, ny, nx)``.

    Returns
    -------
    dict
        Keys: ``params``, ``success``, ``cost``.
        ``params`` is ``[z_c, y_c, x_c, sigma_z, sigma_y, sigma_x, amplitude, offset]``.
    """
    nz, ny, nx = roi.shape
    offset_init = float(np.min(roi))
    amplitude_init = float(np.max(roi)) - offset_init

    idx_max = np.unravel_index(np.argmax(roi), roi.shape)
    z_c_init, y_c_init, x_c_init = idx_max

    p0 = [
        z_c_init,
        y_c_init,
        x_c_init,
        nz / 5.0,
        ny / 5.0,
        nx / 5.0,
        amplitude_init,
        offset_init,
    ]

    z_grid, y_grid, x_grid = np.meshgrid(np.arange(nz), np.arange(ny), np.arange(nx), indexing="ij")
    coords = np.stack([z_grid.ravel(), y_grid.ravel(), x_grid.ravel()], axis=1)
    data_flat = roi.ravel()

    def residuals(params: np.ndarray) -> np.ndarray:
        return gaussian_3d(coords, params) - data_flat

    lower = [0, 0, 0, 0.5, 0.5, 0.5, 0, -np.inf]
    upper = [nz, ny, nx, max(nz, 1.0), ny, nx, np.inf, np.inf]
    # a thin ROI (one slice: nz / 5 < 0.5) starts outside the bounds, which least_squares refuses
    p0 = np.clip(np.asarray(p0, dtype=float), lower, upper)
    result = least_squares(residuals, p0, bounds=(lower, upper), max_nfev=500)

    return {"params": result.x, "success": bool(result.success), "cost": float(result.cost)}


def detect_beads(
    stack: np.ndarray,
    roi_xy: int = 15,
    roi_z: int = 15,
    pixels_per_frame: int = 20,
    min_distance: float = 5.0,
    min_area: int = 2,
) -> list[tuple[int, int, int]]:
    """Detect candidate bead positions in a 3-D image stack.

    Thresholds each sampled z-slice at an adaptive quantile, groups the bright
    pixels into connected regions, and takes each region's intensity-weighted
    centre as a candidate. Regions are considered brightest-first and one is
    dropped when it falls within *min_distance* of an already accepted one.

    Working with regions rather than with individual bright pixels is what
    distinguishes a bead from a hot pixel: a diffraction-limited bead covers
    several pixels, a dead or hot camera pixel covers exactly one. It also puts
    the candidate at the centre of the spot instead of on its brightest pixel,
    which is a better starting point for the Gaussian fit that follows.

    Parameters
    ----------
    stack:
        3-D array ``(nz, ny, nx)``.
    roi_xy:
        Size of the fitting ROI in x/y, pixels (used for boundary exclusion).
    roi_z:
        Size of the fitting ROI in z, slices (used for boundary exclusion and step).
    pixels_per_frame:
        Expected number of bright pixels per frame (used to derive quantile).
    min_distance:
        Minimum lateral distance (pixels) between beads. A bead seen in several planes
        (closer than *roi_z* slices) is one bead, in the plane where it is brightest.
    min_area:
        Smallest number of connected bright pixels that can be a bead. The
        default of 2 rejects single-pixel noise; set it to 1 to keep every
        bright speck.

    Returns
    -------
    list of (z, y, x) tuples
        Detected bead positions, rounded to the nearest pixel.
    """
    from tttrlib import ndimage as ndi

    from chisurf.core.roi import regionprops

    nz, ny, nx = stack.shape
    half_xy = roi_xy // 2
    half_z = roi_z // 2
    total_px = float(ny * nx)
    q_level = max(0.0, min(1.0, 1.0 - pixels_per_frame / total_px)) if total_px > 0 else 0.99
    step_z = max(4, roi_z // 4)

    found: list[tuple[float, int, int, int]] = []  # intensity, z, y, x
    planar = is_planar(stack, roi_z)
    if planar:
        # one plane: its brightest slice (a z-scan needs a stack deeper than the z-ROI)
        slices = [int(np.argmax(np.nansum(stack.reshape(nz, -1), axis=1)))]
    else:
        z_start = half_z + 2
        slices = list(range(z_start, max(z_start, nz - half_z - 2), step_z))

    for z in slices:
        frame = stack[z]
        if not np.any(np.isfinite(frame)):
            continue

        q = np.quantile(frame, q_level)
        labels, n_labels = ndi.label(frame >= q)
        if n_labels == 0:
            continue

        spots = [p for p in regionprops(labels, frame) if p.area >= int(min_area)]
        spots.sort(key=lambda p: p.intensity_max, reverse=True)

        accepted: list[tuple[float, float]] = []
        for spot in spots:
            y, x = spot.centroid_weighted
            if any((y - ay) ** 2 + (x - ax) ** 2 < min_distance**2 for ay, ax in accepted):
                continue
            accepted.append((y, x))
            row, col = int(round(y)), int(round(x))
            if col < half_xy or col >= nx - half_xy:
                continue
            if row < half_xy or row >= ny - half_xy:
                continue
            if not planar and (z < half_z or z >= nz - half_z):
                continue
            found.append((float(spot.intensity_max), z, row, col))

    beads: list[tuple[int, int, int]] = []
    for _, z, row, col in sorted(found, key=lambda spot: -spot[0]):
        if not any(
            abs(z - bz) < roi_z and (row - by) ** 2 + (col - bx) ** 2 < min_distance**2
            for bz, by, bx in beads
        ):
            beads.append((z, row, col))
    return sorted(beads, key=lambda bead: bead[0])


def fit_all_beads(
    stack: np.ndarray,
    detected_beads: list[tuple[int, int, int]],
    roi_xy: int,
    roi_z: int,
    pixel_nm: float,
    z_step_nm: float,
) -> list[dict]:
    """Fit 3-D Gaussian PSF to every detected bead.

    Parameters
    ----------
    stack:
        3-D image stack ``(nz, ny, nx)``.
    detected_beads:
        List of ``(z, y, x)`` positions from :func:`detect_beads`.
    roi_xy, roi_z:
        ROI size in xy (pixels) and z (slices).
    pixel_nm:
        Lateral pixel size in nm.
    z_step_nm:
        Axial step size in nm.

    Returns
    -------
    list of dict
        One dict per bead with keys matching :class:`~.models.PsfFitResult`.
    """
    results = []
    for idx, (z0, y0, x0) in enumerate(detected_beads):
        roi, _ = extract_roi(stack, z0, y0, x0, roi_xy, roi_z)
        if roi is None:
            results.append(
                {
                    "index": idx,
                    "x_px": x0,
                    "y_px": y0,
                    "z_slice": z0,
                    "sigma_x_px": float("nan"),
                    "sigma_y_px": float("nan"),
                    "sigma_z_px": float("nan"),
                    "fwhm_x_nm": float("nan"),
                    "fwhm_y_nm": float("nan"),
                    "fwhm_z_nm": float("nan"),
                    "fwhm_xy_nm": float("nan"),
                    "sigma_xy_nm": float("nan"),
                    "sigma_z_nm": float("nan"),
                    "axial_ratio": float("nan"),
                    "success": False,
                    "cost": float("nan"),
                    "error": "ROI out of bounds",
                }
            )
            continue

        try:
            fit = fit_3d_gaussian(roi)
        except Exception as exc:
            results.append(
                {
                    "index": idx,
                    "x_px": x0,
                    "y_px": y0,
                    "z_slice": z0,
                    "sigma_x_px": float("nan"),
                    "sigma_y_px": float("nan"),
                    "sigma_z_px": float("nan"),
                    "fwhm_x_nm": float("nan"),
                    "fwhm_y_nm": float("nan"),
                    "fwhm_z_nm": float("nan"),
                    "fwhm_xy_nm": float("nan"),
                    "sigma_xy_nm": float("nan"),
                    "sigma_z_nm": float("nan"),
                    "axial_ratio": float("nan"),
                    "success": False,
                    "cost": float("nan"),
                    "error": str(exc),
                }
            )
            continue

        params = fit["params"]
        sigma_z, sigma_y, sigma_x = params[3], params[4], params[5]
        sigma_xy = (sigma_x + sigma_y) / 2.0
        fwhm_x_nm = 2.355 * sigma_x * pixel_nm
        fwhm_y_nm = 2.355 * sigma_y * pixel_nm
        if is_planar(stack, roi_z):
            sigma_z = math.nan  # one plane holds no axial profile
        fwhm_z_nm = 2.355 * sigma_z * z_step_nm
        fwhm_xy_nm = (fwhm_x_nm + fwhm_y_nm) / 2.0
        sigma_xy_nm = sigma_xy * pixel_nm
        sigma_z_nm = sigma_z * z_step_nm
        axial_ratio = sigma_z_nm / sigma_xy_nm if sigma_xy_nm > 0 else math.nan

        results.append(
            {
                "index": idx,
                "x_px": x0,
                "y_px": y0,
                "z_slice": z0,
                "sigma_x_px": float(sigma_x),
                "sigma_y_px": float(sigma_y),
                "sigma_z_px": float(sigma_z),
                "fwhm_x_nm": fwhm_x_nm,
                "fwhm_y_nm": fwhm_y_nm,
                "fwhm_z_nm": fwhm_z_nm,
                "fwhm_xy_nm": fwhm_xy_nm,
                "sigma_xy_nm": sigma_xy_nm,
                "sigma_z_nm": sigma_z_nm,
                "axial_ratio": axial_ratio,
                "success": fit["success"],
                "cost": fit["cost"],
                "error": None,
            }
        )

    return results
