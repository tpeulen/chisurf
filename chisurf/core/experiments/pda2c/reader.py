"""Photon distribution analysis (PDA) experiment utilities.

This module provides helper functions and the :class:`Pda2cReader` used
to construct PDA histograms from time-tagged single-photon (TTTR) data.

The central pieces are:

* :func:`build_idx_map` – vectorized helper that expands per-file
  index intervals into NumPy index arrays.
* :class:`Pda2cReader` – experiment reader that uses :mod:`tttrlib` to
  compute experimental S1S2 histograms and attach PDA metadata to
  :class:`chisurf.core.data.DataCurve` objects.

The examples in this module avoid touching real TTTR files; all
heavy I/O and :mod:`tttrlib` calls are only shown in skipped doctests.
"""

from __future__ import annotations

import copy
import pathlib
from collections.abc import Mapping, Sequence

import numpy as np
import tttrlib
from tttrlib import (
    micro_time_mask,
    ranges_from_inclusive,
    ranges_to_inclusive,
)

import chisurf.core.base
import chisurf.core.curve
import chisurf.core.data
import chisurf.core.fluorescence
import chisurf.core.fluorescence.tcspc
import chisurf.core.settings
import chisurf.plugins.core.formats.fluorescence
from chisurf import logging, typing
from chisurf.core.experiments.core.reader import ExperimentReader
from chisurf.core.fluorescence.burst.streams import FULL_MICRO_TIME

from .index_map import build_idx_map
from .inputs import (
    BURST_EXTENSIONS,
    COLOUR_CHANNELS,
    COLOUR_DEFAULTS,
    COLOUR_WINDOWS,
    PdaInputError,
    ResolvedInputs,
    burst_runs,
    colour_count,
    parse_channels,
    parse_micro_time_ranges,
    preferred_detectors,
    resolve_inputs,
    split_filenames,
    tttr_extensions,
)

_VIEW_JSON = pathlib.Path(__file__).parent / "pda.view.json"


class Pda2cReader(ExperimentReader):
    operation_type = "pda_histogram_computation"
    artifact_kind_source = "raw_data"
    artifact_kind_derived = "pda_histogram"
    derived_data_format = "json"
    derived_mime_type = "application/json"

    """Experiment reader for PDA TTTR data.

    This reader uses :mod:`tttrlib` to construct experimental S1S2
    histograms from TTTR files and attaches PDA metadata to
    :class:`chisurf.core.data.DataCurve` objects.

    Parameters
    ----------
    channels : tuple of list of int, optional
        Channel numbers for donor/acceptor detection (green, red). Left out, a burst run is
        read with the detectors and gates its search recorded.
    micro_time_ranges : list of (int, int), optional
        Micro-time windows used for photon selection.
    reading_routine : str, optional
        :mod:`tttrlib` reader type (e.g. ``'PTU'``, default).
    maximum_number_of_photons : int, optional
        Maximum photon number used for the S1S2 histogram support.
    minimum_number_of_photons : int, optional
        Minimum total photon number for bursts.
    minimum_time_window_length : float, optional
        Minimum time window length for bursts in seconds.

    Notes
    -----
    The :meth:`read` method performs real file I/O and depends on
    :mod:`tttrlib`. A minimal usage pattern (omitting real files) is::

        >>> from chisurf.core.experiments.pda2c import Pda2cReader  # doctest: +SKIP
        >>> r = Pda2cReader(  # doctest: +SKIP
        ...     channels=([0], [1]),
        ...     micro_time_ranges=[(0, 4096)],
        ...     reading_routine='PTU'
        ... )  # doctest: +SKIP
    """

    #: A measurement file: the MMFDB sample it is of is asked after it is chosen.
    asks_sample = True

    def __init__(
        self,
        channels: Sequence[Sequence[int]] | None = None,
        micro_time_ranges: Sequence[Sequence[int]] | None = None,
        reading_routine: str = "PTU",
        maximum_number_of_photons: int = 500,
        minimum_number_of_photons: int = 5,
        minimum_time_window_length: float = 2e-3,
        tw_configs=None,
        n_colors: int | None = None,
        segmentation: str = "burst",
        *args,
        **kwargs,
    ):
        """Initialize a PDA reader.

        Parameters
        ----------
        channels : tuple of list of int, optional
            Detection channel numbers. Two entries ``(green, red)`` for
            two-colour PDA; three ``(blue, green, red)`` for three-colour.
            Left out, a burst run brings its own detectors and gates, and
            other photons are read with the usual channels (0, 3 and 1, 2).
        micro_time_ranges : list of tuple of int, optional
            Micro-time windows ``(start, stop)`` for photon selection. For
            three colours these are the **excitation periods** — the blue and
            green halves of the PIE cycle.
        reading_routine : str
            tttrlib reader type (e.g. ``'PTU'``).
        maximum_number_of_photons : int
            Maximum photon number for the S1S2 histogram support.
        minimum_number_of_photons : int
            Minimum total photon count per burst.
        minimum_time_window_length : float
            Minimum time window length for bursts in seconds.
        tw_configs : list, optional
            List of ``(min_photons, min_tw_len_s)`` configurations.
        n_colors : int, optional
            Number of colours, 2 or 3. Defaults to the number of channel
            groups, so a three-colour detection setup produces three-colour
            data without being told twice.
        segmentation : str
            How the photon stream is cut into observations.

            ``"burst"`` (default) runs a burst search: windows are found where
            the photon flux is high enough, so their durations *vary* and
            ``minimum_time_window_length`` is a lower bound rather than the
            observation time.

            ``"time-bins"`` cuts the whole stream into consecutive windows of
            **exactly** ``minimum_time_window_length``, keeping those within the
            photon-count limits. This is the segmentation classic PDA assumes,
            and the one a dynamic model needs: exchange enters through the
            number of transitions per observation, so the observation time has
            to be a known constant rather than a distribution. Reading the same
            file at several bin widths and fitting them together is what turns
            the dimensionless exchange parameter into an absolute rate.
        """
        super().__init__(*args, **kwargs)
        #: Whether the rows were given or chosen by a person. Unless they were, a burst run is
        #: read with the detectors and gates its search recorded (:meth:`take_run`).
        self.channels_chosen = channels is not None
        if channels is None:
            channels = [parse_channels(c) for c in COLOUR_CHANNELS[colour_count(n_colors or 2)]]
        if micro_time_ranges is None:
            colours = colour_count(n_colors or len(channels))
            micro_time_ranges = [
                window
                for text in COLOUR_WINDOWS[colours]
                for window in parse_micro_time_ranges(text)
            ]
        self.reading_routine = reading_routine
        self.micro_time_ranges = micro_time_ranges
        self.maximum_number_of_photons = maximum_number_of_photons
        self.minimum_number_of_photons = minimum_number_of_photons
        self.minimum_time_window_length = minimum_time_window_length
        self.tw_configs = tw_configs
        self.channels = channels
        # Set behind the property: at construction the windows were given for
        # this colour count, and the setter's job is to fix them up when the
        # count *changes* under them.
        self._n_colors = 3 if int(n_colors or len(channels)) >= 3 else 2
        self.segmentation = str(segmentation)
        #: The saved detector setup the rows were taken from, and the detector
        #: of each row (see :class:`~chisurf.core.experiments.pda2c.settings.PdaReaderSettings`).
        self.detector_setup = ""
        self.detector_names: list = []
        self.micro_time_resolution_ps = None
        #: The file list: ``{"use": bool, "path": str}`` per TTTR file, burst
        #: table or burst-analysis folder. :attr:`filename` is its ticked part.
        self.files: list = []
        #: Read files as soon as they are dropped onto the list, and empty it after.
        self.auto_load = True

    @property
    def filename(self) -> str:
        """The ticked entries of :attr:`files`, ``|``-joined: what a read without a filename takes."""
        return "|".join(row["path"] for row in self.files if row.get("use", True))

    @filename.setter
    def filename(self, value) -> None:
        """Replace the file list by *value* (a path, ``|``-joined paths, or a sequence)."""
        self.files = [{"use": True, "path": path} for path in split_filenames(value)]

    def reads_table(self, path) -> bool:
        """A ``.bur``/``.bid``/``.bst`` burst table is read here, not linked as a table."""
        return pathlib.Path(path).suffix.lower() in BURST_EXTENSIONS

    def resolve_inputs(self, filename=None, progress=None) -> ResolvedInputs:
        """The TTTR files and burst intervals *filename* (default: :attr:`filename`) stands for.

        ``.bur`` tables select the bursts of the measurements they name, a
        burst-analysis folder stands for its tables, and a TTTR file with a
        ``bi4_bur`` folder beside it is read burst-wise from that folder; see
        :func:`~chisurf.core.experiments.pda2c.inputs.resolve_inputs`.

        Raises
        ------
        PdaInputError
            When there is nothing to read.
        """
        paths = split_filenames(self.filename if filename is None else filename)
        # A file named explicitly is read with the reading routine whatever its
        # extension says; only burst tables and identifiers are not TTTR data.
        named = {pathlib.Path(p).suffix.lower() for p in paths if pathlib.Path(p).is_file()}
        exts = set(tttr_extensions()) | (named - set(BURST_EXTENSIONS))
        return resolve_inputs(paths, exts, progress)

    # -- the detectors of a burst run ---------------------------------------

    def take_run(self, *addresses) -> str:
        """Take the detector rows from the setup the burst search of *addresses* recorded.

        Parameters
        ----------
        *addresses : str
            Burst runs of a container (``x.pto/<run>``); anything else is passed over.

        Returns
        -------
        str
            The name of the setup; empty, and the rows as they were, when no run records one.

        Raises
        ------
        PdaInputError
            When the runs were searched with different detectors.
        """
        from chisurf.plugins.burst.workspace_io import run_setup

        setups = [s for s in map(run_setup, burst_runs(addresses)) if s.get("detectors")]
        if not setups:
            return ""
        if any(s["detectors"] != setups[0]["detectors"] for s in setups):
            raise PdaInputError(
                "Different detectors",
                "The burst runs were searched with different detectors or gates. Read them one "
                "after the other.",
            )
        setup = setups[0]
        detectors = setup["detectors"]
        self.detector_setup = str(setup.get("name") or setup.get("setup_name") or "burst run")
        self.detector_names = preferred_detectors(detectors, self.n_colors)
        self.micro_time_resolution_ps = None
        if self.n_colors == 3 and len(setup.get("windows") or {}) >= 2:
            self.take_windows(setup["windows"])
        width = tttrlib.setup_micro_time_resolution(dict(setup))
        self.micro_time_resolution_ps = width * 1e12 if width else None
        self.apply_detectors(detectors)
        return self.detector_setup

    def apply_detectors(self, detectors: Mapping) -> None:
        """Copy the channels, and at two colours the gates, of :attr:`detector_names` onto the rows.

        The gates follow a detector only at two colours, where each detector has its own photon
        selection; at three the windows are the excitation periods of the PIE cycle and belong to
        no detector. A row whose detector is not in *detectors* stays as it is.
        """
        n = self.n_colors
        channels = [list(g or []) for g in (self.channels or [])]
        channels = (channels + [[] for _ in range(n)])[:n]
        windows: list = list(self.micro_time_ranges or [])
        for row, name in enumerate(list(self.detector_names or [])[:n]):
            info = detectors.get(name)
            if not isinstance(info, Mapping):
                continue
            channels[row] = [int(c) for c in info.get("chs", [])]
            if n == 2:
                windows += [[] for _ in range(row + 1 - len(windows))]
                # the setup's gates are [start, stop); the reader's windows inclusive
                windows[row] = [list(r) for r in ranges_to_inclusive(info.get("micro_time_ranges"))]
        self.channels = channels
        if n == 2:
            self.micro_time_ranges = windows

    # -- three-colour path ------------------------------------------------

    @property
    def n_colors(self) -> int:
        """Number of detection colours, 2 or 3.

        Changing it re-derives :attr:`micro_time_ranges`, because the windows
        are not the same quantity at the two counts: with two colours a window
        is a *detector's* photon selection, with three it is an *excitation
        period* of the PIE cycle. Carrying the old values across would leave
        three-colour reading with two identical excitation periods — a setting
        that is not merely a poor default but physically meaningless, and one
        whose effect (every photon counted under both pulses) is invisible until
        the fitted efficiencies come out wrong.
        """
        return self._n_colors

    @n_colors.setter
    def n_colors(self, value: int):
        """Set the colour count, re-deriving the micro-time windows on a change."""
        try:
            value = 3 if int(value) >= 3 else 2
        except (TypeError, ValueError):
            return
        if value == getattr(self, "_n_colors", None):
            return
        self._n_colors = value
        self.micro_time_ranges = self.default_micro_time_ranges(value)
        self.channels = self.default_channels(value)

    def default_channels(self, n_colors: int) -> list:
        """Return the channel groups for *n_colors*, keeping the colours' roles.

        The groups are ordered ``(green, red)`` with two colours and
        ``(blue, green, red)`` with three, so they are *rolled* rather than
        truncated or padded at the end: the detector that was green stays green.
        A colour with nobody to inherit from — blue, when a two-colour setup
        grows a third — comes back empty rather than guessed, because a guessed
        routing channel counts the wrong detector's photons and nothing in the
        analysis complains about it.

        Parameters
        ----------
        n_colors : int
            Colour count the groups should describe.

        Returns
        -------
        list of list of int
            One channel group per colour.
        """
        groups = [list(group) for group in (self.channels or [])]
        if n_colors >= 3:
            if len(groups) >= 3:
                return groups[:3]
            return [[]] + groups[:2] + [[]] * (2 - len(groups[:2]))
        if len(groups) >= 3:
            return groups[1:3]
        return (groups + [[], []])[:2]

    def default_micro_time_ranges(self, n_colors: int) -> list:
        """Return default windows for *n_colors*, spanning the configured range.

        The span is taken from the windows currently set, so switching colour
        counts keeps the instrument's micro-time range and only changes how it
        is divided: halved into a blue and a green excitation period for three
        colours, given whole to each detector for two.

        Parameters
        ----------
        n_colors : int
            Colour count the windows should describe.

        Returns
        -------
        list of list of int
            Two ``[start, stop]`` windows.
        """
        flat = []
        for window in self.micro_time_ranges or []:
            if len(window) and isinstance(window[0], (list, tuple)):
                flat.extend(window)
            elif len(window) >= 2:
                flat.append(window)
        start = min(int(w[0]) for w in flat) if flat else 0
        stop = max(int(w[1]) for w in flat) if flat else 2**15
        if n_colors >= 3:
            middle = start + (stop - start) // 2
            return [[start, middle], [middle, stop]]
        return [[start, stop], [start, stop]]

    def _micro_time_range(self, index: int) -> tuple:
        """Return micro-time window ``index`` as a ``(start, stop)`` pair.

        Falls back to the first window when fewer are configured than asked
        for. A window may arrive as a *list of* ranges — that is how the
        two-colour detector fields spell a multi-range photon selection — in
        which case the first range is used: a detection window is one interval,
        and silently keeping the nested list would build a window that unpacks
        into nothing rather than one that is merely wrong.
        """
        ranges = list(self.micro_time_ranges or [(0, 2**31)])
        window = ranges[min(index, len(ranges) - 1)]
        if len(window) and isinstance(window[0], (list, tuple)):
            window = window[0]
        return tuple(window)

    def detection_windows(self) -> list:
        """Return the ``(channels, micro_time_range)`` pairs a burst is counted in.

        One entry per physical excitation/detection combination, which is what
        makes the two colour counts the same kind of object rather than two
        code paths:

        - **two colours** — green and red detection, each with its own
          photon-selection window;
        - **three colours** — five combinations, because the blue pulse can be
          seen in all three detectors while the green pulse is only visible in
          green and red (nothing emits blue after a green excitation).

        Returns
        -------
        list of (list of int, tuple of int)
            Two-colour order ``(green, red)``, one entry per micro-time range of the colour;
            three-colour order ``F_BB, F_BG, F_BR, F_GG, F_GR``.
        """
        n = 3 if int(getattr(self, "n_colors", 2)) >= 3 else 2
        if len(self.channels) < n:
            raise ValueError(
                f"{n} colours need {n} groups of detection channels, got {len(self.channels)}"
            )
        if n == 3:
            blue_excitation = self._micro_time_range(0)
            green_excitation = self._micro_time_range(1)
            blue, green, red = (list(c) for c in self.channels[:3])
            return [
                (blue, blue_excitation),
                (green, blue_excitation),
                (red, blue_excitation),
                (green, green_excitation),
                (red, green_excitation),
            ]
        return [
            (list(channels), window)
            for index, channels in enumerate(self.channels[:2])
            for window in self._gates(index)
        ]

    def _gates(self, index: int) -> list[tuple[int, int]]:
        """Every micro-time range (inclusive) of colour *index*; the whole TAC without one."""
        ranges = list(self.micro_time_ranges or [])
        window = ranges[min(index, len(ranges) - 1)] if ranges else []
        several = window if len(window) and isinstance(window[0], (list, tuple)) else [window]
        return [(int(r[0]), int(r[1])) for r in several if len(r) >= 2] or [FULL_MICRO_TIME]

    def preflight_setup(self) -> dict:
        """The excitation periods and detectors as a setup the excitation-window check reads.

        Only at three colours: there the two windows are the PIE excitation periods
        :meth:`burst_count_table` counts photons in. At two colours the windows are the two
        colours' detection gates (:meth:`gate_two_colours`), not excitation periods, so there is
        no period to check (an empty setup).
        """
        if int(getattr(self, "n_colors", 2)) < 3:
            return {}
        names = ("blue excitation", "green excitation")
        # The reader's windows are inclusive; a setup's are [start, stop).
        windows = dict(
            zip(
                names, ranges_from_inclusive((self._micro_time_range(0), self._micro_time_range(1)))
            )
        )
        detectors = {
            detector: {"chs": [int(c) for c in chs]}
            for detector, chs in zip(COLOUR_DEFAULTS[3], list(self.channels)[:3])
            if chs
        }
        reading: dict = (
            {"micro_time_resolution": self.micro_time_resolution_ps}
            if self.micro_time_resolution_ps
            else {}
        )
        return {"windows": windows, "detectors": detectors, "tttr_reading": reading}

    def take_windows(self, windows: Mapping) -> None:
        """Use *windows* (``{name: [start, stop)}``) as the two excitation periods, earliest first."""
        ordered = sorted((int(v[0]), int(v[1])) for v in dict(windows).values())[:2]
        if len(ordered) == 2:
            self.micro_time_ranges = [list(r) for r in ranges_to_inclusive(ordered)]
            self.micro_time_resolution_ps = None  # detected windows are in the data's channels

    def windows_warning(self, tttr) -> str | None:
        """The excitation-window pre-flight of the PIE excitation periods against *tttr*.

        Returns
        -------
        str or None
            The warning (or the donor-only note); ``None`` when the periods hold the pulses, or
            at two colours.
        """
        setup = self.preflight_setup()
        if not setup:
            return None
        from chisurf.core.fluorescence.excitation import windows_message, windows_preflight

        try:
            return windows_message(windows_preflight(tttr, None, setup=setup))
        except Exception:  # noqa: BLE001 - a check that cannot run says nothing
            logging.debug("PDA: excitation-window check failed", exc_info=True)
            return None

    def _three_color_curve(
        self,
        blue,
        green,
        name,
        filename,
        minimum_number_of_photons,
        minimum_time_window_length,
        tttr_header_json=None,
        source_filenames=None,
    ):
        """Wrap a three-colour burst table into a DataCurve the PDA3c model reads.

        The curve's ``y`` is the measured proximity-ratio histograms, so the
        ordinary plotting machinery works; the payload the model actually fits
        rides in ``meta_data['pda3c']``.
        """
        from chisurf.core.fluorescence.pda3c import BurstCounts
        from chisurf.core.models.pda3c.pda3c import observed_ratio_histograms

        counts = BurstCounts(blue=blue, green=green)
        histogram = observed_ratio_histograms(counts.collapsed()) * max(blue.shape[0], 1)
        y = np.asarray(histogram, dtype=float)
        x = np.arange(y.size, dtype=float)

        payload = {
            "blue": np.asarray(blue, dtype=float),
            "green": np.asarray(green, dtype=float),
            "n_bursts": int(blue.shape[0]),
            "columns": ["F_BB", "F_BG", "F_BR", "F_GG", "F_GR"],
            "channels": self.channels,
            "micro_time_ranges": self.micro_time_ranges,
            "minimum_number_of_photons": int(minimum_number_of_photons),
            "minimum_time_window_length": float(minimum_time_window_length),
            "segmentation": self.segmentation,
        }
        meta_all = {
            "pda3c": payload,
            "tttr_header_json": tttr_header_json,
            "filenames": source_filenames,
            "reading_routine": self.reading_routine,
            "micro_time_ranges": self.micro_time_ranges,
        }
        data = chisurf.core.data.DataCurve(
            name=name,
            filename=filename,
            load_filename_on_init=False,
            data_reader=self,
            meta_data=meta_all,
            y=y,
            x=x,
            ey=chisurf.core.fluorescence.tcspc.counting_noise(y),
        )
        data.pda3c = payload
        return data

    def burst_count_table(
        self, tttr_data, minimum_number_of_photons: int, minimum_time_window_length: float
    ):
        """Return per-burst photon counts for the three-colour model.

        With :attr:`segmentation` ``"time-bins"`` the observations are the bins of
        :meth:`time_binned_histograms` with at least the minimum number of photons in the
        detection windows. Else they are the time windows ``get_ranges_by_time_window``
        finds, using the same ``minimum_time_window_length`` / ``minimum_number_of_photons``
        settings as the two-colour path.

        **The two paths do not select identical bursts.** Measured on
        ``test/data/tttr/BH/132/BH_SPC132.spc`` at 2 ms / 20 photons, this
        yields 731 windows while ``Pda.compute_experimental_histograms`` reports
        455 — the engine applies a further internal selection that its API does
        not expose and that a duration or photon-count filter does not
        reproduce. The recovered proximity-ratio *distributions* agree to a
        total variation of ~0.17. So: comparable, not interchangeable. Do not
        read a two- and a three-colour analysis of the same file as having
        identical burst sets.

        Counting is done with a cumulative sum per detection window rather than
        a Python loop over bursts, which keeps a multi-million-photon file
        interactive.

        Parameters
        ----------
        tttr_data : tttrlib.TTTR
            Photon stream.
        minimum_number_of_photons : int
            Minimum photons per time window.
        minimum_time_window_length : float
            Minimum time-window length in seconds.

        Returns
        -------
        numpy.ndarray
            ``(n_bursts, n_detection_windows)`` counts, columns ordered as
            :meth:`detection_windows`.
        """
        windows = self.windows_in_data(tttr_data)
        if self.segmentation == "time-bins":
            return self._time_binned_counts(
                tttr_data, windows, minimum_number_of_photons, minimum_time_window_length
            )
        ranges = np.asarray(
            tttr_data.get_ranges_by_time_window(
                minimum_time_window_length,
                -1,
                int(minimum_number_of_photons),
                -1,
            ),
            dtype=np.int64,
        )
        if ranges.size < 2:
            return np.zeros((0, len(windows)))
        ranges = ranges.reshape(-1, 2)
        starts = ranges[:, 0]
        stops = np.minimum(ranges[:, 1], len(tttr_data) - 1)

        routing = np.asarray(tttr_data.routing_channels)
        micro = np.asarray(tttr_data.micro_times)

        counts = np.zeros((starts.size, len(windows)), dtype=float)
        for index, (channels, (low, high)) in enumerate(windows):
            mask = np.isin(routing, channels) & micro_time_mask(
                micro, [(low, high)], inclusive=True
            )
            cumulative = np.concatenate(([0], np.cumsum(mask, dtype=np.int64)))
            # The ranges are INCLUSIVE of ``stop``: measured on real data, every
            # window spans at least ``minimum_time_window_length`` only when the
            # stop photon is counted, and none of them do when it is dropped.
            # (``fluorescence/burst/bva.py`` slices ``[start:stop]`` and so
            # silently loses the last photon of every burst.)
            counts[:, index] = cumulative[stops + 1] - cumulative[starts]
        return counts

    @staticmethod
    def _time_bins(tttr_data, window_length: float) -> np.ndarray:
        """The number of the fixed time bin of *window_length* seconds each photon is in."""
        macro = np.asarray(tttr_data.macro_times, dtype=np.float64)
        ticks = float(window_length) / float(tttr_data.header.macro_time_resolution)
        # Consecutive and abutting by construction: no window is missed and none overlaps.
        return ((macro - macro[0]) / ticks).astype(np.int64)

    def _time_binned_counts(
        self, tttr_data, windows: list, minimum_number_of_photons: int, window_length: float
    ) -> np.ndarray:
        """Counts per detection window (columns) of the fixed time bins with enough photons."""
        if len(tttr_data) == 0:
            return np.zeros((0, len(windows)))
        index = self._time_bins(tttr_data, window_length)
        routing = np.asarray(tttr_data.routing_channels)
        micro = np.asarray(tttr_data.micro_times)
        counts = np.zeros((int(index[-1]) + 1, len(windows)))
        for column, (channels, (low, high)) in enumerate(windows):
            mask = np.isin(routing, channels) & micro_time_mask(
                micro, [(low, high)], inclusive=True
            )
            counts[:, column] = np.bincount(index[mask], minlength=counts.shape[0])
        return counts[counts.sum(axis=1) >= int(minimum_number_of_photons)]

    def windows_in_data(self, tttr_data) -> list:
        """:meth:`detection_windows` with the micro-time ranges in *tttr_data*'s channels.

        Windows recorded at a micro-time resolution (``micro_time_resolution_ps``) are
        converted to the data's own channels; windows without one are already in them.
        """
        windows = self.detection_windows()
        if not self.micro_time_resolution_ps:
            return windows
        from chisurf.core.fluorescence.excitation import windows_in_data

        source = {str(i): r for i, (_, r) in enumerate(windows)}
        record = tttrlib.micro_time_windows(
            windows=dict(zip(source, ranges_from_inclusive(source.values()))),
            micro_time_resolution_ps=self.micro_time_resolution_ps,
        )
        converted = windows_in_data(record, tttr_data)["windows"]
        return [
            (chs, ranges_to_inclusive([converted[str(i)]])[0]) for i, (chs, _) in enumerate(windows)
        ]

    def gate_two_colours(self, tttr_data):
        """The photons of *tttr_data* inside the green or the red detection window.

        At two colours each colour is a set of routing channels *and* a micro-time
        window, and the S1S2 histogram must count only the photons of that pair. Under
        PIE or µs-ALEX the acceptor detector also records the acceptor-excitation
        photons; counted as FRET signal they shift every efficiency up. Windows that
        cover a channel's whole range select every photon, and the stream is returned
        unchanged.
        """
        from chisurf.plugins.core.formats.photon_views import photon_column

        routing = photon_column(tttr_data, "routing_channels")
        micro = photon_column(tttr_data, "micro_times")
        keep = np.zeros(routing.shape, dtype=bool)
        for channels, (low, high) in self.windows_in_data(tttr_data):
            keep |= np.isin(routing, channels) & micro_time_mask(
                micro, [(low, high)], inclusive=True
            )
        if keep.all():
            return tttr_data
        return tttr_data[np.flatnonzero(keep).astype(np.int64)]

    def time_binned_histograms(
        self,
        tttr_data,
        channels_1,
        channels_2,
        window_length: float,
        minimum_number_of_photons: int,
        maximum_number_of_photons: int,
    ):
        """Return the S1S2 histogram of consecutive fixed-width time bins.

        The segmentation classic PDA is defined on: the whole photon stream is
        cut into abutting windows of *exactly* ``window_length``, and each
        surviving window contributes one ``(S1, S2)`` pair to the histogram. A
        burst search cannot substitute for this in a dynamic analysis — it
        returns windows whose durations vary with the local photon flux, so the
        observation time that exchange is measured against is a distribution
        rather than a number, and the recovered rate absorbs whatever that
        distribution happened to be.

        Empty and under-filled bins are dropped rather than counted at the
        origin: a window with no molecule in it carries no information about
        exchange, and at typical duty cycles they would otherwise dominate.

        Parameters
        ----------
        tttr_data : tttrlib.TTTR
            Photon stream.
        channels_1, channels_2 : list of int
            Routing channels of the two detection colours.
        window_length : float
            Bin width in seconds. This *is* the observation time.
        minimum_number_of_photons, maximum_number_of_photons : int
            Windows outside this total-count range are discarded; the histogram
            support is ``maximum_number_of_photons`` in each channel.

        Returns
        -------
        s1s2 : numpy.ndarray
            ``(n_max + 1, n_max + 1)`` counts, rows channel 1, columns channel 2
            — the orientation the model's matrix uses.
        ps : numpy.ndarray
            Photon-number distribution: the fraction of kept windows with each
            total photon count, which is what the model needs to weight its
            per-``N`` binomials.
        indices : numpy.ndarray
            First photon index of each kept window, for provenance.
        """
        macro = np.asarray(tttr_data.macro_times, dtype=np.float64)
        if macro.size == 0:
            n_max = int(maximum_number_of_photons)
            return (
                np.zeros((n_max + 1, n_max + 1)),
                np.zeros(n_max + 1),
                np.zeros(0, dtype=np.int64),
            )
        routing = np.asarray(tttr_data.routing_channels)
        index = self._time_bins(tttr_data, window_length)
        n_bins = int(index[-1]) + 1

        in_1 = np.isin(routing, np.asarray(channels_1))
        in_2 = np.isin(routing, np.asarray(channels_2))
        s1 = np.bincount(index[in_1], minlength=n_bins)
        s2 = np.bincount(index[in_2], minlength=n_bins)

        total = s1 + s2
        n_max = int(maximum_number_of_photons)
        keep = (total >= int(minimum_number_of_photons)) & (total <= n_max)
        s1, s2 = s1[keep], s2[keep]

        s1s2 = np.zeros((n_max + 1, n_max + 1), dtype=float)
        np.add.at(s1s2, (s1, s2), 1.0)

        counts = np.bincount(s1 + s2, minlength=n_max + 1)[: n_max + 1].astype(float)
        ps = counts / counts.sum() if counts.sum() > 0 else counts

        first = np.searchsorted(index, np.flatnonzero(keep))
        return s1s2, ps, first.astype(np.int64)

    def view_spec(self):
        """Return the declarative editor spec for PDA reader settings."""
        from chisurf.core.dataspec import load_view_spec

        return load_view_spec(_VIEW_JSON)

    def autofitrange(self, data, **kwargs) -> typing.Tuple[int, int]:
        """Return the full flattened data range as the default fit interval.

        Parameters
        ----------
        data : chisurf.core.base.Data
            The experimental PDA data.

        Returns
        -------
        tuple of int
            ``(0, len(y))`` for the flattened y data.
        """
        logging.warning("PDA autofitrange not yet implemented")
        return 0, len(data.y.flatten())

    def read(
        self, filename: str | typing.List[str] | None = None, *args, **kwargs
    ) -> chisurf.core.data.ExperimentDataGroup:
        """Read PDA TTTR data and return S1S2 histograms.

        Parameters
        ----------
        filename : str or list of str, optional
            TTTR files, ``.bur`` burst tables or burst-analysis folders, as a
            list or ``|``-joined; the ticked entries of :attr:`files` when
            omitted. Unless ``burst_slices`` is given they are resolved by
            :meth:`resolve_inputs`: a table reads the bursts it names, a TTTR
            file with a ``bi4_bur`` folder beside it is read burst-wise from
            that folder, any other TTTR file is read whole.
        burst_slices : dict, optional
            ``{tttr path: [(start, stop), ...]}`` photon intervals to read
            instead of resolving them.

        Returns
        -------
        chisurf.core.data.ExperimentDataGroup
            Group containing :class:`DataCurve` objects with S1S2 histograms.
            Each curve carries the following metadata:

            - ``curve.pda`` — PDA-specific dict with keys:
              ``maximum_number_of_photons``, ``minimum_number_of_photons``,
              ``minimum_time_window_length``, ``channels``, ``s1s2``,
              ``ps``, ``row_indices``, ``col_indices``, ``ndim``, ``shape``,
              ``size``, ``reading_routine``, ``micro_time_ranges``,
              ``tttr_indices``.
            - ``curve.meta_data`` — generic metadata dict with keys:
              ``filenames`` (list of source file paths), ``grid`` (2D grid
              description), ``tttr_header_json`` (TTTR file header JSON
              string), ``tw_configs`` (list of time-window configurations
              used).
        """
        if filename is None:
            raise ValueError("Pda2cReader.read needs at least one file name")
        # Inputs name photon streams and the photons to take of them (burst runs of a container,
        # burst tables); resolve them unless the caller already did (the burst bridge hands its own).
        burst_slices = kwargs.get("burst_slices", None)
        if not burst_slices:
            runs = [] if self.channels_chosen else burst_runs(split_filenames(filename))
            if runs:
                # A reader of its own: the rows of this one stay for the next file.
                reader = copy.copy(self)
                if reader.take_run(*runs):
                    reader.channels_chosen = True
                    return reader.read(filename, *args, **kwargs)
            resolved = self.resolve_inputs(filename)
            filename, burst_slices = list(resolved.tttr_files), resolved.burst_slices
            kwargs["burst_slices"] = burst_slices
        elif isinstance(filename, str):
            filename = split_filenames(filename)

        filename.sort()
        from chisurf.core.registry.file_formats import FILE_FORMATS as _FILE_FORMATS
        from chisurf.plugins.core.formats.analysis_path import split_container_path

        def available(address: str) -> bool:
            """A file, or a photon stream of an existing container."""
            container, member = split_container_path(address)
            if container is None:
                return pathlib.Path(address).is_file()
            if not container.is_file():
                return False
            from chisurf.plugins.core.formats.pto import Measurement

            with Measurement.open(container) as m:
                # a bare container opens its default photon stream (what ndX's burst IDs name)
                return (
                    bool(m.photon_member_names())
                    if not member
                    else member in m.photon_member_names()
                )

        streams = [str(f) for f in filename if available(str(f))]
        missing = [str(f) for f in filename if str(f) not in streams]
        if missing:
            raise PdaInputError("Not found", "No photon data at: " + ", ".join(missing))
        source_filenames = [
            {
                "path": f,
                "format": _FILE_FORMATS.get(pathlib.PurePath(f).suffix.lower(), {}).get("name", ""),
            }
            for f in streams
        ]
        fn = pathlib.Path(streams[0])
        data_group: chisurf.core.data.ExperimentDataGroup[chisurf.core.data.DataCurve] = (
            chisurf.core.data.ExperimentDataGroup([])
        )

        # Optional burst slicing: {stream: [(start, stop), ...]}, stop exclusive.
        burst_slices = kwargs.get("burst_slices", None) or None
        t = None
        if burst_slices:

            def intervals(address: str):
                path = pathlib.PurePath(address)
                return (
                    burst_slices.get(address)
                    or burst_slices.get(path.name)
                    or burst_slices.get(path.stem)
                    or []
                )

            for stream in streams:
                ranges = intervals(stream)
                if not ranges:
                    continue
                idxs = build_idx_map({stream: ranges}, inclusive_stop=False, dtype=np.int64)[stream]
                selected = self._open_tttr(stream, self.reading_routine)[idxs]
                if t is None:
                    t = selected
                else:
                    t.append(selected)
            if t is None:
                raise PdaInputError(
                    "No bursts", "None of the burst intervals belongs to a stream that was read."
                )
        else:
            # Joined in an object of its own: appending to the shared handle of the first file
            # lengthened it for every other tool, again with every read.
            own = {"cache": False} if len(streams) > 1 else {}
            t = self._open_tttr(streams[0], self.reading_routine, **own)
            for stream in streams[1:]:
                t.append(self._open_tttr(stream, self.reading_routine))

        if t is not None:
            # Passthrough TTTR metadata: extract header JSON once for reuse
            # across all time-window configurations.
            tttr_header_json = None
            try:
                tttr_header_json = t.get_header().get_json()
            except Exception:
                pass

            channels_1 = self.channels[0]
            channels_2 = self.channels[1]
            if int(getattr(self, "n_colors", 2)) < 3:
                # Each colour counts only inside its own micro-time window.
                t = self.gate_two_colours(t)

            # Determine the list of (minimum_number_of_photons, minimum_time_window_length)
            # configurations to run. If no explicit list was provided, fall back to the
            # single reader-level thresholds for backward compatibility.
            configs = []
            tw_cfgs = getattr(self, "tw_configs", None)
            if tw_cfgs:
                for cfg in tw_cfgs:
                    try:
                        n_ph, tw_len = int(cfg[0]), float(cfg[1])
                    except Exception:
                        continue
                    if n_ph <= 0 or tw_len <= 0.0:
                        continue
                    configs.append((n_ph, tw_len))
            if not configs:
                try:
                    configs = [
                        (
                            int(self.minimum_number_of_photons),
                            float(self.minimum_time_window_length),
                        )
                    ]
                except Exception:
                    configs = []

            base_name = fn.stem
            multi = len(configs) > 1

            if int(getattr(self, "n_colors", 2)) >= 3:
                window_warning = self.windows_warning(t)
                if window_warning:
                    logging.warning("PDA3c: %s", window_warning)
                # Three-colour setups take the burst-table path: PDA3c fits a
                # per-burst photon partition, not an S1S2 histogram, so there is
                # nothing to build a 2D grid from. Same file reading, same burst
                # definition, different payload.
                for n_ph_cfg, tw_len_cfg in configs:
                    table = self.burst_count_table(t, n_ph_cfg, tw_len_cfg)
                    blue, green = table[:, :3], table[:, 3:]
                    name = base_name
                    if multi:
                        name = f"{base_name}_TW{float(tw_len_cfg) * 1e3:g}ms"
                    data = self._three_color_curve(
                        blue,
                        green,
                        name=name,
                        filename=(source_filenames[0]["path"] if source_filenames else str(fn)),
                        minimum_number_of_photons=n_ph_cfg,
                        minimum_time_window_length=tw_len_cfg,
                        tttr_header_json=tttr_header_json,
                        source_filenames=source_filenames,
                    )
                    if window_warning:
                        data.meta_data["warnings"] = [window_warning]
                    data_group.append(data)
                    logging.info("PDA3c: %s -> %d bursts", name, int(blue.shape[0]))
                return data_group

            for n_ph_cfg, tw_len_cfg in configs:
                logging.debug(
                    {
                        "channels_1": channels_1,
                        "channels_2": channels_2,
                        "max_photons": self.maximum_number_of_photons,
                        "min_photons": n_ph_cfg,
                        "min_tw_len_s": tw_len_cfg,
                    }
                )
                try:
                    logging.info(
                        "PDA TRACE: calling tttrlib.Pda.compute_experimental_histograms (min_photons=%d, min_tw_len_s=%g)",
                        int(n_ph_cfg),
                        float(tw_len_cfg),
                    )
                except Exception:
                    pass
                time_binned = str(getattr(self, "segmentation", "burst")) == "time-bins"
                if time_binned:
                    s1s2_e, ps, tttr_indices = self.time_binned_histograms(
                        t,
                        channels_1,
                        channels_2,
                        window_length=tw_len_cfg,
                        minimum_number_of_photons=n_ph_cfg,
                        maximum_number_of_photons=self.maximum_number_of_photons,
                    )
                else:
                    s1s2_e, ps, tttr_indices = tttrlib.Pda.compute_experimental_histograms(
                        tttr_data=t,
                        channels_1=channels_1,
                        channels_2=channels_2,
                        maximum_number_of_photons=self.maximum_number_of_photons,
                        minimum_number_of_photons=n_ph_cfg,
                        minimum_time_window_length=tw_len_cfg,
                    )

                # Both paths count rows in the donor detector and columns in the acceptor detector, as the
                # model does: a transposed matrix fits as well, with 1 - E in place of E.
                s1s2_e = np.asarray(s1s2_e)

                # Attach PDA-specific metadata describing the 2D S1S2 grid and
                # the 1D flattening used for fitting. We now use a standard
                # row-major flattening of the full 2D support so that the
                # resulting 1D vector can be treated in the same way as other
                # grid-based datasets (e.g. RICS).
                s1s2_shape = tuple(getattr(s1s2_e, "shape", (0, 0)))
                ny, nx = s1s2_shape if len(s1s2_shape) == 2 else (0, 0)

                # Precompute row/column indices consistent with row-major
                # flattening so PDA-specific code (e.g. photon-number gating)
                # can still access N = row + col for each 1D bin.
                if ny > 0 and nx > 0:
                    rr, cc = np.indices((ny, nx))
                    row_indices = rr.ravel().tolist()
                    col_indices = cc.ravel().tolist()
                else:
                    row_indices, col_indices = [], []

                d = {
                    "maximum_number_of_photons": self.maximum_number_of_photons,
                    "minimum_number_of_photons": n_ph_cfg,
                    "minimum_time_window_length": tw_len_cfg,
                    # How long each observation lasted, which is what a dynamic
                    # model converts an exchange rate into transitions-per-window
                    # with. Exact under fixed-width binning; under a burst search
                    # the durations vary and this is only their lower bound, so
                    # the segmentation is recorded alongside it.
                    "segmentation": "time-bins" if time_binned else "burst",
                    "observation_time": float(tw_len_cfg),
                    "channels": self.channels,
                    "s1s2": s1s2_e,
                    "ps": ps,
                    "row_indices": row_indices,
                    "col_indices": col_indices,
                    # Dimensionality/meta for 2D handling (kept here for PDA-
                    # specific consumers, but GUI should prefer the generic
                    # meta_data['grid'] entry added below).
                    "ndim": 2,
                    "shape": s1s2_shape,
                    # Total number of 1D points in the PDA-specific flattening
                    "size": int(len(row_indices)),
                    "tttr_indices": tttr_indices,
                }

                # Generic grid metadata describing the 2D S1S2 support and the
                # mapping from the 2D grid to the 1D histogram used for fitting.
                # This is consumed by GUI components in a model-agnostic manner
                # and uses a standard NumPy-style row-major order ('C').
                grid_meta = {
                    "ndim": 2,
                    "shape": s1s2_shape,
                    # NumPy-style order string: 'C' -> row-major, 'F' -> column-major
                    "order": "C",
                    # Total number of 1D points in the flattened representation
                    "size": int(np.prod(s1s2_shape)) if len(s1s2_shape) == 2 else 0,
                }

                meta_all = {
                    "grid": grid_meta,
                    "tttr_header_json": tttr_header_json,
                    "tw_configs": getattr(self, "tw_configs", None),
                    "filenames": source_filenames,
                    "reading_routine": self.reading_routine,
                    "micro_time_ranges": self.micro_time_ranges,
                }

                # Use the full S1S2 matrix as data, flattened in row-major
                # order. Elements outside the physically populated triangular
                # support (if any) will naturally carry zero counts.
                y = np.asarray(s1s2_e, dtype=float).ravel(order="C")
                x = np.arange(y.size)

                name = base_name
                if multi:
                    try:
                        tw_ms_val = float(tw_len_cfg) * 1.0e3
                        name = f"{base_name}_TW{tw_ms_val:g}ms"
                    except Exception:
                        name = base_name

                try:
                    logging.info(
                        "PDA TRACE: constructing DataCurve (name=%s, y_len=%d)",
                        name,
                        int(y.size) if hasattr(y, "size") else -1,
                    )
                except Exception:
                    pass
                data = chisurf.core.data.DataCurve(
                    name=name,
                    filename=source_filenames[0]["path"] if source_filenames else str(fn),
                    load_filename_on_init=False,
                    data_reader=self,
                    pda=d,
                    meta_data=meta_all,
                    y=y,
                    x=x,
                    ey=chisurf.core.fluorescence.tcspc.counting_noise(y),
                )
                data_group.append(data)
                logging.debug(
                    {
                        "s1s2_shape": s1s2_e.shape if hasattr(s1s2_e, "shape") else None,
                        "y_len": len(y),
                    }
                )
        else:
            logging.warning("PDA.read: No TTTR data could be constructed from the provided files.")

        try:
            logging.info(
                "PDA TRACE: Pda2cReader.read returning ExperimentDataGroup with %d entry(ies)",
                len(data_group),
            )
        except Exception:
            pass
        data_group.data_reader = self
        return data_group
