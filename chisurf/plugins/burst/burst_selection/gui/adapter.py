"""The burst table as the window shows it."""

from __future__ import annotations

import numpy as np

from chisurf.core.datastore import (
    column_names,
    numeric_column,
    row_count,
    store_from_arrays,
    take_where,
)

from ..api.features import _find_detector_series, proximity_ratio

UI_COLUMNS = [
    "File Idx",
    "First Photon",
    "Last Photon",
    "Duration (ms)",
    "Mean Macro Time (ms)",
    "Number of Photons",
    "Count Rate (KHz)",
    # The acceptor (FRET) and donor photons; a table naming its detectors otherwise fills
    # them by role (make_ui_dataframe).
    "Number of Photons (R|G)",
    "Number of Photons (G|G)",
]

PROXIMITY_RATIO_COLUMN = "Proximity Ratio"


def _numeric_series(frame, column: str):
    """Return ``column`` as floats when present, else ``None``."""
    if column not in column_names(frame):
        return None
    return numeric_column(frame, column)


def _ratio_series(numerator, denominator):
    """Return ``numerator / denominator``, ``NaN`` where the denominator is
    not positive — a burst with no signal has no ratio, and 0/0 must not
    become 0.
    """
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.divide(
            numerator,
            denominator,
            out=np.full(len(numerator), np.nan, dtype=float),
            where=denominator > 0,
        )
    return out


def proximity_ratio_from_frame(frame):
    """Compute or return the proximity ratio when source columns exist."""
    return proximity_ratio(frame)


def make_ui_dataframe(df):
    """Create the limited table the GUI shows."""
    rows = burst_rows_for_display(df)
    n = row_count(rows)
    present = column_names(rows)
    columns = {
        name: (numeric_column(rows, name) if name in present else np.zeros(n))
        for name in UI_COLUMNS
    }
    if "Number of Photons (R|G)" not in present:
        red_series = _find_detector_series(rows, "acceptor")
        if red_series is not None:
            columns["Number of Photons (R|G)"] = red_series
    if "Number of Photons (G|G)" not in present:
        green_series = _find_detector_series(rows, "donor")
        if green_series is not None:
            columns["Number of Photons (G|G)"] = green_series

    for name in present:
        if name not in columns:
            values = np.asarray(rows[name])
            numbers = numeric_column(rows, name)
            # File names stay text: as numbers every burst's file read NaN, and the histogram
            # of the visible window could not tell the files apart.
            text = values.dtype.kind in "OSU" and not np.isfinite(numbers).any()
            columns[name] = values if text else numbers

    pr = proximity_ratio_from_frame(rows)
    if pr is not None:
        columns[PROXIMITY_RATIO_COLUMN] = np.round(pr, 6)
    else:
        columns[PROXIMITY_RATIO_COLUMN] = np.full(n, np.nan, dtype=float)

    return store_from_arrays(columns)


def burst_rows_for_display(df):
    """Return burst rows for GUI display, excluding Margarita zero separators.

    The ChiSurf/Margarita ``.bur`` format writes interleaved all-zero rows for
    compatibility. Those rows must remain in files, but they should not appear
    in tables, histograms, or GMM inputs.
    """
    # Converted at the entry: the branches below reach for `take_where`, and the
    # store-only helpers refuse a frame. Callers still hand this one either.
    from chisurf.plugins.core.formats.fluorescence.burst_container import as_table

    df = as_table(df)
    names = column_names(df)
    if row_count(df) == 0:
        return df
    if "Number of Photons" in names:
        photons = np.nan_to_num(numeric_column(df, "Number of Photons"))
        return take_where(df, photons > 0)
    red = _find_detector_series(df, "acceptor")
    green = _find_detector_series(df, "donor")
    if red is not None and green is not None:
        return take_where(df, (np.nan_to_num(red) + np.nan_to_num(green)) > 0)
    # No photon-count column: a row is a separator when every numeric column of
    # it is zero.
    numeric = [np.nan_to_num(numeric_column(df, n)) for n in names]
    numeric = [v for v in numeric if np.isfinite(v).any()]
    if not numeric:
        return df
    return take_where(df, ~np.all(np.vstack(numeric) == 0, axis=0))
