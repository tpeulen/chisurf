"""Qt-free helpers for merging / averaging FCS correlation curves.

These primitives back both the shared ``WizardFcsMerger`` widget and the
FCS-Merger plugin (its core / backend RPC). A "correlation" is a plain dict with
keys ``x`` (lag times), ``y`` (G), ``duration`` (s), ``count_rate`` (kHz),
optional ``ey`` and per-channel ``channel_a`` / ``channel_b`` count dicts.
"""

from __future__ import annotations

import logging
import pathlib
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


def compute_average_correlations(correlations: list[dict]) -> dict:
    """Average a list of correlation dicts into a single curve, every curve counting the same.

    The acquisition time is summed, and the count rate is weighted by duration.
    The uncertainty ``ey`` is the standard error of the mean, from the sample
    standard deviation (n - 1) of the curves; one curve keeps its own.
    ``repeats`` are the averaged curves themselves, one row each: neighbouring lags vary
    together, which only they tell (:mod:`chisurf.core.fitting.repeats`).
    Points without a positive lag (the zero-lag bin of a correlator) are left out.
    """
    taus: list[np.ndarray] = []
    cors: list[np.ndarray] = []
    acquisition_time = 0.0
    weighted_count_rate_sum = 0.0
    n_curves = len(correlations)

    for correlation in correlations:
        tau = np.array(correlation["x"], dtype=float)
        cor = np.array(correlation["y"], dtype=float)
        duration = float(correlation["duration"])
        acquisition_time += duration
        # a curve of filtered species carries no photon counts
        counts = sum(
            float((correlation.get(name) or {}).get("counts", 0.0))
            for name in ("channel_a", "channel_b")
        )
        cr = (counts / 2.0) / duration / 1000.0 if duration > 0 else 0.0
        weighted_count_rate_sum += duration * cr
        taus.append(tau)
        cors.append(cor)

    ys = np.array(cors)
    avg_count_rate = weighted_count_rate_sum / acquisition_time if acquisition_time > 0 else 0.0

    if n_curves == 1:  # no scatter between curves: the errors it came with
        ey = np.asarray(correlations[0].get("ey", np.zeros_like(ys[0])), dtype=float)
    else:
        ey = np.std(ys, axis=0, ddof=1) / np.sqrt(n_curves)

    x = np.array(taus).mean(axis=0)
    lag = x > 0.0
    return {
        "x": x[lag],
        "y": ys.mean(axis=0)[lag],
        "ey": ey[lag],
        "repeats": ys[:, lag],
        "duration": acquisition_time,
        "count_rate": avg_count_rate,
    }


def _correlation_from_cor_array(arr: np.ndarray) -> dict[str, Any]:
    """Build a correlation dict from a loaded ``.cor`` array (PAM/ChiSurf format)."""
    if arr.ndim == 1 and arr.size >= 2:
        arr = arr.reshape(-1, arr.size)
    x = arr[:, 0]
    y = arr[:, 1]
    duration = float(arr[0, 2]) if arr.shape[1] > 2 and arr.shape[0] >= 1 else 0.0
    count_rate = float(arr[1, 2]) if arr.shape[1] > 2 and arr.shape[0] >= 2 else 0.0
    ey = arr[:, 3] if arr.shape[1] > 3 else np.zeros_like(x)
    # ``count_rate`` is the mean *per-channel* rate in kHz (Kristine convention),
    # while ``compute_average_correlations`` re-derives it as
    # ``(counts_a + counts_b) / 2 / duration / 1000`` — so a channel holds
    # ``count_rate * 1e3 * duration`` counts. Anything else loses a factor 2000.
    half_counts = count_rate * 1e3 * duration
    return {
        "x": x.tolist(),
        "y": y.tolist(),
        "ey": ey.tolist(),
        "duration": duration,
        "count_rate": count_rate,
        "channel_a": {"channels": [], "microtime_range": None, "counts": half_counts},
        "channel_b": {"channels": [], "microtime_range": None, "counts": half_counts},
    }


def parse_correlation_folder(folder: pathlib.Path) -> list[dict[str, Any]]:
    """Load all ``.cor`` (and legacy ``.json.gz``) correlation chunks in a folder."""
    return [curve for curve, _path in parse_correlation_folder_with_paths(folder)]


def parse_correlation_folder_with_paths(
    folder: pathlib.Path,
) -> list[tuple[dict[str, Any], pathlib.Path]]:
    """``(correlation, path)`` of every readable ``.json.gz`` then ``.cor`` chunk in a folder."""
    folder = pathlib.Path(folder)
    out: list[tuple[dict[str, Any], pathlib.Path]] = []
    if not folder.is_dir():
        return out

    for file in sorted(folder.glob("*.json.gz")):
        try:
            import json

            from chisurf.plugins.core.formats.zipped import open_maybe_zipped

            with open_maybe_zipped(file) as fp:
                out.append((json.load(fp), file))
        except Exception:
            logger.warning("not read as a correlation: %s", file, exc_info=True)

    for file in sorted(folder.glob("*.cor")):
        try:
            # tabs or spaces: both kinds of .cor file are written
            out.append((_correlation_from_cor_array(np.loadtxt(str(file))), file))
        except Exception:
            logger.warning("not read as a correlation: %s", file, exc_info=True)
    return out


def save_mean_correlation(
    correlation: dict, filename: pathlib.Path, provenance: dict | None = None
) -> pathlib.Path:
    """Write a merged correlation to a ChiSurf ``.cor`` file (Kristine format) and its settings file beside it.

    *provenance* is the record of how the correlation was computed (:mod:`.provenance`); it is written as
    ``<name>.cor.json`` with the output's checksum added. Without one the settings file still exists and says so
    (``"source": "unknown"``): a ``.cor`` never leaves without the file that tells whether it can be reproduced.
    Returns the settings file's path.

    The uncertainty column is written only when the merge produced one at all
    (a single curve has no spread). Where it did, points whose standard error
    came out as an exact zero — the repeats agreed, which at long lags is
    common — are completed from the noise model, because a reader inverts this
    column into a fit weight and a zero there becomes an infinite weight.

    The averaged curves go into the settings file (``repeats``); a fit takes its error bars from them.
    """
    import chisurf.core.fluorescence.fcs as _fcs

    filename = pathlib.Path(filename)
    try:
        filename.parent.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    x = np.asarray(correlation["x"], dtype=float)
    y = np.asarray(correlation["y"], dtype=float)
    ey = np.asarray(correlation.get("ey", np.zeros_like(x)), dtype=float)
    suren_column = np.zeros_like(x)
    if suren_column.size > 0:
        suren_column[0] = correlation["duration"]
    if suren_column.size > 1:
        suren_column[1] = correlation["count_rate"]
    if np.any(ey > 0):
        ey = _fcs.complete_noise(
            x,
            y,
            ey,
            float(correlation["duration"]),
            float(correlation["count_rate"]),
        )
        c = np.vstack([x, y, suren_column, ey])
    else:
        c = np.vstack([x, y, suren_column])
    np.savetxt(str(filename), c.T, delimiter="\t", fmt="%.5g")
    from .provenance import new_record, write_settings

    record = (
        provenance
        if provenance is not None
        else new_record(
            "unknown", note="Written without the settings that computed it: not reproducible."
        )
    )
    repeats = np.asarray(correlation.get("repeats", ()), dtype=float)
    if repeats.ndim == 2 and len(repeats) > 1:
        record = {**record, "repeats": [[float(f"{v:.6g}") for v in row] for row in repeats]}
    return write_settings(filename, record)


def merge_folder(folder: pathlib.Path, output: pathlib.Path | None = None) -> dict[str, Any]:
    """Parse, average and (optionally) save the correlations in ``folder``.

    Returns the merged correlation as a transport-friendly dict.
    """
    loaded = parse_correlation_folder_with_paths(folder)
    correlations = [curve for curve, _path in loaded]
    if not correlations:
        raise ValueError(f"No readable .cor or .json.gz correlation in {folder}")
    merged = compute_average_correlations(correlations)
    if output is not None:
        from .provenance import file_entry, new_record

        record = new_record(
            "correlations",
            inputs=[file_entry(path) for _curve, path in loaded],
            merge={"used": [True] * len(loaded)},
        )
        save_mean_correlation(merged, output, record)
    return {
        "x": np.asarray(merged["x"], dtype=float).tolist(),
        "y": np.asarray(merged["y"], dtype=float).tolist(),
        "ey": np.asarray(merged["ey"], dtype=float).tolist(),
        "duration": float(merged["duration"]),
        "count_rate": float(merged["count_rate"]),
        "n_curves": len(correlations),
    }
