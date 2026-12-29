from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PortSpec:
    """Specification of a node port used for layout and logic."""

    name: str
    is_output: bool
    # Optional type information and constraints. ``port_type`` is a short
    # abbreviation such as "sF"/"sI"/"vF"/"vI" (scalar/vector int/float).
    # ``fixed`` marks the port as fixed (non-variable), and ``min_value`` /
    # ``max_value`` allow bounded ranges for numeric ports. All fields are
    # optional so existing graphs that only specify names continue to work.
    #
    # Empty means **untyped**: the port draws no type label and matches only
    # another untyped one.
    port_type: str = ""
    fixed: bool = False
    min_value: float | None = None
    max_value: float | None = None
