"""One loader for multi-channel microscopy images (TIFF stacks and TTTR/PTU).

Colocalization — and any other multi-channel pixel analysis — needs the same
thing from very different files: a ``(frame, channel, y, x)`` intensity stack
with named channels. This module is that single seam.

* **Camera / TIFF images** (``.tif``, ``.tiff``) are read through
  :mod:`chisurf.plugins.core.formats.image`, with their axis order taken from the file's
  ImageJ hyperstack metadata rather than guessed.
* **Photon streams** (``.ptu``, ``.ht3``, …) are turned into images by filling a
  confocal-scan image from the marker records, one channel per detector routing
  channel (or per named detector window when a setup provides them).

Both paths return the same :class:`ImageStack`, so downstream analyses never
branch on the file format.
"""

from __future__ import annotations

import dataclasses
import pathlib

import numpy as np

from chisurf.core.runtime.heap import trim_heap

from .intensity import clsm_counts

__all__ = [
    "ImageStack",
    "TTTR_SUFFIXES",
    "header_pixel_size_nm",
    "is_photon_stream",
    "load_image_stack",
]

#: File suffixes read as photon streams (confocal scan) rather than as images.
TTTR_SUFFIXES = frozenset({".ptu", ".ht3", ".pt3", ".pt2", ".t3r", ".spc", ".hdf", ".ht2"})


@dataclasses.dataclass
class ImageStack:
    """A multi-channel image stack with named channels.

    Attributes
    ----------
    data : numpy.ndarray
        Intensities shaped ``(n_frames, n_channels, ny, nx)``.
    channel_names : list of str
        One name per channel (``"ch0"`` … or the detector-window names).
    source : str
        Path the stack was read from.
    kind : str
        ``"image"`` for TIFF-like files, ``"tttr"`` for photon streams.
    metadata : dict
        Reader-specific extras (axis order, header fields, …).
    """

    data: np.ndarray
    channel_names: list[str]
    source: str = ""
    kind: str = "image"
    metadata: dict = dataclasses.field(default_factory=dict)

    @property
    def n_frames(self) -> int:
        """Return the number of frames in the stack."""
        return int(self.data.shape[0])

    @property
    def n_channels(self) -> int:
        """Return the number of channels in the stack."""
        return int(self.data.shape[1])

    @property
    def frame_shape(self) -> tuple[int, int]:
        """Return the ``(ny, nx)`` shape of a single frame."""
        return int(self.data.shape[2]), int(self.data.shape[3])

    def channel_index(self, channel) -> int:
        """Return the integer index of *channel* given as an index or a name.

        Parameters
        ----------
        channel : int or str
            Channel index, or one of :attr:`channel_names`.

        Returns
        -------
        int
            The channel index.
        """
        if isinstance(channel, str):
            if channel not in self.channel_names:
                raise KeyError(f"unknown channel {channel!r}; have {self.channel_names}")
            return self.channel_names.index(channel)
        return int(channel)

    def image(self, channel, frame: int | None = None) -> np.ndarray:
        """Return a 2-D map for *channel*, summed over frames unless *frame* is given.

        Parameters
        ----------
        channel : int or str
            Channel index or name.
        frame : int, optional
            Single frame to return; ``None`` sums the whole stack.

        Returns
        -------
        numpy.ndarray
            2-D ``(ny, nx)`` intensity map.
        """
        idx = self.channel_index(channel)
        if frame is None:
            return np.asarray(self.data[:, idx].sum(axis=0), dtype=float)
        return np.asarray(self.data[int(frame), idx], dtype=float)

    def frames(self, channel) -> np.ndarray:
        """Return the ``(n_frames, ny, nx)`` stack of *channel* (movie source)."""
        return np.asarray(self.data[:, self.channel_index(channel)], dtype=float)


def is_photon_stream(path) -> bool:
    """Return whether *path* is read as a photon stream rather than as an image."""
    return pathlib.Path(path).suffix.lower() in TTTR_SUFFIXES


# --- TIFF / camera images ----------------------------------------------------


def _read_image_array(path: str) -> tuple[np.ndarray, str]:
    """Read an image file into ``(array, axes)``."""
    from chisurf.plugins.core.formats.image import read_labelled

    arr, axes = read_labelled(path)
    return np.asarray(arr), axes


def _stack_from_axes(arr: np.ndarray, axes: str, channel_axis) -> tuple[np.ndarray, dict]:
    """Reshape a labelled array to ``(frame, channel, y, x)``.

    ``axes`` is a label string (``"TCYX"``, ``"ZYX"``, ``"YXS"``, ``"I"``/``"Q"``
    for unlabelled). ``C``/``S`` axes become channels, ``T``/``Z`` frames. A
    single unlabelled axis is ambiguous — it is taken as channels when it is
    short (≤ 4 planes, the usual two/three-colour image) and as frames
    otherwise; *channel_axis* overrides that guess, and ``"none"`` says there is
    no channel axis at all, so every non-YX axis is a frame. That last case is
    not exotic: a plain TIFF stack carries no ImageJ metadata, so a four-frame
    time series arrives unlabelled and would otherwise be guessed into a
    four-channel single frame, which any frame-wise analysis then rejects for
    having one frame. Writing the stack with ``axes="TYX"`` settles it.
    """
    axes = axes.upper()
    if len(axes) != arr.ndim:
        axes = "Q" * (arr.ndim - 2) + "YX"
    if "Y" not in axes or "X" not in axes:
        raise ValueError(f"image axes {axes!r} carry no Y/X plane")

    unlabelled = [i for i, a in enumerate(axes) if a in "QI"]
    channel_axes = [i for i, a in enumerate(axes) if a in "CS"]
    frame_axes = [i for i, a in enumerate(axes) if a in "TZ"]
    no_channels = isinstance(channel_axis, str) and channel_axis.lower() == "none"
    if no_channels:
        channel_axes = []
        frame_axes = [i for i in range(arr.ndim) if axes[i] not in "YX"]
        unlabelled = []
    elif channel_axis is not None:
        forced = (
            axes.index(str(channel_axis).upper())
            if isinstance(channel_axis, str)
            else int(channel_axis)
        )
        channel_axes = [forced]
        frame_axes = [i for i in range(arr.ndim) if i not in channel_axes and axes[i] not in "YX"]
        unlabelled = []
    elif not channel_axes and unlabelled:
        guess = unlabelled[0]
        if arr.shape[guess] <= 4:
            channel_axes = [guess]
            unlabelled = unlabelled[1:]
        else:
            frame_axes = frame_axes + [guess]
            unlabelled = unlabelled[1:]
    frame_axes = frame_axes + unlabelled

    y_axis = axes.index("Y")
    x_axis = axes.index("X")
    order = frame_axes + channel_axes + [y_axis, x_axis]
    moved = np.transpose(arr, order)
    n_frames = int(np.prod([arr.shape[i] for i in frame_axes])) if frame_axes else 1
    n_channels = int(np.prod([arr.shape[i] for i in channel_axes])) if channel_axes else 1
    stack = moved.reshape(n_frames, n_channels, arr.shape[y_axis], arr.shape[x_axis])
    return np.asarray(stack, dtype=np.float32), {"axes": axes}


# --- photon streams ----------------------------------------------------------


def _stack_from_tttr(path: str, channels, windows) -> tuple[np.ndarray, list[str], dict]:
    """Fill a confocal-scan image stack from a photon-stream file.

    One image channel per detector routing channel, or per named detector window
    when *windows* (``{name: {"chs": [...], "micro_time_ranges": [...]}}``) is
    given — so a PIE/micro-time-gated window is a "colour" like any other.
    """
    from chisurf.plugins.core.formats.photon_views import photon_column

    from .pixel_maps import build_clsm_windowed, get_tttr, ranges_for_data, scan_times

    tttr = get_tttr(str(path))
    if windows:
        specs = [
            (
                name,
                list(det.get("chs", [0]) or [0]),
                ranges_for_data(
                    det.get("micro_time_ranges"), det.get("micro_time_resolution_ps"), tttr
                ),
            )
            for name, det in windows.items()
        ]
    else:
        if channels is None:
            # Only *photon* events carry a detector channel. Scanner markers are
            # events too, and they reuse the routing-channel field to carry their
            # marker code — so enumerating every distinct routing channel invents
            # an image channel per marker (a scan with line/frame markers 1/2/4
            # came back as five channels, four of them empty).
            routing = photon_column(tttr, "routing_channels")
            event_type = photon_column(tttr, "event_types")
            if event_type.shape == routing.shape:
                routing = routing[event_type == 0]
            used = [int(c) for c in np.unique(routing)]
        else:
            used = [int(c) for c in channels]
        specs = [(f"ch{c}", [c], []) for c in used]
    if not specs:
        raise ValueError(f"no detector channels found in {path}")

    # Each channel goes into the stack as it is made and its image is let go: all of them kept
    # until a final stacking held the whole measurement twice, and each image is as large.
    names = [name for name, _, _ in specs]
    for i, (_, chs, mtr) in enumerate(specs):
        clsm = build_clsm_windowed(tttr, chs, mtr)
        intensity = clsm_counts(clsm)
        if intensity.ndim == 2:
            intensity = intensity[np.newaxis]
        if i == 0:
            times = scan_times(clsm, tttr)
            n_frames = intensity.shape[0]
            stack = np.empty((n_frames, len(specs), *intensity.shape[1:]), dtype=np.float32)
        n_frames = min(n_frames, intensity.shape[0])
        stack[:n_frames, i] = intensity[:n_frames]
        del intensity, clsm
    trim_heap()
    stack = stack[:n_frames]
    # ChiSurf-generated PTU demos carry their requested visible frame count in
    # a private header tag. Scanner marker reconstruction describes frames by
    # intervals, so the final interval can be absent even though the requested
    # frame is valid. Duplicate only that terminal demo frame; never infer or
    # pad arbitrary external acquisitions.
    try:
        tags = tttr.header.tags
        tags = tags() if callable(tags) else tags
        expected = next(
            int(tag["value"]) for tag in tags if tag.get("name") == "ChiSurf_DemoFrames"
        )
        if expected == stack.shape[0] + 1 and stack.shape[0] > 0:
            stack = np.concatenate((stack, stack[-1:, ...]), axis=0)
    except (AttributeError, KeyError, StopIteration, TypeError, ValueError):
        pass
    # pixel (µs), line and frame (ms); None when the markers give no time
    return stack, names, {"n_photons": int(len(tttr)), "scan_times": times}


def header_pixel_size_nm(filename: str) -> float | None:
    """The pixel size a photon-stream image file records (``ImgHdr_PixResol``, um), in nm.

    A scan written by a PicoQuant system or by ChiSurf's Record tool carries it, so a
    resolution or a PSF width comes out in nm without the user typing what the file already
    says. ``None``
    for a TIFF, a file without the tag, or one that cannot be read.

    Parameters
    ----------
    filename : str
        The image file.

    Returns
    -------
    float or None
    """
    if pathlib.Path(filename).suffix.lower() not in (".ptu", ".pto"):
        return None
    try:
        import tttrlib

        header = tttrlib.TTTR(str(filename)).header
    except Exception:  # noqa: BLE001 - no readable header: the size stays unknown
        return None
    return pixel_size_in_header(header)


def pixel_size_in_header(header) -> float | None:
    """The pixel size (nm) in the header of an open photon stream, None when it names none."""
    import json

    try:
        tags = json.loads(header.json).get("tags", [])
    except (AttributeError, TypeError, ValueError):
        return None
    for tag in tags:
        if tag.get("name") == "ImgHdr_PixResol":
            try:
                value = float(tag.get("value"))
            except (TypeError, ValueError):
                return None
            return value * 1e3 if value > 0 else None
    return None


def load_image_stack(
    path,
    *,
    channels=None,
    windows=None,
    channel_axis=None,
    channel_names=None,
) -> ImageStack:
    """Load *path* into a ``(frame, channel, y, x)`` :class:`ImageStack`.

    Dispatches on the file suffix: photon streams (``.ptu``, ``.ht3``, …) are
    reconstructed into a confocal-scan image, everything else is read as a TIFF /
    camera image with the axis order the file declares.

    Parameters
    ----------
    path : str or pathlib.Path
        Image or photon-stream file.
    channels : sequence of int, optional
        Photon streams only: detector routing channels to fill (default: every
        channel present in the file).
    windows : dict, optional
        Photon streams only: named detector windows
        (``{name: {"chs": [...], "micro_time_ranges": [...]}}``) used as image
        channels instead of raw routing channels.
    channel_axis : int or str, optional
        Images only: force which array axis holds the channels, overriding the
        axis labels / the short-axis heuristic. Pass ``"none"`` when the file has
        no channel axis and every plane is a frame — a short frame series is
        otherwise read as a multi-channel single frame.
    channel_names : sequence of str, optional
        Override the generated channel names.

    Returns
    -------
    ImageStack
        The loaded stack.
    """
    path = str(path)
    if is_photon_stream(path):
        data, names, meta = _stack_from_tttr(path, channels, windows)
        kind = "tttr"
    else:
        arr, axes = _read_image_array(path)
        data, meta = _stack_from_axes(arr, axes, channel_axis)
        names = [f"ch{i}" for i in range(data.shape[1])]
        kind = "image"
    if channel_names:
        names = [str(n) for n in channel_names][: data.shape[1]]
        names += [f"ch{i}" for i in range(len(names), data.shape[1])]
    return ImageStack(data=data, channel_names=list(names), source=path, kind=kind, metadata=meta)
