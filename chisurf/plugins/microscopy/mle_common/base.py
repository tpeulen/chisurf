"""Shared Qt-free view-model plumbing for the MLE imaging tools.

Both MLE view-models proxy their AutoForm scalar fields onto a settings
dataclass with an identical descriptor factory, carry an identical
observer/notify hook and take over one detector of the shared setup. Those pieces live here so each view-model only declares
its own fields and logic.
"""

from __future__ import annotations

import logging
import typing

logger = logging.getLogger(__name__)


def scalar(name: str, cast: typing.Callable, doc: str) -> property:
    """Build a property proxying ``self.settings.<name>`` with a cast.

    Used in a view-model class body: ``tau = scalar("tau", float, "…")``.
    """

    def getter(self):
        return cast(getattr(self.settings, name))

    def setter(self, value):
        setattr(self.settings, name, cast(value))

    getter.__doc__ = doc
    return property(getter, setter)


class MleObserverMixin:
    """Observer hook shared by the MLE view-models.

    The view-model's ``__init__`` must create ``self._observers = []`` (kept in
    the subclass so the rest of its state initialises alongside it).
    """

    _observers: list

    def add_observer(self, cb: typing.Callable[[str], None]) -> None:
        """Register *cb*, called with an event name on every change."""
        self._observers.append(cb)

    def notify(self, event: str = "changed") -> None:
        """Notify observers that state changed."""
        for cb in list(self._observers):
            try:
                cb(event)
            except Exception:
                logger.debug("MLE view-model observer failed", exc_info=True)


class SetupDetectorMixin:
    """One detector of the shared setup: its channels, fit window, corrections and IRF.

    A setup names a detector per colour. A lifetime fit takes the photons of one of them; those
    of all together would give a mixture of the dyes. The first detector is used until another
    is selected.

    The setup and the IRF step give micro-time ranges in the channels of the file, the fit
    window counts binned channels. The range taken over is therefore kept and converted again
    when the binning changes, unless the user has typed another window since.

    A subclass provides ``_use_detector(setup)``, ``_use_calibration(values)`` and the
    property ``_fit_window``.
    """

    #: Name of the detector whose photons are fitted ("" = no setup taken over).
    detector: str = ""
    _setup_payload: typing.Mapping | None = None
    _calibration: typing.Mapping | None = None
    #: Fit window taken over, in the channels of the file.
    _file_window: tuple[int, int] | None = None
    _fit_window: typing.Any
    settings: typing.Any
    if typing.TYPE_CHECKING:

        def notify(self, event: str = "changed") -> None: ...
        def _use_detector(self, setup) -> None: ...
        def _use_calibration(self, values: typing.Mapping) -> None: ...

    def detector_names(self) -> list[str]:
        """The detectors of the setup that have a channel."""
        detectors = (self._setup_payload or {}).get("detectors") or {}
        return [
            str(name)
            for name, values in detectors.items()
            if isinstance(values, typing.Mapping)
            and (values.get("chs") or values.get("ch_p") or values.get("ch_s"))
        ]

    @property
    def one_detector(self) -> bool:
        """Whether the setup leaves nothing to select."""
        return len(self.detector_names()) < 2

    def select_detector(self, name: str) -> None:
        """Fit the photons of the detector *name* of the setup."""
        self.detector = str(name)
        self._adopt_detector()
        self._adopt_calibration()
        self.notify("setup")

    def apply_setup_settings(self, payload: dict) -> None:
        """Take over the shared detector setup: one detector's channels, window, corrections."""
        if not payload:
            return
        self._setup_payload = payload
        names = self.detector_names()
        if self.detector not in names:
            self.detector = names[0] if names else ""
        self._adopt_detector()
        self.notify("setup")

    def apply_calibration(self, calibration: dict) -> None:
        """Take over the IRF, background and window that the IRF step has for the detector."""
        if not calibration:
            return
        self._calibration = calibration
        self._adopt_calibration()
        self.notify("setup")

    def _adopt_detector(self) -> None:
        from chisurf.core.fluorescence.mle import parse_detector_setup

        payload = self._setup_payload or {}
        detectors = payload.get("detectors") or {}
        one = {k: v for k, v in detectors.items() if str(k) == self.detector}
        setup = parse_detector_setup({**payload, "detectors": one})
        if setup.micro_range is not None:
            self._set_file_window(*setup.micro_range)
        self._use_detector(setup)

    def _adopt_calibration(self) -> None:
        entries = self._calibration or {}
        if self.detector in entries:
            values = entries[self.detector]
        else:  # no setup, or one with other names
            values = next(
                (v for v in entries.values() if isinstance(v, typing.Mapping) and v.get("irf")),
                None,
            )
        if not isinstance(values, typing.Mapping) or not values.get("irf"):
            return
        start, stop = int(values.get("conv_start") or 0), int(values.get("conv_stop") or 0)
        if stop > start:
            self._set_file_window(start, stop)
        self._use_calibration(values)

    def _binned(self, window: tuple[int, int]) -> tuple[int, int]:
        """*window* (channels of the file) in binned channels; every channel of it is kept."""
        binning = max(1, int(self.settings.micro_time_binning))
        return window[0] // binning, -(-window[1] // binning)

    def _set_file_window(self, start: int, stop: int) -> None:
        self._file_window = (int(start), int(stop))
        self._fit_window = self._binned(self._file_window)

    @property
    def micro_time_binning(self) -> int:
        """Micro-time channels of the file added up into one channel of the fit."""
        return int(self.settings.micro_time_binning)

    @micro_time_binning.setter
    def micro_time_binning(self, value) -> None:
        window = self._file_window
        taken_over = window is not None and tuple(self._fit_window) == self._binned(window)
        self.settings.micro_time_binning = int(value)
        if window is not None and taken_over:
            self._fit_window = self._binned(window)


def check_fit_window(start: int, stop: int, binning: int, n_channels: int) -> None:
    """Refuse a fit window that lies outside the *n_channels* micro-time channels of a file."""
    n_binned = int(n_channels) // max(1, int(binning))
    if not 0 <= start < min(stop, n_binned):
        raise ValueError(
            f"The fit window {start} to {stop} is outside the micro-time axis: "
            f"{n_channels} channels in bins of {binning} are {n_binned} channels."
        )
