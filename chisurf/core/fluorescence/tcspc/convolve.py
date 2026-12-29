from __future__ import annotations

import numpy as np
import tttrlib


def convolve_lifetime_spectrum_periodic(
    decay: np.ndarray,
    lifetime_spectrum: np.ndarray,
    irf: np.ndarray,
    start: int,
    stop: int,
    n_points: int,
    period: float,
    dt: float,
    conv_stop: int,
):
    """Convolve a lifetime spectrum with a periodic IRF using tttrlib.

    Parameters
    ----------
    decay : np.ndarray
        Output array filled with the convolved decay.
    lifetime_spectrum : np.ndarray
        Interleaved array of amplitudes and lifetimes.
    irf : np.ndarray
        Instrument response function.
    start : int
        Start channel for convolution.
    stop : int
        Stop channel for convolution.
    n_points : int
        Number of points in the decay.
    period : float
        Period of repetition in nanoseconds.
    dt : float
        Channel width in nanoseconds.
    conv_stop : int
        Stopping channel for convolution.

    Notes
    -----
    ``stop`` and ``conv_stop`` are clamped to the last valid *index*. Callers
    pass ``n_points`` (a length), and ``fconv_per_cs`` treats its stop arguments
    as inclusive indices, so an unclamped call reads and writes one element past
    the end of the buffers. That corrupts the heap and aborts the process at some
    later allocation -- far from the real cause, and only on builds that do not
    clamp internally, which is why it surfaced as a GUI crash on a stock
    tttrlib while a locally patched one was fine.

    There used to be a numba twin of this function. It was deleted rather than
    ported: checked against an independent brute-force periodic convolution, it
    never gave the **final channel** its inter-pulse tail -- 2.2e-53 where the
    true value is 1.55e-27 for two lifetimes, and 200x low for 128 -- while this
    path reproduces the reference. The guard that was supposed to keep the two
    in step had been failing.
    """
    last = min(len(irf), len(decay), n_points) - 1
    if last < 0:
        return
    tttrlib.fconv_per_cs(
        decay, irf, lifetime_spectrum, period, min(conv_stop, last), min(stop, last), dt
    )


def channel_averages(decay_curve: np.ndarray) -> np.ndarray:
    """What the channels collect of light that is spread evenly over one channel.

    Parameters
    ----------
    decay_curve : numpy.ndarray
        Decay after a pulse, at the start of every channel, the pulse at channel 0.

    Returns
    -------
    numpy.ndarray
        Light per channel, in units of the channel width.

    Notes
    -----
    The decay is averaged with a triangle two channels wide, of which channel 0 gets the
    half after the pulse. The curve is taken as a parabola within that range, so any curve
    that is smooth after the pulse is right to third order in channel width over lifetime
    (0.2 % at half a lifetime per channel). For a lifetime spectrum
    :func:`convolve_lifetime_spectrum` is exact.

    Examples
    --------
    >>> import numpy as np
    >>> v = 0.1  # channel width over lifetime
    >>> shares = channel_averages(np.exp(-v * np.arange(5)))
    >>> exact = np.exp(-v * np.arange(5)) * (2 / v * np.sinh(v / 2)) ** 2
    >>> exact[0] = (v - 1 + np.exp(-v)) / v**2
    >>> bool(np.allclose(shares, exact, rtol=2e-5))
    True
    """
    decay = np.asarray(decay_curve, dtype=np.float64)
    if decay.size < 3:
        raise ValueError("a decay needs at least three channels")
    shares = np.empty_like(decay)
    shares[1:-1] = (decay[:-2] + 10.0 * decay[1:-1] + decay[2:]) / 12.0
    shares[0] = (7.0 * decay[0] + 6.0 * decay[1] - decay[2]) / 24.0
    shares[-1] = decay[-1] + (decay[-1] - 2.0 * decay[-2] + decay[-3]) / 12.0
    return shares


def convolve_decay(decay_curve: np.ndarray, irf: np.ndarray, dt: float) -> np.ndarray:
    """Convolve a fluorescence decay with an instrument response function.

    For a decay that is not given as lifetimes. Lifetimes: :func:`convolve_lifetime_spectrum`.

    Parameters
    ----------
    decay_curve : numpy.ndarray
        Fluorescence decay after a pulse at the start of channel 0.
    irf : numpy.ndarray
        Instrument response function, a histogram as long as ``decay_curve``.
    dt : float
        Channel width of the decay.

    Returns
    -------
    numpy.ndarray
        The light in every channel, see :func:`channel_averages`.

    Examples
    --------
    >>> import scipy.stats
    >>> time_axis = np.linspace(0, 16, 2048)
    >>> dt = time_axis[1] - time_axis[0]
    >>> irf = scipy.stats.norm.pdf(time_axis, loc=5.0, scale=0.5)
    >>> model_decay = convolve_decay(np.exp(-time_axis / 4.1), irf=irf, dt=dt)
    """
    irf = np.asarray(irf, dtype=np.float64)
    return dt * np.convolve(irf, channel_averages(decay_curve))[: irf.size]


def periodic_shift(arr: np.ndarray, shift: float) -> np.ndarray:
    """Circularly shift a 1-D histogram by ``shift`` channels (wrap-around).

    The micro-time shifter ``(t + shift) mod n``: the shifted-out tail wraps to
    the front rather than being zero-filled — correct for a periodic IRF / a
    TCSPC colour shift. The fractional part is linearly interpolated, also
    circularly. ``shift`` is in channels (bins); convert from ns by dividing by
    the bin width.

    Parameters
    ----------
    arr : numpy-array
        The histogram to shift (IRF or decay).
    shift : float
        Shift in channels; positive delays (moves later in time).
    """
    arr = np.asarray(arr, dtype=float)
    if arr.size == 0 or not shift:
        return arr.copy()
    int_shift = int(np.floor(shift))
    frac = float(shift) - int_shift
    rolled = np.roll(arr, int_shift)
    if frac:
        rolled = (1.0 - frac) * rolled + frac * np.roll(rolled, 1)
    return rolled


def convolve_lifetime_spectrum(
    output_decay: np.ndarray,
    lifetime_spectrum: np.ndarray,
    instrument_response_function: np.ndarray,
    convolution_stop: int = -1,
    time_axis: np.ndarray | None = None,
) -> None:
    """Convolve a lifetime spectrum with an IRF using tttrlib.

    Parameters
    ----------
    output_decay : np.ndarray
        Output array filled with the convolved decay.
    lifetime_spectrum : np.ndarray
        Interleaved array of amplitudes and lifetimes.
    instrument_response_function : np.ndarray
        The instrument response function.
    convolution_stop : int, optional
        Convolution stop channel index.
    time_axis : np.ndarray, optional
        The time axis of the decay.
    """
    if time_axis is None:
        raise ValueError("time_axis is required: the channel width is read from it")
    dt = time_axis[1] - time_axis[0]
    tttrlib.fconv(
        output_decay, instrument_response_function, lifetime_spectrum, 0, convolution_stop, dt
    )
