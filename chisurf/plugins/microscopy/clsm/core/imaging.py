"""CLSM image construction, representations and decay extraction (Qt-free).

``tttrlib`` is imported lazily inside the functions so this module stays
importable (and unit-testable) even where the compiled extension is absent.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from chisurf.core.fluorescence.tcspc import counting_noise
from chisurf.core.math.signal import gaussian_kernel

#: Supported image-representation names.
IMAGE_TYPES = ("Intensity", "Mean micro time", "Intensity, Mean micro time")

#: Frame-reduction modes used by :func:`reduce_frames`.
FRAME_MODES = ("frame", "sum", "mean")


def brush_kernel(
    size: int = 7,
    width: float = 3.0,
    select: bool = True,
    peak: float = 30000.0,
) -> np.ndarray:
    """Build the paint kernel used to brush a pixel selection.

    Parameters
    ----------
    size : int
        Side length of the (square) Gaussian kernel.
    width : float
        Gaussian half-width in standard deviations.
    select : bool
        ``True`` paints (positive kernel), ``False`` erases (negated kernel).
    peak : float
        Value assigned to the kernel core so a single stroke saturates the
        selection mask.

    Returns
    -------
    numpy.ndarray
        The draw kernel.
    """
    kernel = gaussian_kernel(size, width)
    kernel[kernel > 0.001] = peak
    if not select:
        kernel = kernel * -1.0
    return kernel


def build_clsm_image(tttr: Any, setup: Any) -> Any:
    """Construct and fill a ``tttrlib.CLSMImage`` from a TTTR object.

    Parameters
    ----------
    tttr : tttrlib.TTTR
        The loaded TTTR dataset.
    setup : ClsmSetup-like
        Object/dataclass exposing ``frame_marker`` (list[int]),
        ``line_start_marker``, ``line_stop_marker``, ``event_type_marker``,
        ``pixel_per_line``, ``routine`` and ``channels``.

    Returns
    -------
    tttrlib.CLSMImage
        The filled CLSM image.
    """
    import tttrlib

    if getattr(setup, "use_pixel_markers", False):
        clsm_image = tttrlib.CLSMImage(
            tttr_data=tttr,
            marker_frame_start=list(setup.frame_marker),
            marker_line_start=int(setup.line_start_marker),
            marker_line_stop=int(setup.line_stop_marker),
            marker_event_type=int(setup.event_type_marker),
            n_pixel_per_line=int(setup.pixel_per_line),
            use_pixel_markers=True,
            marker_pixel=int(getattr(setup, "marker_pixel", 8)),
            settings={"n_lines": int(getattr(setup, "n_lines", 0) or setup.pixel_per_line)},
        )
    else:
        clsm_image = tttrlib.CLSMImage(
            tttr,
            list(setup.frame_marker),
            int(setup.line_start_marker),
            int(setup.line_stop_marker),
            int(setup.event_type_marker),
            int(setup.pixel_per_line),
            str(setup.routine),
        )
    clsm_image.fill(tttr_data=tttr, channels=list(setup.channels))
    return clsm_image


def micro_time_resolution_ns(tttr: Any) -> float:
    """Return the micro-time resolution of a TTTR dataset in nanoseconds.

    Parameters
    ----------
    tttr : tttrlib.TTTR
        The TTTR dataset.

    Returns
    -------
    float
        Resolution in nanoseconds, or ``-1.0`` when the header does not carry
        one — the sentinel that keeps ``tttrlib`` in units of the micro-time
        channel.
    """
    res_s = float(getattr(tttr.get_header(), "micro_time_resolution", 0.0) or 0.0)
    return res_s * 1e9 if res_s > 0.0 else -1.0


def mean_micro_time(clsm_image: Any, tttr: Any, n_ph_min: int = 1) -> np.ndarray:
    """Compute the per-frame mean micro time in nanoseconds.

    ``tttrlib`` fills pixels that hold fewer than *n_ph_min* photons with
    ``-1 × microtime_resolution``; those are mapped to ``0.0`` here so the
    stack can be reduced and displayed arithmetically.

    Parameters
    ----------
    clsm_image : tttrlib.CLSMImage
        A filled CLSM image.
    tttr : tttrlib.TTTR
        The TTTR dataset the image was built from.
    n_ph_min : int
        Minimum photons per pixel; pixels below it are discriminated.

    Returns
    -------
    numpy.ndarray
        3-D ``float64`` ``(frames, lines, pixel)`` stack in nanoseconds.
    """
    data = np.asarray(
        clsm_image.get_mean_micro_time(tttr, micro_time_resolution_ns(tttr), int(n_ph_min), False),
        dtype=np.float64,
    )
    return np.where(data < 0.0, 0.0, data)


def representation(
    clsm_image: Any,
    tttr: Any,
    image_type: str = "Intensity",
    n_ph_min: int = 1,
) -> np.ndarray:
    """Compute an image representation as a ``(frames, lines, pixel)`` array.

    Parameters
    ----------
    clsm_image : tttrlib.CLSMImage
        A filled CLSM image.
    tttr : tttrlib.TTTR
        The TTTR dataset the image was built from (needed for micro-time stats).
    image_type : str
        One of :data:`IMAGE_TYPES`.
    n_ph_min : int
        Minimum photons per pixel for the mean-micro-time calculation.

    Returns
    -------
    numpy.ndarray
        3-D ``float64`` image stack.
    """
    if image_type == "Intensity":
        return np.asarray(
            clsm_image.get_intensity_u32()
            if hasattr(clsm_image, "get_intensity_u32")
            else clsm_image.intensity,
            dtype=np.float64,
        )
    mmt = mean_micro_time(clsm_image, tttr, n_ph_min)
    if image_type == "Mean micro time":
        return mmt
    # default: intensity-weighted mean micro time
    return mmt * np.asarray(
        clsm_image.get_intensity_u32()
        if hasattr(clsm_image, "get_intensity_u32")
        else clsm_image.intensity,
        dtype=np.float64,
    )


def all_frames(
    clsm_image: Any,
    tttr: Any,
    image_type: str = "Intensity",
    n_ph_min: int = 1,
) -> np.ndarray | None:
    """The image of all frames together, where it is not the sum of the frames.

    Mean micro times of frames do not add up: the photons of all frames are averaged,
    and *n_ph_min* applies to their total. Pixels below it are ``0.0``.

    Parameters
    ----------
    clsm_image, tttr, image_type, n_ph_min
        As for :func:`representation`.

    Returns
    -------
    numpy.ndarray or None
        The 2-D image; ``None`` for a quantity that may be added up frame by frame.
    """
    if image_type != "Mean micro time":
        return None
    data = np.asarray(
        clsm_image.get_mean_micro_time(tttr, micro_time_resolution_ns(tttr), int(n_ph_min), True),
        dtype=np.float64,
    )
    return np.where(data < 0.0, 0.0, data).reshape(data.shape[-2:])


def reduce_frames(
    image: np.ndarray,
    mode: str = "sum",
    frame_idx: int = 0,
    together: np.ndarray | None = None,
) -> np.ndarray:
    """Reduce a 3-D image stack to the 2-D image to display.

    Parameters
    ----------
    image : numpy.ndarray
        3-D ``(frames, lines, pixel)`` stack.
    mode : str
        ``"sum"`` / ``"mean"`` collapse all frames; ``"frame"`` selects one.
    frame_idx : int
        Frame index used when *mode* is ``"frame"``.
    together : numpy.ndarray, optional
        The image of all frames (:func:`all_frames`), shown in place of their sum or mean.

    Returns
    -------
    numpy.ndarray
        The 2-D image.
    """
    if together is not None and mode in ("sum", "mean"):
        return together
    if mode == "sum":
        return image.sum(axis=0)
    if mode == "mean":
        return image.mean(axis=0)
    return image[frame_idx]


def selection_array(
    mask: Any, shape: tuple[int, int], image: np.ndarray | None = None
) -> np.ndarray:
    """Return a ``uint8`` pixel selection from a region or a raw array.

    The one place the two notions of "selection" meet: a brush paints an array,
    while a drawn, loaded or thresholded region is a
    :class:`chisurf.core.roi.ROI`. Everything downstream wants the array.

    Parameters
    ----------
    mask : chisurf.core.roi.ROI or numpy.ndarray
        The region. A ROI is rasterised onto *shape*; an array is taken as the
        paint buffer it is, where only **positive** entries are selected — the
        erase brush writes negatives, and counting those as "inside" would
        select exactly what the user rubbed out.
    shape : tuple of int
        Frame shape ``(n_lines, n_pixel)`` to rasterise onto.
    image : numpy.ndarray, optional
        Intensity image, needed only by intensity-dependent regions such as
        :class:`~chisurf.core.roi.ThresholdROI`.

    Returns
    -------
    numpy.ndarray
        ``uint8`` array of 0/1, shaped ``shape``.
    """
    from chisurf.core.roi import as_mask

    return as_mask(mask, shape, image=image).astype(np.uint8)


def decay_of_selection(
    clsm_image: Any,
    tttr: Any,
    mask: Any,
    tac_coarsening: int = 1,
    stack_frames: bool = True,
    frame_idx: int = 0,
    trim_trailing_zeros: bool = True,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build a fluorescence decay histogram from a 2-D pixel selection.

    Parameters
    ----------
    clsm_image : tttrlib.CLSMImage
        The filled CLSM image.
    tttr : tttrlib.TTTR
        The TTTR dataset (for the micro-time resolution).
    mask : chisurf.core.roi.ROI or numpy.ndarray
        The selected pixels — any region (a brushed mask, a drawn shape, a
        threshold, a loaded segmentation) or a raw 2-D array whose non-zero
        pixels are included. Broadcast across all frames internally.
    tac_coarsening : int
        Micro-time (TAC) binning factor.
    stack_frames : bool
        If ``True`` sum the decay over all frames, otherwise return the decay of
        *frame_idx*.
    frame_idx : int
        Frame to return when *stack_frames* is ``False``.
    trim_trailing_zeros : bool
        Drop the empty tail of the histogram.

    Returns
    -------
    t : numpy.ndarray
        Time axis in nanoseconds.
    y : numpy.ndarray
        Photon counts per micro-time bin.
    ey : numpy.ndarray
        Poisson weights (see :func:`counting_noise`).
    """
    sel = selection_array(mask, (clsm_image.n_lines, clsm_image.n_pixel))
    selection = np.ascontiguousarray(
        np.broadcast_to(
            sel,
            (clsm_image.n_frames, clsm_image.n_lines, clsm_image.n_pixel),
        )
    )
    decay = clsm_image.get_decay_of_pixels(
        tttr_data=tttr,
        mask=selection,
        tac_coarsening=tac_coarsening,
        stack_frames=stack_frames,
    )
    header = tttr.get_header()
    x = np.arange(decay.shape[1])
    t = x * header.micro_time_resolution * tac_coarsening * 1e9  # ns

    if stack_frames:
        y = decay.sum(axis=0)
    else:
        y = decay[frame_idx]
    y = y.astype(np.float64)

    if trim_trailing_zeros:
        y_pos = np.where(y > 0)[0]
        if len(y_pos) > 0:
            i_y_max = y_pos[-1] + 1
            y = y[:i_y_max]
            t = t[:i_y_max]
    return t, y, counting_noise(y)
