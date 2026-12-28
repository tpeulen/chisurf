"""The one pre-flight every PIE analysis runs before it uses micro-time windows.

Burst selection, the burst analyses that read prompt/delayed streams and any other consumer of
a setup's windows call :func:`windows_preflight` on the measurement they are about to analyse.
It runs the shared detection and check (:func:`~.measure.check_setup`) on the micro time only
(the windows are micro-time ranges; a raw µs-ALEX file is the Alternation step's business, and in
the container it writes the micro time is the phase of the lasers) and turns
the verdict into one line for the analysis's warnings -- the same words everywhere. A donor-only
measurement gives a short note, never a warning: one pulse cannot say where the windows belong.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from tttrlib import (
    as_micro_time_windows,
    micro_time_windows_setup,
    setup_definition,
    setup_detectors,
    setup_micro_time_resolution,
)

from chisurf.core.fluorescence.detector_names import role

from .alternation_fold import alternation_period_of
from .measure import (
    check_setup,
    detect_folded_windows,
    detect_windows,
    histograms_from_tttr,
)
from .result import WindowCheck

__all__ = ["WindowsPreflightMixin", "apply_check", "windows_message", "windows_preflight"]

from .setup import GATE_CODES as _GATE_CODES  # noqa: E402 - one definition

#: Findings that may concern gates as much as windows.
_EITHER_CODES = {"resolution_mismatch", "single_pulse", "unclear"}
#: Photons the pre-flight reads: the shape of the decays, not the whole file.
PREFLIGHT_PHOTONS = 1_000_000


def windows_preflight(
    tttr: Any,
    windows: Mapping | None = None,
    *,
    detectors: Mapping | None = None,
    setup: Mapping | None = None,
) -> WindowCheck | None:
    """Check windows and gates against the micro time of *tttr*; ``None`` when there is nothing to
    check (no windows and no micro time).

    Parameters
    ----------
    tttr : tttrlib.TTTR or path
        The measurement about to be analysed.
    windows : mapping, optional
        The windows record (``tttrlib.micro_time_windows``: ``windows``, ``gates`` and the
        ``micro_time_resolution_ps`` they are in). Bare ``{name: [start, stop]}`` windows are
        refused: without their channel width a binning cannot be told from a wrong window. The
        record's gates replace the detectors' gates.
    detectors : mapping, optional
        ``{name: {"chs": [...]}}`` -- names the histograms the gates are checked against.
    setup : mapping, optional
        A whole setup (it carries its own windows, gates and channel width); *windows* and
        *detectors*, when given, replace its parts.
    """
    s = setup_definition(setup) if setup else {}
    if detectors is not None:
        s["detectors"] = dict(detectors)
    if windows is not None:
        s = micro_time_windows_setup(as_micro_time_windows(windows), s)
    try:
        from .measure import _load  # noqa: PLC0415 - a path is read once for both steps

        tttr = _load(tttr)
        if alternation_period_of(tttr):
            return _check_folded(tttr, s)
        det = detect_windows(tttr, setup=s, kind="pie", max_photons=PREFLIGHT_PHOTONS)
    except Exception:  # noqa: BLE001 - a stream that cannot be histogrammed: nothing to say
        return None
    if det.n_channels <= 8 and not s.get("windows"):
        return None
    hists, _, _ = histograms_from_tttr(
        tttr, setup_detectors(s) or None, max_photons=PREFLIGHT_PHOTONS
    )
    return check_setup(s, detection=det, histograms=hists)


def _check_folded(tttr: Any, setup: Mapping) -> WindowCheck:
    """The check of an ALEX-converted measurement: its windows are phases of the laser alternation,
    in macro-time ticks, and hold a laser's plateau instead of a pulse."""
    detectors = setup_detectors(setup) or None
    det = detect_folded_windows(tttr, detectors, max_photons=PREFLIGHT_PHOTONS)
    hists, _, _ = histograms_from_tttr(tttr, detectors, max_photons=PREFLIGHT_PHOTONS)
    check = check_setup(
        setup,
        detection=det,
        histograms=hists,
        windows_resolution_s=setup_micro_time_resolution(setup) or det.resolution_s,
    )
    for name, ranges in check.proposal_gates.items():
        if det.windows and ranges != check.gates.get(name):
            # a gate opened to the whole period would mix both lasers: the laser of its detector
            window = "delayed" if role(name) == "acceptor_direct" else "prompt"
            check.proposal_gates[name] = [list(det.windows[window])]
    return check


def windows_message(check: WindowCheck | None) -> str | None:
    """One line for an analysis's warnings, or ``None`` when the windows hold the pulses."""
    if check is None:
        return None
    raw = next((" " + i.message for i in check.issues if i.code == "resolution_unknown"), "")
    line = _windows_line(check)
    return line + raw if line else None


def _windows_line(check: WindowCheck) -> str | None:
    """The verdict without the note on windows of unknown channel width."""
    det = check.detection
    codes = {i.code for i in check.issues}
    if not det.alternating and check.mismatch and codes & _GATE_CODES:
        # one pulse (or none), but a gate that sees nothing of it: say so, whatever the scheme
        fixed = {d: g for d, g in check.proposal_gates.items() if g != check.gates.get(d)}
        gates = ", ".join(f"{d} " + " ".join(f"{a}:{b}" for a, b in g) for d, g in fixed.items())
        first = next(i.message for i in check.issues if i.code in _GATE_CODES)
        return (
            f"Detector gates do not match the data: {first}"
            + (f" Detected gates: {gates}." if gates else "")
            + (
                " One excitation pulse in the micro time (donor-only or not PIE): the PIE "
                "windows were not checked."
                if det.kind == "single" and check.windows
                else ""
            )
        )
    if not det.alternating:
        if det.kind == "single" and check.windows:
            return (
                "One excitation pulse in the micro time (donor-only or not PIE): the PIE "
                "windows were not checked against the data."
            )
        return None
    if not check.mismatch:
        return None
    found = check.proposal or check.detection.windows
    proposal = ", ".join(f"{k} {v[0]}:{v[1]}" for k, v in found.items())
    fixed = {d: g for d, g in check.proposal_gates.items() if g != check.gates.get(d)}
    if fixed:
        proposal += (
            ("; " if proposal else "")
            + "gates "
            + ", ".join(f"{d} " + " ".join(f"{a}:{b}" for a, b in g) for d, g in fixed.items())
        )
    what = (
        "Detector gates"
        if codes & _GATE_CODES
        and not codes - _GATE_CODES - _EITHER_CODES
        or (not check.windows and check.gates)
        else ("ALEX windows" if det.kind == "alex" else "PIE windows")
    )
    return (
        f"{what} do not match the data: {check.summary} Detected windows: {proposal} "
        "(Excitation Windows / setup editor: Auto-detect)."
    )


def apply_check(setup: Mapping, check: WindowCheck) -> dict:
    """*setup* with what *check* proposes: the windows, the detector gates, and the channel width
    they are in -- what *Use detected windows* writes everywhere. Unchanged when nothing is
    proposed (one pulse, unclear)."""
    out = dict(setup)
    if not check.proposal and not (check.mismatch and check.proposal_gates):
        return out
    det = check.detection
    if det.domain == "macro":
        out["alex_windows"] = {k: list(v) for k, v in check.proposal.items()}
        out["alex_period_s"] = det.n_channels * det.resolution_s
        return out
    if check.proposal:
        out["windows"] = {k: [int(v[0]), int(v[1])] for k, v in check.proposal.items()}
    elif check.windows:  # a gate-only fix keeps the windows, in the data's channels
        out["windows"] = {k: [int(v[0]), int(v[1])] for k, v in check.windows.items()}
    if check.proposal_gates:
        detectors = {k: dict(v) for k, v in (out.get("detectors") or {}).items()}
        for name, ranges in check.proposal_gates.items():
            if name in detectors:
                detectors[name]["micro_time_ranges"] = [list(r) for r in ranges]
        out["detectors"] = detectors
    out["tttr_reading"] = {
        **(out.get("tttr_reading") or {}),
        "micro_time_resolution": det.resolution_s * 1e12,
    }
    return out


class WindowsPreflightMixin:
    """The pre-flight as a tool model holds it: the latest check, its line, the offer.

    Every tool that uses a setup's windows mixes this in, so the warning, the *Use detected
    windows* button and what pressing it does are the same everywhere. The host implements
    :meth:`preflight_setup` (the setup the tool will use: ``windows``, ``detectors``,
    ``tttr_reading``) and :meth:`take_preflight_setup` (store the corrected setup), calls
    :meth:`run_windows_preflight` with the measurement it is about to analyse, and declares in its
    ``view.json``::

        {"type": "info", "source": "windows_check_text",
         "hidden_when": {"attr": "windows_check_quiet", "equals": true}, ...},
        {"type": "button_row", "hidden_when": {"attr": "windows_check_offer", "equals": false},
         "buttons": [{"label": "Use detected windows", "action": "use_detected_windows", ...}]}
    """

    #: The latest check (``None`` before a measurement was looked at).
    windows_check: WindowCheck | None = None

    def preflight_setup(self) -> dict:  # pragma: no cover - the host's
        """The setup the tool uses (``windows``, ``detectors``, ``tttr_reading``)."""
        raise NotImplementedError

    def take_preflight_setup(self, setup: dict) -> None:  # pragma: no cover - the host's
        """Store *setup* (the windows, gates and channel width the user took)."""
        raise NotImplementedError

    def run_windows_preflight(self, tttr: Any) -> str | None:
        """Check the tool's setup against *tttr*; the line for its warnings (``None``: fine)."""
        try:
            self.windows_check = windows_preflight(tttr, None, setup=self.preflight_setup())
        except Exception:  # noqa: BLE001 - a check that cannot run says nothing
            self.windows_check = None
        return windows_message(self.windows_check)

    def windows_check_text(self) -> str:
        """The verdict line (empty when the windows hold the pulses)."""
        return windows_message(self.windows_check) or ""

    @property
    def windows_check_quiet(self) -> bool:
        """Nothing to say about the windows."""
        return not self.windows_check_text()

    @property
    def windows_check_offer(self) -> bool:
        """The windows do not match and detected ones can be taken."""
        c = self.windows_check
        return bool(c is not None and c.mismatch and (c.proposal or c.proposal_gates))

    def use_detected_windows(self) -> bool:
        """Take the detected windows (and gates, and their channel width) into the tool's setup."""
        c = self.windows_check
        if c is None or not (c.proposal or (c.mismatch and c.proposal_gates)):
            return False
        self.take_preflight_setup(apply_check(self.preflight_setup(), c))
        self.windows_check = None
        return True
