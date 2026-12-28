"""The instrument response from a fluorescence decay alone, with the lifetimes of its tail.

Once the excitation pulse and the detector's response are over, a decay is a sum of exponentials on
a constant background. That tail is fitted first, with as many lifetimes as the counts support
(:func:`fit_tail`). The same exponentials, started at the pulse, are the kernel the response was
smeared with, so the prompt is deconvolved with them (:func:`blind_irf`).

What the estimate rests on, and what follows from it:

* The counts are Poisson distributed. The tail is weighted with its model, and a further lifetime
  is taken only when the deviance falls by more than its two parameters cost (BIC). A rise in the
  tail ends it only when it is larger than the noise.
* The background is part of the model, never subtracted: counts minus a background are not counts.
  In a window shorter than the decay it cannot be read off the last bins, which still hold
  fluorescence; the bins before the rise tell it.
* The response is zero once the tail starts. Without that bound every misfit of the tail would
  return as a long, low response.
* One pulse is described. Where the counts hold several (pulsed interleaved excitation), it is the
  highest: the bins from the end of the decay before it to the next rise. :attr:`BlindIrf.pulses`
  names them all. What is left of the earlier decay runs on beneath it, as one exponential.
* A response that itself has a slow part (a detector's diffusion tail) cannot be told from
  fluorescence. Only a measured one can.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from chisurf.core.math import numerics

__all__ = [
    "BlindIrf",
    "DecayTail",
    "blind_irf",
    "exponential_kernel",
    "find_pulses",
    "fit_tail",
    "lifetime_text",
    "tail_range",
]

#: The rise is timed from where the decay stands above its level before the pulse by this part of
#: its peak.
RISE_LEVEL = 0.01
#: A tail that climbs by this part of the peak (and by more than its noise) has met the next pulse.
NEXT_PULSE = 0.05
#: Noise multiple a climb must exceed.
SIGNIFICANT = 5.0
#: Data whose largest bin is below this are taken as a normalised curve, not as counts.
COUNTS_FROM = 20.0


@dataclass
class DecayTail:
    """The exponentials of a decay's tail.

    ``amplitudes`` are the counts per bin each has at ``start``. ``periodic`` says that the counts
    before the rise are the end of the previous pulse's decay. ``pulses`` are the bins of the
    maxima of all pulses in the counts, the described one among them. ``carried`` is the decay of
    an earlier pulse beneath this one: its counts per bin at ``first`` and its lifetime.
    """

    lifetimes: np.ndarray
    amplitudes: np.ndarray
    background: float
    onset: int
    start: int
    stop: int
    first: int = 0
    periodic: bool = False
    deviance: float = 0.0
    pulses: tuple[int, ...] = ()
    carried: tuple[float, float] = (0.0, 1.0)


@dataclass
class BlindIrf:
    """A blind estimate: the response, the kernel's lifetimes and the decay they make together.

    ``irf`` are counts per bin (the photons that arrived with that delay of the instrument);
    ``fractions`` are the lifetimes' amplitudes at the pulse, summing to one; ``model`` is
    ``irf`` convolved with the kernel plus ``background``, NaN where no data were used.
    """

    irf: np.ndarray
    lifetimes: np.ndarray
    fractions: np.ndarray
    background: float
    model: np.ndarray
    chi2r: float
    tail: DecayTail
    iterations: int = 0
    info: dict = field(default_factory=dict)

    @property
    def pulses(self) -> tuple[int, ...]:
        """The bins of the maxima of all pulses in the counts; more than one: only the highest
        is described."""
        return self.tail.pulses


def _smooth(y: np.ndarray, width: int) -> np.ndarray:
    """Running mean over *width* bins; at the ends over the bins there are."""
    box = np.ones(int(width))
    return np.convolve(y, box, "same") / np.convolve(np.ones_like(y), box, "same")


def _used_bins(y: np.ndarray, peak: int) -> tuple[int, int]:
    """``[first, stop)`` without the empty channels at both ends.

    A run of zeros at an end is empty (outside the converter's range, cut away) when the level
    of the ten bins next to it would hardly ever give so many zeros in a row; else it is data.
    """
    filled = np.flatnonzero(y > 0)
    first, stop = 0, y.size
    lo, hi = int(filled[0]), int(filled[-1]) + 1
    if y.size - hi and float(y[max(hi - 10, 0) : hi].mean()) * (y.size - hi) > 14.0:
        stop = hi
    if lo and peak - lo > 20 and float(np.median(y[lo : lo + 10])) * lo > 14.0:
        first = lo
    return first, stop


def find_pulses(counts: np.ndarray) -> tuple[int, ...]:
    """The bins of the maxima of the excitation pulses in *counts*, in their order.

    A pulse is a climb by more than :data:`NEXT_PULSE` of the highest peak, and more than the
    noise, from which the counts fall again by half. Humps closer than that belong to one response.
    """
    y = np.asarray(counts, dtype=float)
    width = max(5, y.size // 100)
    smooth = _smooth(y, width)
    height = float(smooth.max() - smooth.min())
    noise = SIGNIFICANT * np.sqrt(np.maximum(smooth, 1.0) / width)
    pulses: list[int] = []
    low, top, climbing = float(smooth[0]), 0, False
    for i, value in enumerate(smooth.tolist()):
        if climbing and value > smooth[top]:
            top = i
        elif climbing and value - low < 0.5 * (float(smooth[top]) - low):
            pulses.append(top)
            low, climbing = value, False
        elif not climbing and value - low > NEXT_PULSE * height + noise[i]:
            top, climbing = i, True
        elif not climbing:
            low = min(low, value)
    if climbing:  # the highest one's decay goes on beyond the window; else the window's edge
        if not pulses or smooth[top] >= smooth[pulses].max():
            pulses.append(top)
    fine = _smooth(y, 5)
    reach = width // 2 + 1
    return tuple(
        max(p - reach, 0) + int(np.argmax(fine[max(p - reach, 0) : p + reach])) for p in pulses
    )


def tail_range(counts: np.ndarray) -> tuple[int, int, int, int]:
    """``(first, onset, start, stop)`` of a decay, in bins.

    ``onset`` is where the decay leaves the noise before the pulse. The tail, free of the pulse,
    runs from ``start`` -- as long after the peak as the rise took from :data:`RISE_LEVEL` to
    it -- to ``stop``: the last filled bin, or where the decay climbs again (the next pulse, the
    edge of the time window). An earlier pulse is no level before this one: ``first`` is then
    half-way from it to the lowest bin between the two, where its decay is seen to run out.
    """
    y = np.asarray(counts, dtype=float)
    smooth = _smooth(y, 5)
    peak = int(np.argmax(smooth))
    first, stop = _used_bins(y, peak)
    trough = first
    for pulse in find_pulses(y):
        if pulse >= peak:
            break
        between = _smooth(y[pulse:peak], max(5, (peak - pulse) // 50))
        if between.min() < 0.5 * smooth[pulse]:  # else a maximum of the same pulse
            trough = pulse + int(np.argmin(between))
            first = max(first, (pulse + trough) // 2)
    lowest_before = max(first, trough)
    before = y[lowest_before:peak]
    base = float(np.quantile(before, 0.1)) if before.size else 0.0
    height = float(smooth[peak]) - base
    noise = 3.0 * np.sqrt(max(base, 1.0) / 5.0)
    rise = onset = peak
    while rise > lowest_before and smooth[rise - 1] > base + max(RISE_LEVEL * height, noise):
        rise -= 1
    while onset > lowest_before and smooth[onset - 1] > base + noise:
        onset -= 1
    start = min(peak + max(peak - rise, 2), stop)
    width = max(5, y.size // 100)
    late = _smooth(y[start:stop], width) if stop - start > width else np.empty(0)
    if late.size:
        lowest = np.minimum.accumulate(late)
        noise = SIGNIFICANT * np.sqrt(np.maximum(lowest, 1.0) / width)
        climbs = np.flatnonzero(late - lowest > NEXT_PULSE * height + noise)
        if climbs.size:
            stop = start + int(np.argmin(late[: climbs[0]])) + 1
    return first, onset, start, _before_the_edge(y, start, stop)


def _before_the_edge(y: np.ndarray, start: int, stop: int) -> int:
    """*stop*, or where the counts begin to climb towards it.

    The last channels of a time window often fill up (the edge of a TAC range, a closing gate).
    No decay does that, however small the climb is beside the peak.
    """
    width = max(5, (stop - start) // 20)
    if stop - start < 6 * width:
        return stop
    late = _smooth(y[start:stop], width)
    level = float(np.median(late[-late.size // 3 :]))
    if late[-width:].max() - level <= SIGNIFICANT * np.sqrt(max(level, 1.0) / width):
        return stop
    return start + int(np.argmin(late)) + 1


def exponential_kernel(n: int, tau: float) -> np.ndarray:
    """``exp(-t / tau)`` as photon delays are binned, on *n* bins; *tau* in bins.

    The pulse and the photon each fall anywhere in their bins, so a delay of *k* bins collects
    the exponential under a triangle two bins wide, half of it for ``k = 0``.
    """
    u = 1.0 / float(tau)
    k = np.exp(-u * np.arange(int(n))) * (np.expm1(u) + np.expm1(-u)) / u**2
    k[0] = (u + np.expm1(-u)) / u**2
    return k


def _deviance(y: np.ndarray, m: np.ndarray) -> float:
    """Poisson deviance of the counts *y* from the model *m*."""
    m = np.maximum(m, 1e-9)
    logs = np.zeros_like(y)
    some = y > 0
    logs[some] = y[some] * np.log(y[some] / m[some])
    return float(2.0 * np.sum(m - y + logs))


def _nonnegative(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, float]:
    """Non-negative least squares; two nearly equal lifetimes take more steps than usual."""
    return numerics.nnls(a, b, maxiter=100 * a.shape[1])


def _start_lifetimes(design, y, weights, grid, kept, beneath) -> np.ndarray:
    """The best lifetimes of *grid* to start a fit from: *kept* ones and one or two more.

    *beneath* are the columns that belong to every set: the background, an earlier decay.
    """
    columns = np.column_stack([design(np.array([tau])) for tau in grid] + [beneath])
    q, r = np.linalg.qr(columns * weights[:, None])  # the same problem on a few rows
    rhs = q.T @ (y * weights)
    best, chosen = np.inf, None
    last = grid.size
    nearest = [int(np.argmin(np.abs(np.log(grid / tau)))) for tau in kept]
    if len(kept) == 1:
        sets = [[i, j] for i in range(last) for j in range(i + 1, last)]
    else:
        sets = [sorted({*nearest, i}) for i in range(last)]
    for chosen_set in sets:
        if len(chosen_set) != len(kept) + 1:
            continue
        misfit = _nonnegative(r[:, [*chosen_set, *range(last, columns.shape[1])]], rhs)[1]
        if misfit < best:
            best, chosen = misfit, chosen_set
    return grid[chosen]


def fit_tail(
    counts: np.ndarray,
    *,
    limits: tuple[int, int, int, int] | None = None,
    max_lifetimes: int = 3,
    background: float | None = None,
) -> DecayTail:
    """Fit a decay's tail with one to *max_lifetimes* exponentials and a constant background.

    The bins before the rise belong to the fit: they hold the background, and where the window
    is the pulse period also the end of the previous pulse's decay. Both are tried; the one
    that describes the counts better is taken.

    Parameters
    ----------
    counts : numpy.ndarray
        Counts per bin.
    limits : tuple of int, optional
        ``(first, onset, start, stop)``; :func:`tail_range` when omitted.
    max_lifetimes : int
        The most lifetimes tried. A further one is taken when it lowers the deviance by more
        than ``2 ln(bins)``.
    background : float, optional
        Counts per bin, when known. Fitted otherwise.

    Raises
    ------
    ValueError
        The tail has fewer than ten bins.
    """
    y = np.asarray(counts, dtype=float)
    first, onset, start, stop = tail_range(y) if limits is None else limits
    if stop - start < 10:
        raise ValueError(
            "The decay ends too soon after its peak: fewer than ten bins are left to read a "
            "lifetime from. Choose a longer range or finer bins."
        )
    early = np.arange(first, max(first, onset - 2))
    late = np.arange(start, stop)
    data = np.concatenate([y[early], y[late]])
    grid = np.geomspace(2.0, 3.0 * (stop - first), 28)

    def fitted(periodic: bool, carried: float | None = None) -> DecayTail:
        """The tail; *carried*: the lifetime in bins an earlier pulse's decay is tried from."""
        times = np.concatenate([early + float(stop - first if periodic else 0), late]) - start
        shown = np.ones(times.size) if periodic else (times >= 0).astype(float)
        delays = times * shown  # a bin far before the tail would overflow the exponential
        since = np.concatenate([early, late]) - float(first)
        extra = 0 if carried is None else 1

        def design(taus: np.ndarray) -> np.ndarray:
            return np.exp(-delays[:, None] / taus[None, :]) * shown[:, None]

        def solve(all_taus: np.ndarray, weights: np.ndarray):
            """The amplitudes (the earlier decay's last), the background and the counts."""
            columns = design(all_taus[: all_taus.size - extra])
            if extra:
                columns = np.column_stack([columns, np.exp(-since / all_taus[-1])])
            if background is None:
                columns = np.column_stack([columns, np.ones(data.size)])
                x = _nonnegative(columns * weights[:, None], data * weights)[0]
                return x[:-1], float(x[-1]), columns @ x
            x = _nonnegative(columns * weights[:, None], (data - background) * weights)[0]
            return x, float(background), columns @ x + background

        def refined(taus: np.ndarray, weights: np.ndarray):
            lowest, highest = np.log(0.5), np.log(20.0 * (stop - first))

            def misfit(logs: np.ndarray) -> float:
                model = solve(np.exp(np.clip(logs, lowest, highest)), weights)[2]
                return float(np.sum(((data - model) * weights) ** 2))

            found = numerics.minimize(
                misfit,
                np.log(taus),
                method="Nelder-Mead",
                options={"maxiter": 200 * taus.size, "xatol": 1e-4, "fatol": 1e-3},
            )
            return np.exp(np.clip(np.asarray(found.x, dtype=float), lowest, highest))

        weights = 1.0 / np.sqrt(np.maximum(_smooth(data, 5), 1.0))
        best = None
        taus: np.ndarray = np.empty(0)
        earlier = np.array([carried] if carried is not None else [], dtype=float)
        for n in range(1, max(int(max_lifetimes), 1) + 1):
            beneath = np.column_stack(
                [np.exp(-since / tau) for tau in earlier] + [np.ones_like(data)]
            )
            trial = _start_lifetimes(design, data, weights, grid, taus, beneath)
            trial = np.concatenate([trial, earlier])
            for _ in range(3):  # the weights are the model's, not the counts'
                trial = refined(trial, weights)
                amplitudes, level, model = solve(trial, weights)
                weights = 1.0 / np.sqrt(np.maximum(model, 0.1))
            deviance = _deviance(data, model)
            cost = 2.0 * np.log(data.size)
            if best is not None and best.deviance - deviance < cost:
                break
            if np.count_nonzero(amplitudes[:n] > 0) < n:
                if best is None:
                    raise ValueError("The decay does not fall after its peak: no lifetime to read.")
                break
            order = np.argsort(trial[:n])
            taus, earlier = trial[:n][order], trial[n:]
            best = DecayTail(
                taus, amplitudes[:n][order], level, onset, start, stop, first, periodic, deviance
            )
            if extra:
                best.carried = float(amplitudes[-1]), float(trial[-1])
        assert best is not None
        return best

    pulses = find_pulses(y)
    best = fitted(False)
    if early.size >= 5:
        if not any(p < first for p in pulses):
            wrapped = fitted(True)
            if wrapped.deviance < best.deviance - 2.0:
                best = wrapped
        # an earlier pulse's decay falls through the bins before the rise
        width = max(early.size // 4, 1)
        begins, ends = (float(part.mean()) for part in (y[early[:width]], y[early[-width:]]))
        if begins - ends > 3.0 * np.sqrt((begins + ends) / width):
            beneath = fitted(False, carried=max(early.size / 3.0, 2.0))
            if beneath.deviance < best.deviance - 2.0 * np.log(data.size):
                best = beneath
    best.pulses = pulses
    return best


def _median(x: np.ndarray, width: int) -> np.ndarray:
    """Running median over *width* bins (odd)."""
    half = int(width) // 2
    return np.median(np.lib.stride_tricks.sliding_window_view(np.pad(x, half), 2 * half + 1), -1)


def blind_irf(
    counts: np.ndarray,
    *,
    limits: tuple[int, int, int, int] | None = None,
    max_lifetimes: int = 3,
    background: float | None = None,
    iterations: int = 500,
    smooth: int = 1,
) -> BlindIrf:
    """The response, blind: the tail's exponentials taken out of the prompt.

    The deconvolution (Richardson-Lucy) keeps the background in its model, sees only the bins
    used, and stops when the prompt is described at its Poisson noise or no better any more.

    Parameters
    ----------
    counts : numpy.ndarray
        Counts per bin of one decay. Lifetimes are returned in bins.
    limits, max_lifetimes, background
        As in :func:`fit_tail`.
    iterations : int
        The most deconvolution steps.
    smooth : int
        The widest running median over the result, in bins (odd; 1: none). It is made narrower
        until the prompt is described as well as without; ``info["smooth"]`` is the width used.
    """
    y = np.clip(np.asarray(counts, dtype=float), 0.0, None)
    if y.ndim != 1 or y.size < 20 or not np.isfinite(y).all() or y.max() <= 0:
        raise ValueError("Expected one decay of at least 20 finite counts per bin, not all zero.")
    scale = 1.0 if y.max() >= COUNTS_FROM else 1e4 / float(y.max())
    y = y * scale
    known = None if background is None else float(background) * scale
    tail = fit_tail(y, limits=limits, max_lifetimes=max_lifetimes, background=known)
    first, stop = tail.first, tail.stop
    data = y[first:stop]
    n = data.size
    size = n if tail.periodic else 2 * n
    kernels = np.array([exponential_kernel(n, tau) for tau in tail.lifetimes])
    if tail.periodic:
        kernels /= -np.expm1(-n / tail.lifetimes)[:, None]
    rise, begin = max(tail.onset - first - 3, 0), tail.start - first
    level = np.full(size, tail.background)
    level[:n] += tail.carried[0] * np.exp(-np.arange(n) / tail.carried[1])
    support = np.zeros(size)
    support[rise:begin] = 1.0
    seen = np.zeros(size)
    seen[:n] = 1.0
    padded = np.zeros(size)
    padded[:n] = data
    prompt = slice(rise, min(begin + (begin - rise), n))
    x = support * float(max(data.max() - tail.background, 1.0))
    done = 0
    steps = max(int(iterations), 1)
    for _ in range(4):  # the kernel's weights need the response, the response its kernel
        reach = np.array([float(x[:begin] @ k[begin:0:-1]) for k in kernels])
        weights = tail.amplitudes / np.maximum(reach, 1e-300)
        weights = weights / weights.sum()
        kernel = np.zeros(size)
        kernel[:n] = weights @ kernels
        kernel /= kernel.sum()
        forward = np.fft.rfft(kernel)
        backward = np.conj(forward)
        norm = np.maximum(np.fft.irfft(np.fft.rfft(seen) * backward, size), 1e-12)
        misfits: list[float] = []
        for done in range(1, steps + 1):
            model = np.fft.irfft(np.fft.rfft(x) * forward, size) + level
            model = np.maximum(model, 1e-9)
            if done % 10 == 0:
                part = model[prompt]
                misfits.append(float(np.mean((data[prompt] - part) ** 2 / np.maximum(part, 1.0))))
                stalled = len(misfits) > 5 and misfits[-6] - misfits[-1] < 1e-3 * misfits[-1]
                if misfits[-1] <= 1.0 or stalled:
                    break
            x = x * support * np.fft.irfft(np.fft.rfft(seen * padded / model) * backward, size)
            x = np.maximum(x / norm, 0.0)

    def decay(response: np.ndarray) -> np.ndarray:
        return np.fft.irfft(np.fft.rfft(response) * forward, size)[:n] + level[:n]

    def misfit(model: np.ndarray) -> float:
        part = model[prompt]
        return float(np.mean((data[prompt] - part) ** 2 / np.maximum(part, 1.0)))

    model = decay(x)
    allowed = misfit(model) + 3.0 * np.sqrt(2.0 / data[prompt].size)
    width = 1
    for wide in range(int(smooth) | 1, 1, -2):  # a median erases what is narrower than half of it
        smoothed = np.zeros(size)
        smoothed[:n] = _median(x[:n], wide) * support[:n]
        if smoothed.sum() <= 0.0:
            continue
        smoothed *= x.sum() / smoothed.sum()
        if misfit(decay(smoothed)) <= allowed:
            x, model, width = smoothed, decay(smoothed), wide
            break
    chi2r = float(np.mean((data - model) ** 2 / np.maximum(model, 1.0)))
    irf = np.zeros(y.size)
    irf[first:stop] = x[:n]
    drawn = np.full(y.size, np.nan)
    drawn[first:stop] = model
    return BlindIrf(
        irf / scale,
        tail.lifetimes,
        weights,
        tail.background / scale,
        drawn / scale,
        chi2r,
        tail,
        done,
        {"smooth": width},
    )


def lifetime_text(lifetimes: Sequence[float], fractions: Sequence[float]) -> str:
    """``"1.10 ns (70 %) + 3.90 ns (30 %)"``; one lifetime without its share."""
    pairs = list(zip(lifetimes, fractions))
    if len(pairs) == 1:
        return f"{pairs[0][0]:.3f} ns"
    return " + ".join(f"{tau:.2f} ns ({100.0 * share:.0f} %)" for tau, share in pairs)
