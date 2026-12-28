"""The micro-time channels of one excitation period -- not the TDC range the header names.

A MultiHarp (and other TCSPC units) writes ``MeasDesc_NumberMicrotimes`` as the full range of its
time digitiser (32768 channels), whatever the laser rate: at 25 MHz and 80 ps only the first 500
channels can hold a photon. Taken from the header, a decay histogram was 32768 bins long, a fit
window ran to 32k, and a lifetime fit's period was 2.6 us instead of 40 ns. tttrlib knows the
effective count (from the sync period); these helpers use it everywhere a histogram or a period is
built.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

__all__ = [
    "acquisition_time_s",
    "alternation_period_from_photons",
    "channels_per_period",
    "clip_to_excitation_period",
    "correct_alternation_header",
    "excitation_period_ns",
    "largest_storable_micro_time",
    "micro_time_resolution",
    "period_histogram",
]


#: The largest micro time a photon record can hold, by tttrlib's record type; 0: it has none.
_RECORD_LIMITS = {
    1: 0,
    2: 0,
    3: 32767,
    4: 32767,
    5: 4095,
    6: 0,
    7: 4095,
    8: 255,
    9: 4095,
    10: 0,
    11: 0,
    12: 32767,
    13: 0,
    14: 32767,
    15: 4095,
    16: 4095,
}
_PHOTON_HDF5 = 5  #: container type: arrays of 16 bit instead of records


def largest_storable_micro_time(header: Any) -> int | None:
    """The largest micro time a file written with *header* can hold; ``None`` if that is not known.

    tttrlib writes a larger one as this one, without a word: of a measurement with 32768 channels
    written as SPC-130, every photon after channel 4095 ends up in channel 4095.
    """
    if int(header.tttr_container_type) == _PHOTON_HDF5:
        return 65535
    return _RECORD_LIMITS.get(int(header.tttr_record_type))


def channels_per_period(tttr: Any) -> int:
    """Micro-time channels in one excitation period of *tttr* (at least 1).

    tttrlib's effective count when it has one; otherwise macro / micro resolution (macro ticks are
    the sync in T3 data); never more than the header's range. After a µs-ALEX conversion the micro
    time is the phase of the alternation in macro ticks: the header's range is that period.
    """
    header = getattr(tttr, "header", None)
    if header is None:
        return 1
    adc = int(getattr(header, "number_of_micro_time_channels", 0) or 0)
    micro = float(getattr(header, "micro_time_resolution", 0.0) or 0.0)
    tick = float(getattr(header, "macro_time_resolution", 0.0) or 0.0)
    if adc >= 2 and tick > 0.0 and abs(micro - tick) <= 1e-9 * tick:
        return adc
    effective = 0
    # The laser's sync rate is the period itself, when the file names it (PicoQuant's
    # TTResult_SyncRate): a macro clock need not be the sync (ChiSurf's recordings tick at 9.77 ns
    # with a 32 ns laser), so it is the first answer.
    sync = _sync_rate(header)
    if sync > 0.0 and micro > 0.0:
        effective = int(round(1.0 / (sync * micro)))
    get = (
        getattr(header, "get_effective_number_of_micro_time_channels", None)
        if effective <= 0
        else None
    )
    if callable(get):
        try:
            effective = int(get())
        except Exception:  # noqa: BLE001 - an old tttrlib: compute it below
            effective = 0
    if effective <= 0:
        macro = float(getattr(header, "macro_time_resolution", 0.0) or 0.0)
        if micro > 0.0 and macro > 0.0:
            effective = int(round(macro / micro))
    if effective > 0 and adc > 0:
        effective = min(effective, adc)
    return max(1, effective or adc or 1)


def micro_time_resolution(tttr: Any) -> float:
    """Width of one micro-time channel of *tttr*, in seconds (0.0 when the file does not say).

    The header's resolution (``MeasDesc_Resolution``), unless it claims a channel at least as wide
    as a macro-time tick. No TCSPC digitiser is coarser than the clock it subdivides, so a header
    that says so describes a micro time that was not measured but **folded from the macro time**
    -- a µs-ALEX measurement after ``alex_to_microtime``, written with the reader's default of
    1 s and one channel. That micro time counts macro ticks (the alternation phase), so its
    channel is the macro resolution. Taken from the header, the axis of a micro-time histogram of
    such a container ran in seconds per bin.
    """
    header = getattr(tttr, "header", None)
    if header is None:
        return 0.0
    micro = float(getattr(header, "micro_time_resolution", 0.0) or 0.0)
    macro = float(getattr(header, "macro_time_resolution", 0.0) or 0.0)
    if macro > 0.0 and (micro <= 0.0 or micro >= macro):
        return macro
    return max(0.0, micro)


def alternation_period_from_photons(macro_times, micro_times) -> int:
    """The period (macro ticks) whose phase the micro times are, 0 when they are measured times.

    A µs-ALEX conversion writes ``micro = (macro + shift) mod period``, so ``macro - micro`` moves
    in whole periods from photon to photon and the period is the greatest common divisor of its
    steps. For the micro times of a TCSPC card the divisor is 1.
    """
    macro, micro = np.asarray(macro_times), np.asarray(micro_times)
    if macro.size < 100 or np.unique(micro[:2000]).size < 10:
        return 0
    steps = np.diff(macro.astype(np.int64) - micro.astype(np.int64))
    period = int(np.gcd.reduce(steps[:2000]))
    if period <= int(micro.max()):
        return 0
    # Files that were joined start at phases of their own: a few steps are not whole periods.
    return period if np.count_nonzero(steps % period) <= 0.001 * steps.size else 0


def correct_alternation_header(tttr: Any, name: str = "") -> int:
    """Correct the header of a µs-ALEX measurement whose micro time is the alternation phase.

    Containers converted before 16 November 2026 kept the header of their source: 1 s per channel
    and one channel for a ``.sm`` file. Every decay axis and every period read from it was wrong.
    The period follows exactly from the photons (:func:`alternation_period_from_photons`); the
    header then says one macro tick per channel and as many channels as the period has ticks.

    Returns
    -------
    int
        The period written into the header, 0 when there was nothing to correct.
    """
    header = getattr(tttr, "header", None)
    macro = float(getattr(header, "macro_time_resolution", 0.0) or 0.0)
    micro = float(getattr(header, "micro_time_resolution", 0.0) or 0.0)
    if header is None or macro <= 0.0 or len(tttr) == 0 or abs(micro - macro) <= 1e-9 * macro:
        return 0
    # Two thousand photons tell; a stream of measured times is not looked at any further.
    first = tttr[:2000]
    if not alternation_period_from_photons(first.macro_times, first.micro_times):
        return 0
    period = alternation_period_from_photons(tttr.macro_times, tttr.micro_times)
    if not period:
        return 0
    header.set_micro_time_resolution(macro)
    header.set_number_of_micro_time_channels(period)
    logger.warning(
        "%s: the micro times are the phase of the laser alternation, but the header of this older "
        "ALEX conversion says %.3g s per channel. Read as %d channels of %.4g ns.",
        name or "ALEX measurement",
        micro,
        period,
        macro * 1e9,
    )
    return period


def excitation_period_ns(tttr: Any) -> float | None:
    """The time between two excitation pulses of *tttr* in ns, ``None`` when the file does not say.

    The laser's sync rate when the header names it. Otherwise the macro clock, which is the sync in
    T3 data and on the SPC cards, but only while every micro time lies within one of its ticks: a
    micro time beyond it shows another clock.
    """
    header = getattr(tttr, "header", None)
    if header is None:
        return None
    sync = _sync_rate(header)
    if sync > 0.0:
        return 1.0e9 / sync
    macro = float(getattr(header, "macro_time_resolution", 0.0) or 0.0)
    micro = float(getattr(header, "micro_time_resolution", 0.0) or 0.0)
    if not 0.0 < micro < macro:
        return None
    last = np.max(np.asarray(tttr.micro_times), initial=0)
    return macro * 1.0e9 if 0 < last * micro <= macro * (1.0 + 1.0e-3) else None


def acquisition_time_s(tttr: Any) -> float | None:
    """How long *tttr* was recorded, in s: the macro time of its last event, which starts at zero.

    Not the header's times: ``MeasDesc_AcquisitionTime`` is the longest time allowed, and the
    ``StopAfter`` of an HT3 file can be anything.
    """
    header = getattr(tttr, "header", None)
    macro = float(getattr(header, "macro_time_resolution", 0.0) or 0.0)
    times = np.asarray(tttr.macro_times)
    if macro <= 0.0 or times.size == 0:
        return None
    seconds = float(times[-1]) * macro
    return seconds if seconds > 0.0 else None


def _sync_rate(header: Any) -> float:
    """The header's ``TTResult_SyncRate`` (Hz), 0 when it has none."""
    get = getattr(header, "tag", None)
    if not callable(get):
        return 0.0
    try:
        tag = get("TTResult_SyncRate")
    except Exception:  # noqa: BLE001 - no such tag
        return 0.0
    value = tag.get("value") if isinstance(tag, dict) else tag
    try:
        return max(0.0, float(value)) if value is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def clip_to_excitation_period(counts, period: int) -> np.ndarray:
    """Drop the empty tail past one excitation period.

    A MultiHarp header names the digitiser's full range (32768 channels). One
    laser period occupies the first thousand or so, and the rest of the
    histogram is zeros. Drawn in full, the decay is a spike on an empty axis
    and looks cut off. Bins at or past *period* that hold photons stay: that
    tail was recorded.
    """
    y = np.asarray(counts)
    n = int(period)
    if n <= 0 or n >= y.size or np.any(y[n:] > 0):
        return y
    return y[:n]


def period_histogram(tttr: Any, binning: int = 1, *, period: int | None = None) -> np.ndarray:
    """The micro-time histogram of *tttr* at *binning*, one excitation period long.

    *period* (raw channels) overrides the period of *tttr* -- a subset of photons keeps its file's
    header, but pass the file's period when the histogram must line up with others.
    """
    b = max(1, int(binning))
    hist = np.asarray(tttr.get_microtime_histogram(b)[0], dtype=np.float64)
    n = int(period) if period else channels_per_period(tttr)
    bins = max(1, -(-n // b))  # ceil
    return hist[:bins]
