"""Curves of other software (no setup metadata) made into curve sets.

A *layout* cuts a file into slices (one curve each); the user says what each slice is (a curve
kind), its sample and role and the setup channels it was recorded from; the result is a
:class:`~chisurf.plugins.core.formats.curve_set.CurveSet`. A mapping is proposed only from what
a file states (a ChiSurf VV/VH footer, a Paris/Margarita ``info.txt`` setup), never from its name.
"""

from __future__ import annotations

import hashlib
import pathlib
import re
from dataclasses import dataclass, field

import numpy as np

from chisurf.core.fluorescence import detector_names as dn
from chisurf.plugins.core.formats import curve_set as cs_mod
from chisurf.plugins.core.formats.curve_set import Curve, CurveSet, CurveSetError

LAYOUTS: dict[str, str] = {
    "columns": "Numeric columns. A strictly increasing first column is the x axis (a linear one "
    "also gives the bin width); every other column is one curve.",
    "halves": "One column holding two curves, the first half then the second (VV then VH, as "
    "Paris/Margarita write them).",
    "chisurf_vv_vh": "A ChiSurf VV/VH file: its footer names the channels.",
}

__all__ = [
    "LAYOUTS",
    "Slice",
    "cut",
    "import_curves",
    "is_paris_info",
    "read_paris_info",
    "sniff_layout",
]


@dataclass
class Slice:
    file: str
    index: int
    label: str
    counts: np.ndarray
    layout: str
    sha256: str
    dt_ns: float | None = None
    polarization: str = ""
    x: np.ndarray | None = None
    meta: dict = field(default_factory=dict)


def _sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _footer(path: pathlib.Path) -> dict:
    from chisurf.plugins.core.formats.vv_vh import _parse_footer_metadata

    text = path.read_text(encoding="utf-8", errors="replace")
    return _parse_footer_metadata(
        "\n".join(ln for ln in text.splitlines() if ln.lstrip().startswith("#"))
    )


def sniff_layout(path: str | pathlib.Path) -> str:
    """``chisurf_vv_vh`` when the footer names polarisation channels, else ``columns``.
    (``halves`` cannot be told from a single column of counts; the user chooses it.)"""
    meta = _footer(pathlib.Path(path))
    return "chisurf_vv_vh" if {"channels", "VV", "VH"} & set(meta) else "columns"


def _table(path: pathlib.Path) -> np.ndarray:
    from chisurf.plugins.core.formats.ascii import Csv

    csv = Csv(filename=str(path), use_header=True)
    data = np.atleast_2d(np.asarray(csv.data, dtype=float))
    if data.size == 0:
        raise ValueError(f"{path.name}: no numeric table")
    return data  # columns x rows


def _time_axis(col: np.ndarray) -> float | None:
    d = np.diff(col)
    if col.size > 2 and d[0] > 0 and np.allclose(d, d[0], rtol=1e-6, atol=0):
        return float(d[0])
    return None


def cut(path: str | pathlib.Path, layout: str = "") -> list[Slice]:
    """The curves of *path* under *layout* (``sniff_layout`` when empty)."""
    path = pathlib.Path(path)
    layout = layout or sniff_layout(path)
    if layout not in LAYOUTS:
        raise ValueError(f"unknown layout {layout!r}; one of {', '.join(LAYOUTS)}")
    sha = _sha256(path)
    make = lambda i, label, counts, **kw: Slice(
        str(path), i, label, np.asarray(counts, float), layout, sha, **kw
    )  # noqa: E731
    if layout == "chisurf_vv_vh":
        from chisurf.plugins.core.formats.vv_vh import read_vv_vh

        channels, meta = read_vv_vh(path, split=True, return_metadata=True)
        dt = (
            float(meta["dt"])
            if isinstance(meta.get("dt"), (int, float)) and meta["dt"] > 0
            else None
        )
        return [
            make(
                i,
                name,
                counts,
                dt_ns=dt,
                polarization=name if name in cs_mod.POLARIZATIONS else "",
                meta=meta,
            )
            for i, (name, counts) in enumerate(channels.items())
        ]
    data = _table(path)
    if layout == "halves":
        if data.shape[0] != 1 or data.shape[1] % 2:
            raise ValueError(
                f"{path.name}: 'halves' needs one column with an even number of rows "
                f"(found {data.shape[0]} columns, {data.shape[1]} rows)"
            )
        n = data.shape[1] // 2
        return [
            make(0, "first half", data[0, :n], polarization="VV"),
            make(1, "second half", data[0, n:], polarization="VH"),
        ]
    x = (
        data[0]
        if data.shape[0] > 1 and data.shape[1] > 2 and np.all(np.diff(data[0]) > 0)
        else None
    )
    if x is None:
        return [make(i, f"column {i + 1}", c) for i, c in enumerate(data)]
    dt = _time_axis(x)
    return [
        make(i, f"column {i + 2}", c, dt_ns=dt, x=None if dt else x) for i, c in enumerate(data[1:])
    ]


def is_paris_info(path: str | pathlib.Path) -> bool:
    """Whether *path* is a Paris/Margarita info file (its first 64 KiB name detector channels)."""
    try:
        head = pathlib.Path(path).read_bytes()[:65536].decode("latin-1")
    except OSError:
        return False
    return "\toutput setup\t" in head and " ch#.[" in head


def read_paris_info(path: str | pathlib.Path) -> tuple[str, dict]:
    """A ChiSurf detector setup from a Paris/Margarita ``info.txt``.

    ``green ch#.[0]``/``[1]`` are the parallel / perpendicular routing channels of the green
    detector (``G|G``), ``red ch#`` those of red under green excitation (``R|G``), ``yellow ch#``
    those of red under red excitation (``R|R``); ``Japan. corr. factors`` are l1, l2; the
    ``G-factor`` of the green and red fit blocks are the detectors' g; ``TAC cal.`` the bin width
    in ns, ``Laser repetition time`` the period in ns.
    """
    path = pathlib.Path(path)
    items: dict[str, str] = {}
    block = ""
    blocks: dict[str, dict[str, str]] = {}
    for line in path.read_text(encoding="latin-1").splitlines():
        parts = [p.strip() for p in line.split("\t") if p.strip()]
        if len(parts) < 2:
            continue
        key, value = parts[-2].rstrip(":"), parts[-1]
        if parts[0] == ":":
            block = value.split()[0].lower()  # "Green fit parameters" -> green
            continue
        items.setdefault(key, value)
        if block:
            blocks.setdefault(block, {}).setdefault(key, value)

    def channels(colour):
        found = [
            (int(m.group(1)), int(float(v)))
            for k, v in items.items()
            if (m := re.fullmatch(rf"{colour} ch#\.\[(\d+)\]", k))
        ]
        return [c for _i, c in sorted(found)]

    def number(text, default):
        try:
            return float(text)
        except (TypeError, ValueError):
            return default

    l1 = number(items.get("Japan. corr. factors.[0]"), 0.0)
    l2 = number(items.get("Japan. corr. factors.[1]"), 0.0)
    g_channels = [int(number(items.get(f"G-factor channels.[{i}]"), 0)) for i in (0, 1)]
    detectors = {}
    for colour, name, g_block in (
        ("green", dn.DONOR, "green"),
        ("red", dn.ACCEPTOR, "red"),
        ("yellow", dn.ACCEPTOR_DIRECT, "red"),
    ):
        chs = channels(colour)
        if chs:
            detectors[name] = {
                "chs": chs,
                "micro_time_ranges": [],
                "g_factor": number(blocks.get(g_block, {}).get("G-factor"), 1.0),
                "l1": l1,
                "l2": l2,
            }
            if any(g_channels):
                detectors[name]["g_factor_channels"] = g_channels
    if not detectors:
        raise ValueError(f"{path.name}: no 'green/red/yellow ch#' entries; not a Paris info file")
    reading = {
        "micro_time_resolution": number(items.get("TAC cal."), 0.0),
        "macro_time_resolution": number(items.get("Macro Time cal."), 0.0),
        "micro_time_binning": 1,
    }
    return path.stem, {"detectors": detectors, "windows": {}, "tttr_reading": reading}


def _channels(m: dict) -> list[dict]:
    if m.get("channels"):
        return [dict(c) for c in m["channels"]]
    if m.get("detector") not in (None, "") and m.get("routing_channel") not in (None, ""):
        return [{"detector": str(m["detector"]), "routing_channel": int(m["routing_channel"])}]
    return []


def import_curves(
    slices: list[Slice],
    mapping: list[dict | None],
    setup_name: str,
    setup: dict,
    samples: dict[str, str],
    dx: float | None = None,
) -> CurveSet:
    """A curve set of *slices*; ``mapping[i]`` says what slice ``i`` is -- ``kind`` (default
    ``tcspc_decay``), ``sample``, ``role``, its setup ``channels`` (or one ``detector`` +
    ``routing_channel``), optional ``window`` and ``description`` -- or is ``None`` to leave it out.

    The bin width is the file's when it states one, else *dx*; a file and *dx* that disagree are
    refused, as is a slice whose stated polarisation contradicts its channel.
    """
    if len(mapping) != len(slices):
        raise CurveSetError(f"{len(slices)} slices, {len(mapping)} mapping rows")
    curves, problems = [], []
    for s, m in zip(slices, mapping):
        if m is None:
            continue
        name = f"{pathlib.Path(s.file).name} {s.label}"
        missing = [k for k in ("sample", "role") if not m.get(k)]
        if missing:
            problems.append(f"{name}: no {', '.join(missing)}")
            continue
        step = s.dt_ns or dx
        if s.dt_ns and dx and not np.isclose(s.dt_ns, dx, rtol=1e-6):
            problems.append(f"{name}: the file's bin width {s.dt_ns:g} is not {dx:g}")
            continue
        if s.x is not None:
            step = None
        elif not step:
            problems.append(f"{name}: no bin width (the file states none; give one)")
            continue
        channels = _channels(m)
        if s.polarization and len(channels) == 1:
            channels[0]["polarization"] = s.polarization
        curves.append(
            Curve(
                s.counts,
                str(m.get("kind") or "tcspc_decay"),
                str(m["sample"]),
                str(m["role"]),
                x=s.x,
                dx=float(step) if step else None,
                channels=channels,
                window=str(m.get("window") or ""),
                description=dict(m.get("description") or {}),
                source={
                    "file": pathlib.Path(s.file).name,
                    "sha256": s.sha256,
                    "layout": s.layout,
                    "slice": s.index,
                },
            )
        )
    if problems:
        raise CurveSetError("; ".join(problems))
    out = CurveSet(setup_name, setup, dict(samples), curves)
    cs_mod.validate(out)
    return out
