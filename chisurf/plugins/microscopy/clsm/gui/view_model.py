"""Qt-free view-model backing the CLSM tool.

:class:`ClsmViewModel` holds all interactive state (TTTR data, CLSM images,
representations, the pixel selection, regions and saved decays) and performs
every computation through the plugin ``core`` layer. The brush paints an array —
that is what a brush is — but a saved selection is a
:class:`chisurf.core.roi.ROI`, so it can be measured, combined, stored and
handed to another tool like any other region. It carries the attribute groups
that AutoForm binds its setting fields to, the ``source`` methods the declarative
plot sections read, and a tiny observer hook so the custom widgets refresh when
state changes.

Deliberately free of Qt and pyqtgraph imports so it can be unit-tested headlessly
and so the architecture's GUI/logic boundary is respected.
"""

from __future__ import annotations

import dataclasses
import pathlib
from collections.abc import Callable
from typing import Any

import numpy as np

from chisurf.core.roi import RegionCollection

from ..api.models import ClsmSetup
from ..core import imaging, setups

_VIEW_JSON = pathlib.Path(__file__).parent / "clsm.view.json"


@dataclasses.dataclass
class _SetupGroup:
    """Reader settings: the AutoForm binding target of the ``setup`` section."""

    setup_name: str
    tttr_type: str = "PTU"
    routine: str = "default"
    frame_marker_text: str = ""
    line_start_marker: int = 1
    line_stop_marker: int = 2
    event_type_marker: int = 1
    pixel_per_line: int = 0
    channels_text: str = "0"
    use_pixel_markers: bool = False
    marker_pixel: int = 8
    n_lines: int = 0


@dataclasses.dataclass
class _BrushGroup:
    """Selection brush: the AutoForm binding target of the ``brush`` section."""

    size: int = 7
    width: float = 3.0
    mode: str = "select"
    live_update: bool = True


@dataclasses.dataclass
class _DecayGroup:
    """Image/decay settings: the AutoForm binding target of the ``decay`` section."""

    image_type: str = "Intensity"
    n_ph_min: int = 1
    tac_coarsening: int = 1
    frame_mode: str = "sum"
    frame_idx: int = 0


def _parse_int_list(text: str) -> list[int]:
    return [int(p.strip()) for p in str(text).split(",") if p.strip()]


class ClsmViewModel:
    """State + logic for the interactive CLSM tool (no Qt)."""

    def view_spec(self):
        """Resolve AutoForm's view spec from the authored ``clsm.view.json``."""
        from chisurf.core.dataspec import load_view_spec

        return load_view_spec(_VIEW_JSON)

    def __init__(self) -> None:
        self._presets = setups.builtin_setups()
        first = next(iter(self._presets))

        # ── AutoForm-bound setting groups ──────────────────────────────
        preset = self._presets[first]
        self.setup = _SetupGroup(
            setup_name=first,
            tttr_type=preset.get("tttr_type", "PTU"),
            routine=preset.get("routine", "default"),
            frame_marker_text=",".join(str(m) for m in preset.get("frame_marker", [])),
            line_start_marker=int(preset.get("line_start_marker", 1)),
            line_stop_marker=int(preset.get("line_stop_marker", 2)),
            event_type_marker=int(preset.get("event_type_marker", 1)),
            pixel_per_line=int(preset.get("pixel_per_line", 0) or 0),
            channels_text="0",
            use_pixel_markers=False,
            marker_pixel=8,
            n_lines=0,
        )
        self.brush = _BrushGroup()
        self.colormap = "magma"
        self.decay = _DecayGroup()

        # ── runtime state ──────────────────────────────────────────────
        self.filename: str = ""
        self.tttr_data: Any = None
        self.clsm_images: dict[str, Any] = {}
        self.representations: dict[str, np.ndarray] = {}
        self.representation_sources: dict[str, str] = {}
        #: the image of all frames, where it is not their sum (:func:`imaging.all_frames`)
        self.representations_together: dict[str, np.ndarray | None] = {}
        self.current_clsm_name: str = ""
        self.current_representation_name: str = ""
        self.current_image: np.ndarray | None = None
        self.selection_mask: np.ndarray | None = None
        #: Saved regions — the shared, ordered, named list every ROI GUI edits.
        self.regions = RegionCollection(combine="or", name="selection")
        self.curves: list[dict[str, Any]] = []
        self.current_decay: dict[str, Any] | None = None

        self._observers: list[Callable[[str], None]] = []

    # ── observer hook ──────────────────────────────────────────────────
    def add_observer(self, cb: Callable[[str], None]) -> None:
        """Register *cb* to be called with an event name on every change."""
        self._observers.append(cb)

    def notify(self, event: str = "changed") -> None:
        """Notify observers that state changed (e.g. ``"image"``/``"decay"``)."""
        for cb in list(self._observers):
            try:
                cb(event)
            except Exception:
                pass

    # ── setup helpers ──────────────────────────────────────────────────
    @property
    def setup_names(self) -> list[str]:
        """Names of the available setup presets."""
        return list(self._presets)

    def clsm_image_names(self) -> list[str]:
        """Names of the built CLSM images (drives the CLSM selector combo)."""
        return list(self.clsm_images)

    def representation_names(self) -> list[str]:
        """Names of the image representations (drives the Image selector combo)."""
        return list(self.representations)

    def apply_preset(self, name: str) -> None:
        """Copy a named preset into the bound ``setup`` group."""
        preset = self._presets.get(name)
        if not preset:
            return
        self.setup.setup_name = name
        self.setup.tttr_type = preset.get("tttr_type", "PTU")
        self.setup.routine = preset.get("routine", "default")
        self.setup.frame_marker_text = ",".join(str(m) for m in preset.get("frame_marker", []))
        self.setup.line_start_marker = int(preset.get("line_start_marker", 1))
        self.setup.line_stop_marker = int(preset.get("line_stop_marker", 2))
        self.setup.event_type_marker = int(preset.get("event_type_marker", 1))
        self.setup.pixel_per_line = int(preset.get("pixel_per_line", 0) or 0)
        self.notify("setup")

    def build_setup(self) -> ClsmSetup:
        """Build a :class:`ClsmSetup` from the current bound setting groups."""
        s = self.setup
        return ClsmSetup(
            tttr_type=s.tttr_type,
            routine=s.routine,
            frame_marker=_parse_int_list(s.frame_marker_text),
            line_start_marker=int(s.line_start_marker),
            line_stop_marker=int(s.line_stop_marker),
            event_type_marker=int(s.event_type_marker),
            pixel_per_line=int(s.pixel_per_line),
            channels=_parse_int_list(s.channels_text),
            use_pixel_markers=bool(s.use_pixel_markers),
            marker_pixel=int(s.marker_pixel),
            n_lines=int(s.n_lines),
        )

    # ── data operations (delegate to core) ─────────────────────────────
    def load_file(self, filename: str) -> None:
        """Load a TTTR file, or an imaging HDF5 resolved to its source photon data.

        An imaging HDF5 (``.h5`` / ``.hdf5``) written by the imaging tools carries
        a back-reference to the original TTTR file; CLSM Draw follows it so pixel
        selections can still extract decays from the raw photons.
        """
        p = str(filename)
        if p.lower().endswith((".h5", ".hdf5")):
            from chisurf.core.fluorescence.imaging import read_imaging_source

            source = read_imaging_source(p)
            if not source:
                raise RuntimeError(f"Imaging HDF5 has no source-TTTR back-reference: {p}")
            self.load_tttr(source)
        else:
            self.load_tttr(p)

    def load_tttr(self, filename: str) -> None:
        """Load a TTTR file and auto-fill markers detected from its header."""
        import tttrlib

        from chisurf.plugins.core.formats.staging import open_tttr

        self.filename = filename
        # A file that names its own container (PTU, HT3, ...) opens as what it
        # is; the preset's type is for the ones that do not.
        named = tttrlib.inferTTTRFileType(str(filename)) >= 0
        self.tttr_data = open_tttr(
            filename, None if named else self.setup.tttr_type, apply_lut=False
        )
        detected = setups.read_clsm_markers(self.tttr_data)
        if detected:
            if detected.get("frame_marker"):
                self.setup.frame_marker_text = ",".join(str(m) for m in detected["frame_marker"])
            for key in (
                "line_start_marker",
                "line_stop_marker",
                "event_type_marker",
                "pixel_per_line",
            ):
                if detected.get(key) is not None:
                    setattr(self.setup, key, int(detected[key]))
        sidecar = pathlib.Path(filename).with_suffix(".json")
        if sidecar.is_file():
            import json

            try:
                metadata = json.loads(sidecar.read_text(encoding="utf-8"))
                layout = metadata.get("scan_layout", {})
                if layout.get("kind") == "chisurf-simulated-raster":
                    self.setup.frame_marker_text = "4"
                    self.setup.line_start_marker, self.setup.line_stop_marker = 1, 2
                    self.setup.event_type_marker = 1
                    self.setup.pixel_per_line = int(layout["n_pixel_per_line"])
                    self.setup.n_lines = self.setup.pixel_per_line
                    self.setup.use_pixel_markers = True
                    self.setup.marker_pixel = 8
            except (OSError, ValueError, AttributeError):
                pass
        self.clsm_images = {}
        self.representations = {}
        self.representation_sources = {}
        self.representations_together = {}
        self.current_clsm_name = self.current_representation_name = ""
        self.current_image = self.selection_mask = self.current_decay = None
        self.curves = []
        self.notify("setup")

    def add_clsm(self) -> str:
        """Build a CLSM image from the current setup/channels; returns its name."""
        if self.tttr_data is None:
            raise RuntimeError("Load a TTTR file first")
        setup = self.build_setup()
        clsm_image = imaging.build_clsm_image(self.tttr_data, setup)
        stem = pathlib.Path(self.filename).stem or "clsm"
        name = f"{stem}_ch({self.setup.channels_text})"
        self.clsm_images[name] = clsm_image
        self.current_clsm_name = name
        self.notify("clsm")
        return name

    def remove_clsm(self, name: str) -> None:
        """Remove a CLSM image by name."""
        self.clsm_images.pop(name, None)
        for rep, source in list(self.representation_sources.items()):
            if source == name:
                self.remove_representation(rep)
        if self.current_clsm_name == name:
            self.current_clsm_name = next(iter(self.clsm_images), "")
        self.notify("clsm")

    def add_representation(self) -> str:
        """Compute the current image representation; returns its name."""
        clsm_image = self.clsm_images.get(self.current_clsm_name)
        if clsm_image is None:
            raise RuntimeError("Create a CLSM image first")
        image_type = self.decay.image_type
        data = imaging.representation(
            clsm_image, self.tttr_data, image_type, int(self.decay.n_ph_min)
        )
        name = f"{self.current_clsm_name}_{image_type}"
        self.representations[name] = data
        self.representation_sources[name] = self.current_clsm_name
        self.representations_together[name] = imaging.all_frames(
            clsm_image, self.tttr_data, image_type, int(self.decay.n_ph_min)
        )
        self.select_representation(name)
        return name

    def remove_representation(self, name: str) -> None:
        """Remove an image representation by name; select another if available."""
        self.representations.pop(name, None)
        self.representation_sources.pop(name, None)
        self.representations_together.pop(name, None)
        if self.current_representation_name == name:
            remaining = next(iter(self.representations), "")
            if remaining:
                self.select_representation(remaining)
            else:
                self.current_representation_name = ""
                self.current_image = None
                self.notify("image")

    @property
    def n_frames(self) -> int:
        """Number of frames in the current representation (0 if none)."""
        img = self.representations.get(self.current_representation_name)
        return int(img.shape[0]) if img is not None else 0

    def select_representation(self, name: str) -> None:
        """Make *name* the displayed representation and reduce its frames."""
        image = self.representations.get(name)
        if image is None:
            return
        self.current_representation_name = name
        if name in self.representation_sources:
            self.current_clsm_name = self.representation_sources[name]
        self.current_decay = None
        current = imaging.reduce_frames(
            image,
            self.decay.frame_mode,
            int(self.decay.frame_idx),
            self.representations_together.get(name),
        )
        self.current_image = current
        self.selection_mask = np.zeros_like(current)
        self.notify("image")

    def refresh_current_image(self) -> None:
        """Re-reduce the active representation (after a frame-mode change)."""
        if self.current_representation_name:
            self.select_representation(self.current_representation_name)

    # ── brush ──────────────────────────────────────────────────────────
    @property
    def live_update(self) -> bool:
        """Whether the decay recomputes live while brushing."""
        return bool(self.brush.live_update)

    def brush_kernel(self) -> np.ndarray:
        """Return the current paint kernel for the image-canvas brush."""
        b = self.brush
        return imaging.brush_kernel(int(b.size), float(b.width), select=(b.mode == "select"))

    # ── selection / decay ──────────────────────────────────────────────
    def clear_selection(self) -> None:
        """Reset the pixel selection mask to empty."""
        if self.current_image is not None:
            self.selection_mask = np.zeros_like(self.current_image)
        self.current_decay = None
        self.notify("selection")

    def recompute_decay(self) -> dict[str, Any] | None:
        """Recompute the decay of the current pixel selection."""
        clsm_image = self.clsm_images.get(self.current_clsm_name)
        if clsm_image is None or self.selection_mask is None:
            return None
        stack = self.decay.frame_mode in ("sum", "mean")
        t, y, ey = imaging.decay_of_selection(
            clsm_image,
            self.tttr_data,
            self.selection_mask,
            tac_coarsening=int(self.decay.tac_coarsening),
            stack_frames=stack,
            frame_idx=int(self.decay.frame_idx),
        )
        self.current_decay = {"time_ns": t, "counts": y, "noise": ey}
        self.notify("decay")
        return self.current_decay

    def add_decay_curve(self, name: str | None = None) -> str:
        """Persist the current decay as a named curve; returns its name."""
        if self.current_decay is None:
            return ""
        roi = self.current_representation_name or "selection"
        curve = dict(self.current_decay)
        curve["name"] = name or f"{self.current_clsm_name}_ROI({roi})"
        self.curves.append(curve)
        self.notify("decay")
        return curve["name"]

    def to_chisurf_dataset(self) -> bool:
        """Export the current decay as a ChiSurf TCSPC dataset (best-effort)."""
        decay = self.recompute_decay()
        if not decay:
            return False
        name = self.add_decay_curve()
        try:
            import chisurf as cs
            from chisurf.core.data import DataCurve
            from chisurf.emtk.datasets import register_dataset

            try:
                experiment = cs.experiment["TCSPC"]
            except Exception:
                experiment = None
            curve = DataCurve(
                x=np.asarray(decay["time_ns"]),
                y=np.asarray(decay["counts"]),
                ey=np.asarray(decay["noise"]),
                experiment=experiment,
                load_filename_on_init=False,
            )
            curve.name = name
            register_dataset(curve)
            return True
        except Exception:
            return False

    # ── ROI management ─────────────────────────────────────────────────
    def selection_roi(self):
        """Return the brushed selection as a region of interest.

        Returns
        -------
        chisurf.core.roi.MaskROI or None
            The painted pixels as the shared region type, or ``None`` when
            nothing is selected.
        """
        from chisurf.core.roi import MaskROI

        if self.selection_mask is None or not np.any(self.selection_mask > 0):
            return None
        return MaskROI(np.asarray(self.selection_mask) > 0, name="selection")

    def region_properties(self, name: str = ""):
        """Measure a saved region, or the current selection when unnamed.

        Parameters
        ----------
        name : str
            Name of a saved region; empty measures the live selection.

        Returns
        -------
        chisurf.core.roi.RegionProperties or None
            Area, centroid, shape and — when an image is displayed — the
            intensity statistics of the region; ``None`` if there is none.
        """
        roi = self.regions.roi(name) if name else self.selection_roi()
        if roi is None or self.current_image is None:
            return None
        return roi.properties(self.current_image.shape, image=self.current_image)

    def region_summary(self, name: str = "") -> str:
        """Return a one-line description of a region for the UI.

        Parameters
        ----------
        name : str
            Name of a saved region; empty summarises the live selection.

        Returns
        -------
        str
            ``"<n> px, <mean> ph/px"`` — the two numbers that say whether a
            selection is worth building a decay from. Empty when there is none.
        """
        props = self.region_properties(name)
        if props is None:
            return ""
        return f"{props.area} px, {props.intensity_mean:.1f} ph/px"

    def add_roi(self, name: str) -> str:
        """Save the current brushed selection as a named region.

        Returns
        -------
        str
            The name it was stored under, which differs from *name* when that
            was already taken.
        """
        roi = self.selection_roi()
        if roi is None:
            return ""
        stored = self.regions.add(roi, name=name)
        self.notify("roi")
        return stored

    def apply_roi(self, name: str) -> None:
        """Make a saved region the current selection and recompute the decay."""
        roi = self.regions.roi(name)
        if roi is not None and self.current_image is not None:
            self.selection_mask = roi.to_mask(
                self.current_image.shape, image=self.current_image
            ).astype(self.current_image.dtype)
            self.recompute_decay()
            self.notify("selection")

    def apply_regions(self) -> None:
        """Make the *combined* region the current selection.

        This is what the shared editor's tick boxes are for: several regions,
        some inverted, reduced by the collection's rule to the one selection the
        decay is built from. The old list could only apply one region at a time.
        """
        if self.current_image is None:
            return
        combined = self.regions.combined()
        if combined is None:
            return
        self.selection_mask = combined.to_mask(
            self.current_image.shape, image=self.current_image
        ).astype(self.current_image.dtype)
        self.recompute_decay()
        self.notify("selection")

    def remove_roi(self, name: str) -> None:
        """Remove a saved region by name."""
        if self.regions.remove(name):
            self.notify("roi")

    # ── plot sources (read by declarative PlotSection widgets) ─────────
    def decay_series(self) -> list[dict[str, Any]]:
        """Series for the decay plot: saved curves plus the current selection."""
        series: list[dict[str, Any]] = []
        for i, c in enumerate(self.curves):
            series.append(
                {
                    "x": np.asarray(c["time_ns"]),
                    "y": np.asarray(c["counts"]),
                    "name": c.get("name", f"curve {i}"),
                }
            )
        if self.current_decay is not None:
            series.append(
                {
                    "x": np.asarray(self.current_decay["time_ns"]),
                    "y": np.asarray(self.current_decay["counts"]),
                    "name": "Current selection",
                    "width": 2,
                }
            )
        return series
