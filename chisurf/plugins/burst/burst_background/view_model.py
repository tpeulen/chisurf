"""Qt-free view-model backing the Burst Background Estimation tool.

:class:`BackgroundViewModel` holds the loaded TTTR files and the per-file,
per-detector background diagnostics from
:func:`chisurf.core.fluorescence.burst.background_diagnostics_from_bursts` (the
inter-photon-time histogram, the fitted background-tail model, and the resulting
rate in kHz). The detector channel definition comes from the detector editor
via an injected ``channels_provider`` callable, keeping this model Qt-free. The
emtk app (``gui/app``) draws it. Mirrors :class:`~...burst_irf_bg.gui.view_model.IrfBackgroundViewModel`.
"""

from __future__ import annotations

import copy
import logging
import os
import pathlib
from collections.abc import Callable
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

_VIEW_JSON = pathlib.Path(__file__).parent / "gui" / "background.view.json"

# Stable per-detector colours for the diagnostics traces / bars.
_COLORS = {
    "green": (44, 160, 44),
    "red": (214, 39, 40),
    "yellow": (188, 189, 34),
    "blue": (31, 119, 180),
}
_FALLBACK = [(148, 103, 189), (255, 127, 14), (23, 190, 207), (140, 86, 75)]


def det_color(name: str) -> tuple[int, int, int]:
    """Return an RGB colour for detector *name*: its emission colour (``R|G`` red), else a hash.
    ``R|R`` (acceptor under acceptor excitation) keeps the yellow the PIE plots used for it."""
    from chisurf.core.fluorescence.detector_names import COLOURS, canonical, emission

    if canonical(name) == "R|R":
        return _COLORS["yellow"]
    letter = emission(name)
    if letter is not None:
        return _COLORS[dict(COLOURS)[letter]]
    key = str(name).lower()
    if key in _COLORS:
        return _COLORS[key]
    return _FALLBACK[hash(key) % len(_FALLBACK)]


class BackgroundViewModel:
    """State + logic for the Burst Background Estimation tool (no Qt)."""

    def __init__(
        self,
        show_channel_definition: bool = True,
        show_files: bool = True,
    ) -> None:
        self.show_channel_definition = bool(show_channel_definition)
        #: Whether the tool picks its own files. A workflow that has already
        #: chosen the measurements hides the dock and pushes them in.
        self.show_files = bool(show_files)
        self.files: list[str] = []

        # ── the fit, and what it is fitted to ──────────────────────────
        #: Where the background tail starts, as a fraction of the longest
        #: inter-photon time. This is *the* judgement call in a background
        #: estimate — too small and bursts are fitted as background, too large
        #: and there is nothing left to fit — and it was a hidden default.
        self.tail_fraction: float = 0.8
        #: The fit window in **milliseconds**, which is what the fit actually
        #: uses once a measurement has been read. :attr:`tail_fraction` only
        #: seeds it (``fit_from = fraction × longest inter-photon time``); after
        #: that the window is the state, because it is what the user drags on
        #: the plot and what has a physical meaning independent of how long the
        #: longest gap in this particular file happened to be.
        #:
        #: The *upper* edge is the half the fraction rule never had. The far
        #: tail is bins holding one count each: it stretches the fit over a
        #: decade that carries almost no information, and on a short
        #: measurement it visibly pulls the line off the points.
        self.fit_from_ms: float = 0.0
        self.fit_to_ms: float = 0.0
        #: Longest inter-photon time in the loaded files, in ms. The scale the
        #: window is seeded and clamped against.
        self.max_dt_ms: float = 0.0
        #: Inter-photon-time histogram bin width.
        self.binsize_ms: float = 0.1
        #: Bins below this count are ignored by the tail fit.
        self.min_counts: int = 1
        #: ``{path: {detector: dt_ms}}`` from the last read, so moving the
        #: slider re-fits instead of re-reading the measurement — a 45 MB file
        #: per tick would make the slider unusable.
        self._interphoton: dict[str, dict[str, np.ndarray]] = {}
        # The definition belongs to the cached intervals, not to whichever
        # controls happen to be selected when they are later fitted or saved.
        self._interphoton_settings: dict = {}
        self._result_settings: dict | None = None
        #: Callable returning the detectors map (set by the GUI).
        self.channels_provider: Callable[[], dict] | None = None

        # Results.
        self.backgrounds: dict[str, dict[str, float]] = {}
        self.diagnostics: dict[str, dict] = {}
        #: ``{path: (run, {detector: kHz}, info)}``: the strict background selection around the
        #: bursts of each measurement's newest burst run, written as ``<run>/background``.
        self._strict: dict[str, tuple] = {}
        self.status: str = "Load files, define detectors, then estimate."

        self._observers: list[Callable[[str], None]] = []

    def view_spec(self):
        """Resolve the view spec, dropping the channels dock when hidden."""
        from chisurf.core.dataspec import load_view_spec

        spec = load_view_spec(_VIEW_JSON)
        hidden = set()
        if not self.show_channel_definition:
            hidden.add("Channel Definition")  # the shell supplies the channels
        if not self.show_files:
            hidden.add("Files")  # the shell supplies the files
        if not hidden:
            return spec
        import dataclasses

        root = spec.sections[0]
        kept = tuple(s for s in root.sections if s.title not in hidden)
        new_root = dataclasses.replace(root, sections=kept)
        return dataclasses.replace(spec, sections=(new_root,))

    # ── observers ──────────────────────────────────────────────────────
    def add_observer(self, cb: Callable[[str], None]) -> None:
        """Register *cb* to be called with an event name on every change."""
        self._observers.append(cb)

    def notify(self, event: str = "changed") -> None:
        """Notify observers that state changed."""
        for cb in list(self._observers):
            try:
                cb(event)
            except Exception:
                logger.debug("background observer failed", exc_info=True)

    # ── file list ──────────────────────────────────────────────────────
    def add_files(self, paths: list[str]) -> None:
        """Add unique TTTR files, sorted lexically by basename."""
        added = False
        for p in paths:
            if p and p not in self.files:
                self.files.append(p)
                added = True
        if added:
            self.files.sort(key=lambda p: os.path.basename(p).lower())
            self.notify("files")

    def clear(self) -> None:
        """Drop all files and results."""
        self.files = []
        self.backgrounds.clear()
        self.diagnostics.clear()
        self._interphoton.clear()
        self._interphoton_settings = {}
        self._result_settings = None
        self.fit_from_ms = self.fit_to_ms = self.max_dt_ms = 0.0
        self.notify("files")

    # ── estimate ───────────────────────────────────────────────────────
    def _channels(self) -> dict:
        try:
            return self.channels_provider() if callable(self.channels_provider) else {}
        except Exception:
            logger.warning("background: channels_provider failed", exc_info=True)
            return {}

    def can_estimate(self) -> str | None:
        """Return ``None`` when an estimate can run, else a reason string."""
        if not self.files:
            return "Please load TTTR files first."
        if not self._channels():
            return "Please define at least one detector in the channel definition tab."
        return None

    def estimate(self, cancel_check=None) -> None:
        """Estimate per-file, per-detector background from every loaded file."""
        reason = self.can_estimate()
        if reason is not None:
            raise ValueError(reason)

        import chisurf.core.fluorescence.burst as _burst
        from chisurf.plugins.core.formats.staging import open_tttr

        detectors = copy.deepcopy(self._channels())
        input_settings = copy.deepcopy(getattr(self, "_input_settings", None))
        if input_settings is not None and "channel_luts" in input_settings:
            # PTO settings are JSON; ndarray's abbreviated string would lose
            # the actual correction values and collide across LUT revisions.
            input_settings["channel_luts"] = {
                str(channel): np.asarray(values).tolist()
                for channel, values in input_settings["channel_luts"].items()
            }
        self._interphoton_settings = {
            "detectors": detectors,
            "input_settings": input_settings,
        }
        self._result_settings = None
        self._interphoton.clear()
        unreadable = []
        for path in self.files:
            if callable(cancel_check):
                cancel_check()
            try:
                # Through the shared seam, so the measurement the burst search
                # and the diagnostics already opened is not read a fourth time.
                provider = getattr(self, "tttr_provider", None)
                tttr = provider(path) if callable(provider) else open_tttr(path)
            except Exception as exc:
                logger.warning("background: could not read %s: %s", path, exc)
                unreadable.append(os.path.basename(path))
                continue
            scale = float(getattr(tttr.header, "macro_time_resolution", 1.0)) * 1000.0
            from tttrlib import setup_micro_time_resolution

            width = setup_micro_time_resolution(input_settings or {})
            applied = _burst.background._applied_detectors(
                tttr, detectors, width * 1e12 if width else None
            )
            self._interphoton[path] = {
                name: _burst.background._detector_interphoton_times(tttr, info, scale)
                for name, info in applied.items()
            }
            self._strict_selection(path, tttr, applied)
        if callable(cancel_check):
            cancel_check()
        if not self._interphoton:
            raise ValueError("No readable TTTR measurements were loaded.")
        self._seed_fit_window()
        self.refit()
        if unreadable:
            self.status += " Unreadable files skipped: " + ", ".join(unreadable) + "."
        self._write_containers()
        self.notify("computed")

    def _seed_fit_window(self) -> None:
        """Seed the fit window from the data, the first time only.

        Re-estimating with more files must not silently move a window the user
        placed by hand — that would change the rates without anything having
        been touched — so an existing window is kept and only re-clamped to the
        new scale.

        **The seed is a pair of quantiles, not a fraction of the longest gap.**
        One window is shared by every detector (it is one band the user drags,
        and a background *rate* is a property of the measurement), so the seed
        has to land where all of them have counts. A fraction of the largest
        inter-photon time cannot do that: that time is the single longest gap in
        the file, an outlier, and it belongs to whichever detector happens to
        have the longest one. Measured on a real µs-ALEX container, 80 % of it
        put the window at 8.7–10.9 ms, where green had **no bins at all** — a
        rate of exactly 0.0 kHz reported without complaint — while red and
        yellow had one bin each, which is not a fit of a two-parameter
        exponential but a coincidence. The quantile seed puts the same window
        at 1.2–2.6 ms with thousands of intervals per detector.
        """
        arrays = [
            np.asarray(dt, dtype=float)
            for per_detector in self._interphoton.values()
            for dt in per_detector.values()
        ]
        arrays = [a for a in arrays if a.size > 1 and np.isfinite(a).all()]
        if not arrays:
            return
        # The scale the *slider* spans stays the true maximum: the user must be
        # able to drag out to the end of the data even though nothing is seeded
        # there.
        self.max_dt_ms = max(float(np.max(a)) for a in arrays)
        if self.fit_from_ms > 0.0 and self.fit_to_ms > self.fit_from_ms:
            self.fit_to_ms = min(self.fit_to_ms, self.max_dt_ms)
            return
        # Start past the burst-dominated short intervals of *every* detector,
        # end before the sparse far tail of *any* of them (shared with the IRF tool).
        from chisurf.core.fluorescence.burst.background import seed_tail_window

        window = seed_tail_window(
            arrays,
            binsize_ms=self.binsize_ms,
            min_counts=self.min_counts,
            min_tail_bins=self.MIN_TAIL_BINS,
        )
        if window is not None:
            self.fit_from_ms, self.fit_to_ms = window
            return
        # Nothing fits -- keep the legacy fraction rule rather than no window,
        # so the numbers are at worst the ones this tool used to produce.
        self.fit_from_ms = float(self.tail_fraction) * self.max_dt_ms
        self.fit_to_ms = self.max_dt_ms

    def fit_range(self) -> tuple[float, float] | None:
        """The fit window in ms, or ``None`` while the fraction rule still holds.

        ``None`` before the first estimate, so a headless caller that never
        touches the window gets exactly the behaviour it had before.
        """
        low, high = float(self.fit_from_ms), float(self.fit_to_ms)
        if low <= 0.0 or high <= low:
            return None
        return low, high

    def refit(self) -> None:
        """Re-fit the cached inter-photon times with the current settings.

        Separate from :meth:`estimate` because reading the photons is what costs
        — seconds per measurement — while the fit is a histogram and a line.
        Moving the tail slider therefore re-fits at once instead of re-reading,
        which is the only way a slider over this parameter is usable at all.
        """
        from chisurf.core.fluorescence.burst.background import (
            interphoton_time_diagnostics,
        )

        self.backgrounds.clear()
        self.diagnostics.clear()
        for path, per_detector in self._interphoton.items():
            diags = {
                name: interphoton_time_diagnostics(
                    dt_ms,
                    binsize_ms=float(self.binsize_ms),
                    tail_fraction=float(self.tail_fraction),
                    min_counts=int(self.min_counts),
                    tail_range_ms=self.fit_range(),
                )
                for name, dt_ms in per_detector.items()
            }
            self.diagnostics[path] = diags
            self.backgrounds[path] = {n: float(d.rate_khz) for n, d in diags.items()}
        window = self.fit_range()
        self._result_settings = {
            **copy.deepcopy(self._interphoton_settings),
            "binsize_ms": float(self.binsize_ms),
            "min_counts": int(self.min_counts),
            "tail_fraction": float(self.tail_fraction),
            "tail_range_ms": None if window is None else list(window),
        }
        where = (
            f"tail from {self.tail_fraction:.0%}"
            if window is None
            else f"fit window {window[0]:.3g}\u2013{window[1]:.3g} ms"
        )
        self.status = (
            f"{len(self.diagnostics)} file(s), "
            f"{len({n for b in self.backgrounds.values() for n in b})} detector(s) "
            f"estimated; {where}."
        )
        # A window that misses a detector's data entirely yields a rate of
        # exactly zero, and zero background is not a measurement -- it is a
        # missing one, and it propagates silently into every corrected
        # efficiency downstream. Say so where the estimate is read.
        starved = sorted(self._underdetermined())
        if starved:
            self.status += (
                f" \u26a0 {', '.join(starved)}: too few bins in the window "
                f"\u2014 widen it or lower 'Min. counts per bin'."
            )

    #: Fewer tail bins than this cannot constrain an amplitude and a rate; the
    #: fit returns a number either way, which is what makes it worth naming.
    MIN_TAIL_BINS = 3

    def _underdetermined(self) -> set[str]:
        """Detectors whose fit window holds too few bins to fit two parameters."""
        starved: set[str] = set()
        for diags in self.diagnostics.values():
            for name, diag in diags.items():
                mask = np.asarray(getattr(diag, "tail_mask", ()), dtype=bool)
                if int(mask.sum()) < self.MIN_TAIL_BINS:
                    starved.add(name)
        return starved

    # -- view-form ``call`` hooks of the spin fields -------------------------------------------- #
    def on_fit_from_edited(self, *_args) -> None:
        """``fit_from_ms`` committed: keep the window increasing and refit."""
        if self.fit_to_ms > 0 and self.fit_from_ms >= self.fit_to_ms:
            self.fit_from_ms = max(0.0, self.fit_to_ms - self.binsize_ms)
        if self.fit_from_ms < 0:
            self.fit_from_ms = 0.0
        self.update()

    def on_fit_to_edited(self, *_args) -> None:
        """``fit_to_ms`` committed: keep the window increasing and refit."""
        if self.fit_to_ms <= self.fit_from_ms:
            self.fit_to_ms = self.fit_from_ms + self.binsize_ms
        self.update()

    def on_binsize_edited(self, *_args) -> None:
        """``binsize_ms`` committed: refit."""
        if self.binsize_ms <= 0:
            self.binsize_ms = 0.001
        self.update()

    def on_min_counts_edited(self, *_args) -> None:
        """``min_counts`` committed: refit."""
        if self.min_counts < 0:
            self.min_counts = 0
        self.update()

    def update(self) -> None:
        """AutoForm hook: a bound field changed.

        A fit setting re-fits immediately when there is something to re-fit; the
        file list only notifies.
        """
        if self._interphoton:
            self.refit()
            self.notify("computed")
        else:
            self.notify("files")

    def _container_target(self, path) -> dict:
        """Where *path*'s results go: a workspace dataset's (and every file the window was given,
        ``in_project``) into its analysis container in the project, the photons linked; a file
        named through the API keeps its own container."""
        from chisurf.core.project.analysis import container_dir

        uid = (getattr(self, "sources", None) or {}).get(str(path), "")
        in_project = uid or getattr(self, "in_project", False)
        return {"out_dir": container_dir(uid), "raw_data": "sidecar"} if in_project else {}

    def _strict_selection(self, path, tttr, applied) -> None:
        """The strict background selection around the bursts of *path*'s newest burst run (its
        container's), per detector -- the background the run's bursts are corrected with; nothing
        before a burst search."""
        from chisurf.plugins.core.formats.analysis_path import split_artifact_name
        from chisurf.plugins.core.formats.fluorescence.burst_container import (
            burst_table_name,
            container_for,
        )
        from chisurf.plugins.core.formats.fluorescence.run_background import (
            _burst_mask,
            strict_selection_rates,
        )
        from chisurf.plugins.core.formats.pto import Measurement, is_measurement

        self._strict.pop(path, None)
        target = container_for(path, self._container_target(path).get("out_dir"))
        try:
            if not is_measurement(target):
                return
            with Measurement.open(target) as m:
                table = burst_table_name(m)
                if not table:
                    return
                mask = _burst_mask(m, table, len(tttr))
            rates, info = strict_selection_rates(tttr, mask, applied)
        except Exception:  # noqa: BLE001 - the inter-photon estimate stands without it
            logger.debug("no strict background selection for %s", path, exc_info=True)
            return
        if rates:
            self._strict[path] = (split_artifact_name(table)[0], rates, info)

    def _write_containers(self) -> None:
        """Record each file's background rates in its measurement container.

        A background rate is a property *of a measurement*, and until now it
        lived only in this window: every later step that needs one — an MLE
        fit, a burst search, an accurate-FRET correction — takes it as a number
        the user types in again, with nothing recording that the two came from
        the same estimate.

        One row per detector, at `channel` grain, plus the inter-photon-time
        histogram the rate was fitted from, so the estimate can be checked
        rather than believed.

        A failure here must not lose the estimate on screen.
        """
        from chisurf.core.datastore import store_from_arrays
        from chisurf.plugins.core.formats.fluorescence.burst_container import (
            open_measurement,
            units_for,
        )

        if self._result_settings is None:
            return
        parameters = copy.deepcopy(self._result_settings)

        from chisurf.core.project.analysis import container_dir

        sources = getattr(self, "sources", None) or {}
        for path, diags in self.diagnostics.items():
            if not diags:
                continue
            names = list(diags)
            uid = sources.get(str(path), "")
            # A workspace dataset's results go into its analysis container in the project (the
            # photons linked, not copied), and so does every file the window was given
            # (``in_project``: never a container beside the user's photons); only a file named
            # through the API keeps its own container.
            in_project = uid or getattr(self, "in_project", False)
            target: dict[str, Any] = (
                {"out_dir": container_dir(uid), "raw_data": "sidecar"} if in_project else {}
            )
            try:
                with open_measurement(path, **target) as measurement:
                    rates = store_from_arrays(
                        {
                            "Detector": np.array(names, dtype=object),
                            "Rate": np.array(
                                [float(diags[n].rate_khz) for n in names], dtype=float
                            ),
                            "Amplitude": np.array(
                                [float(diags[n].amplitude) for n in names], dtype=float
                            ),
                        }
                    )
                    background_uid = measurement.put_table(
                        "background",
                        rates,
                        artifact_kind="background_data",
                        operation_type="background_correction",
                        row_grain="channel",
                        parameters=parameters,
                        derived_from=measurement.instrument_uids or measurement.instrument_uid,
                        units=units_for(rates, {"Rate": "kilohertz", "Amplitude": "counts"}),
                    )
                    for name in names:
                        diag = diags[name]
                        if not len(diag.centers):
                            continue
                        histogram = store_from_arrays(
                            {
                                "Interphoton Time": np.asarray(diag.centers, dtype=float),
                                "Counts": np.asarray(diag.counts, dtype=float),
                                "Model": np.asarray(diag.model, dtype=float),
                                "In Tail": np.asarray(diag.tail_mask, dtype=bool),
                            }
                        )
                        measurement.put_table(
                            f"background histogram {name}",
                            histogram,
                            artifact_kind="background_data",
                            operation_type="background_correction",
                            row_grain="curve_point",
                            parameters=parameters,
                            derived_from=background_uid,
                            units=units_for(
                                histogram,
                                {
                                    "Interphoton Time": "milliseconds",
                                    "Counts": "counts",
                                    "Model": "counts",
                                },
                            ),
                        )
                    if path in self._strict:
                        # the run's own background: the strict selection around its bursts
                        from chisurf.plugins.core.formats.fluorescence.run_background import (
                            write_run_background,
                        )

                        run, strict_rates, info = self._strict[path]
                        write_run_background(
                            measurement,
                            run,
                            strict_rates,
                            "strict selection",
                            seconds=info["seconds"],
                            parameters={**parameters, "warning": info["warning"]},
                        )
            except Exception:
                logger.debug("could not write the container for %s", path, exc_info=True)

    def has_results(self) -> bool:
        """Whether an estimate has produced results."""
        return bool(self.backgrounds)

    # ── AutoForm accessors ─────────────────────────────────────────────
    def results_rows(self) -> list[dict]:
        """Per-(file, detector) background-rate rows for the results table."""
        rows = []
        for path, bg in self.backgrounds.items():
            fname = os.path.basename(path)
            for det, rate in bg.items():
                rows.append({"file": fname, "detector": str(det), "rate_khz": f"{float(rate):.3f}"})
        return rows

    def iht_series(self) -> list[dict]:
        """Inter-photon-time histogram lines + fitted-tail model lines, per detector."""
        records = []
        for path, det_diags in self.diagnostics.items():
            stem = os.path.basename(path)
            for det, diag in det_diags.items():
                centers = np.asarray(diag.centers, dtype=float)
                counts = np.asarray(diag.counts, dtype=float)
                if centers.size == 0:
                    continue
                records.append((det, stem, centers, counts, diag))
        # Histograms are dense, so the data are drawn as lines: a marker per bin
        # is a draw call per point for no extra information. With many files the
        # per-file suffixes would flood the legend -- there one entry per
        # detector is enough and the per-file series share the detector's entry
        # (items registered under the same label collapse into one).
        collapse_legend = len(records) > 8
        multi = len(self.diagnostics) > 1
        series: list[dict] = []
        for det, stem, centers, counts, diag in records:
            color = "#{:02x}{:02x}{:02x}".format(*det_color(det))
            label = det if not multi or collapse_legend else f"{det} · {stem}"
            nz = counts > 0
            series.append(
                {
                    "x": centers[nz],
                    "y": counts[nz],
                    "name": label,
                    "color": color,
                    "width": 1.0,
                }
            )
            model = np.asarray(diag.model, dtype=float)
            # Only where the model predicts something observable. It is an
            # exponential drawn over the whole range, so a steep fit reaches
            # 1e-15 counts at the far end -- and a log y axis then autoscales
            # over twenty decades, squashing the data into the top eighth of
            # the plot. Half a count is the floor: nothing below it can be
            # seen in a histogram of counts.
            m = model >= 0.5
            if m.any():
                series.append({"x": centers[m], "y": model[m], "color": color, "width": 2})
        return series

    def rate_rows(self) -> list[dict]:
        """Mean per-detector background rate (kHz) across files, for the bar plot."""
        agg: dict[str, list] = {}
        for det_diags in self.diagnostics.values():
            for det, diag in det_diags.items():
                agg.setdefault(det, []).append(float(diag.rate_khz))
        return [
            {"detector": det, "rate": float(np.mean(rates)), "color": det_color(det)}
            for det, rates in agg.items()
        ]


__all__ = ["BackgroundViewModel", "det_color"]
