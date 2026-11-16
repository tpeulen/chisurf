"""Burst-wise PDA of a container run, end to end: selection, windows, state fits, session.

One function, :func:`run_pda`, that the PDA step of both pipelines, ``csc burst-pda fit`` and
``csc alex-suite pda`` call. The bursts inside the stoichiometry window -- further restricted to
the ones the Burst cleanup step kept, when the run stores a cleanup -- are cut into windows of
exactly ``T``; the green and red photons of the donor-excitation gate are counted in each; 1, 2,
3 ... Gaussian distance states are fitted with the accurate-FRET corrections and the background
rates the run stores; the data and every fit go into a ChiSurf session (``*_pda.cs.pto``) that
the GUI reopens.

The building blocks are :mod:`chisurf.core.experiments.pda2c.burstwise`.
"""

from __future__ import annotations

import dataclasses
import pathlib
from collections.abc import Mapping, Sequence

import numpy as np

__all__ = ["PdaRun", "proximity_histogram", "run_pda", "session_path"]


@dataclasses.dataclass
class PdaRun:
    """What :func:`run_pda` produced."""

    data: object
    fits: list
    summaries: list[dict]
    selection: dict
    session: str
    corrections: dict
    background_khz: dict

    def payload(self) -> dict:
        """JSON-ready report."""
        return {
            "selection": self.selection,
            "fits": self.summaries,
            "session": self.session,
            "corrections": self.corrections,
            "background_khz": self.background_khz,
        }


def session_path(container: pathlib.Path) -> pathlib.Path:
    """``<stem>_pda.cs.pto`` beside the container (``_alex`` dropped: ``x_alex.pto`` -> ``x_pda``)."""
    stem = container.stem
    if stem.endswith("_alex"):
        stem = stem[: -len("_alex")]
    return container.with_name(f"{stem}_pda.cs.pto")


def run_pda(
    run: str,
    setup: Mapping | None = None,
    *,
    s_range: Sequence[float] = (0.3, 0.75),
    window_ms: float = 1.0,
    min_photons: int = 10,
    max_photons: int = 120,
    states: Sequence[int] = (1, 2, 3),
    r0: float | None = None,
    use_cleanup: bool = True,
    session: str | pathlib.Path | None = None,
    fold_alternation: bool = True,
) -> PdaRun:
    """Fit PDA to the selected (and cleaned) burst population of a container *run*.

    Parameters
    ----------
    run : str
        A container run (``m.pto/<run>``) with a stored accurate-FRET calibration.
    setup : mapping, optional
        Detector setup with ``G|G`` and ``R|G``; default: the one the container stores.
    s_range : sequence of float
        Stoichiometry window (accurate S when stored).
    window_ms : float
        Observation time ``T`` of the PDA windows.
    min_photons, max_photons : int
        Window photon-number range.
    states : sequence of int
        Numbers of Gaussian distance states to fit.
    r0 : float, optional
        Förster radius (Å); default: the stored calibration's.
    use_cleanup : bool
        Restrict the selection to the bursts the stored cleanup (``<run>/cleanup``) kept.
    session : path, optional
        Session to write (default :func:`session_path`).
    fold_alternation : bool
        µs-ALEX: cut the windows on the folded clock (default; no effect on PIE data), so every
        window of real length ``T`` holds the same donor-excitation time.

    Raises
    ------
    ValueError
        No container run, no detectors, no stored calibration or no Förster radius.
    """
    from chisurf.core.experiments.pda2c import burstwise as bw
    from chisurf.core.fluorescence import detector_names as names
    from chisurf.core.fluorescence.burst.cleanup import read_cleanup_mask
    from chisurf.core.project.session import capture_session
    from chisurf.core.project.storage import save_file
    from chisurf.plugins.core.formats.address import split_address
    from chisurf.plugins.core.formats.fluorescence.run_background import read_run_background

    container, member = split_address(str(run))
    if container is None or not member:
        raise ValueError("RUN must be a container run, e.g. m.pto/<run>")
    if setup is None:
        from chisurf.plugins.burst.alex_suite.gui.alternation_model import container_setup

        setup = container_setup(container)
    detectors = (setup or {}).get("detectors") or {}
    if names.DONOR not in detectors or names.ACCEPTOR not in detectors:
        raise ValueError("no G|G / R|G detectors: pass the detector setup (the container stores none)")
    calibration = bw.accurate_calibration(str(run))
    missing = [k for k in ("alpha", "beta", "gamma", "delta") if k not in calibration]
    if missing:
        raise ValueError(
            f"the run stores no accurate-FRET calibration ({', '.join(missing)}): run Accurate FRET first"
        )
    forster_radius = r0 if r0 else (calibration.get("r0") or _calibrated_forster_radius(container))
    if not forster_radius:
        raise ValueError("no Förster radius stored with the calibration: give R0")
    stored = read_run_background(container, member.split("/")[0])
    background = {name: float(entry["rate_khz"]) for name, entry in stored.items()}

    mask, mask_name = None, ""
    if use_cleanup:
        mask = read_cleanup_mask(str(run))
        if mask is not None:
            mask_name = "Burst cleanup (Tukey upper fences, SVA)"
    data = bw.pda_curve(
        str(run),
        green=bw.Stream.from_detector(detectors[names.DONOR]),
        red=bw.Stream.from_detector(detectors[names.ACCEPTOR]),
        window_length=float(window_ms) * 1e-3,
        min_photons=int(min_photons),
        max_photons=int(max_photons),
        s_range=(float(s_range[0]), float(s_range[1])),
        mask=mask,
        mask_name=mask_name,
        fold_alternation=bool(fold_alternation),
    )
    fits, summaries = [], []
    for n in states:
        result = bw.fit_states(
            data,
            n_states=int(n),
            corrections=calibration,
            forster_radius=float(forster_radius),
            background_green_khz=background.get(names.DONOR, 0.0),
            background_red_khz=background.get(names.ACCEPTOR, 0.0),
        )
        fits.append(result.fit)
        summaries.append(result.summary())
    target = pathlib.Path(session) if session else session_path(container)
    save_file(capture_session([data], fits), target)
    selection = dict(data.meta_data["burst_selection"])
    selection["cleanup"] = mask_name or "none"
    selection["background"] = "stored rates" if background else "none stored: fitted without background"
    corrections = {k: float(calibration[k]) for k in ("alpha", "beta", "gamma", "delta")}
    corrections["r0"] = float(forster_radius)
    return PdaRun(data, fits, summaries, selection, str(target), corrections, background)


def _calibrated_forster_radius(container) -> float | None:
    """The Förster radius the newest accurate-FRET calibration of *container* was made with (its
    settings record it even when the calibration table carries no ``r0`` column)."""
    from chisurf.plugins.core.formats.pto import Measurement

    with Measurement.open(container, writable=False) as m:
        for artifact in reversed(m.artifacts()):
            record = m.provenance(artifact.uid)
            if record.get("name") in ("accurate fret", "accurate fret calibration"):
                value = (record.get("settings") or {}).get("forster_radius")
                if value:
                    return float(value)
    return None


def proximity_histogram(s1s2: np.ndarray, bins: int = 41, n_min: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Proximity-ratio histogram ``Pr = R / (G + R)`` of an S1S2 matrix (rows green, columns red).

    Returns
    -------
    tuple of ndarray
        Bin centres and the summed counts.
    """
    m = np.asarray(s1s2, dtype=float)
    g, r = np.indices(m.shape)
    total = g + r
    keep = (total > 0) & (total >= n_min)
    pr = np.where(keep, r / np.maximum(total, 1), 0.0)
    counts, edges = np.histogram(pr[keep], bins=bins, range=(0.0, 1.0), weights=m[keep])
    return 0.5 * (edges[:-1] + edges[1:]), counts
