"""Read-only, zero-copy views of a photon stream's columns.

``tttr.macro_times`` (and ``micro_times``, ``routing_channels``, ``event_types``) hands out a
fresh copy of the whole column on every call -- 90 ms and 96 MB for the macro times of a
12 M-photon measurement, and the burst pipeline asked for them a dozen times per search. The
photons are a columnar table (``tttr.data()``) whose numeric columns are views into the C++
buffer; :func:`photon_column` returns those views, read-only, so a caller cannot change the
photons other holders of the shared handle see.

The view is the getter's values only when the stream stores what the getter returns: macro times
held delta-compressed, or shifted by a display offset (``macro_time_offset``), are not in the
column, and then the getter's copy is returned. Callers that write into the array must copy it.

A view holds its stream alive. It sees the stream's buffer, so it is for a stream nobody resizes
or rewrites meanwhile: the shared handles of :func:`chisurf.plugins.core.formats.staging.open_tttr` are
read-only by contract, and the analyses using this read the photons, they do not edit them.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

#: getter attribute -> data-store column
COLUMNS = {
    "macro_times": "macro_time",
    "micro_times": "micro_time",
    "routing_channels": "routing_channel",
    "event_types": "event_type",
}

#: tttrlib's other spellings, which photon-like stand-ins carry too
_ALIASES = {"routing_channels": ("routing_channel",), "event_types": ("event_type",)}


class _Holder:
    """An array interface that keeps the objects owning the buffer alive (the view's base)."""

    def __init__(self, array: np.ndarray, owners: tuple) -> None:
        self.__array_interface__ = array.__array_interface__
        self._keep = (array, owners)


def _macro_column_is_plain(tttr: Any) -> bool:
    """The stored macro times are what ``get_macro_times`` returns (no compression, no offset)."""
    try:
        if int(getattr(tttr, "macro_time_offset", 0) or 0) != 0:
            return False
        compressed = getattr(tttr, "is_macro_time_compression_enabled", None)
        return not (callable(compressed) and compressed())
    except Exception:  # noqa: BLE001 - unknown: the getter's copy is always right
        return False


def photon_column(tttr: Any, name: str) -> np.ndarray:
    """The photon column *name* of *tttr* (``"macro_times"``, ``"micro_times"``,
    ``"routing_channels"``, ``"event_types"``) as a read-only array, without a copy when the
    stream allows it (see the module docstring), else the getter's array.

    Parameters
    ----------
    tttr : tttrlib.TTTR or object
        A photon stream; anything else with the attribute *name* gets ``np.asarray`` of it.
    name : str
        The getter's name.

    Returns
    -------
    numpy.ndarray
        Same values and dtype as ``np.asarray(getattr(tttr, name))``.
    """
    column = COLUMNS.get(name)
    if column is None:
        raise ValueError(f"unknown photon column {name!r}; one of {sorted(COLUMNS)}")
    data = getattr(tttr, "data", None)
    if callable(data) and (name != "macro_times" or _macro_column_is_plain(tttr)):
        try:
            store = data()
            col = store[column]
            view = col.numpy()
        except Exception:  # noqa: BLE001 - an old tttrlib without columns: the getter
            view = None
        if view is not None and len(view) == len(tttr):
            # The array's base holds the stream: the buffer is the TTTR's, and not every tttrlib
            # build ties a column view's lifetime to it (one freed the photons under the view).
            view = np.asarray(_Holder(view, (tttr, store, col)))
            view.flags.writeable = False
            return view
    for attribute in (name, *_ALIASES.get(name, ())):
        if hasattr(tttr, attribute):
            return np.asarray(getattr(tttr, attribute))
    raise AttributeError(f"{type(tttr).__name__} has no {name}")


#: What tttrlib writes into ``event_types`` for a marker (a photon is 0).
MARKER = 1

#: tttrlib's number of the ``.sm`` format, which knows no markers.
_SM_CONTAINER = 7

#: The log names wrong event types of a ``.sm`` stream once: the mask is asked for many times.
_warned_of_sm_types = False


def photon_mask(tttr: Any) -> np.ndarray:
    """Which events of *tttr* are photons: all but the markers of a scanner.

    A scan's line and frame markers are events with a routing channel of their own numbering (1, 2,
    4), which detectors use as well. Selecting detector 1 then gives its photons and every line
    start: a peak in the first channel of a decay, a period of one line in a correlation. An image
    needs the markers; whatever counts, bins or correlates photons does not.

    A ``.sm`` file has no event types. tttrlib up to 0.26.2 read arbitrary values in their place,
    which stay in a ``.pto`` converted with it. So for a stream that comes from ``.sm`` every event
    is a photon, and the log says so once. For the same reason the column is used only while it holds
    nothing but photons and markers.
    """
    global _warned_of_sm_types
    try:
        kinds = photon_column(tttr, "event_types")
    except AttributeError:
        kinds = np.empty(0, dtype=np.int8)
    header = getattr(tttr, "header", None)
    if getattr(header, "tttr_container_type", None) == _SM_CONTAINER and kinds.any():
        if not _warned_of_sm_types:
            _warned_of_sm_types = True
            logger.warning(
                "A photon stream from an .sm file holds markers, which the format does not have: "
                "all its events are taken as photons. Convert the .sm file again."
            )
        return np.ones(kinds.size, dtype=bool)
    if kinds.size == 0:
        return np.ones(photon_column(tttr, "micro_times").size, dtype=bool)
    if kinds.max() != MARKER or kinds.min() < 0:
        return np.ones(kinds.size, dtype=bool)
    return kinds != MARKER


def photons_only(tttr: Any) -> Any:
    """*tttr* without its markers (:func:`photon_mask`); the same object when it has none.

    Photon indices (a burst table) count the events of the whole stream: apply them before.
    """
    mask = photon_mask(tttr)
    return tttr if mask.all() else tttr[np.flatnonzero(mask)]
