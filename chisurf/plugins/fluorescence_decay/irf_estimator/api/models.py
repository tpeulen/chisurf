from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class IRFEstimationSettings:
    """Settings for IRF estimation."""

    max_lifetimes: int = 3
    rl_iterations: int = 500
    regularization: int = 3
    manual_background: float = 0.0
    use_range_selection: bool = False
    range_bounds: list[float] = field(default_factory=lambda: [0.0, 100.0])


@dataclass
class IRFEstimationResult:
    """Result of an IRF estimation run.

    ``lifetime_ns`` is the decay's lifetime or, with several, their mean weighted by
    ``fractions`` (the amplitudes at the pulse, summing to one). ``model`` is the IRF convolved
    with the decay plus the background, in counts; ``None`` where no data were used.
    ``pulses_ns`` are the times of all pulses in the channels used, from the first channel of the
    data; with more than one, the estimate describes the highest.
    """

    irf: list[float]
    params: dict[str, Any]
    time_axis: list[float]
    dt: float
    lifetime_ns: float
    decay_rate_ns: float
    amplitude: float
    offset: float
    lifetimes_ns: list[float] = field(default_factory=list)
    fractions: list[float] = field(default_factory=list)
    model: list[float | None] = field(default_factory=list)
    chi2r: float = float("nan")
    pulses_ns: list[float] = field(default_factory=list)


@dataclass
class DecayData:
    """Decay data loaded from a file or dataset."""

    time_axis: list[float]
    intensity: list[float]
    intensity_original: list[float]
    dt: float
    source: str = ""
    filename: str | None = None


def dataclass_to_dict(value: Any) -> Any:
    """Convert a dataclass (or a list/dict holding them) to JSON-safe values."""
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if hasattr(value, "__dataclass_fields__"):
        return asdict(value)
    if isinstance(value, list):
        return [dataclass_to_dict(item) for item in value]
    if isinstance(value, dict):
        return {str(key): dataclass_to_dict(val) for key, val in value.items()}
    return value
