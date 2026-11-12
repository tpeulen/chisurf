"""Decay sets: TCSPC decays that state the setup, detector and channel they were measured on.

A decay set is a ``.pto`` (profile :data:`PROFILE`) holding

* the detector setup, in the measurement metadata under MMFDB's names: ``_mmfdb_setup``,
  ``_mmfdb_setup_detector_channel`` (one row per detector) and ``_mmfdb_setup_pie_window``;
* the samples, as ``_flr_sample`` rows (flrCIF);
* one curve per decay (``tcspc_decay``; ``irf_curve`` for an instrument response), whose
  parameters name its ``sample``, ``role``, ``detector``, ``routing_channel``, ``polarization``,
  ``window``, ``dt_ns`` and, for an imported decay, its ``source``.

A detector's ``chs`` alternate parallel and perpendicular (``chs[0::2]`` VV, ``chs[1::2]`` VH),
as :meth:`ChannelDefinition.calculate_g` reads them; a detector with one channel is VM. The
polarisation of every decay follows from its channel, and a stated one that disagrees is refused.
"""

from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass, field
from typing import Any

import numpy as np

PROFILE = "ChiSurf.DecaySet"
PROFILE_VERSION = 1
ROLES = ("sample", "donor_only", "acceptor_only", "reference", "irf", "background")
POLARIZATIONS = ("VV", "VH", "VM")
OPERATION = "tcspc_curve_load"

__all__ = [
    "Decay", "DecaySet", "DecaySetError", "PROFILE", "POLARIZATIONS", "ROLES",
    "channel_polarization", "read_decay_set", "validate", "write_decay_set",
]


class DecaySetError(ValueError):
    """A decay set that does not say unambiguously where each decay was measured."""


@dataclass
class Decay:
    counts: np.ndarray
    dt_ns: float
    sample: str
    role: str
    detector: str
    routing_channel: int
    polarization: str = ""
    window: str = ""
    source: dict = field(default_factory=dict)

    @property
    def key(self) -> tuple:
        return self.sample, self.role, self.detector, self.routing_channel


@dataclass
class DecaySet:
    setup_name: str
    setup: dict
    samples: dict[str, str]
    decays: list[Decay]

    def find(self, **match) -> list[Decay]:
        """The decays whose fields equal every ``match`` item."""
        return [d for d in self.decays if all(getattr(d, k) == v for k, v in match.items())]


def channel_polarization(setup: dict, detector: str, channel: int) -> str:
    """VV / VH / VM of *channel* of *detector* in *setup* (the position in ``chs``)."""
    det = (setup.get("detectors") or {}).get(detector)
    if det is None:
        raise DecaySetError(f"detector {detector!r} is not in the setup "
                            f"(it has {', '.join(setup.get('detectors') or {}) or 'none'})")
    chs = [int(c) for c in det.get("chs") or det.get("channels") or []]
    if int(channel) not in chs:
        raise DecaySetError(f"channel {channel} is not a channel of detector {detector!r} {chs}")
    if len(chs) == 1:
        return "VM"
    return "VV" if chs.index(int(channel)) % 2 == 0 else "VH"


def validate(ds: DecaySet) -> None:
    """Refuse a set whose mapping is incomplete or contradicts its setup; fill derived
    polarisations. Raises :class:`DecaySetError` naming every problem."""
    problems, seen = [], {}
    windows = set((ds.setup.get("windows") or {}))
    for i, d in enumerate(ds.decays):
        label = f"decay {i + 1} ({d.sample or '?'} {d.role or '?'} {d.detector or '?'} ch{d.routing_channel})"
        if d.sample not in ds.samples:
            problems.append(f"{label}: sample {d.sample!r} is not one of the set's samples")
        if d.role not in ROLES:
            problems.append(f"{label}: role {d.role!r} is not one of {', '.join(ROLES)}")
        try:
            implied = channel_polarization(ds.setup, d.detector, d.routing_channel)
        except DecaySetError as e:
            problems.append(f"{label}: {e}")
        else:
            if d.polarization and d.polarization != implied:
                problems.append(f"{label}: stated {d.polarization}, but the channel's position in "
                                f"the detector makes it {implied}")
            d.polarization = implied
        if d.window and d.window not in windows:
            problems.append(f"{label}: window {d.window!r} is not a window of the setup")
        if not (np.isfinite(d.dt_ns) and d.dt_ns > 0):
            problems.append(f"{label}: bin width must be positive")
        c = np.asarray(d.counts, dtype=float)
        if c.ndim != 1 or c.size == 0 or not np.all(np.isfinite(c)) or np.any(c < 0):
            problems.append(f"{label}: counts must be a non-empty, finite, non-negative histogram")
        if d.key in seen:
            problems.append(f"{label}: same sample, role, detector and channel as decay {seen[d.key] + 1}")
        seen.setdefault(d.key, i)
    if not ds.decays:
        problems.append("the set has no decays")
    if problems:
        raise DecaySetError("; ".join(problems))


def _setup_metadata(name: str, setup: dict) -> dict:
    reading = setup.get("tttr_reading") or {}
    head = {"setup_id": name, "name": name}
    for key in ("micro_time_resolution", "macro_time_resolution", "micro_time_binning"):
        if reading.get(key):
            head[key] = reading[key]
    channels = [
        {"id": i + 1, "setup_id": name, "name": det_name,
         "channels": json.dumps([int(c) for c in det.get("chs") or det.get("channels") or []]),
         "micro_time_ranges": json.dumps(det.get("micro_time_ranges") or []),
         "g_factor": det.get("g_factor", 1.0), "l1": det.get("l1", 0.0), "l2": det.get("l2", 0.0),
         **({"g_factor_channels": json.dumps(det["g_factor_channels"])} if det.get("g_factor_channels") else {})}
        for i, (det_name, det) in enumerate((setup.get("detectors") or {}).items())
    ]
    meta: dict[str, Any] = {"mmfdb_setup": head, "mmfdb_setup_detector_channel": channels}
    windows = [{"id": i + 1, "setup_id": name, "name": w, "start": rng[0], "end": rng[1]}
               for i, (w, rng) in enumerate((setup.get("windows") or {}).items())]
    if windows:
        meta["mmfdb_setup_pie_window"] = windows
    return meta


def _setup_from_metadata(meta: dict) -> tuple[str, dict]:
    head = (meta.get("mmfdb_setup") or [{}])[0]
    reading = {k: float(head[k]) for k in ("micro_time_resolution", "macro_time_resolution") if head.get(k)}
    if head.get("micro_time_binning"):
        reading["micro_time_binning"] = int(float(head["micro_time_binning"]))
    detectors = {
        row["name"]: {"chs": json.loads(row.get("channels") or "[]"),
                      "micro_time_ranges": json.loads(row.get("micro_time_ranges") or "[]"),
                      "g_factor": float(row.get("g_factor") or 1.0),
                      "l1": float(row.get("l1") or 0.0), "l2": float(row.get("l2") or 0.0),
                      **({"g_factor_channels": json.loads(row["g_factor_channels"])}
                         if row.get("g_factor_channels") else {})}
        for row in meta.get("mmfdb_setup_detector_channel") or []
    }
    windows = {row["name"]: [float(row["start"]), float(row["end"])]
               for row in meta.get("mmfdb_setup_pie_window") or []}
    setup = {"detectors": detectors, "windows": windows}
    if reading:
        setup["tttr_reading"] = reading
    return head.get("name", ""), setup


def _curve_name(d: Decay) -> str:
    return f"{d.sample} {d.role} {d.detector} ch{d.routing_channel}"


def write_decay_set(path: str | pathlib.Path, ds: DecaySet, *, title: str = "") -> pathlib.Path:
    """Validate *ds* and write it to a new ``.pto`` at *path* (an existing file is refused)."""
    from chisurf.core.fio.pto import Measurement

    validate(ds)
    path = pathlib.Path(path)
    if path.exists():
        raise FileExistsError(f"{path} exists; a decay set is written once")
    meta = _setup_metadata(ds.setup_name, ds.setup)
    meta["flr_sample"] = [{"id": sid, "sample_description": text or sid}
                          for sid, text in ds.samples.items()]
    m = Measurement.create_empty(path, title=title or path.stem)
    try:
        m.set_profile(PROFILE, PROFILE_VERSION)
        m.put_metadata(meta)
        for d in ds.decays:
            counts = np.asarray(d.counts, dtype=float)
            m.put_curve(
                _curve_name(d), np.arange(counts.size) * float(d.dt_ns), counts,
                artifact_kind="irf_curve" if d.role == "irf" else "tcspc_decay",
                operation_type=OPERATION, x_units="nanoseconds", y_units="counts",
                parameters={"sample": d.sample, "role": d.role, "detector": d.detector,
                            "routing_channel": int(d.routing_channel),
                            "polarization": d.polarization, "window": d.window,
                            "dt_ns": float(d.dt_ns), "source": dict(d.source)},
            )
        m.commit()
    finally:
        m.close()
    return path


def read_decay_set(path: str | pathlib.Path) -> DecaySet:
    """Read and validate the decay set at *path*."""
    from chisurf.core.fio.pto import Measurement

    with Measurement.open(path) as m:
        meta = m.metadata_categories()
        name, setup = _setup_from_metadata(meta)
        samples = {row["id"]: row.get("sample_description", "") for row in meta.get("flr_sample") or []}
        decays = []
        for obj in m.artifacts(operation_type=OPERATION):
            p = m.provenance(obj.uid)["settings"]
            if obj.kind not in ("tcspc_decay", "irf_curve") or "routing_channel" not in p:
                continue
            curve = m.get_curve(obj.uid)
            decays.append(Decay(
                counts=np.asarray(curve["y"], dtype=float), dt_ns=float(p["dt_ns"]),
                sample=p["sample"], role=p["role"], detector=p["detector"],
                routing_channel=int(p["routing_channel"]), polarization=p.get("polarization", ""),
                window=p.get("window", ""), source=dict(p.get("source") or {}),
            ))
    ds = DecaySet(setup_name=name, setup=setup, samples=samples, decays=decays)
    validate(ds)
    return ds
