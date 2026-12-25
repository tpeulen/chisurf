"""Motorised and guided alignment of a confocal instrument (count rate, FCS counts per molecule).

scan: objectives, backlash-aware line scans, axis groups, the automatic procedure.
guided: the foolproof guided procedure (operator protocol, live meter for manual knobs, pass / fail with diagnosis).
"""

from . import guided, scan  # noqa: F401
