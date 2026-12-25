"""Qt-free-ish view-model backing the ① Compute LUT AutoForm panel.

Holds the compute state (loaded micro-times, histogram, current LUT table) and
the AutoForm-bound parameters, and delegates all math to the pure ``..api``
layer. The native app (:mod:`.app`) draws the plots from this model; parameter
fields live declaratively in ``lut_compute.view.json``. Mirrors
:class:`chisurf.plugins.tttr.ptu_alex_creator.gui.view_model.AlexViewModel`.
"""

from __future__ import annotations

import logging
import os
import pathlib
from collections.abc import Callable

import numpy as np

from ..api import compute as _compute
from ..api import io as _io
from ..api import lut as _lut
from ..api import reference as _reference

#: The light a LUT is computed from: uncorrelated (flat) light, or a reference dye's decay.
SOURCES = ("Flat light", "Reference-dye decay (no flat light)")

logger = logging.getLogger(__name__)

_VIEW_JSON = pathlib.Path(__file__).parent / "lut_compute.view.json"


class LutComputeViewModel:
    """State + view wiring for the ① Compute LUT panel (math lives in ``api``)."""

    def view_spec(self):
        """Resolve AutoForm's view spec from ``lut_compute.view.json``."""
        from chisurf.core.dataspec import load_view_spec

        return load_view_spec(_VIEW_JSON)

    def __init__(self) -> None:
        # ── AutoForm-bound parameters ───────────────────────────────────
        self.linear_start = 1000
        self.linear_stop = 2000
        self.ntac_required = 4096
        self.noffset = 500
        self.preview_photons = 500000
        self.seed = 12345
        self.normalize = False
        self.mitigate_wrap = False
        self.eps = 1e-6
        self.threshold = 0.2
        #: 0 flat light, 1 a reference-dye decay (``SOURCES``)
        self.source = 0
        self.code_width_ns = 0.0
        self.period_ns = 0.0
        self.inl_order = 1
        self.tail_delay_ns = 1.5
        self.split_repeats = 0
        self.free_start_ns = 0.0
        self.free_end_ns = 1.4
        #: the dye's known lifetime in ns (0: fit it)
        self.lifetime_ns = 0.0
        #: why the last reference fit gave no LUT (shown in the info line)
        self.error = ""

        # ── loaded data / result state ──────────────────────────────────
        #: Routing channel (as a string, AutoForm choice-bound) to build the LUT
        #: for. TAC DNL is per channel, so a LUT is always computed per channel.
        self.channel = ""
        self.available_channels: list[int] = []
        self.files: list[str] = []
        self._loaded_files: list[str] = []
        self._selected_channel: str | None = None
        self._micro_all: np.ndarray | None = None  # all channels, all files
        self._route_all: np.ndarray | None = None
        self.micro: np.ndarray | None = None  # selected channel only
        self.counts: np.ndarray | None = None
        self.n_bins: int | None = None
        self.current_table: dict | None = None
        self._observers: list[Callable[[str], None]] = []

    def channels_options(self) -> list[str]:
        """Routing-channel choices for the AutoForm ``channel`` selector."""
        return [str(c) for c in self.available_channels]

    # ── observer hook ──────────────────────────────────────────────────
    def add_observer(self, cb: Callable[[str], None]) -> None:
        """Register *cb*, called with an event name on every change."""
        self._observers.append(cb)

    def notify(self, event: str = "changed") -> None:
        """Notify observers that state changed."""
        for cb in list(self._observers):
            try:
                cb(event)
            except Exception:  # pragma: no cover
                logger.debug("lut compute observer failed", exc_info=True)

    def update(self, *_args) -> None:
        """AutoForm hook after a bound field changes.

        The ``path_list`` file section, the ``channel`` selector and every
        parameter field route here. A changed file list (re)loads the data; a
        changed channel re-histograms that channel; otherwise we just recompute.
        The value some ``call`` hooks pass in is ignored — the model attribute is
        already committed before this runs.
        """
        if list(self.files) != self._loaded_files:
            if self.files:
                self._reload()
            else:
                self.clear()
            return
        if self.channel != self._selected_channel:
            self._select_channel()
            self.notify("plot")
            return
        self.compute()
        self.notify("plot")

    # ── file loading ────────────────────────────────────────────────────
    def _reload(self) -> None:
        """Load the current ``files`` (all channels), then select a channel."""
        paths = [str(p) for p in self.files]
        self._micro_all, self._route_all = _io.load_micro_and_routing(paths)
        self._loaded_files = list(paths)
        self.n_bins = _lut.infer_n_bins(self._micro_all, None)
        try:
            width, macro = _io.load_tac_timing(paths)
            self.code_width_ns = width or self.code_width_ns
            if not self.period_ns:
                self.period_ns = macro
        except Exception:  # noqa: BLE001 - the user enters them
            logger.debug("no TAC timing in the header", exc_info=True)
        self.available_channels = sorted({int(c) for c in np.unique(self._route_all)})
        if str(self.channel) not in {str(c) for c in self.available_channels}:
            self.channel = str(self.available_channels[0]) if self.available_channels else ""
        self._select_channel()
        self.notify("loaded")

    def _select_channel(self) -> None:
        """Histogram the currently selected routing channel + seed the region."""
        self._selected_channel = self.channel
        n_bins = self.n_bins  # set with the photons, cleared with them
        if self._micro_all is None or n_bins is None or not self.channel:
            self.micro = self.counts = None
            self.current_table = None
            return
        ch = int(self.channel)
        self.micro = self._micro_all[self._route_all == ch]
        self.counts = _lut.histogram_micro(self.micro, n_bins)
        self._seed_region()
        self.ntac_required = int(n_bins)
        self.compute()

    def load_files(self, paths: list[str]) -> None:
        """Load TTTR files (programmatic entry point)."""
        self.files = [str(p) for p in paths]
        self._reload()

    def clear(self) -> None:
        """Reset all loaded data and the current LUT."""
        self.files = []
        self._loaded_files = []
        self._selected_channel = None
        self.available_channels = []
        self.channel = ""
        self._micro_all = self._route_all = None
        self.micro = self.counts = None
        self.n_bins = None
        self.current_table = None
        self.notify("loaded")

    def autodetect(self) -> None:
        """Auto-detect the linear region from the current histogram."""
        if self.counts is None:
            return
        try:
            self.linear_start, self.linear_stop = _lut.autodetect_linear_region(self.counts)
            self.compute()
            self.notify("plot")
        except Exception as exc:  # pragma: no cover - user feedback path
            logger.info("autodetect failed: %s", exc)

    @property
    def is_reference(self) -> bool:
        """Whether the LUT comes from a reference-dye decay instead of flat light."""
        return int(self.source) == 1

    def _seed_region(self) -> None:
        """The flat plateau, or for a reference decay the usable TAC range."""
        if self.counts is None:
            return
        try:
            if self.is_reference and self.code_width_ns > 0:
                self.linear_start, self.linear_stop = _reference.default_usable_range(self.counts)
            else:
                self.linear_start, self.linear_stop = _lut.autodetect_linear_region(self.counts)
        except Exception:
            self.linear_start, self.linear_stop = self._fallback_region()

    def _reference_tables(self, channels: list[int]) -> dict[int, dict]:
        """Reference-decay tables of *channels*, fitted together (one dye, one lifetime)."""
        if not (self.code_width_ns > 0 and self.period_ns > 0):
            raise ValueError("Enter the code width and the laser period (ns).")
        assert self._micro_all is not None and self._route_all is not None  # a file is loaded
        assert self.n_bins is not None
        counts = {
            int(ch): _lut.histogram_micro(
                self._micro_all[self._route_all == int(ch)], self.n_bins
            ).astype(float)
            for ch in channels
        }
        return _reference.build_reference_tables(
            counts,
            float(self.code_width_ns),
            float(self.period_ns),
            int(self.linear_start),
            int(self.linear_stop),
            int(self.ntac_required),
            int(self.noffset),
            inl_order=int(self.inl_order),
            tail_delay=float(self.tail_delay_ns),
            split_repeats=int(self.split_repeats),
            seed=int(self.seed),
            free_start=float(self.free_start_ns),
            free_end=float(self.free_end_ns),
            fixed_lifetime=float(self.lifetime_ns) or None,
        )

    def _fallback_region(self, counts: np.ndarray | None = None) -> tuple[int, int]:
        if counts is None:
            counts = self.counts
        n = len(counts) if counts is not None else 4096
        nonzero = np.where(counts > 0)[0] if counts is not None else np.array([])
        if nonzero.size < 4:
            start = max(0, n // 4)
            return start, min(n, start + max(32, n // 10))
        first, last = nonzero[0], nonzero[-1] + 1
        width = max(32, (last - first) // 5)
        start = first + (last - first - width) // 2
        return int(start), int(start + width)

    # ── computation ─────────────────────────────────────────────────────
    def counts_effective(self) -> np.ndarray | None:
        """Return counts after thresholding (the histogram used for the LUT)."""
        if self.counts is None:
            return None
        counts = self.counts.copy().astype(float)
        start, stop = int(self.linear_start), int(self.linear_stop)
        if self.normalize:
            region = counts[start:stop]
            mean = float(region.mean()) if region.size else 1.0
            display = counts / (mean if mean > 0 else 1.0)
        else:
            display = counts
        counts[display < float(self.threshold)] = 0
        return counts

    def compute(self) -> None:
        """Build the current LUT table from the effective histogram."""
        counts = self.counts_effective()
        if counts is None:
            self.current_table = None
            return
        self.error = ""
        if self.is_reference:
            try:
                self.current_table = self._reference_tables([int(self.channel)])[int(self.channel)]
            except Exception as exc:  # noqa: BLE001 - shown under the plots
                self.current_table = None
                self.error = str(exc)
            return
        try:
            self.current_table = _lut.build_linearization_table(
                counts,
                int(self.linear_start),
                int(self.linear_stop),
                int(self.ntac_required),
                int(self.noffset),
            )
        except Exception:
            self.current_table = None

    def _lut_for_channel(self, ch: int, linear_start=None, linear_stop=None) -> dict | None:
        """Build the LUT table for one routing channel (auto-region if unset)."""
        n_bins = self.n_bins
        if self._micro_all is None or n_bins is None:
            return None
        micro = self._micro_all[self._route_all == int(ch)]
        if micro.size == 0:
            return None
        counts = _lut.histogram_micro(micro, n_bins).astype(float)
        counts[counts < float(self.threshold)] = 0
        if linear_start is None or linear_stop is None:
            try:
                linear_start, linear_stop = _lut.autodetect_linear_region(counts)
            except Exception:
                linear_start, linear_stop = self._fallback_region(counts)
        try:
            return _lut.build_linearization_table(
                counts,
                int(linear_start),
                int(linear_stop),
                int(self.ntac_required),
                int(self.noffset),
            )
        except Exception:
            return None

    def compute_all_channels(self) -> dict[int, np.ndarray]:
        """Compute a LUT for **every** used routing channel (auto-region each).

        The currently selected channel keeps its (possibly hand-tuned) region;
        the others use their own auto-detected plateau. Shared ``ntac_required``
        / ``noffset`` apply to all. Returns ``{channel: NTAC_fract}``.
        """
        out: dict[int, np.ndarray] = {}
        if self.is_reference:
            # one lifetime for every channel of the reference dye
            tables = self._reference_tables([int(c) for c in self.available_channels])
            #: stage 2 of the two-stage correction, ``{channel: lintable}``, for the setup
            self.last_lintables = {
                ch: np.asarray(t["lintable"], dtype=float) for ch, t in tables.items()
            }
            return {ch: np.asarray(t["NTAC_fract"], dtype=float) for ch, t in tables.items()}
        for ch in self.available_channels:
            tbl: dict | None
            if str(ch) == str(self._selected_channel) and self.current_table is not None:
                tbl = self.current_table
            else:
                tbl = self._lut_for_channel(int(ch))
            if tbl is not None:
                out[int(ch)] = np.asarray(tbl["NTAC_fract"], dtype=float)
        return out

    def corrected_after_hist(self) -> tuple[np.ndarray, np.ndarray] | None:
        """Return ``(x, counts)`` of the corrected micro-time preview histogram."""
        if self.current_table is None or self.micro is None:
            return None
        corrected = _lut.stochastic_rebin_ntac(
            self.micro,
            self.current_table["NTAC_fract"],
            self.current_table["noffset"],
            seed=int(self.seed),
            max_photons=int(self.preview_photons),
            rounding="floor" if self.mitigate_wrap else "ceil",
            eps=float(self.eps) if self.mitigate_wrap else 0.0,
        )
        ntac = int(self.ntac_required)
        hist, _ = np.histogram((corrected % ntac).astype(int), bins=ntac, range=(0, ntac))
        return np.arange(ntac), hist

    def info_text(self) -> str:
        """One-line summary of the current LUT for the status label."""
        t = self.current_table
        if not t:
            if getattr(self, "error", ""):
                return f"No LUT: {self.error}"
            return "No LUT — load a uniform-illumination file and pick a channel + region."
        if t.get("source") == "reference_decay":
            ch = f"ch {self.channel} | " if self.channel != "" else ""
            pre = "none" if t["pre"] is None else f"[{t['pre'][0]}, {t['pre'][1]})"
            order0, split = t.get("lifetime_order0"), t.get("lifetime_split_sd")
            text = f"τ {t['lifetime']:.3f} ns (order {t['inl_order']}"
            if split:
                text += f" ± {split:.4f}"
            if order0 is not None:
                text += f"; order 0: {order0:.3f} ns"
            later = sorted(t.get("lifetime_by_tail_delay", {}).items())[1:]
            if later:
                text += "; tail from " + ", ".join(f"{d:g} ns: {v:.3f}" for d, v in later)
            return (
                f"{text}) | {ch}range [{t['linear_start']}, {t['linear_stop']}) | "
                f"tail [{t['tail'][0]}, {t['tail'][1]}) | pre {pre}"
            )
        ch = f"ch {self.channel} | " if self.channel != "" else ""
        return (
            f"{ch}Range [{t['linear_start']}, {t['linear_stop']}) | "
            f"width={t['linear_stop'] - t['linear_start']} | "
            f"f={t['f']:.6f} | n_mean={t['n_mean']:.2f}"
        )

    # ── export ──────────────────────────────────────────────────────────
    def save_lut(self, path: str) -> str:
        """Save the current LUT table (delegates to the api)."""
        if self.current_table is None:
            raise ValueError("Compute a LUT first.")
        return _io.save_lut(path, self.current_table)

    def export_corrected(self, path: str) -> str:
        """Export the corrected micro-times of all photons."""
        if self.current_table is None or self.micro is None:
            raise ValueError("Compute a LUT first.")
        corrected = _lut.stochastic_rebin_ntac(
            self.micro,
            self.current_table["NTAC_fract"],
            self.current_table["noffset"],
            seed=int(self.seed),
            rounding="floor" if self.mitigate_wrap else "ceil",
            eps=float(self.eps) if self.mitigate_wrap else 0.0,
        )
        ext = os.path.splitext(path)[1].lower()
        if ext == ".npz":
            np.savez_compressed(path, corrected_ntac=corrected)
        elif ext == ".csv":
            np.savetxt(path, corrected, fmt="%d", delimiter=",")
        elif ext == ".txt":
            np.savetxt(path, corrected, fmt="%d")
        else:
            np.save(path, corrected)
        return path

    # kept for symmetry / future rpc use
    compute_lut_from_files = staticmethod(_compute.compute_lut_from_files)
