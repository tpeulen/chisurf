"""What is written down about a burst search, and the settings read back from it.

A run is recorded in the measurement's container, in the ``Info`` file of a legacy folder and in
the MMFDB database. Each record holds *every* setting of the search that ran, with the defaults
written out: a default is a property of the program, not of the run, and a later version may have
another one (the search itself changed from the count-rate filter to the sliding window).

A record that does not name its search predates this. It is read with the defaults of the program
that wrote it (:data:`LEGACY_PHOTON_FILTER`) and the log says so.
"""

from __future__ import annotations

import json
from typing import Any

from chisurf import logging
from chisurf.core.fluorescence.burst import tttrlib_search

from .models import (
    AnalysisSettings,
    BurstFilterMode,
    PhotonFilterSettings,
    TttrlibSearchSettings,
)
from .serialization import settings_from_dict, to_jsonable

#: The photon-filter defaults of the program that did not record its search. Written out rather
#: than taken from the present defaults, which may change again.
LEGACY_PHOTON_FILTER: dict[str, Any] = {
    "used_filter": BurstFilterMode.COUNT_RATE.value,
    "max_gap": 4,
    "delta_macro_time_filter": {
        "dT_min": 1e-4,
        "dT_max": 0.15,
        "dT_min_active": True,
        "dT_max_active": True,
    },
}


def search_that_runs(photon_filter: PhotonFilterSettings) -> BurstFilterMode:
    """The search *photon_filter* leads to with the installed tttrlib.

    A tttrlib without a burst-search registry cannot run a registered search; the built-in one
    (:attr:`BurstFilterMode.BURST`) takes its place.
    """
    used = BurstFilterMode(photon_filter.used_filter)
    if used == BurstFilterMode.TTTRLIB and not tttrlib_search.is_available():
        return BurstFilterMode.BURST
    return used


def search_name(photon_filter: PhotonFilterSettings) -> str:
    """The search as ``--search`` names it: a tttrlib algorithm, or ChiSurf's own mode."""
    used = search_that_runs(photon_filter)
    if used == BurstFilterMode.TTTRLIB:
        return photon_filter.tttrlib_search.algorithm
    return used.value


def select_search(photon_filter: PhotonFilterSettings, name: str) -> None:
    """Make *name* the search of *photon_filter*, with its default parameters.

    A search tttrlib registers comes first; ``kalman`` and ``bocpd`` are also modes of ChiSurf's
    own. Nothing happens when *name* is the search already.

    Raises
    ------
    ValueError
        If there is no search of that name; the message lists the known ones.
    """
    if name == search_name(photon_filter):
        return
    registered = tttrlib_search.algorithms()
    own = [mode.value for mode in BurstFilterMode if mode != BurstFilterMode.TTTRLIB]
    if name in registered:
        photon_filter.used_filter = BurstFilterMode.TTTRLIB
        photon_filter.tttrlib_search = TttrlibSearchSettings(algorithm=name)
    elif name in own:
        photon_filter.used_filter = BurstFilterMode(name)
    else:
        known = ", ".join(dict.fromkeys([*registered, *own]))
        raise ValueError(f"Unknown search {name!r}. Known: {known}.")


def recorded_settings(settings: AnalysisSettings) -> dict[str, Any]:
    """*settings* as a JSON-safe record of the run: complete, the search's defaults written out."""
    record = to_jsonable(settings)
    photon = record["photon_filter"]
    photon["used_filter"] = search_that_runs(settings.photon_filter).value
    if photon["used_filter"] == BurstFilterMode.TTTRLIB.value:
        search = photon["tttrlib_search"]
        try:
            defaults = tttrlib_search.defaults(search["algorithm"])
        except ValueError:  # not registered: the search itself says so
            defaults = {}
        search["parameters"] = {**defaults, **(search["parameters"] or {})}
    # The same values whether the record is kept as a dictionary or as text.
    return json.loads(json.dumps(record, default=str))


def settings_from_record(record: dict[str, Any], source: str = "") -> AnalysisSettings:
    """The settings a run was made with, from its *record*.

    Parameters
    ----------
    record : dict
        What :func:`recorded_settings` returned, or an older, incomplete record.
    source : str
        Where the record comes from, for the log.
    """
    record = json.loads(json.dumps(record or {}, default=str))
    photon = record.setdefault("photon_filter", {})
    where = f" of {source}" if source else ""
    if not photon.get("used_filter"):
        logging.warning(
            f"The record{where} does not name its burst search: it was written before the search "
            "was recorded. It is read as the count-rate search with the settings of that time."
        )
        photon.pop("used_filter", None)
        gap = {**LEGACY_PHOTON_FILTER["delta_macro_time_filter"]}
        gap.update(photon.get("delta_macro_time_filter") or {})
        record["photon_filter"] = {
            **LEGACY_PHOTON_FILTER,
            **photon,
            "delta_macro_time_filter": gap,
        }
        return settings_from_dict(record)
    if photon["used_filter"] == BurstFilterMode.TTTRLIB.value:
        search = photon.get("tttrlib_search") or {}
        algorithm = str(search.get("algorithm") or "")
        given = search.get("parameters") or {}
        try:
            missing = sorted(set(tttrlib_search.defaults(algorithm)) - set(given))
        except ValueError:
            missing = []
        if missing:
            logging.warning(
                f"The record{where} does not give {', '.join(missing)} of the search "
                f"{algorithm}; the defaults of the installed tttrlib are used."
            )
    return settings_from_dict(record)
