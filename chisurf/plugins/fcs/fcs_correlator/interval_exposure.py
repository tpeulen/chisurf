"""Exact lag-bin exposure for disjoint macro-time observation windows.

This is an arithmetic building block, not a correction for the statistical
bias introduced when the same photons are used to select the windows.
"""

from bisect import bisect_left

import numpy as np


def lag_bin_exposure(intervals, lag_edges):
    """Count ordered tick pairs in each lag bin for half-open windows.

    Parameters
    ----------
    intervals : iterable of pairs of int
        Non-overlapping, half-open intervals in the original macro-time ticks.
    lag_edges : iterable of int
        Monotonic bin edges; a pair contributes when ``edge[k] <= t2-t1 < edge[k+1]``.

    Returns
    -------
    numpy.ndarray
        Exact pair-exposure counts as Python integers (object dtype).

    Notes
    -----
    Prefix moments of the signed interval endpoints reduce the work to
    O(number of windows * number of edges * log(number of windows)). Python
    integers avoid catastrophic cancellation and overflow for long streams.
    """
    spans = [(int(a), int(b)) for a, b in intervals]
    edges = [int(x) for x in lag_edges]
    if any(a < 0 or b <= a for a, b in spans):
        raise ValueError("Observation windows must be non-empty and nonnegative")
    spans.sort()
    if any(b > c for (_, b), (c, _) in zip(spans, spans[1:])):
        raise ValueError("Observation windows must not overlap")
    if any(a > b for a, b in zip(edges, edges[1:])):
        raise ValueError("Lag edges must be sorted")
    if not spans:
        return np.zeros(max(0, len(edges) - 1), dtype=object)
    # Translation avoids unnecessary large integer intermediates.
    origin = spans[0][0]
    endpoints = sorted([(a - origin, 1) for a, _ in spans] +
                       [(b - origin, -1) for _, b in spans])
    times = [t for t, _ in endpoints]
    p0, p1, p2 = [0], [0], [0]
    for t, sign in endpoints:
        p0.append(p0[-1] + sign)
        p1.append(p1[-1] + sign * t)
        p2.append(p2[-1] + sign * t * t)

    def cumulative(edge):
        value = 0
        for t, sign in endpoints:
            q = t + edge - 1
            i = bisect_left(times, q)
            value -= sign * ((q * q + q) * p0[i] - (2 * q + 1) * p1[i] + p2[i])
        return value // 2

    cumulative_values = [cumulative(edge) for edge in edges]
    return np.asarray([b - a for a, b in zip(cumulative_values, cumulative_values[1:])], dtype=object)
