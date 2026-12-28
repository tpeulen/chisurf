"""Qt-free view-model backing the colocalization imaging tool.

Holds the analysis settings the AutoForm binds to, runs the Qt-free compute, and
exposes the maps / histogram / metric rows the ``coloc.view.json`` sections read.
"""

from __future__ import annotations

import logging
import pathlib
from collections.abc import Callable

import numpy as np

from chisurf.core.fluorescence.imaging import ColocalizationResult
from chisurf.core.roi import RegionCollection

from .. import core as _core

logger = logging.getLogger(__name__)

_VIEW_JSON = pathlib.Path(__file__).parent / "coloc.view.json"


class ColocViewModel:
    """State + logic for the interactive two-channel colocalization tool (no Qt)."""

    def __init__(self) -> None:
        #: The authored view spec (also the anchor for view-relative resources).
        self._view_json = _VIEW_JSON
        # ── AutoForm-bound settings ──
        #: Detector setup whose named windows become the image channels ("" = raw).
        self.setup_name: str = ""
        self.filename: str = ""
        self.channel_a: str = ""
        self.channel_b: str = ""
        #: Frame index; ``-1`` sums every frame of the stack.
        self.frame: int = -1
        #: Images with unlabelled axes: how to read the extra axis.
        self.channel_axis_mode: str = "auto"
        self.auto_background: bool = True
        self.background_quantile: float = 0.05
        self.background_a: float = 0.0
        self.background_b: float = 0.0
        self.auto_threshold: bool = False
        self.threshold_a: float = 0.0
        self.threshold_b: float = 0.0
        self.gate_enabled: bool = False
        #: Gate regions on the intensity scatter — the typed box, a painted
        #: population, anything drawn — combined by the collection's rule.
        self.gates = RegionCollection(combine="or", name="gate")
        #: Paint buffer over the histogram bins; the gate brush writes into it.
        self.gate_paint: np.ndarray | None = None
        self.gate_a_min: float = 0.0
        self.gate_a_max: float = 0.0
        self.gate_b_min: float = 0.0
        self.gate_b_max: float = 0.0
        self.bins: int = 128
        self.log_histogram: bool = True
        self.costes_test: bool = False
        self.costes_block: int = 4
        self.costes_randomizations: int = 200
        self.costes_seed: int = 0
        self.ccf_max_shift: int = 0
        self.profile_bins: int = 30
        self.object_analysis: bool = False
        self.object_min_size: int = 4
        self.object_smoothing: float = 0.0
        self.object_split: bool = False
        self.object_distance: float = 3.0
        self.brush_size: int = 9
        self.colormap: str = "magma"
        # ── detector windows from the selected setup ──
        #: ``{window: {"chs": [...], "micro_time_ranges": [...]}}`` (empty = raw channels).
        self.detectors: dict[str, dict] = {}
        #: Painted region the analysis is restricted to (``None`` = whole image).
        self.roi_mask: np.ndarray | None = None
        # ── runtime state ──
        self._stack = None
        self._result: ColocalizationResult | None = None
        self._metrics: dict = {}
        #: The channel pair of the result.
        self._computed_pair: tuple[str, str] = ("", "")
        self.results_text: str = (
            "Pick a TIFF stack or photon-stream image in the Input section and press Run."
        )
        self._observers: list[Callable[[str], None]] = []

    # ── observer hook ──
    def add_observer(self, cb: Callable[[str], None]) -> None:
        """Register *cb* to be called with an event name on every change."""
        self._observers.append(cb)

    def notify(self, event: str = "changed") -> None:
        """Notify observers that state changed."""
        for cb in list(self._observers):
            try:
                cb(event)
            except Exception:
                logger.debug("colocalization observer failed", exc_info=True)

    def view_spec(self):
        """Resolve AutoForm's view spec from the authored view.json."""
        from chisurf.core.dataspec import load_view_spec

        return load_view_spec(_VIEW_JSON)

    # ── file / channels ──
    def set_filename(self, path: str) -> None:
        """Adopt a new source file and drop the previous result."""
        path = str(path or "")
        if path == self.filename:
            return
        self.filename = path
        self._stack = None
        self._result = None
        self._metrics = {}
        if not (self.detectors and self._uses_windows()):
            # Channel identities came from the previous file; with a setup selected
            # the named windows stay valid across files.
            self.channel_a = ""
            self.channel_b = ""
        self.results_text = f"Loaded {pathlib.Path(path).name}. Press Run."
        self.notify("file")

    def apply_setup_settings(self, payload: dict) -> None:
        """Adopt the detector windows of a picked setup as the image channels.

        The shared hook every imaging step implements: the setup's named windows
        (green / red / …, each a channel set plus optional micro-time gates) become
        the channels offered for the colocalization pair, instead of the raw
        routing-channel numbers found in the file. An empty payload clears them.

        Parameters
        ----------
        payload : dict
            ``{"name": <setup>, "detectors": {...}}`` from the setup picker.
        """
        from chisurf.core.fluorescence.imaging import windows_from_payload

        name = str((payload or {}).get("name") or (payload or {}).get("setup_name") or "")
        try:
            windows = windows_from_payload(payload or {})
        except Exception:
            logger.debug("apply_setup_settings failed", exc_info=True)
            windows = {}
        if name == self.setup_name and windows == self.detectors:
            return
        self.setup_name = name
        self.detectors = windows
        # The channel identities changed; drop the stale pair and result.
        self.channel_a = ""
        self.channel_b = ""
        self._stack = None
        self._result = None
        self._metrics = {}
        self.notify("setup")

    #: The Setup choice that keeps the raw routing channels of the file.
    RAW_SETUP = "— raw detector channels —"
    #: What the Setup choice shows for windows handed over without a saved name (the Image Tools hub's Setup).
    SHARED_SETUP = "— Image Tools setup —"

    @staticmethod
    def _read_setups() -> dict:
        """The saved detector setups by name (what *Setup: Channel Definition* saves); ``{}`` without a store."""
        try:
            from chisurf.core.data_io.detector_setups import load_detector_setups

            setups = (load_detector_setups() or {}).get("setups") or {}
        except Exception:  # noqa: BLE001 - no store: only the raw channels
            logger.debug("detector setups unavailable", exc_info=True)
            setups = {}
        return dict(setups) if isinstance(setups, dict) else {}

    def setup_choices(self) -> list[str]:
        """The saved detector setups the Setup choice offers, after the raw-channel entry.

        The choice asks on every frame, and opening the store costs a few hundred milliseconds,
        so it is read on a worker thread (again after a few seconds, for setups saved meanwhile);
        the list fills in when it lands.
        """
        import threading
        import time

        cached = getattr(self, "_setup_cache", None)
        stale = cached is None or time.monotonic() - cached[0] > 5.0
        if stale and not getattr(self, "_setup_loading", False):
            self._setup_loading = True

            def load():
                try:
                    self._setup_cache = (time.monotonic(), self._read_setups())
                finally:
                    self._setup_loading = False
                self.notify("setup_choices")

            threading.Thread(target=load, name="coloc-setups", daemon=True).start()
        names = sorted((cached or (0.0, {}))[1])
        current = self.setup_pick
        if current not in names and current != self.RAW_SETUP:
            names.append(current)
        return [self.RAW_SETUP, *names]

    @property
    def setup_pick(self) -> str:
        """The Setup choice: the picked setup's name, the hub's windows, or the raw-channel entry."""
        if self.setup_name:
            return self.setup_name
        return self.SHARED_SETUP if self.detectors else self.RAW_SETUP

    @setup_pick.setter
    def setup_pick(self, value: str) -> None:
        if value == self.SHARED_SETUP:
            return  # already in force
        name = "" if value in ("", self.RAW_SETUP) else str(value)
        if not name:
            self.apply_setup_settings({})
            return
        import time

        setups = self._read_setups()  # a pick is a user action: read the store now
        self._setup_cache = (time.monotonic(), setups)
        settings = dict(setups.get(name) or {})
        self.apply_setup_settings({**settings, "name": name})

    def window_names(self) -> list[str]:
        """Return the detector-window names of the selected setup (may be empty)."""
        return list(self.detectors.keys())

    def channel_names(self) -> list[str]:
        """Return the pickable channel names.

        The selected setup's detector windows when one is chosen (available
        immediately, before any file is read), otherwise the channels of the
        loaded stack.
        """
        if self.detectors and self._uses_windows():
            return self.window_names()
        return list(self._stack.channel_names) if self._stack is not None else []

    def _uses_windows(self) -> bool:
        """Return whether detector windows apply (photon streams only)."""
        if not self.filename:
            return True
        from chisurf.core.fluorescence.imaging import is_photon_stream

        return is_photon_stream(self.filename)

    def refresh_display(self, value=None) -> None:
        """Show the picked pair; a result of another pair is dropped, it would stand under its name."""
        if self._result is not None and (self.channel_a, self.channel_b) != self._computed_pair:
            self._result = None
            self._metrics = {}
            self.results_text = f"{self.channel_a} vs {self.channel_b}: press Run."
        self.notify("run")

    def _channel_axis(self):
        """Return the ``channel_axis`` override implied by :attr:`channel_axis_mode`."""
        return {"auto": None, "first axis": 0}.get(self.channel_axis_mode, None)

    def _gate(self):
        """Return the scatter-plane gate, or ``None`` when disabled.

        The rectangle, the painted population and anything else drawn are
        entries in one :class:`~chisurf.core.roi.RegionCollection`, so they
        *compose* by its rule. Before, a painted gate simply won over the
        rectangle and there was no way to say "this cloud **and** above that
        threshold".
        """
        if not self.gate_enabled:
            return None
        self._sync_box_gate()
        return self.gates.combined()

    def gate_extent(self) -> tuple:
        """Return ``(a0, a1, b0, b1)``: the intensity span the histogram covers.

        The joint histogram is drawn on these axes, so a gate drawn on the plane
        is already in the intensities the analysis works in — no bin conversion
        at the call sites, and the axes read what the user is actually choosing.
        """
        if self._result is None:
            return (0.0, 1.0, 0.0, 1.0)
        edges_a = self._result.histogram.get("edges_a")
        edges_b = self._result.histogram.get("edges_b")
        if edges_a is None or edges_b is None or len(edges_a) < 2:
            return (0.0, 1.0, 0.0, 1.0)
        return (float(edges_a[0]), float(edges_a[-1]), float(edges_b[0]), float(edges_b[-1]))

    def _sync_box_gate(self) -> None:
        """Keep the typed rectangle in step with the region list.

        The four spin boxes are the way to type a box exactly; the list is the
        way to see and combine it. One entry, named ``box``, is the same thing
        in both.

        The upper bounds are nudged to the next representable float because a
        ``RectangleROI`` is half-open — ``[min, max)`` — while a typed range
        means ``[min, max]``, and the difference is exactly the brightest pixel.
        """
        if self.gate_a_max <= self.gate_a_min or self.gate_b_max <= self.gate_b_min:
            self.gates.remove("box")
            return
        from chisurf.core.roi import RectangleROI

        box = RectangleROI(
            self.gate_a_min,
            self.gate_b_min,
            float(np.nextafter(self.gate_a_max, np.inf)),
            float(np.nextafter(self.gate_b_max, np.inf)),
            name="box",
        )
        entry = self.gates.get("box")
        if entry is None:
            self.gates.add(box)
        else:
            entry.roi = box

    def gate_histogram(self):
        """The joint histogram, for measuring regions drawn on it."""
        return self.histogram_image()

    # ── spatial ROI (painted on the channel-A map) ──
    def _roi(self):
        """Return the painted region as a :class:`MaskROI`, or ``None``.

        Returning a ROI rather than a bare array means the painted region
        composes with the other selections (``roi & ThresholdROI(...)``) and
        serialises, like every other region in ChiSurf.
        """
        if self.roi_mask is None:
            return None
        mask = np.asarray(self.roi_mask) > 0
        if not mask.any():
            return None
        from chisurf.core.roi import MaskROI

        return MaskROI(mask, name="painted")

    def brush_kernel(self):
        """Return the paint kernel for the ROI brush (a square of ``brush_size``)."""
        size = max(int(self.brush_size), 1)
        return np.ones((size, size))

    def on_roi_drawn(self) -> None:
        """Recompute after the ROI brush stroke finished."""
        self.compute()

    def clear_roi(self) -> None:
        """Drop the painted ROI and recompute over the whole image."""
        if self.roi_mask is not None:
            self.roi_mask = np.zeros_like(np.asarray(self.roi_mask))
        self.compute()

    # ── compute ──
    def compute(self, progress: Callable[[float, str], None] | None = None) -> bool:
        """Load the image (if needed) and evaluate every colocalization coefficient.

        Parameters
        ----------
        progress : callable, optional
            Called as ``progress(fraction, text)`` while working.

        Returns
        -------
        bool
            Whether the computation produced a result.
        """
        if not self.filename:
            return False
        if progress:
            progress(0.1, "Loading image…")
        try:
            names = self.channel_names()
            channel_a = self.channel_a or (names[0] if names else 0)
            channel_b = self.channel_b or (names[1] if len(names) > 1 else 1)
            out = _core.compute_colocalization(
                self.filename,
                channel_a=channel_a,
                channel_b=channel_b,
                frame=None if int(self.frame) < 0 else int(self.frame),
                windows=self.detectors if (self.detectors and self._uses_windows()) else None,
                channel_axis=self._channel_axis(),
                auto_background=bool(self.auto_background),
                background_quantile=float(self.background_quantile),
                background_a=float(self.background_a),
                background_b=float(self.background_b),
                threshold_a=float(self.threshold_a),
                threshold_b=float(self.threshold_b),
                auto_threshold=bool(self.auto_threshold),
                gate=self._gate(),
                bins=int(self.bins),
                costes_test=bool(self.costes_test),
                costes_block=int(self.costes_block),
                costes_randomizations=int(self.costes_randomizations),
                costes_seed=int(self.costes_seed),
                ccf_max_shift=int(self.ccf_max_shift),
                ccf_2d=bool(self.ccf_max_shift),
                profiles=True,
                profile_bins=int(self.profile_bins),
                roi=self._roi(),
                object_analysis=bool(self.object_analysis),
                object_min_size=int(self.object_min_size),
                object_smoothing=float(self.object_smoothing),
                object_split=bool(self.object_split),
                object_distance=float(self.object_distance),
            )
        except Exception as exc:
            logger.debug("colocalization compute failed", exc_info=True)
            self.results_text = f"Failed: {exc}"
            self.notify("run")
            return False
        if progress:
            progress(0.9, "Computing coefficients…")
        self._stack = out["stack"]
        result: ColocalizationResult = out["result"]
        self._result = result
        self._metrics = out["metrics"]
        # The brush overlay needs a mask of the image's shape to paint into.
        shape = np.asarray(out["image_a"]).shape
        if self.roi_mask is None or np.asarray(self.roi_mask).shape != shape:
            self.roi_mask = np.zeros(shape, dtype=float)
        # ... and the scatter gate needs one shaped like the joint histogram.
        hist = result.histogram.get("histogram")
        if hist is not None:
            if self.gate_paint is None or np.asarray(self.gate_paint).shape != hist.shape:
                self.gate_paint = np.zeros(hist.shape, dtype=float)
        names = self.channel_names()
        if names:
            self.channel_a = str(channel_a) if str(channel_a) in names else names[0]
            self.channel_b = (
                str(channel_b) if str(channel_b) in names else names[min(1, len(names) - 1)]
            )
        if self.auto_background:
            self.background_a = self._metrics.get("background_a", self.background_a)
            self.background_b = self._metrics.get("background_b", self.background_b)
        if self.auto_threshold:
            self.threshold_a = self._metrics.get("threshold_a", self.threshold_a)
            self.threshold_b = self._metrics.get("threshold_b", self.threshold_b)
        self._computed_pair = (self.channel_a, self.channel_b)
        ny, nx = out["shape"]
        pcc = self._metrics.get("pearson", float("nan"))
        self.results_text = (
            f"{pathlib.Path(self.filename).name} · {nx}×{ny} px · "
            f"{self.channel_a} vs {self.channel_b} · PCC = {pcc:.3f}"
        )
        if self._metrics.get("warning"):
            self.results_text += f"\n⚠ {self._metrics['warning']}"
        for line in out.get("warnings") or []:
            self.results_text += f"\n⚠ {line}"
        self.notify("run")
        return True

    def estimate_background(self) -> None:
        """Set both backgrounds from the current images' low quantile and recompute."""
        if self._result is None:
            self.auto_background = True
            self.compute()
            return
        from chisurf.core.fluorescence.imaging import estimate_background as _estimate

        raw_a = self._result.image_a + self.background_a
        raw_b = self._result.image_b + self.background_b
        self.background_a = _estimate(raw_a, self.background_quantile)
        self.background_b = _estimate(raw_b, self.background_quantile)
        self.auto_background = False
        self.compute()

    def clear_gate(self) -> None:
        """Drop every gate region and recompute over the whole scatter."""
        self.gate_enabled = False
        self.gates.clear()
        if self.gate_paint is not None:
            self.gate_paint = np.zeros_like(np.asarray(self.gate_paint))
        self.notify("gate")
        self.compute()

    def on_gate_painted(self) -> None:
        """Adopt the painted histogram bins as the gate and recompute.

        A population in an intensity scatter is a cloud, not a box: this takes
        the bins the user painted, reads the intensities they stand for off the
        histogram edges, and gates on exactly those. Painting nothing (or
        erasing everything) falls back to the rectangle.
        """
        if self._result is None or self.gate_paint is None:
            return
        edges_a = self._result.histogram.get("edges_a")
        edges_b = self._result.histogram.get("edges_b")
        painted = np.asarray(self.gate_paint) > 0
        self.gates.remove("painted")
        if edges_a is not None and edges_b is not None and painted.any():
            from chisurf.core.roi import MaskROI

            # The histogram is indexed [a_bin, b_bin] and drawn with A
            # horizontal, so the region — which wants rows along y — takes the
            # transpose.
            self.gates.add(MaskROI.from_histogram(painted.T, edges_a, edges_b, name="painted"))
            self.gate_enabled = True
        self.notify("gate")
        self.compute()

    def gate_brush_kernel(self):
        """Return the paint kernel for the scatter-gate brush."""
        return self.brush_kernel()

    # ── AutoForm accessors ──
    # (:attr:`results_text` is shown in the host's status bar, not in a panel.)
    def metric_rows(self) -> list[dict]:
        """Return the coefficient table rows (``name`` / ``value``)."""
        return _core.metric_rows(self._metrics) if self._metrics else []

    def image_a(self):
        """Return the background-subtracted map of channel A (or ``None``)."""
        return None if self._result is None else self._result.image_a

    def image_b(self):
        """Return the background-subtracted map of channel B (or ``None``)."""
        return None if self._result is None else self._result.image_b

    def coloc_mask_image(self):
        """Return the colocalized-pixel mask as a 0/1 map (or ``None``).

        Pixels inside the scatter gate are marked ``2`` so the gated population is
        visible against the merely above-threshold pixels.
        """
        if self._result is None:
            return None
        mask = self._result.coloc_mask.astype(float)
        if self.gate_enabled:
            mask = mask + self._result.mask.astype(float)
        return mask

    def histogram_image(self):
        """Return the 2-D intensity joint histogram (log-scaled when enabled)."""
        if self._result is None:
            return None
        hist = self._result.histogram.get("histogram")
        if hist is None:
            return None
        return np.log1p(hist) if self.log_histogram else hist

    def ccf_map_image(self):
        """Return the 2-D cross-correlation plane (or ``None``)."""
        if self._result is None or not self._result.ccf_map:
            return None
        return self._result.ccf_map.get("map")

    def profile_series(self) -> list[dict]:
        """Return the intensity-resolved correlation profiles as plot series.

        Three curves — Pearson versus channel A, versus channel B and versus the
        A/B intensity ratio — so a correlation that only exists in bright pixels,
        or that collapses at high intensity, is visible instead of averaged away.
        """
        if self._result is None or not self._result.profiles:
            return []
        labels = {"a": "vs channel A", "b": "vs channel B", "ratio": "vs A/B ratio"}
        colours = {"a": "#2ca02c", "b": "#d62728", "ratio": "#7f7f7f"}
        series = []
        for key, profile in self._result.profiles.items():
            x = np.asarray(profile["x"], dtype=float)
            y = np.asarray(profile["pearson"], dtype=float)
            good = np.isfinite(x) & np.isfinite(y)
            if not good.any():
                continue
            series.append(
                {
                    "x": x[good],
                    "y": y[good],
                    "name": labels.get(key, key),
                    "color": colours.get(key),
                }
            )
        return series

    def object_map_image(self):
        """Return a categorical map of the segmented objects (or ``None``).

        ``1`` = channel-A object only, ``2`` = channel-B object only, ``3`` = both,
        so coincidence is visible directly instead of via two separate masks.
        """
        if self._result is None or not self._result.objects:
            return None
        objects = self._result.objects
        mask_a = objects["objects_a"].mask
        mask_b = objects["objects_b"].mask
        return mask_a.astype(float) + 2.0 * mask_b.astype(float)

    def object_distance_series(self) -> list[dict]:
        """Return the nearest-neighbour object-distance histograms as plot series.

        A peak at short distance is real coincidence; a broad distribution centred
        on the mean inter-object spacing is what chance looks like.
        """
        if self._result is None or not self._result.objects:
            return []
        from chisurf.core.fluorescence.imaging import object_distance_histogram

        objects = self._result.objects
        series = []
        for key, name, colour in (
            ("distances_a", "A → nearest B", "#2ca02c"),
            ("distances_b", "B → nearest A", "#d62728"),
        ):
            histogram = object_distance_histogram(objects[key], bins=20)
            if not np.any(histogram["counts"]):
                continue
            series.append(
                {
                    "x": np.asarray(histogram["x"], dtype=float),
                    "y": np.asarray(histogram["counts"], dtype=float),
                    "name": name,
                    "color": colour,
                }
            )
        return series

    def ccf_series(self) -> list[dict]:
        """Return the van Steensel shift profile as an AutoForm plot series."""
        if self._result is None or not self._result.ccf:
            return []
        ccf = self._result.ccf
        return [
            {"x": np.asarray(ccf["shift"], dtype=float), "y": np.asarray(ccf["ccf"]), "name": "CCF"}
        ]

    # ── scatter gate (driven by the histogram's rectangle ROI) ──
    def gate_region(self):
        """Return the typed rectangle, for the draggable handle on the plane.

        Returns
        -------
        chisurf.core.roi.RectangleROI or None
            In intensity coordinates — the axes the histogram is drawn on — or
            ``None`` when gating is off.
        """
        if self._result is None or not self.gate_enabled:
            return None
        self._sync_box_gate()
        return self.gates.roi("box")

    def set_gate_region(self, roi) -> None:
        """Adopt a rectangle dragged on the joint histogram as the typed box.

        The plane carries intensities now, so nothing has to be converted: what
        was dragged is what the spin boxes read.

        Parameters
        ----------
        roi : chisurf.core.roi.ROI
            The drawn region; its bounding box is used.
        """
        box = roi.bounds()
        if box is None:
            return
        a0, b0, a1, b1 = box
        self.gate_a_min, self.gate_a_max = float(a0), float(a1)
        self.gate_b_min, self.gate_b_max = float(b0), float(b1)
        self.gate_enabled = True
        self._sync_box_gate()
        self.notify("gate")
        self.compute()

    @staticmethod
    def _to_value(bin_index: float, edges) -> float:
        """Map a (fractional) histogram bin index to an intensity."""
        edges = np.asarray(edges, dtype=float)
        lo, hi = float(edges[0]), float(edges[-1])
        n = len(edges) - 1
        return float(lo + (hi - lo) * (float(bin_index) / n)) if n > 0 else lo

    @staticmethod
    def _to_bin(value: float, edges) -> float:
        """Map an intensity to a (fractional) histogram bin index."""
        edges = np.asarray(edges, dtype=float)
        lo, hi = float(edges[0]), float(edges[-1])
        n = len(edges) - 1
        if hi <= lo or n <= 0:
            return 0.0
        return float((float(value) - lo) / (hi - lo) * n)

    # ── export ──
    def export_csv(self, path: str) -> str:
        """Write the coefficient table to *path* as CSV and return the path."""
        import csv

        with open(path, "w", encoding="utf-8", newline="") as fp:
            writer = csv.writer(fp)
            writer.writerow(["source", self.filename])
            writer.writerow(["channel_a", self.channel_a])
            writer.writerow(["channel_b", self.channel_b])
            writer.writerow([])
            writer.writerow(["metric", "value"])
            for key, value in self._metrics.items():
                writer.writerow([key, value])
        return path
