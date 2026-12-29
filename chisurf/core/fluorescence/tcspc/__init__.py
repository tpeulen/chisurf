from __future__ import annotations

import chisurf.core.fluorescence.tcspc.convolve
import chisurf.core.fluorescence.tcspc.corrections
from chisurf import typing

from .tcspc import *
from .tcspc import rescale_w_bg


def counting_noise(
    decay: np.ndarray, treat_zeros: bool = True, zero_value: float = 1.0
) -> np.ndarray:
    """Calculated Poisson noise (sqrt of counts) for TCSPC fluorescence decays

    Parameters
    ----------
    decay : numpy-array
        the photon counts
    treat_zeros: bool
        If treat zeros is True (default) a number specified by `zero_value`
        will be assigned for cases the decay is zero.
    zero_value : float
        The number that will be assigned cases where the value of the decay is
        zero.

    Returns
    -------
    numpy-array
        an array containing noise estimates of the decay that can ve used in
        the data analysis.

    """
    w = np.array(decay, dtype=np.float64)
    if treat_zeros:
        w[w <= 0.0] = zero_value
    return np.sqrt(w)


def _trim_rising_tail(decay: np.ndarray, start: int, stop: int, rise: float = 1.25) -> int:
    """Return *stop*, moved in front of a rise at the end of the decay.

    A fluorescence decay only falls between two excitation pulses. A gated or
    time-windowed recording (TAC edge, gate closing, the last channels of a
    stacked polarisation) shows the instrument instead: the counts climb again over
    the last channels before the data stop. No decay model describes that rise, and
    its residuals dominate chi2. The edge is found from the decay itself, not from
    channel numbers: the decay is smoothed over about 2.5 % of the range and, when
    the smoothed curve ends at least *rise* times above its own minimum, the range
    is cut one smoothing window before that minimum.

    Parameters
    ----------
    decay : numpy.ndarray
        Photon counts per channel.
    start, stop : int
        The range found so far (``stop`` exclusive).
    rise : float, optional
        How far above its minimum the smoothed tail has to climb to count as an
        edge (default 1.25).

    Returns
    -------
    int
        The (possibly smaller) stop channel.
    """
    span = int(stop) - int(start)
    window = max(3, span // 40)
    if span < 8 * window:
        return stop
    kernel = np.ones(window) / window
    y = np.asarray(decay, dtype=np.float64)[int(start) : int(stop)]
    smooth = np.convolve(y, kernel, mode="valid")  # smooth[i] covers y[i : i + window]
    kmin = int(np.argmin(smooth))
    floor = smooth[kmin]
    if floor <= 0 or smooth[kmin:].max() < rise * floor:
        return stop
    return max(int(start) + 8 * window, int(start) + kmin - window)


def get_analysis_range(
    fluorescence_decay: np.ndarray,
    count_threshold: float = 10.0,
    area: float = 0.95,
    start_at_peak: bool = True,
    start_fraction: float = 0.8,
    skip_first_channels: int = 0,
    skip_last_channels: int = 0,
    verbose: bool = False,
) -> typing.Tuple[int, int]:
    """Determines a fitting range based on the total number of photons to be
    fitted (fitting area).

    Parameters
    ----------
    fluorescence_decay : numpy-array
        a numpy array containing the photon counts
    count_threshold : float
        a threshold value. Lowest index of the fitting range is the first
        encountered bin with a photon count higher than the threshold.
    area : float
        The area which should be considered for fitting. Here 1.0 corresponds
        to all measured photons. 0.9 to 90% of the total measured photons.
    count_threshold : float
         The minimum number of photons in a channel (default value = 10.0)
    area: float
         (Default value = 0.999)
    start_at_peak: bool
        If set to True (default is False) sets the initial value of the fit range
        to min(start_fraction * max(fluorescence_decay))
    start_fraction: float
        Is the fraction of the maximum of the fluorescence decay at which the
        fit range starts (if start_at_peak is set to True)
    verbose: bool
        If set to True (default is False) prints the analysis range to the
        standard output.

    Returns
    -------
        A tuple of integers (start, stop)
    """
    if start_at_peak:
        x_min = np.where(fluorescence_decay > start_fraction * np.max(fluorescence_decay))[0][0]
    else:
        x_min = np.where(fluorescence_decay > count_threshold)[0][0]
    f_min = fluorescence_decay[x_min:]
    cumsum = np.cumsum(f_min, dtype=np.float64)
    s = np.sum(f_min, dtype=np.float64)
    n_decay = len(fluorescence_decay)
    x_max = np.where(cumsum >= s * area)[0][0] + x_min
    if fluorescence_decay[x_max] < count_threshold:
        x_max = np.searchsorted(fluorescence_decay[::-1], [count_threshold])[-1]
    x_max = min(n_decay, x_max)
    while True:
        if x_max >= n_decay:
            break
        if fluorescence_decay[x_max] < count_threshold:
            break
        else:
            x_max += 1
    x_max = _trim_rising_tail(fluorescence_decay, x_min, x_max)
    a_min = x_min + skip_first_channels
    a_max = min(x_max, len(fluorescence_decay) - skip_last_channels - 1)

    if verbose:
        print("GET_ANALYSIS_RANGE")
        print("-- count_threshold:", count_threshold)
        print("-- area:", area)
        print("-- start_at_peak:", start_at_peak)
        print("-- start_fraction:", start_fraction)
        print("-- analysis range: ", a_min, a_max)
    return a_min, a_max
