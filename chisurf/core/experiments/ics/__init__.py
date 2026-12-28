"""Image correlation spectroscopy (ICS) experiment reader.

Reads an image stack -- from a TIFF stack or reconstructed from TTTR/CLSM
photon data -- and correlates it into a spatiotemporal carpet
:math:`G(\\xi, \\psi, \\Delta)`. RICS, STICS, TICS and iMSD are readings of that
one carpet rather than separate analyses; see
:mod:`chisurf.core.experiments.ics.data`.
"""

from __future__ import annotations

import logging
import pathlib
from typing import Any

import numpy as np
import tttrlib
from tttrlib import ranges_to_inclusive, setup_gates

import chisurf.core.data
import chisurf.plugins.core.formats.image
from chisurf.core.experiments.core.reader import ExperimentReader
from chisurf.core.fluorescence.excitation import WindowsPreflightMixin
from chisurf.core.fluorescence.imaging.drift import correct_drift
from chisurf.core.fluorescence.imaging.image_source import pixel_size_in_header
from chisurf.core.fluorescence.imaging.pixel_maps import scan_times
from chisurf.core.roi import ROI, as_roi
from chisurf.core.support.i18n import tr

from .data import FlowVector, IcsCarpet, IcsSettings, IcsTiming, lag_time
from .flow_map import FlowMap, pcf_flow_map, stics_flow_map, tile_slices
from .ics_core import compute_ics_carpet, frame_pairs
from .pair_correlation import (
    PcfCarpet,
    correct_bleaching,
    kymograph,
    pcf_from_kymograph,
    pcf_from_stack,
)
from .tttr_loader import load_clsm_from_tttr

_VIEW_JSON = pathlib.Path(__file__).parent / "ics.view.json"

#: The error bar of a point that must not count in a fit: finite, so that a project stores it and a
#: likelihood stays finite, and far above any correlation amplitude.
NO_WEIGHT = 1.0e9


def _load_tiff_stack(path: str) -> np.ndarray:
    """Load a (possibly multi-frame, compressed) TIFF into a NumPy array.

    Parameters
    ----------
    path : str
        Path to the TIFF file.

    Returns
    -------
    numpy.ndarray
        Array of shape ``(n_frames, ny, nx)`` for a stack, or ``(ny, nx)`` /
        ``(ny, nx, channels)`` for a single frame.
    """
    return np.asarray(chisurf.plugins.core.formats.image.imread(path))


class ICSReader(ExperimentReader, WindowsPreflightMixin):
    """Reader producing a spatiotemporal image-correlation carpet.

    A TTTR stack read through micro-time ranges is checked against the measurement's excitation
    pulses (the shared excitation-window pre-flight): the line goes to the curve's
    ``meta_data['warnings']`` and the log, and the reader form offers the detected gates.
    """

    name: str = "Image correlation (RICS/STICS/TICS/iMSD)"
    operation_type = "image_analysis"
    artifact_kind_source = "raw_measurement"
    artifact_kind_derived = "analysis_result"

    def __init__(
        self,
        name: str = "Image correlation (RICS/STICS/TICS/iMSD)",
        reading_routine: str | None = "PTU",
        channel: int = 0,
        pixel_duration: float | None = None,
        line_duration: float | None = None,
        frame_duration: float | None = None,
        pixel_size_nm: float = 40.0,
        x_range=None,
        y_range=None,
        subtract_average: str = "frame",
        max_frame_lag: int = 0,
        fftshift: bool = True,
        roi=None,
        drift_correction: str = "",
        micro_time_ranges=None,
        *args,
        **kwargs,
    ):
        """Initialize an image-correlation reader.

        Parameters
        ----------
        name : str
            Human-readable reader name.
        reading_routine : str or None
            tttrlib reading routine (e.g. ``'PTU'``).
        channel : int
            Default routing channel index.
        pixel_duration : float, optional
            Pixel dwell time in microseconds. Left unset (``None``) it is taken
            from the scanner's markers in the file being read; a value given
            here wins.
        line_duration : float, optional
            Line duration in milliseconds. Left unset (``None``) it is taken
            from the scanner's markers in the file being read; a value given
            here wins.
        frame_duration : float, optional
            Frame duration in milliseconds. Left unset it is measured from the scanner's markers,
            or ``n_lines * line_duration`` where there are none.
        pixel_size_nm : float
            Physical pixel size in nanometres.
        x_range : tuple of int, optional
            ROI x-range ``(start, stop)``.
        y_range : tuple of int, optional
            ROI y-range ``(start, stop)``.
        subtract_average : str
            Background subtraction mode (``'frame'``, ``'stack'``, or ``''``).
        max_frame_lag : int
            Largest frame lag :math:`\\Delta` to correlate. ``0`` yields the
            zero-lag slice only, i.e. a classic RICS map; larger values extend
            the carpet along time so STICS/TICS/iMSD become readable from it.
        fftshift : bool
            Whether to centre the zero-lag pixel in each spatial map.
        roi : ROI or dict, optional
            Region to restrict the correlation to — any
            :class:`chisurf.core.roi.ROI` or its serialised form. Pixels
            outside it are zeroed before correlating.
        drift_correction : str
            Empty to leave the stack alone, otherwise the reference mode
            (``'first'``, ``'previous'`` or ``'mean'``) used to estimate and
            remove inter-frame drift. Worth enabling whenever frame lags are
            used: a translation between frames is indistinguishable from
            diffusive decorrelation, so uncorrected drift inflates the fitted
            diffusion coefficient at exactly the long lags.
        micro_time_ranges : list, optional
            Micro-time ranges for photon selection, half-open ``[start, stop)`` raw channels
            (a detector setup's gates).
        """
        super().__init__(*args, **kwargs)
        self.name = name
        self.reading_routine = reading_routine
        self.channel = int(channel)
        # Optional per-dataset imaging timing parameters. These hold what the
        # user configured — ``None`` means "auto-detect" — and are never
        # overwritten by a file: a measured value is kept apart (below) and only
        # used where nothing was configured, so a corrected dwell time survives
        # every re-read. They are propagated into the ICS metadata so the models
        # can convert carpet lags into lag times.
        self.pixel_duration = pixel_duration
        self.line_duration = line_duration
        self.frame_duration = frame_duration
        # The times measured from the markers of the last scan read (µs, ms, ms); None without any.
        self._scan_times: tuple[float, float, float] | None = None
        # The pixel size (nm) in the header of the last file read; None when it names none.
        self._file_pixel_size: float | None = None
        # What the last read took as the times of the scan, for the form (:meth:`scan_times_text`).
        self._scan_times_used: str = ""
        self.pixel_size_nm = float(pixel_size_nm)
        # Optional list of TTTR routing channels defining this logical
        # tttr_channeldefinition. When present, the TTTR reader will use all of
        # these channels instead of the single "channel" index.
        if not hasattr(self, "channel_numbers"):
            self.channel_numbers = None
        self.micro_time_ranges = micro_time_ranges
        self.x_range = x_range
        self.y_range = y_range
        self.subtract_average = subtract_average
        self.max_frame_lag = int(max_frame_lag)
        self.fftshift = bool(fftshift)
        self.roi = roi
        self.drift_correction = str(drift_correction or "")

        # Optional internal cache to reuse the most recently loaded image stack
        # for previews and data loading. Keyed by filename + selection.
        self._cache_filename: str | None = None
        self._cache_images: np.ndarray | None = None
        self._cache_channels: tuple[int, ...] | None = None
        self._cache_micro_time_ranges: tuple[tuple[int, int], ...] | None = None

    def autofitrange(self, data, **kwargs):
        """Return the full data range as the default fit interval.

        Parameters
        ----------
        data : chisurf.core.base.Data
            The experimental ICS data.

        Returns
        -------
        tuple of int
            ``(0, len(y))`` on success, ``(0, 0)`` on failure.
        """
        try:
            y = data.y
            return 0, len(y)
        except Exception:
            return 0, 0

    @property
    def pixel_duration_us(self) -> float:
        """Pixel dwell time in µs; 0.0 means measured from the scanner's markers."""
        v = self.pixel_duration
        return float(v) if v is not None else 0.0

    @pixel_duration_us.setter
    def pixel_duration_us(self, value: float) -> None:
        self.pixel_duration = float(value) if float(value) > 0.0 else None

    @property
    def line_duration_ms(self) -> float:
        """Line scan time in ms; 0.0 means measured from the scanner's markers."""
        v = self.line_duration
        return float(v) if v is not None else 0.0

    @line_duration_ms.setter
    def line_duration_ms(self, value: float) -> None:
        self.line_duration = float(value) if float(value) > 0.0 else None

    @property
    def frame_duration_ms(self) -> float:
        """Frame time in ms; 0.0 means measured from the scanner's markers, or from the line time."""
        v = self.frame_duration
        return float(v) if v is not None else 0.0

    @frame_duration_ms.setter
    def frame_duration_ms(self, value: float) -> None:
        self.frame_duration = float(value) if float(value) > 0.0 else None

    # -- the excitation-window pre-flight ------------------------------------------------ #
    @property
    def windows_check(self):
        """The check of the micro-time ranges against the last TTTR read (``None``: none)."""
        return self.__dict__.get("_windows_check")

    @windows_check.setter
    def windows_check(self, value) -> None:
        self.__dict__["_windows_check"] = value

    def preflight_setup(self) -> dict:
        """The micro-time ranges as the gate of one detector on the channels read (no PIE
        windows: the ranges select photons, they are not windows of an analysis)."""
        ranges = [[int(r[0]), int(r[1])] for r in (self.micro_time_ranges or []) if len(r) >= 2]
        chs = getattr(self, "_channels_read", None) or tuple(
            self.channel_numbers or [int(self.channel)]
        )
        if not ranges:
            return {}
        detector = {"chs": list(chs), "micro_time_ranges": ranges}
        return {"windows": {}, "detectors": {"ics": detector}}

    def take_preflight_setup(self, setup: dict) -> None:
        """Read through the gate detected in the data from now on (the next read applies it)."""
        gates = setup_gates(setup).get("ics")
        if gates:
            self.micro_time_ranges = gates

    def view_spec(self):
        """Return the declarative editor spec for ICS reader settings."""
        from chisurf.core.dataspec import load_view_spec

        return load_view_spec(_VIEW_JSON)

    def _resolve_roi(self) -> ROI | None:
        """Return the configured region as an :class:`ROI`, or ``None``.

        Accepts either a live ROI object or its serialised dictionary, so a
        region restored from a project needs no special handling here.

        Returns
        -------
        ROI or None
            The region, or ``None`` when unset or unreadable.
        """
        try:
            return as_roi(getattr(self, "roi", None))
        except Exception:
            # A reader is restored from whatever a project file holds; an
            # unreadable region must not stop the data loading.
            return None

    def _effective_timing(self) -> tuple[float, float, float]:
        """Return the pixel dwell (µs), line time (ms) and frame time (ms) a read will use.

        A configured value wins over the one measured from the scanner's markers, and that over the
        scanner-agnostic default. A frame time of 0 stands for "lines per frame times line time".

        Returns
        -------
        tuple of float
            ``(pixel_duration_us, line_duration_ms, frame_duration_ms)``.
        """
        pixel_us, line_ms, frame_ms = self._scan_times or (0.0, 0.0, 0.0)
        if self.line_duration_ms:
            frame_ms = 0.0  # a corrected line time corrects the frame time with it
        return (
            self.pixel_duration_us or pixel_us or 11.1,
            self.line_duration_ms or line_ms or 3.33,
            self.frame_duration_ms or frame_ms,
        )

    def _timing_warning(self) -> str:
        """Say which times of the scan nobody gave: the fitted D is proportional to them."""
        if self._scan_times is not None:
            return ""
        pixel_us, line_ms, _ = self._effective_timing()
        assumed = []
        if not self.pixel_duration_us:
            assumed.append(f"{pixel_us:g} µs per pixel")
        if not self.line_duration_ms:
            assumed.append(f"{line_ms:g} ms per line")
        if not assumed:
            return ""
        return (
            f"The file has no scan times: {' and '.join(assumed)} assumed. "
            "Enter the times of your scan, D and the flow depend on them."
        )

    def scan_times_text(self) -> str:
        """The scan times of the last read, each with its source, and what is missing; "" before a read."""
        return self._scan_times_used

    @property
    def scan_times_quiet(self) -> bool:
        """Nothing was read yet."""
        return not self._scan_times_used

    def _describe_scan_times(self, name: str, n_lines: int) -> str:
        """Say for the file *name* with *n_lines* lines per frame which scan times are used."""
        pixel_us, line_ms, frame_ms = self._effective_timing()
        measured = self._scan_times is not None

        def source(entered: float) -> str:
            return tr("entered") if entered else tr("measured") if measured else tr("assumed")

        pixel = tr("{time} µs per pixel ({source})").format(
            time=f"{pixel_us:.4g}", source=source(self.pixel_duration_us)
        )
        line = tr("{time} ms per line ({source})").format(
            time=f"{line_ms:.4g}", source=source(self.line_duration_ms)
        )
        if frame_ms:
            taken = source(self.frame_duration_ms)
        else:
            taken = tr("{lines} × line time").format(lines=n_lines)
            frame_ms = n_lines * line_ms
        frame = tr("{time} ms per frame ({source})").format(time=f"{frame_ms:.4g}", source=taken)
        rows = [f"{name}: {pixel}, {line}, {frame}."]
        if self._timing_warning():
            rows.append(
                tr("The file has no scan times. Enter them: D and the flow depend on them.")
            )
        size = self._file_pixel_size
        if self._pixel_size_warning() and size is not None:
            rows.append(
                tr("The file names a pixel size of {file} nm, {used} nm is set.").format(
                    file=f"{size:.4g}", used=f"{self.pixel_size_nm:.4g}"
                )
            )
        return "\n".join(rows)

    def _pixel_size_warning(self) -> str:
        """Say when the file names another pixel size than the one that is set."""
        size, used = self._file_pixel_size, float(self.pixel_size_nm)
        if size is None or abs(size - used) <= 0.01 * used:
            return ""
        return f"The file names a pixel size of {size:.4g} nm, {used:.4g} nm is set."

    def _load_images(self, fn: pathlib.Path, channels: tuple[int, ...], mtr_norm):
        """Return the image stack for a file, reading TIFF or TTTR as needed.

        Parameters
        ----------
        fn : pathlib.Path
            Path to a TIFF stack or a TTTR container.
        channels : tuple of int
            Routing channels used for TTTR/CLSM reconstruction.
        mtr_norm : tuple or None
            Normalized micro-time ranges, or ``None``.

        Returns
        -------
        numpy.ndarray or None
            Stack of shape ``(n_frames, ny, nx)``, or ``None`` when the file
            could not be interpreted as an image stack.
        """
        self.windows_check = None  # the check is of the stack read now
        self._scan_times = self._file_pixel_size = None  # and so are the numbers of the scan
        suffix = fn.suffix.lower()
        if suffix in (".tif", ".tiff"):
            arr = np.asarray(_load_tiff_stack(fn.as_posix()))
            if arr.ndim == 2:
                arr = arr[None, ...]
            elif arr.ndim == 3 and arr.shape[-1] in (3, 4):
                # Colour image (ny, nx, channels)
                ch = int(getattr(self, "channel", 0) or 0)
                ch = max(0, min(ch, arr.shape[-1] - 1))
                arr = arr[..., ch][None, ...]
            elif arr.ndim == 3:
                pass  # already (n_frames, ny, nx)
            elif arr.ndim == 4:
                ch = int(getattr(self, "channel", 0) or 0)
                ch = max(0, min(ch, arr.shape[-1] - 1))
                arr = arr[..., ch]
            else:
                return None
            return np.asarray(arr, dtype=float)

        # TTTR/CLSM reconstruction. The full TTTR object plus a channel list is
        # passed to CLSMImage rather than pre-filtering the TTTR, which is the
        # pattern used throughout the tttrlib examples and avoids empty
        # selections.
        if self.reading_routine:
            tttr_all = self._open_tttr(fn.as_posix(), self.reading_routine)
        else:
            tttr_all = self._open_tttr(fn.as_posix())

        # The ranges are setup gates, half-open [start, stop); CLSMImage takes inclusive ranges.
        mtr_arg = ranges_to_inclusive(mtr_norm) if mtr_norm else None

        # The ranges gate the photons in the data's channels: held against its excitation pulses.
        self._channels_read = tuple(int(c) for c in channels)
        if mtr_arg:
            self.run_windows_preflight(tttr_all)

        kwargs = dict(tttr_data=tttr_all, channels=list(channels), fill=True)
        if mtr_arg:
            kwargs["micro_time_ranges"] = mtr_arg
        clsm = tttrlib.CLSMImage(**kwargs)
        # From the markers, not from the header: many files name no times there, and others hold a
        # placeholder (one clock per pixel, where the scanner stayed 20 µs).
        self._scan_times = scan_times(clsm, tttr_all)
        self._file_pixel_size = pixel_size_in_header(tttr_all.header)
        images = np.asarray(clsm.intensity, dtype=float)
        if images.ndim == 2:
            images = images[None, ...]
        return images

    def read(
        self, filename: str | None = None, *args, **kwargs
    ) -> chisurf.core.data.ExperimentDataCurveGroup:
        """Read an image stack and return its spatiotemporal correlation carpet.

        Parameters
        ----------
        filename : str, optional
            Path to the TTTR file or TIFF stack.

        Returns
        -------
        chisurf.core.data.ExperimentDataCurveGroup
            Group containing one curve whose ``y`` is the flattened carpet and
            whose ``meta_data['ics']`` holds the carpet, lag grids and timing.
        """
        group = chisurf.core.data.ExperimentDataCurveGroup([])
        if filename is None:
            return group
        if isinstance(filename, (list, tuple)):
            if not filename:
                return group
            filename = filename[0]
        fn = pathlib.Path(filename)
        if not fn.is_file():
            return group

        chs = getattr(self, "channel_numbers", None)
        if chs is None:
            chs = [int(getattr(self, "channel", 0) or 0)]
        try:
            current_channels = tuple(sorted({int(c) for c in chs}))
        except Exception:
            current_channels = (int(getattr(self, "channel", 0) or 0),)

        mtr_norm = None
        mtr_value = getattr(self, "micro_time_ranges", None)
        if isinstance(mtr_value, (list, tuple)):
            tmp = []
            for r in mtr_value:
                if isinstance(r, (list, tuple)) and len(r) >= 2:
                    try:
                        tmp.append((int(r[0]), int(r[1])))
                    except Exception:
                        continue
            if tmp:
                mtr_norm = tuple(tmp)

        use_cache = (
            self._cache_filename is not None
            and str(fn) == self._cache_filename
            and self._cache_images is not None
            and getattr(self, "_cache_channels", None) == current_channels
            and getattr(self, "_cache_micro_time_ranges", None) == mtr_norm
        )
        if use_cache:
            images = np.asarray(self._cache_images, dtype=float)
        else:
            images = self._load_images(fn, current_channels, mtr_norm)
            if images is None:
                return group
            self._cache_filename = str(fn)
            self._cache_images = images
            self._cache_channels = current_channels
            self._cache_micro_time_ranges = mtr_norm

        x_range = self.x_range
        if not isinstance(x_range, (list, tuple)) or len(x_range) < 2:
            x_range = (0, -1)
        y_range = self.y_range
        if not isinstance(y_range, (list, tuple)) or len(y_range) < 2:
            y_range = (0, -1)

        # Drift correction runs before correlation: a translation between frames
        # is indistinguishable from diffusive decorrelation, so leaving it in
        # inflates the diffusion coefficient fitted from long frame lags.
        roi = self._resolve_roi()
        drift_shifts = None
        drift_mode = str(getattr(self, "drift_correction", "") or "")
        if drift_mode:
            images, drift_shifts = correct_drift(images, reference=drift_mode, roi=roi)

        max_lag = max(0, int(getattr(self, "max_frame_lag", 0) or 0))
        pixel_duration_us, line_duration_ms, frame_duration_ms = self._effective_timing()
        timing = IcsTiming(
            pixel_duration_us=pixel_duration_us,
            line_duration_ms=line_duration_ms,
            frame_duration_ms=frame_duration_ms,
            pixel_size_nm=float(getattr(self, "pixel_size_nm", 40.0) or 40.0),
        )
        settings = IcsSettings(
            x_range=(int(x_range[0]), int(x_range[1])),
            y_range=(int(y_range[0]), int(y_range[1])),
            frame_lags=tuple(range(0, max_lag + 1)),
            subtract_average=getattr(self, "subtract_average", "frame") or "",
            timing=timing,
        )

        carpet = compute_ics_carpet(
            images, settings=settings, mask=roi, use_fftshift=bool(self.fftshift)
        )

        y = carpet.ravel()
        ey = np.asarray(carpet.error, dtype=float).ravel()
        ey = np.where(ey > 0, ey, 1.0)
        # Lags without a pair of pixels, and the zero lag within a frame: there every photon is
        # correlated with itself, which adds 1 / <counts> to G and is not in any model.
        ey[~np.isfinite(ey)] = NO_WEIGHT
        nowhere = (carpet.pixel_shift == 0) & (carpet.line_shift == 0)
        ey[((carpet.frame_lags[:, None, None] == 0) & nowhere).ravel()] = NO_WEIGHT
        x = np.arange(y.size, dtype=float)

        intensity_mean = images.mean(axis=0) if images.ndim == 3 else None

        meta_ics = carpet.to_meta()
        meta_ics.update(
            {
                "filename": str(fn),
                "n_frames": int(images.shape[0]),
                "max_frame_lag": max_lag,
                "micro_time_ranges": mtr_norm,
                "intensity_stack": images,
                "intensity_mean": intensity_mean,
                "roi": roi.to_dict() if roi is not None else None,
                "drift_correction": drift_mode or None,
                # Keeping the shifts makes the correction auditable: a drift larger
                # than the beam waist means the long lags were compromised.
                "drift_shifts": drift_shifts,
            }
        )

        meta_all_warnings = []
        window_warning = self.windows_check_text() if mtr_norm is not None else ""
        for warning in (self._timing_warning(), self._pixel_size_warning(), window_warning):
            if warning:
                logging.warning("ICS %s: %s", fn.name, warning)
                meta_all_warnings.append(warning)

        self._scan_times_used = self._describe_scan_times(fn.name, int(images.shape[-2]))

        n_lags, ny, nx = carpet.shape
        from chisurf.core.experiments.ics.data import carpet_coordinates

        meta_all: dict[str, Any] = {
            "ics": meta_ics,
            # Where each flattened value sits, by name -- what a model fitted
            # to the carpet is a function of. Generic: a model reads the names,
            # never this reader.
            "coordinates": carpet_coordinates(meta_ics),
            # Instrument numbers a model may name but not fit.
            "parameter_defaults": {"pxl_size": float(timing.pixel_size_nm)},
            # Scan times that had to be assumed, and the excitation-window pre-flight of the
            # micro-time ranges the stack was read with.
            "warnings": meta_all_warnings,
            # Experiment-agnostic grid description so GUI components can reason
            # about the layout of the flattened carpet without knowing about ICS.
            "grid": {
                "ndim": 3,
                "shape": (int(n_lags), int(ny), int(nx)),
                "order": "C",
                "size": int(y.size),
            },
        }

        # What the error bars of a fit are taken from (chisurf.core.fitting.repeats).
        meta_all["points_vary_together"] = True
        if carpet.parts is not None:
            meta_all["repeats"] = carpet.parts.reshape(len(carpet.parts), -1)

        data = chisurf.core.data.DataCurve(
            name=fn.stem,
            x=x,
            y=y,
            ey=ey,
            filename=str(fn),
            data_reader=self,
            meta_data=meta_all,
            load_filename_on_init=False,
        )
        group.append(data)
        group.data_reader = self
        return group
