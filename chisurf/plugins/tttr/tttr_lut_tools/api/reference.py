"""TAC lookup tables from a reference-dye decay, for data without a flat-light measurement.

The flat-light LUT (:func:`.lut.build_linearization_table`) needs uncorrelated light; many
older measurements have only a decay of a reference dye (Rh110, fluorescein) recorded with the
same TAC settings. The widths of the TAC codes are then estimated from that decay by
``tttrlib.ReferenceDecayLinearization`` (the algorithm lives there, not here): per routing
channel a slow non-linearity times a fast one, the decays of one dye sharing a lifetime, the
pre-pulse window tying the slow part to it through the laser period.

This module chooses the fit windows, runs it for one or several routing channels and returns
the same table as the flat-light path (``NTAC_fract`` and its metadata), plus what the
reference fit found. Theory and limits: the TAC linearisation concept of the documentation.
"""

from __future__ import annotations

import numpy as np

#: Explained beside every result: what the lifetime of a reference-decay LUT can and cannot fix.
DEGENERACY_NOTE = (
    "A slow, exponential-shaped TAC non-linearity looks like a different lifetime. The pre-pulse "
    "window (one laser period after the previous pulse) is what separates the two; order 0 "
    "leaves it in the lifetime. Compare the lifetimes of order 0 and order 1: a large difference "
    "is a slow non-linearity, and order 1 rests on the period link."
)


def _engine():
    import tttrlib

    cls = getattr(tttrlib, "ReferenceDecayLinearization", None)
    if cls is None:
        raise RuntimeError(
            "This tttrlib has no ReferenceDecayLinearization: rebuild tttrlib from a checkout "
            "that has it (pixi run build-tttrlib)."
        )
    return cls


def _smooth(counts: np.ndarray, half: int = 8) -> np.ndarray:
    k = np.hanning(2 * half + 3)[1:-1]
    return np.convolve(counts, k / k.sum(), mode="same")


def reference_windows(
    counts: np.ndarray,
    code_width: float,
    range_start: int = 0,
    range_stop: int | None = None,
    tail_delay: float = 1.5,
    pre_gap: float = 0.1,
) -> tuple[tuple[int, int], tuple[int, int] | None]:
    """Fit windows of a reference decay: the tail after the response, the pre-pulse block before it.

    Parameters
    ----------
    counts : numpy.ndarray
        Photons per TAC code.
    code_width : float
        Nominal code width, ns.
    range_start, range_stop : int
        Range of the TAC; the windows stay inside it.
    tail_delay : float
        ns between the peak and the start of the tail. The instrument response must have
        decayed by then: a slow detector tail of 2 % of the peak at +1.5 ns moved the lifetime
        by 0.3 ns at 0.6 ns, hence the default of 1.5 ns.
    pre_gap : float
        ns between the end of the pre-pulse window and the onset of the rise (the first code
        5 % of the way from the pre-pulse level to the peak). The rise starts well before the
        maximum of a decay (150-220 codes on SPC-130 Rh110), so the window is placed from the
        onset, not from the peak.

    Returns
    -------
    tuple
        ``((tail_start, tail_stop), (pre_start, pre_stop) or None)``. The pre-pulse window is
        ``None`` when fewer than 32 codes lie before it.
    """
    counts = np.asarray(counts, dtype=float)
    stop = len(counts) if range_stop is None else int(range_stop)
    start = int(range_start)
    smooth = _smooth(counts)
    peak = start + int(np.argmax(smooth[start:stop]))
    tail = (min(stop - 2, peak + int(round(tail_delay / code_width))), stop)
    first = start + 5  # the first codes of a TAC are often irregular
    base = float(np.median(counts[first : min(first + 50, peak)])) if peak - first > 8 else 0.0
    above = np.flatnonzero(smooth[first:peak] > base + 0.05 * (smooth[peak] - base))
    onset = first + int(above[0]) if above.size else peak
    pre_stop = onset - int(round(pre_gap / code_width))
    pre = (first, pre_stop) if pre_stop - first >= 32 else None
    if tail[1] - tail[0] < 32:
        raise ValueError("The tail window after the peak is too short: lower the tail delay.")
    return tail, pre


def build_reference_tables(
    counts_by_channel: dict[int, np.ndarray],
    code_width: float,
    period: float,
    range_start: int,
    range_stop: int,
    ntac_required: int,
    noffset: int = 0,
    inl_order: int = 1,
    tail_delay: float = 1.5,
    pre_gap: float = 0.1,
    flat_by_channel: dict[int, np.ndarray] | None = None,
    compare_orders: bool = True,
    split_repeats: int = 0,
    seed: int = 0,
    tail_scan: tuple[float, ...] = (0.5, 1.0),
    free_start: float = 0.0,
    free_end: float = 1.4,
    gap_window: int = 16,
    fixed_lifetime: float | None = None,
    width_window: int = 128,
    two_stage: bool = True,
    lut_window: int = 128,
    lin_window: int = 24,
) -> dict[int, dict]:
    """LUT tables of several routing channels from decays of one reference dye.

    All channels share one lifetime (one dye), which removes the relative ambiguity between
    channels. Each channel gets its own code widths.

    Parameters
    ----------
    counts_by_channel : dict
        ``{routing channel: photons per TAC code}``, all of the same length.
    code_width, period : float
        Nominal code width and laser period, ns.
    range_start, range_stop : int
        TAC range ``[start, stop)`` the LUT covers: the widths are normalised over it and the
        tail ends at ``stop``. Normally every counted code.
    ntac_required : int
        Number of corrected TAC channels of ``NTAC_fract``.
    noffset : int
        Offset subtracted from the corrected channel numbers.
    inl_order : int
        Order (0..3) of the slow non-linearity; 1 needs a pre-pulse window to be meaningful.
    tail_delay, pre_gap : float
        Window placement (ns), see :func:`reference_windows`.
    flat_by_channel : dict or None
        Optional flat histograms (buffer, dark counts) of the same channels and TAC settings.
    compare_orders : bool
        Also fit order 0 and report its lifetime (``lifetime_order0``).
    split_repeats : int
        Photon halvings (binomial thinning) for a statistical error of the lifetime
        (``lifetime_split_sd``); 0 skips them.
    seed : int
        Seed of the halvings.
    free_start, free_end : float
        ns at the start / end of the range whose widths are fitted code by code, counts over the
        decay the rest predicts, outside the lifetime fit. The end of a TAC often widens steeply
        (the decay curves up); 1.4 ns covers the ~350 codes of an SPC-130.
    gap_window : int
        Half-width (codes) of the local fit that gives the widths under the response peak,
        between the pre-pulse block and the tail. 16 takes code-to-code structure only; a wider
        window also takes slower waves -- which may be an instrumental ripple rather than uneven
        codes (see the TAC linearization concept). 0 leaves those codes at width 1.
    width_window : int
        Half-width (codes) of the Hann window that defines the local mean of the fast widths:
        width structure slower than about this goes to the slow trend (order ``inl_order``)
        instead. With a known lifetime a wide window lets the widths take slow waves too.
    two_stage : bool
        True (default): ``NTAC_fract`` re-bins the photons with the widths smoothed over
        ``lut_window`` codes (the stretch onto the period and the slow non-linearity), and
        ``lintable`` carries the rest (code-to-code DNL, waves) on the corrected bins, smoothed
        over ``lin_window`` bins, to multiply the decay model. The reference's counting noise
        then stays out of the photons. False: one LUT from the full widths, ``lintable`` ones.
    lut_window, lin_window : int
        Half-widths of those two Hann windows (codes, corrected bins).
    fixed_lifetime : float or None
        The dye's lifetime in ns when it is known (Rh110 in water, for example), used as given;
        ``None`` fits it. A known lifetime is physics, not a calibration: it removes the
        trade-off between the lifetime and the slow trend that a short pre-pulse block leaves.
    tail_scan : tuple of float
        Also fit with the tail starting this much later (ns) and report the lifetimes
        (``lifetime_by_tail_delay``). A lifetime that still moves means the instrument response
        is not over at ``tail_delay``: no width estimate is then free of it.

    Returns
    -------
    dict
        ``{channel: table}``; a table has the flat-light keys (``NTAC_fract``, ``w``, ``f``,
        ``n_bins``, ``linear_start``, ``linear_stop``, ``ntac_required``, ``noffset``,
        ``n_mean``, ``total_counts``) and ``source``, ``lifetime``, ``lifetime_error``,
        ``lifetime_order0``, ``lifetime_split_sd``, ``lifetime_by_tail_delay``, ``inl_order``, ``inl_coefficients``,
        ``covered``, ``width_errors``, ``tail``, ``pre``, ``code_width``, ``period``, ``note``.
    """
    cls = _engine()
    channels = sorted(int(c) for c in counts_by_channel)
    if not channels:
        raise ValueError("No routing channel has counts.")
    n = len(next(iter(counts_by_channel.values())))

    def windows_at(delay: float) -> dict:
        return {
            ch: reference_windows(
                counts_by_channel[ch], code_width, range_start, range_stop, delay, pre_gap
            )
            for ch in channels
        }

    windows = windows_at(tail_delay)

    def run(order: int, data: dict[int, np.ndarray], flat: dict | None, windows=windows):
        engine = cls(int(n), float(code_width), float(period))
        engine.set_range(int(range_start), int(range_stop))
        engine.set_free_edges(
            int(round(free_start / code_width)), int(round(free_end / code_width))
        )
        engine.set_gap_window(int(gap_window))
        engine.set_window(int(width_window))
        if fixed_lifetime:
            engine.set_fixed_lifetime(float(fixed_lifetime))
        for ch in channels:
            (t0, t1), pre = windows[ch]
            p0, p1 = pre if pre else (-1, -1)
            engine.add_decay(
                ch, np.asarray(data[ch], dtype=float), int(t0), int(t1), int(p0), int(p1)
            )
            if flat and ch in flat:
                engine.add_flat(
                    ch, np.asarray(flat[ch], dtype=float), int(range_start), int(range_stop)
                )
        engine.set_inl_order(int(order))
        engine.compute()
        return engine

    main = run(inl_order, counts_by_channel, flat_by_channel)
    order0 = None
    if compare_orders and inl_order != 0:
        order0 = run(0, counts_by_channel, flat_by_channel).get_lifetime()
    by_delay = {float(tail_delay): float(main.get_lifetime())}
    for offset in tail_scan:
        delay = float(tail_delay) + float(offset)
        try:
            later = windows_at(delay)
        except ValueError:  # the tail got too short
            continue
        by_delay[delay] = float(
            run(inl_order, counts_by_channel, flat_by_channel, later).get_lifetime()
        )
    split_sd = None
    if split_repeats > 0:
        rng = np.random.default_rng(seed)
        taus = []
        for _ in range(int(split_repeats)):
            half = {
                ch: rng.binomial(np.asarray(counts_by_channel[ch], dtype=np.int64), 0.5)
                for ch in channels
            }
            other = {
                ch: np.asarray(counts_by_channel[ch], dtype=np.int64) - half[ch] for ch in channels
            }
            for part in (half, other):
                taus.append(run(inl_order, part, flat_by_channel).get_lifetime())
        # a half has twice the variance of the whole
        split_sd = float(np.std(taus, ddof=1) / np.sqrt(2.0)) if len(taus) > 1 else None

    tables: dict[int, dict] = {}
    for ch in channels:
        widths = np.asarray(main.get_widths(ch), dtype=float)
        # ntac_required bins span one laser period (period / ntac_required each), the range's
        # first code starts bin 0: the corrected micro time is in true time and wraps at the
        # period, which is what every decay model with a repetition period assumes
        smooth = int(lut_window) if two_stage else 0
        ntac = np.asarray(main.get_time_lut(ch, int(ntac_required), smooth), dtype=float)
        lintable = (
            np.asarray(
                main.get_linearization(ch, int(ntac_required), smooth, int(lin_window)), dtype=float
            )
            if two_stage
            else np.ones(int(ntac_required))
        )
        covered = np.asarray(main.get_covered(ch), dtype=bool)
        counts = np.asarray(counts_by_channel[ch], dtype=float)
        tail, pre = windows[ch]
        tables[ch] = {
            "NTAC_fract": ntac,
            "lintable": lintable,
            "w": widths,
            "f": float(code_width) / (float(period) / float(ntac_required)),
            "bin_width": float(period) / float(ntac_required),
            "n_bins": int(n),
            "linear_start": int(range_start),
            "linear_stop": int(range_stop),
            "ntac_required": int(ntac_required),
            "noffset": int(noffset),
            "n_mean": float(counts[covered].mean()) if covered.any() else 0.0,
            "total_counts": int(counts.sum()),
            "source": "reference_decay",
            "lifetime": float(main.get_lifetime()),
            "lifetime_error": float(main.get_lifetime_error()),
            "lifetime_order0": None if order0 is None else float(order0),
            "lifetime_split_sd": split_sd,
            "lifetime_by_tail_delay": by_delay,
            "inl_order": int(inl_order),
            "inl_coefficients": [float(v) for v in main.get_inl_coefficients(ch)],
            "covered": covered,
            "width_errors": np.asarray(main.get_width_errors(ch), dtype=float),
            "tail": tuple(int(v) for v in tail),
            "pre": None if pre is None else tuple(int(v) for v in pre),
            "code_width": float(code_width),
            "period": float(period),
            "free_edges": (int(round(free_start / code_width)), int(round(free_end / code_width))),
            "note": DEGENERACY_NOTE,
        }
    return tables


def build_reference_table(
    counts: np.ndarray,
    code_width: float,
    period: float,
    range_start: int,
    range_stop: int,
    ntac_required: int,
    noffset: int = 0,
    **kwargs,
) -> dict:
    """:func:`build_reference_tables` for one channel (channel 0)."""
    return build_reference_tables(
        {0: np.asarray(counts)},
        code_width,
        period,
        range_start,
        range_stop,
        ntac_required,
        noffset,
        **kwargs,
    )[0]


def default_usable_range(counts: np.ndarray) -> tuple[int, int]:
    """First to last code with counts: the LUT covers the whole TAC.

    A widening end is fitted, not cut off (``free_end`` of :func:`build_reference_tables`).
    """
    counts = np.asarray(counts)
    nonzero = np.flatnonzero(counts > 0)
    if nonzero.size < 64:
        raise ValueError("Too few codes with counts for a reference decay.")
    return int(nonzero[0]), int(nonzero[-1]) + 1


def reference_tables_from_files(
    files: list[str],
    routine: str | None = None,
    period: float | None = None,
    code_width: float | None = None,
    channels: list[int] | None = None,
    range_start: int | None = None,
    range_stop: int | None = None,
    ntac_required: int | None = None,
    noffset: int = 0,
    **kwargs,
) -> dict[int, dict]:
    """:func:`build_reference_tables` from photon files of a reference dye.

    The code width comes from the header; the period too when the macro-time clock is the
    laser sync (PicoQuant T3), otherwise pass it. ``ValueError`` when one is neither recorded
    nor given: every lifetime scales with the width, so it is never guessed. The range defaults to every counted code of
    all channels pooled (:func:`default_usable_range`). ``kwargs`` go to
    :func:`build_reference_tables`.
    """
    from . import io as _io
    from . import lut as _lut

    micro, route = _io.load_micro_and_routing(list(files), routine)
    header_width, header_macro = _io.load_tac_timing(list(files), routine)
    code_width = float(code_width or header_width)
    period = float(period or header_macro)
    missing = [
        name
        for name, value in (("code width", code_width), ("laser period", period))
        if not value > 0
    ]
    if missing:
        raise ValueError(
            f"The file does not record the {' and the '.join(missing)} (ns): enter it."
        )
    n_bins = _lut.infer_n_bins(micro, None)
    channels = sorted({int(c) for c in np.unique(route)}) if channels is None else list(channels)
    counts = {ch: _lut.histogram_micro(micro[route == ch], n_bins).astype(float) for ch in channels}
    if range_start is None or range_stop is None:
        lo, hi = default_usable_range(np.asarray(sum(counts.values())))
        range_start = lo if range_start is None else range_start
        range_stop = hi if range_stop is None else range_stop
    return build_reference_tables(
        counts,
        code_width,
        period,
        int(range_start),
        int(range_stop),
        int(ntac_required or n_bins),
        int(noffset),
        **kwargs,
    )
