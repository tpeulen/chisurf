"""Curve sets: curves that say what they are and which setup channels they were recorded from.

A curve set is a ``.pto`` (profile :data:`PROFILE`) holding

* the detector setup, in the measurement metadata under MMFDB's names: ``_mmfdb_setup``,
  ``_mmfdb_setup_detector_channel`` (one row per detector) and ``_mmfdb_setup_pie_window``;
* the samples, as ``_flr_sample`` rows (flrCIF);
* one curve per object. What it is, is its MMFDB artifact kind (:data:`KINDS`: a TCSPC decay, an
  instrument response, an FCS correlation, ...) and its parameters: ``sample``, ``role``, the
  setup ``channels`` it was recorded from (each ``{detector, routing_channel, polarization}``),
  the PIE ``window``, the axes' units and a free ``description`` of anything else the curve is
  (excitation, temperature, the correlator, ...); for an imported curve also its ``source``.

A detector's ``chs`` alternate parallel and perpendicular (``chs[0::2]`` VV, ``chs[1::2]`` VH),
as :meth:`ChannelDefinition.calculate_g` reads them; a detector with one channel is VM. Every
channel's polarisation follows from it, and a stated one that disagrees is refused. A kind says
how many channels its curves need (:data:`KINDS`), so a decay without its channel cannot be
written.
"""

from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass, field
from typing import Any

import numpy as np

PROFILE = "ChiSurf.CurveSet"
PROFILE_VERSION = 1
ROLES = (
    "sample",
    "donor_only",
    "acceptor_only",
    "reference",
    "irf",
    "background",
    "buffer",
    "calibration",
)
POLARIZATIONS = ("VV", "VH", "VM")
OPERATION = "tcspc_curve_load"


@dataclass(frozen=True)
class Kind:
    label: str
    x_units: str
    y_units: str
    channels: tuple[int, int]  # least, most setup channels a curve of this kind names


#: What a curve can be (``_mmfdb_artifact.artifact_kind`` terms).
KINDS: dict[str, Kind] = {
    "tcspc_decay": Kind("fluorescence decay (TCSPC histogram)", "nanoseconds", "counts", (1, 1)),
    "irf_curve": Kind("instrument response / scatter", "nanoseconds", "counts", (1, 1)),
    "anisotropy_curve": Kind("time-resolved anisotropy", "nanoseconds", "dimensionless", (2, 2)),
    "fcs_correlation": Kind("FCS correlation", "milliseconds", "dimensionless", (1, 2)),
    "background_data": Kind("background", "nanoseconds", "counts", (0, 1)),
    "pda_histogram": Kind("photon distribution histogram", "dimensionless", "counts", (0, 4)),
    "pch_histogram": Kind("photon counting histogram", "dimensionless", "counts", (0, 1)),
    "spectra": Kind("spectrum", "nanometers", "dimensionless", (0, 0)),
    "model_curve": Kind("model", "", "", (0, 4)),
    "residual": Kind("weighted residuals", "", "dimensionless", (0, 4)),
}

__all__ = [
    "Curve",
    "CurveSet",
    "CurveSetError",
    "KINDS",
    "PROFILE",
    "POLARIZATIONS",
    "ROLES",
    "channel_polarization",
    "read_curves_container",
    "validate",
    "write_curves_container",
]


class CurveSetError(ValueError):
    """A curve set that does not say unambiguously what each curve is and where it was recorded."""


@dataclass
class Curve:
    y: np.ndarray
    kind: str
    sample: str
    role: str
    x: np.ndarray | None = None
    dx: float | None = None
    channels: list[dict] = field(default_factory=list)
    window: str = ""
    x_units: str = ""
    y_units: str = ""
    ey: np.ndarray | None = None
    description: dict = field(default_factory=dict)
    source: dict = field(default_factory=dict)

    def axis(self) -> np.ndarray:
        """x, or the bin starts ``k * dx``."""
        if self.x is not None:
            return np.asarray(self.x, dtype=float)
        assert self.dx is not None  # a curve without x states its bin width (validate)
        return np.arange(np.asarray(self.y).size) * float(self.dx)

    @property
    def detector(self) -> str:
        return self.channels[0]["detector"] if self.channels else ""

    @property
    def routing_channel(self) -> int | None:
        return int(self.channels[0]["routing_channel"]) if self.channels else None

    @property
    def polarization(self) -> str:
        return self.channels[0].get("polarization", "") if self.channels else ""

    @property
    def key(self) -> tuple:
        return (
            self.kind,
            self.sample,
            self.role,
            tuple((c["detector"], int(c["routing_channel"])) for c in self.channels),
        )


@dataclass
class CurveSet:
    setup_name: str
    setup: dict
    samples: dict[str, str]
    curves: list[Curve]

    def find(self, **match) -> list[Curve]:
        """The curves whose fields equal every ``match`` item."""
        return [c for c in self.curves if all(getattr(c, k) == v for k, v in match.items())]


def channel_polarization(setup: dict, detector: str, channel: int) -> str:
    """VV / VH / VM of *channel* of *detector* in *setup* (the position in ``chs``)."""
    det = (setup.get("detectors") or {}).get(detector)
    if det is None:
        raise CurveSetError(
            f"detector {detector!r} is not in the setup "
            f"(it has {', '.join(setup.get('detectors') or {}) or 'none'})"
        )
    chs = [int(c) for c in det.get("chs") or det.get("channels") or []]
    if int(channel) not in chs:
        raise CurveSetError(f"channel {channel} is not a channel of detector {detector!r} {chs}")
    if len(chs) == 1:
        return "VM"
    return "VV" if chs.index(int(channel)) % 2 == 0 else "VH"


def validate(cs: CurveSet) -> None:
    """Refuse a set whose curves are incomplete or contradict its setup; fill derived
    polarisations and default units. Raises :class:`CurveSetError` naming every problem."""
    problems: list[str] = []
    seen: dict = {}
    windows = set(cs.setup.get("windows") or {})
    for i, c in enumerate(cs.curves):
        where = ", ".join(
            f"{ch.get('detector', '?')} ch{ch.get('routing_channel', '?')}" for ch in c.channels
        )
        label = f"curve {i + 1} ({c.kind} {c.sample or '?'} {c.role or '?'}{' ' + where if where else ''})"
        kind = KINDS.get(c.kind)
        if kind is None:
            problems.append(f"{label}: kind {c.kind!r} is not one of {', '.join(KINDS)}")
        else:
            least, most = kind.channels
            if not least <= len(c.channels) <= most:
                need = f"{least}" if least == most else f"{least} to {most}"
                problems.append(
                    f"{label}: a {kind.label} names {need} setup channel(s), not {len(c.channels)}"
                )
            c.x_units = c.x_units or kind.x_units
            c.y_units = c.y_units or kind.y_units
        if c.sample not in cs.samples:
            problems.append(f"{label}: sample {c.sample!r} is not one of the set's samples")
        if c.role not in ROLES:
            problems.append(f"{label}: role {c.role!r} is not one of {', '.join(ROLES)}")
        for ch in c.channels:
            try:
                implied = channel_polarization(
                    cs.setup, ch.get("detector", ""), ch.get("routing_channel", -1)
                )
            except (CurveSetError, TypeError, ValueError) as e:
                problems.append(f"{label}: {e}")
                continue
            if ch.get("polarization") and ch["polarization"] != implied:
                problems.append(
                    f"{label}: stated {ch['polarization']}, but the channel's position in "
                    f"the detector makes it {implied}"
                )
            ch["polarization"] = implied
            ch["routing_channel"] = int(ch["routing_channel"])
        if (
            c.kind == "anisotropy_curve"
            and len(c.channels) == 2
            and sorted(ch.get("polarization", "") for ch in c.channels) != ["VH", "VV"]
        ):
            problems.append(f"{label}: an anisotropy names a VV and a VH channel")
        if c.window and c.window not in windows:
            problems.append(f"{label}: window {c.window!r} is not a window of the setup")
        y = np.asarray(c.y, dtype=float)
        if y.ndim != 1 or y.size == 0 or not np.all(np.isfinite(y)):
            problems.append(f"{label}: y must be a non-empty, finite curve")
        if c.y_units == "counts" and np.any(y < 0):
            problems.append(f"{label}: counts cannot be negative")
        if c.x is None and not (c.dx is not None and np.isfinite(c.dx) and c.dx > 0):
            problems.append(f"{label}: give x or a positive bin width dx")
        if c.x is not None and np.asarray(c.x).shape != y.shape:
            problems.append(f"{label}: x and y differ in length")
        if c.key in seen:
            problems.append(
                f"{label}: same kind, sample, role and channels as curve {seen[c.key] + 1}"
            )
        seen.setdefault(c.key, i)
    if not cs.curves:
        problems.append("the set has no curves")
    if problems:
        raise CurveSetError("; ".join(problems))


def _setup_metadata(name: str, setup: dict) -> dict:
    reading = setup.get("tttr_reading") or {}
    head = {"setup_id": name, "name": name}
    for key in ("micro_time_resolution", "macro_time_resolution", "micro_time_binning"):
        if reading.get(key):
            head[key] = reading[key]
    channels = [
        {
            "id": i + 1,
            "setup_id": name,
            "name": det_name,
            "channels": json.dumps([int(c) for c in det.get("chs") or det.get("channels") or []]),
            "micro_time_ranges": json.dumps(det.get("micro_time_ranges") or []),
            "g_factor": det.get("g_factor", 1.0),
            "l1": det.get("l1", 0.0),
            "l2": det.get("l2", 0.0),
            **(
                {"g_factor_channels": json.dumps(det["g_factor_channels"])}
                if det.get("g_factor_channels")
                else {}
            ),
        }
        for i, (det_name, det) in enumerate((setup.get("detectors") or {}).items())
    ]
    meta: dict[str, Any] = {"mmfdb_setup": head}
    if channels:
        meta["mmfdb_setup_detector_channel"] = channels
    windows = [
        {"id": i + 1, "setup_id": name, "name": w, "start": rng[0], "end": rng[1]}
        for i, (w, rng) in enumerate((setup.get("windows") or {}).items())
    ]
    if windows:
        meta["mmfdb_setup_pie_window"] = windows
    return meta


def _setup_from_metadata(meta: dict) -> tuple[str, dict]:
    head = (meta.get("mmfdb_setup") or [{}])[0]
    reading = {
        k: float(head[k]) for k in ("micro_time_resolution", "macro_time_resolution") if head.get(k)
    }
    if head.get("micro_time_binning"):
        reading["micro_time_binning"] = int(float(head["micro_time_binning"]))
    detectors = {
        row["name"]: {
            "chs": json.loads(row.get("channels") or "[]"),
            "micro_time_ranges": json.loads(row.get("micro_time_ranges") or "[]"),
            "g_factor": float(row.get("g_factor") or 1.0),
            "l1": float(row.get("l1") or 0.0),
            "l2": float(row.get("l2") or 0.0),
            **(
                {"g_factor_channels": json.loads(row["g_factor_channels"])}
                if row.get("g_factor_channels")
                else {}
            ),
        }
        for row in meta.get("mmfdb_setup_detector_channel") or []
    }
    windows = {
        row["name"]: [float(row["start"]), float(row["end"])]
        for row in meta.get("mmfdb_setup_pie_window") or []
    }
    setup = {"detectors": detectors, "windows": windows}
    if reading:
        setup["tttr_reading"] = reading
    return head.get("name", ""), setup


def _curve_name(i: int, c: Curve) -> str:
    where = " ".join(f"{ch['detector']} ch{ch['routing_channel']}" for ch in c.channels)
    return f"{i + 1:03d} {c.kind} {c.sample} {c.role}{' ' + where if where else ''}"


def write_curves_container(
    path: str | pathlib.Path, cs: CurveSet, *, title: str = ""
) -> pathlib.Path:
    """Validate *cs* and write it to a new ``.pto`` at *path* (an existing file is refused)."""
    from chisurf.plugins.core.formats.pto import Measurement

    validate(cs)
    path = pathlib.Path(path)
    if path.exists():
        raise FileExistsError(f"{path} exists; a curve set is written once")
    meta = _setup_metadata(cs.setup_name, cs.setup)
    meta["flr_sample"] = [
        {"id": sid, "sample_description": text or sid} for sid, text in cs.samples.items()
    ]
    m = Measurement.create_empty(path, title=title or path.stem)
    try:
        m.set_profile(PROFILE, PROFILE_VERSION)
        m.put_metadata(meta)
        for i, c in enumerate(cs.curves):
            m.put_curve(
                _curve_name(i, c),
                c.axis(),
                np.asarray(c.y, dtype=float),
                ey=None if c.ey is None else np.asarray(c.ey, dtype=float),
                artifact_kind=c.kind,
                operation_type=OPERATION,
                x_units=c.x_units,
                y_units=c.y_units,
                parameters={
                    "sample": c.sample,
                    "role": c.role,
                    "channels": [dict(ch) for ch in c.channels],
                    "window": c.window,
                    "dx": c.dx,
                    "description": dict(c.description),
                    "source": dict(c.source),
                },
            )
        m.commit()
    finally:
        m.close()
    return path


def read_curves_container(path: str | pathlib.Path) -> CurveSet:
    """Read and validate the curve set at *path*."""
    from chisurf.plugins.core.formats.pto import Measurement

    with Measurement.open(path) as m:
        meta = m.metadata_categories()
        name, setup = _setup_from_metadata(meta)
        samples = {
            row["id"]: row.get("sample_description", "") for row in meta.get("flr_sample") or []
        }
        curves = []
        for obj in m.artifacts(operation_type=OPERATION):
            p = m.provenance(obj.uid)["settings"]
            if obj.kind not in KINDS or "channels" not in p:
                continue
            data = m.get_curve(obj.uid)
            dx = p.get("dx")
            curves.append(
                Curve(
                    y=np.asarray(data["y"], dtype=float),
                    kind=obj.kind,
                    sample=p["sample"],
                    role=p["role"],
                    x=None if dx else np.asarray(data["x"], dtype=float),
                    dx=dx,
                    channels=[dict(ch) for ch in p["channels"]],
                    window=p.get("window", ""),
                    x_units=data.get("x_units", ""),
                    y_units=data.get("y_units", ""),
                    ey=np.asarray(data["ey"], dtype=float) if "ey" in data else None,
                    description=dict(p.get("description") or {}),
                    source=dict(p.get("source") or {}),
                )
            )
    cs = CurveSet(setup_name=name, setup=setup, samples=samples, curves=curves)
    validate(cs)
    return cs
