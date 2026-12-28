"""Spatiotemporal image correlation: one carpet for RICS, STICS, TICS and iMSD.

The correlator computes :math:`G(\\xi, \\psi, \\Delta)` -- the correlation of an
image stack over the fast-axis lag :math:`\\xi`, the slow-axis lag :math:`\\psi`
and the frame lag :math:`\\Delta`. Restricting :math:`\\Delta` to ``0`` gives a
classic RICS map; adding frame lags extends the same object along the time axis,
which is all that separates RICS from STICS, TICS and iMSD (see
:func:`chisurf.core.experiments.ics.data.lag_time`).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

try:
    import tttrlib
except Exception:  # pragma: no cover - optional at import time
    tttrlib = None

from chisurf.core.fitting.repeats import MIN_REPEATS
from chisurf.core.roi import ROI, as_mask

from .data import IcsCarpet, IcsSettings


def _ensure_3d_stack(images: np.ndarray) -> np.ndarray:
    """Return images as an ``(n_frames, ny, nx)`` stack.

    Parameters
    ----------
    images : numpy.ndarray
        A single frame ``(ny, nx)``, a stack ``(n_frames, ny, nx)``, or a
        multi-channel stack ``(n_frames, ny, nx, n_channels)`` which is summed
        over its channels.

    Returns
    -------
    numpy.ndarray
        Float stack of shape ``(n_frames, ny, nx)``.

    Raises
    ------
    ValueError
        If the array shape cannot be interpreted as an image stack.
    """
    # The correlation backend reads the buffer directly, so a non-contiguous
    # view (e.g. an ROI slice of a larger stack) must be materialised first.
    arr = np.ascontiguousarray(np.asarray(images, dtype=float))
    if arr.ndim == 2:
        return arr[None, ...]
    if arr.ndim == 3:
        return arr
    if arr.ndim == 4:
        return np.ascontiguousarray(arr.sum(axis=-1))
    raise ValueError(f"Unsupported image array shape for ICS: {arr.shape}")


def frame_pairs(n_frames: int, frame_lag: int) -> list[tuple[int, int]]:
    """Return the frame pairs that realise a given frame lag.

    Parameters
    ----------
    n_frames : int
        Number of frames in the stack.
    frame_lag : int
        The frame lag :math:`\\Delta`.

    Returns
    -------
    list of tuple of int
        Pairs ``(i, i + Delta)`` for every frame that has a partner. Empty when
        the lag exceeds the stack length.

    Examples
    --------
    >>> frame_pairs(4, 0)
    [(0, 0), (1, 1), (2, 2), (3, 3)]
    >>> frame_pairs(4, 2)
    [(0, 2), (1, 3)]
    """
    d = int(frame_lag)
    if d < 0:
        d = -d
    if n_frames <= 0 or d >= n_frames:
        return []
    return [(i, i + d) for i in range(n_frames - d)]


def _bounds(span: Sequence[int] | None, size: int) -> tuple[int, int]:
    """Return ``(start, stop)`` of a range on an axis of *size*; a negative stop means the end."""
    if span is None:
        return 0, size
    start, stop = max(0, int(span[0])), int(span[1])
    return start, size if stop < 0 or stop > size else stop


def _fluctuations(stack: np.ndarray, mode: str, mask: np.ndarray | None) -> np.ndarray:
    """Return the stack without the chosen average; pixels outside *mask* are zero.

    Parameters
    ----------
    stack : numpy.ndarray
        Images of shape ``(n_frames, ny, nx)``.
    mode : str
        What the fluctuation is measured from: ``"frame"`` the mean of every frame, ``"stack"`` the
        mean image, anything else the mean of the whole stack.
    mask : numpy.ndarray, optional
        The pixels that belong to the region; every average is taken over them alone.
    """
    kept = stack if mask is None else stack[:, mask]
    if mode == "frame":
        average = kept.reshape(len(stack), -1).mean(axis=1)[:, None, None]
    elif mode == "stack":
        average = stack.mean(axis=0)
    else:
        average = kept.mean()
    fluctuation = stack - average
    return fluctuation if mask is None else fluctuation * mask


def _correlate(
    frames: np.ndarray, pairs: Sequence[tuple[int, int]], periodic: bool = False
) -> np.ndarray:
    """Sum of products over the pixels both frames share, for every lag up to half the frame.

    The Fourier correlation is periodic: at a lag of a quarter of the image, a quarter of the pixels
    is paired with the opposite edge. A margin of empty pixels keeps them apart.

    Parameters
    ----------
    frames : numpy.ndarray
        Images of shape ``(n, ny, nx)``.
    pairs : sequence of tuple of int
        The frames to correlate with each other.
    periodic : bool
        Leave the margin out: the frame continues at its opposite edge.

    Returns
    -------
    numpy.ndarray
        One map per pair, shape ``(n_pairs, ny, nx)``, zero lag at ``(ny // 2, nx // 2)``.
    """
    n, ny, nx = frames.shape
    py, px = (ny, nx) if periodic else (ny + ny // 2 + 1, nx + nx // 2 + 1)
    padded = np.zeros((n, py, px))
    padded[:, :ny, :nx] = frames
    raw = tttrlib.CLSMImage.compute_ics(
        images=padded,
        x_range=[0, -1],
        y_range=[0, -1],
        subtract_average="",
        frames_index_pairs=[(int(a), int(b)) for a, b in pairs],
    )
    rows = (np.arange(ny) - ny // 2) % py
    cols = (np.arange(nx) - nx // 2) % px
    return np.asarray(raw, dtype=float).reshape(len(pairs), py, px)[:, rows[:, None], cols]


#: Images correlated in one go, in bytes of the images with their margin.
_CHUNK_BYTES = 128 * 2**20


#: Most parts a stack is divided into for the error bars of a fit, and the most memory for them.
_MAX_PARTS = 50
_MAX_PARTS_BYTES = 32 * 1024**2


def compute_ics_carpet(
    images: np.ndarray,
    settings: IcsSettings | None = None,
    mask: np.ndarray | ROI | None = None,
    use_fftshift: bool = True,
    periodic: bool = False,
) -> IcsCarpet:
    """Compute the spatiotemporal correlation carpet of an image stack.

    For every requested frame lag :math:`\\Delta` the correlation is averaged
    over all frame pairs separated by :math:`\\Delta`, giving one spatial map
    per lag. The default ``frame_lags=(0,)`` reproduces the classic RICS map;
    passing more lags extends the same carpet along time, which is what STICS,
    TICS and iMSD read.

    Parameters
    ----------
    images : numpy.ndarray
        Image stack of shape ``(n_frames, ny, nx)`` or compatible.
    settings : IcsSettings, optional
        Region of interest, frame lags, background handling and scanner timing.
        Defaults to a full-field, zero-frame-lag (RICS) correlation.
    mask : ROI or numpy.ndarray, optional
        Region to restrict the correlation to: any
        :class:`chisurf.core.roi.ROI` (rasterised against the frame shape and
        the stack, so intensity-dependent regions work) or a ready-made boolean
        array ``(ny, nx)``. The stack is **cropped** to the region's bounding
        box, so the returned maps are the size of that box rather than of the
        input. Pixels of the box outside the region take no part (see Notes).
    use_fftshift : bool
        Centre the zero lag in each spatial map. When false the maps are left in
        FFT order, with the zero lag at ``[0, 0]``, and the returned lag grids
        are built in that same order so that map and grids stay paired.
    periodic : bool
        Correlate the image as if it continued at its opposite edge and divide every lag by the same
        number of pixels. The amplitude then falls with the lag and a peak that leaves on one side
        returns on the other, but the subtracted mean is one constant for the whole map. That is what
        tracking a peak within a small tile needs
        (:mod:`~chisurf.core.experiments.ics.flow_map`), and never what a fit needs.

    Returns
    -------
    IcsCarpet
        The carpet, its per-lag standard error, the lag grids and the timing.

    Raises
    ------
    RuntimeError
        If the correlation backend is unavailable.
    ValueError
        If none of the requested frame lags is realisable in the stack, or if
        the region selects no pixels.

    Notes
    -----
    A map is ``G = <dI(r + lag) dI(r)> / <I>^2``, where the average runs over the pixel pairs that
    exist at that lag: ``(nx - |xi|) (ny - |psi|)`` for a rectangle, the correlation of the region
    with itself for any other shape (arbitrary-region RICS, Hendrix et al., Biophys. J. 111 (2016)
    1785). No pixel is paired with the opposite edge of the image, and a pixel outside the region
    counts nowhere, so the amplitude depends neither on the size nor on the shape of the region. The
    price is paid in noise: the largest lags average the fewest pairs.

    A lag at which the region holds no pair of pixels has the value 0 and an infinite error.
    """
    if tttrlib is None:
        raise RuntimeError("tttrlib is not available; cannot compute ICS")

    if settings is None:
        settings = IcsSettings()

    stack = _ensure_3d_stack(images)
    n_frames, ny, nx = stack.shape
    # a frame lasts as long as all its lines, however few of them are correlated
    timing = settings.timing.resolved(n_lines=ny)

    region: np.ndarray | None = None
    y0, y1 = _bounds(settings.y_range, ny)
    x0, x1 = _bounds(settings.x_range, nx)
    if mask is not None:
        m = as_mask(mask, (ny, nx), image=stack)
        if m.shape != (ny, nx):
            raise ValueError(f"Mask shape {m.shape} does not match image shape {(ny, nx)}")
        m = m[y0:y1, x0:x1]
        rows = np.flatnonzero(m.any(axis=1))
        cols = np.flatnonzero(m.any(axis=0))
        if rows.size == 0 or cols.size == 0:
            raise ValueError("The region selects no pixels; nothing to correlate")
        m = m[rows[0] : rows[-1] + 1, cols[0] : cols[-1] + 1]
        y0, y1 = y0 + int(rows[0]), y0 + int(rows[-1]) + 1
        x0, x1 = x0 + int(cols[0]), x0 + int(cols[-1]) + 1
        region = None if m.all() else m
    stack = stack[:, y0:y1, x0:x1]
    n_frames, ny, nx = stack.shape
    if stack.size == 0:
        raise ValueError("The region selects no pixels; nothing to correlate")

    subtract_average = settings.subtract_average or ""
    if subtract_average not in ("frame", "stack", ""):
        subtract_average = "frame"

    line_shift, pixel_shift = np.indices((ny, nx))
    line_shift = (line_shift - ny // 2).astype(float)
    pixel_shift = (pixel_shift - nx // 2).astype(float)

    # how many pairs of pixels stand behind every lag
    if periodic:
        kept = ny * nx if region is None else int(np.count_nonzero(region))
        n_pairs_of_pixels = np.full((ny, nx), float(kept))
    elif region is None:
        n_pairs_of_pixels = (ny - np.abs(line_shift)) * (nx - np.abs(pixel_shift))
    else:
        n_pairs_of_pixels = np.round(_correlate(region[None].astype(float), [(0, 0)])[0])
    mean_intensity = float((stack if region is None else stack[:, region]).mean())
    norm = mean_intensity**2 * n_pairs_of_pixels
    empty = ~(norm > 0.0)
    norm = np.where(empty, 1.0, norm)

    stack = _fluctuations(stack, subtract_average, region)
    chunk = max(1, _CHUNK_BYTES // (8 * 5 * ny * nx))

    lags = [int(d) for d in settings.frame_lags] or [0]
    counts = [len(pairs) for pairs in (frame_pairs(n_frames, d) for d in lags) if pairs]
    room = _MAX_PARTS_BYTES // max(1, 4 * len(counts) * ny * nx)
    # Parts of (nearly) the same number of frames: they count alike in the scatter. Longer than the
    # longest frame lag where the stack allows it: molecules seen again join neighbouring parts.
    fewest = min(counts, default=0)
    length = max(1, -(-fewest // min(_MAX_PARTS, max(MIN_REPEATS, room))))
    length = max(length, min(max(lags) + 1, fewest // MIN_REPEATS))
    n_parts = fewest // length
    parts: list[np.ndarray] = []
    maps: list[np.ndarray] = []
    errors: list[np.ndarray] = []
    realised: list[int] = []

    for d in lags:
        pairs = frame_pairs(n_frames, d)
        if not pairs:
            continue
        # The mean and the scatter over the frame pairs, updated chunk by chunk.
        n, mean, scatter = 0, np.zeros((ny, nx)), np.zeros((ny, nx))
        part_of = np.arange(len(pairs)) * n_parts // len(pairs)  # consecutive pairs, equal shares
        pieces = np.zeros((n_parts if n_parts >= MIN_REPEATS else 0, ny, nx))
        for start in range(0, len(pairs), chunk):
            part = pairs[start : start + chunk]
            first = stack[[a for a, _ in part]]
            if d == 0:
                raw = _correlate(first, [(k, k) for k in range(len(part))], periodic)
            else:
                both = np.concatenate([first, stack[[b for _, b in part]]])
                raw = _correlate(both, [(k, k + len(part)) for k in range(len(part))], periodic)
            raw /= norm
            if len(pieces):
                np.add.at(pieces, part_of[start : start + len(part)], raw)
            m_part, k = raw.mean(axis=0), len(part)
            scatter += ((raw - m_part) ** 2).sum(axis=0) + (m_part - mean) ** 2 * n * k / (n + k)
            mean += (m_part - mean) * k / (n + k)
            n += k
        # a single pair has no scatter: zero, as for a single segment of a pCF
        err = np.sqrt(scatter / (n - 1) / n) if n > 1 else np.zeros_like(mean)
        mean[empty], err[empty] = 0.0, np.inf
        if n_parts >= MIN_REPEATS:
            pieces /= np.bincount(part_of, minlength=n_parts)[:, None, None]
            pieces[:, empty] = 0.0
            parts.append(pieces.astype(np.float32))
        maps.append(mean)
        errors.append(err)
        realised.append(d)

    if not maps:
        raise ValueError(f"No frame lag in {lags} is realisable in a stack of {n_frames} frames")

    correlation = np.asarray(maps, dtype=float)
    error = np.asarray(errors, dtype=float)

    split = np.stack(parts, axis=1) if parts else None
    if not use_fftshift:
        # The grids follow the maps: every consumer pairs a carpet element with the lag at the same
        # index -- zero_lag_index, the TICS decay, lag_time_grid and the model fit.
        correlation = np.fft.ifftshift(correlation, axes=(1, 2))
        error = np.fft.ifftshift(error, axes=(1, 2))
        split = None if split is None else np.fft.ifftshift(split, axes=(2, 3))
        line_shift = np.fft.ifftshift(line_shift)
        pixel_shift = np.fft.ifftshift(pixel_shift)

    meta: dict[str, Any] = {
        "n_input_frames": int(n_frames),
        "fftshifted": bool(use_fftshift),
        "x_range": (x0, x1),
        "y_range": (y0, y1),
        "subtract_average": subtract_average,
        "periodic": bool(periodic),
    }

    return IcsCarpet(
        correlation=correlation,
        error=error,
        pixel_shift=pixel_shift,
        line_shift=line_shift,
        frame_lags=np.asarray(realised, dtype=int),
        timing=timing,
        meta=meta,
        parts=split,
    )
