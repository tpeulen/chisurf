"""Fold the µs-ALEX laser alternation out of the macro-time clock -- the default for ALEX data.

Under µs-ALEX the lasers alternate with a period ``P`` (typically 100 µs): in every period the
donor-excitation photons arrive in one slot and the acceptor-excitation photons in another. An
analysis that models photon arrival times on the raw clock sees that alternation as a property
of the molecule -- an H2MM of FRET bursts with the streams DD/DA/AA fits states cycling
DD/DA -> AA at the alternation rate (BmrA, 2026-11: six states at ~60 000/s, the laser), a
correlation curve oscillates with period ``P``, a short time window sees one laser.

Folding maps every period onto one slot length ``L`` and overlays the slots, as if both lasers
were on together (the data then look like PIE)::

    psi = (phase - s_0) mod P            k = slot holding psi        c = t - psi
    t'  = floor(c * L / P) + (psi - (s_k - s_0)) + L

One folded tick is ``P / L`` macro ticks of real time on average (:attr:`AlternationFold.tick_scale`;
2 for two equal slots, ``P / L_max`` for an unequal duty cycle), so every rate and lag computed
on the folded clock is converted back to seconds with ``macro_time_resolution * tick_scale``.

Whole periods: the burst search cuts a burst at an arbitrary phase, so its first and last periods
hold part of one excitation's window only. On the folded clock they would be a short state with S
near 0 or 1 at every burst edge; photon-by-photon analyses drop them (:meth:`AlternationFold.interior`)
and PDA windows start at the first complete period.

Folded by default (ALEX data, ``fold_alternation`` setting on): photon-by-photon HMMs (H2MM,
Gopich-Szabo), BVA and SVA windows, burst-wise PDA time windows, burst-wise FCS. Never folded:
burst search, burst durations, count rates -- they describe real residence time and photons per
real second, and a folded duration would only be shorter by ``tick_scale``.

The phase is the micro time after the ALEX conversion (``TTTR.alex_to_microtime``; the header then
has ``micro_time_resolution == macro_time_resolution`` and the period as its number of micro-time
channels). The per-photon cycle start ``t - psi`` is exact even across files of a container whose
clocks start at different phases. The native kernel is ``tttrlib.AlternationFold`` /
``TTTR.get_folded_macro_times``; the numpy transcription here is used when the installed tttrlib
predates it and is pinned against it in the tests. Theory: ``docs/concepts/alternation_fold.md``.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, Any

import numpy as np

__all__ = [
    "AlternationFold",
    "alternation_fold_for",
    "alternation_period_of",
    "fold_provenance",
    "setup_windows",
]

#: The ungated stream's range (``chisurf.core.fluorescence.burst.streams.FULL_MICRO_TIME``): no window.
_UNGATED = (0, 32768)


def _floordiv(a: int, b: int) -> int:
    return a // b


@dataclasses.dataclass(frozen=True)
class AlternationFold:
    """Slot layout of one alternation period and the fold it defines.

    Attributes
    ----------
    period : int
        Alternation period in macro-time ticks.
    slot_starts : tuple of int
        Ascending phases in ``[0, period)`` at which the excitation slots start.
    windows : tuple of (int, int)
        The excitation windows the slots were placed for, one per slot (inclusive, unwrapped:
        ``stop`` may exceed the period), or empty. With them the windows are *aligned*: the
        centred common window of length ``min(window lengths)`` of every slot lands on one
        folded interval (:attr:`common_window_length`, :meth:`in_common_window`).
    """

    period: int
    slot_starts: tuple[int, ...]
    windows: tuple[tuple[int, int], ...] = ()

    if TYPE_CHECKING:  # no fields: set by __post_init__ from the ones above
        _lo: np.ndarray | None = dataclasses.field(init=False)
        _common: int = dataclasses.field(init=False)

    def __post_init__(self):
        p = int(self.period)
        s = tuple(sorted(int(x) for x in self.slot_starts))
        if p <= 0 or not s or s[0] < 0 or s[-1] >= p or len(set(s)) != len(s):
            raise ValueError(f"invalid alternation fold: period {p}, slot starts {s}")
        object.__setattr__(self, "period", p)
        object.__setattr__(self, "slot_starts", s)
        w = tuple((int(a), int(b)) for a, b in self.windows)
        object.__setattr__(self, "windows", w)
        lo = None
        if len(w) >= 2 and len(w) == len(s):
            common = min(b - a + 1 for a, b in w)
            rel = np.asarray(s, np.int64) - s[0]
            lo = np.full(len(s), -1, np.int64)
            for a, b in w:
                psi_a = (a - s[0]) % p
                k = int(np.searchsorted(rel, psi_a, side="right") - 1)
                if lo[k] >= 0:
                    lo = None
                    break
                lo[k] = psi_a + (b - a + 1 - common) // 2
        object.__setattr__(self, "_lo", lo)
        object.__setattr__(self, "_common", 0 if lo is None else int(common))

    # -- layout -------------------------------------------------------------------------------
    @property
    def _relative(self) -> np.ndarray:
        return np.asarray(self.slot_starts, np.int64) - self.slot_starts[0]

    @property
    def slot_length(self) -> int:
        """Length of the longest slot (macro ticks): the folded period."""
        rel = self._relative
        ends = np.append(rel[1:], self.period)
        return int(np.max(ends - rel))

    @property
    def common_window_length(self) -> int:
        """Length (macro ticks) of the aligned common window; 0 when the windows are not aligned."""
        return self._common

    def _positions(self, phi):
        """Slot index, ``psi`` and the position inside the folded period of every phase."""
        rel = self._relative
        psi = (np.asarray(phi).astype(np.int64) - self.slot_starts[0]) % self.period
        k = np.searchsorted(rel, psi, side="right") - 1
        pos = psi - rel[k]
        inside = np.ones(psi.shape, dtype=bool)
        if self._common:
            x = psi - self._lo[k]
            inside = (x >= 0) & (x < self._common)
            pos = np.where(inside, (self.slot_length - self._common) // 2 + x, pos)
        return psi, pos, inside

    def in_common_window(self, phases) -> np.ndarray:
        """Mask of the phases inside the aligned common window (all ``True`` when not aligned).

        Analyses that compare the excitations photon by photon (H2MM, Gopich-Szabo) use only
        these: outside it one excitation is gated and the other is not, which a photon HMM fits
        as a state visited once per period.
        """
        return self._positions(phases)[2]

    @property
    def tick_scale(self) -> float:
        """Real macro ticks per folded tick, ``P / L`` (2.0 for two equal slots)."""
        return self.period / self.slot_length

    @classmethod
    def equal(cls, period: int, n_slots: int = 2, offset: int = 0) -> AlternationFold:
        """*n_slots* equal slots, the first at phase *offset* (period must divide evenly)."""
        period, n_slots = int(period), int(n_slots)
        if n_slots < 1 or period <= 0 or period % n_slots:
            raise ValueError("equal slots need a period that is a positive multiple of n_slots")
        length = period // n_slots
        return cls(period, tuple((int(offset) + k * length) % period for k in range(n_slots)))

    @classmethod
    def from_windows(
        cls, period: int, windows: Iterable[Sequence[int]], n_lasers: int = 2
    ) -> AlternationFold:
        """Slots placed so every inclusive excitation window lies inside one.

        Overlapping windows merge (one laser is listed once per detector). With as many equal
        slots as merged windows that each contain one window, those are used, the boundaries
        centred in the gaps; otherwise each boundary sits mid-gap and the slots differ in length.
        A single known window (only the streams of one laser were selected) is placed centred in
        one of *n_lasers* equal slots -- µs-ALEX alternates *n_lasers* lasers even when an
        analysis reads one of them. Mirrors ``tttrlib.AlternationFold.from_windows`` except for
        that single-window case, where the native one returns a single slot (no fold).
        """
        period = int(period)
        unwrapped = []
        for a, b in windows:
            a, b = int(a), int(b)
            if not (0 <= a < period and 0 <= b < period):
                raise ValueError(f"window ({a}, {b}) outside [0, {period})")
            unwrapped.append((a, b if b >= a else b + period))
        if not unwrapped:
            raise ValueError("no excitation window")
        unwrapped.sort()
        merged: list[list[int]] = []
        for a, b in unwrapped:
            if merged and a <= merged[-1][1] + 1:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        while len(merged) > 1 and merged[-1][1] + 1 >= merged[0][0] + period:
            last = merged.pop()
            merged[0] = [last[0] - period, max(merged[0][1], last[1] - period)]
        n = len(merged)
        if n == 1:
            a, b = merged[0]
            if n_lasers > 1 and period % n_lasers == 0 and b - a + 1 <= period // n_lasers:
                length = period // n_lasers
                return cls.equal(period, n_lasers, _floordiv(a + b + 1 - length, 2))
            return cls(period, ((_floordiv(b + 1 + a + period, 2)) % period,))
        if any(b - a + 1 >= period for a, b in merged):
            raise ValueError("excitation windows cover the whole period")
        if period % n == 0:
            length = period // n
            lo = max(b + 1 - (i + 1) * length for i, (a, b) in enumerate(merged))
            hi = min(a - i * length for i, (a, b) in enumerate(merged))
            if lo <= hi:
                eq = cls.equal(period, n, _floordiv(lo + hi, 2))
                return cls(period, eq.slot_starts, tuple((a, b) for a, b in merged))
        starts = []
        for i, (a, _b) in enumerate(merged):
            prev_end = merged[i - 1][1] - (period if i == 0 else 0)
            starts.append(_floordiv(prev_end + 1 + a, 2) % period)
        return cls(period, tuple(starts), tuple((a, b) for a, b in merged))

    # -- folding ------------------------------------------------------------------------------
    def native_fold(self):
        """The ``tttrlib.AlternationFold`` of this layout, or ``None`` on an older tttrlib."""
        try:
            import tttrlib  # noqa: PLC0415

            if not self._common:
                return tttrlib.AlternationFold(self.period, list(self.slot_starts))
            flat = [v % self.period for a, b in self.windows for v in (a, b)]
            native = tttrlib.AlternationFold.from_windows(self.period, flat)
            same = (
                list(native.get_slot_starts()) == list(self.slot_starts)
                and int(native.get_common_window_length()) == self._common
            )
            return native if same else None
        except (ImportError, AttributeError, TypeError, RuntimeError, ValueError):
            return None

    def fold(self, macro_times, phases) -> np.ndarray:
        """Folded macro times (int64, input order) of photons with alternation *phases*.

        Parameters
        ----------
        macro_times : array_like of int
            Macro times in ticks.
        phases : array_like of int
            Alternation phase of every photon in ``[0, period)`` -- the micro time of an
            ALEX-converted stream.

        Raises
        ------
        ValueError
            If a phase lies outside ``[0, period)`` (the micro times are not alternation phases).
        """
        t = np.asarray(macro_times)
        phi = np.asarray(phases).astype(np.int64, copy=False)
        if t.shape != phi.shape:
            raise ValueError("macro and micro time arrays differ in length")
        if phi.size and (phi.min() < 0 or phi.max() >= self.period):
            raise ValueError("micro time exceeds the alternation period: not an alternation phase")
        native = self.native_fold()
        if native is not None and hasattr(native, "fold_with_phases"):
            return np.asarray(
                native.fold_with_phases(
                    np.ascontiguousarray(t, np.uint64), np.ascontiguousarray(phi, np.uint16)
                ),
                np.int64,
            )
        return self._fold_numpy(t, phi)

    def _fold_numpy(self, t, phi) -> np.ndarray:
        p, length = self.period, self.slot_length
        psi, pos, _ = self._positions(phi)
        c = np.asarray(t, np.int64) + (p - psi)
        base = (c // p) * length + ((c % p) * length) // p
        return base + pos

    def cycles(self, macro_times, phases) -> np.ndarray:
        """Alternation period (cycle) index of every photon, ``(t - psi) div P``.

        Consecutive periods of one file differ by one; the index is what "whole periods" are
        counted in (:meth:`interior`).
        """
        t = np.asarray(macro_times).astype(np.int64)
        psi = (np.asarray(phases).astype(np.int64) - self.slot_starts[0]) % self.period
        return (t - psi) // self.period

    def cycle_starts(self, folded, phases) -> np.ndarray:
        """Folded time at which the period of every photon starts (*folded* from :meth:`fold`)."""
        return np.asarray(folded, np.int64) - self._positions(phases)[1]

    @staticmethod
    def interior(cycles) -> np.ndarray:
        """Mask of the photons of one burst in its complete periods: neither the first nor the last.

        A burst search on the real clock starts and ends a burst at an arbitrary phase, so its
        first and last alternation periods hold only part of one excitation's window. On the
        folded clock those partial periods appear as a short state with S near 0 or 1 at every
        burst edge (an H2MM of static molecules found it as an extra state leaving at ~15 000/s);
        dropping them is what makes the folded burst a whole number of periods.
        """
        c = np.asarray(cycles)
        if c.size == 0:
            return np.zeros(0, dtype=bool)
        return (c > c.min()) & (c < c.max())

    def fold_tttr(self, tttr) -> np.ndarray:
        """Folded macro times of an ALEX-converted ``tttrlib.TTTR`` (its micro time is the phase)."""
        native = self.native_fold()
        if native is not None and hasattr(tttr, "get_folded_macro_times"):
            return np.asarray(tttr.get_folded_macro_times(native), np.int64)
        return self.fold(np.asarray(tttr.macro_times), np.asarray(tttr.micro_times))

    def provenance(self) -> dict:
        """What the folded clock was, for a result's provenance record."""
        return {
            "fold_alternation": True,
            "alternation_period": self.period,
            "alternation_slot_starts": list(self.slot_starts),
            "alternation_slot_length": self.slot_length,
            "alternation_windows": [list(w) for w in self.windows],
            "alternation_common_window": self.common_window_length,
            "alternation_tick_scale": self.tick_scale,
        }


def fold_provenance(fold: AlternationFold | None, requested: bool = True) -> dict:
    """Provenance of the clock a time-resolved analysis ran on.

    ``fold_alternation`` records what happened; ``fold_alternation_requested`` the setting (on
    non-ALEX data the setting is on but nothing is folded).
    """
    if fold is not None:
        return {**fold.provenance(), "fold_alternation_requested": bool(requested)}
    return {
        "fold_alternation": False,
        "fold_alternation_requested": bool(requested),
        "alternation_tick_scale": 1.0,
    }


def alternation_period_of(tttr) -> int:
    """The alternation period whose phases the micro times of *tttr* are, or 0.

    The ALEX-conversion contract: micro-time resolution equals macro-time resolution and the
    number of micro-time channels is the period. TCSPC/PIE data return 0.
    """
    if hasattr(tttr, "get_alternation_period"):
        try:
            return int(tttr.get_alternation_period())
        except Exception:  # noqa: BLE001 - fall through to the header
            pass
    try:
        h = tttr.header
        macro, micro = float(h.macro_time_resolution), float(h.micro_time_resolution)
        channels = int(h.number_of_micro_time_channels)
    except Exception:  # noqa: BLE001 - no header: not ALEX-converted
        return 0
    if macro > 0 and micro > 0 and channels >= 2 and abs(micro - macro) <= 1e-9 * macro:
        return channels
    return 0


def _legacy_alex_header(tttr) -> bool:
    """An ALEX conversion before 2026-11-16 left the source header: a micro channel at least as wide
    as the macro tick (``.sm``: 1 s, one channel), which no TCSPC header has."""
    try:
        h = tttr.header
        macro, micro = float(h.macro_time_resolution), float(h.micro_time_resolution)
    except Exception:  # noqa: BLE001 - no header
        return False
    return macro > 0 and micro >= macro * (1 + 1e-9)


def setup_windows(setup: Mapping[str, Any] | None) -> list[tuple[int, int]]:
    """Inclusive excitation windows (phase ticks) of a detector setup: every gated detector range
    plus the named ``windows`` (``[start, stop)``)."""
    out: list[tuple[int, int]] = []
    if not setup:
        return out
    for det in (setup.get("detectors") or {}).values():
        for r in det.get("micro_time_ranges") or []:
            if tuple(int(x) for x in r[:2]) != _UNGATED:
                out.append((int(r[0]), int(r[1])))
    for r in (setup.get("windows") or {}).values():
        if r and len(r) >= 2:
            out.append((int(r[0]), int(r[1]) - 1))
    return out


def alternation_fold_for(
    tttr=None,
    windows: Iterable[Sequence[int]] | None = None,
    *,
    setup: Mapping[str, Any] | None = None,
    period: int | None = None,
    enabled: bool = True,
) -> AlternationFold | None:
    """The fold to apply to *tttr*, or ``None`` when there is nothing to fold.

    ``None`` when disabled, or when the data are not ALEX-converted (TCSPC/PIE micro times).
    The slots come from the excitation *windows* (and those of *setup*), in phase ticks; with
    none known, two equal slots starting at phase 0 (a 50/50 duty cycle with the windows inside
    the two half periods, which the ALEX conversion's period shift arranges).

    Parameters
    ----------
    tttr : tttrlib.TTTR, optional
        The measurement; its header decides whether the micro time is an alternation phase.
    windows : iterable of (start, stop), optional
        Inclusive phase windows (stream gates in the data's channels).
    setup : mapping, optional
        A detector setup; its gated detector ranges and named windows are added.
    period : int, optional
        The period when there is no *tttr* to read it from.
    enabled : bool
        The ``fold_alternation`` setting.
    """
    if not enabled:
        return None
    p = int(period or 0)
    if tttr is not None:
        p = alternation_period_of(tttr)
        if p < 2 and _legacy_alex_header(tttr):
            import logging  # noqa: PLC0415

            logging.getLogger(__name__).warning(
                "this µs-ALEX container was converted before the header carried the alternation "
                "period (micro-time resolution >= macro-time resolution); the alternation is NOT "
                "folded out -- re-convert it with the ALEX Creator / ALEX Suite"
            )
    if p < 2:
        return None
    w = [(int(a), int(b)) for a, b in (windows or []) if (int(a), int(b)) != _UNGATED]
    w += setup_windows(setup)
    w = [(a, b) for a, b in w if 0 <= a < p and 0 <= b < p]
    if w:
        try:
            return AlternationFold.from_windows(p, w)
        except ValueError:
            pass
    return AlternationFold.equal(p, 2, 0) if p % 2 == 0 else None
