"""Maintenance mode (id ``calibration``): measure the reference samples step by step and keep what they give.

The steps are data (``calibration_steps.json``, named by the Calibration entry of
``user_modes.json``); each names an analysis of :mod:`..live.calibration.live_steps`. Measure
records the step's sample for its duration (a normal recording, kept beside the others); when
the run ends its analysis runs on the run's per-channel micro-time histograms and the result
is stored, with the recording's path and the time, in the instrument calibration file
(``<output>/calibration/instrument_calibration.json``) -- the latest result per step.

Routine references (``routine: true`` steps, in their order: green dye, red dye, IRF) are the daily
check of a mode with ``requires_references`` (Simple). Each is a button that leads the user
through it: what to put on the stage (``prepare``), Start, a progress bar while the run goes on
until its quality is good (``until``, :mod:`..live.calibration.reference_watch`), and the result.
A wrong sample shows a yellow or red light with what to do (dilute, fresh water, refocus) and nothing
is stored; a result counts for ``max_age_h`` and is checked against the step's ``spec``. Start of
a real measurement waits for all of them in spec -- "All OK" -- unless the user overrides
(logged). Every routine result is appended to ``<output>/calibration/reference_history.jsonl``
and its recording kept beside the others, for whoever services the instrument.
"""

from __future__ import annotations

import copy
import datetime
import json
from pathlib import Path
from typing import Any

from emtk import im
from emtk import style as _style
from emtk.i18n import tr

from chisurf.plugins.core.acq.gui.record_host import RecordHost

HERE = Path(__file__).resolve().parent
CALIBRATION_FILE = "instrument_calibration.json"
HISTORY_FILE = "reference_history.jsonl"


def _mean_temp(start, end) -> float | None:
    """The run's room temperature: the mean of start and end, either alone, or None."""
    vals = [v for v in (start, end) if isinstance(v, (int, float))]
    return round(sum(vals) / len(vals), 2) if vals else None


def flat_values(results: dict, names) -> dict[str, float]:
    """A step's results as ``{"analysis/label.key": number}`` (``"analysis/key"`` for a result
    without labels), numbers only: what a run is tracked by (the IRF of every detector and
    window, every detector's dark rate, crosstalk, the LUT's deviation ...)."""
    import math

    blocks = results if not isinstance(names, str) else {names: results}
    out: dict[str, float] = {}
    for analysis, block in (blocks or {}).items():
        for label, value in (block or {}).items():
            if isinstance(value, dict):
                for key, v in value.items():
                    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                        out[f"{analysis}/{label}.{key}"] = float(v)
            elif (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
            ):
                out[f"{analysis}/{label}"] = float(value)
    return out


def _forget(path) -> None:
    from chisurf.plugins.core.acq.live.file_cache import forget

    forget(path)


def load_groups(name: str = "calibration_steps.json") -> dict:
    """The References panel's rows: group id -> label (``groups`` of the steps file)."""
    from chisurf.plugins.core.acq.live.file_cache import read_json

    return dict((read_json(HERE / name, {}) or {}).get("groups") or {})


def load_steps(name: str = "calibration_steps.json") -> list[dict]:
    """The steps (read again only when the file changed; the dicts are shared -- copy one to
    change it)."""
    from chisurf.plugins.core.acq.live.file_cache import read_json

    return list((read_json(HERE / (name or "calibration_steps.json"), {}) or {}).get("steps") or [])


REFERENCE_DYES_FILE = "reference_dyes.json"


def load_reference_dyes() -> list[dict]:
    """The reference dyes, as data (``reference_dyes.json``): the dyes the user picks from, in
    the file's order, each with its spectrum, lifetime and their sources."""
    from chisurf.plugins.core.acq.live.file_cache import read_json

    return [
        d
        for d in (read_json(HERE / REFERENCE_DYES_FILE, {}) or {}).get("dyes") or []
        if d.get("name")
    ]


def _dye_entry(name: str) -> dict:
    """A reference dye: the dye database's entry (lifetime, D, aliases) with the values of
    ``reference_dyes.json`` over it -- the file names the dye, holds its spectrum, and fills
    what the database lacks. A configured MMFDB database that is absent makes the database
    refuse; the curated export ChiSurf ships then serves, the same set."""
    from chisurf.core.fluorescence import dyes

    try:
        entry = dyes.get_dye(name) or {}
    except dyes.ReferenceSourceUnavailable:
        key = dyes._normalized(name)
        entry = next(
            (
                e
                for e in dyes._entries_from_package()
                if key in {dyes._normalized(n) for n in [e["name"], *(e.get("aliases") or [])]}
            ),
            {},
        )
    own = next((d for d in load_reference_dyes() if d["name"] == name), {})
    return {**entry, **{k: v for k, v in own.items() if v is not None}}


def step_dyes(step: dict) -> list[str]:
    """A dye step's choices: its ``dyes`` list, or with ``"reference_dyes"`` the dyes of
    ``reference_dyes.json``."""
    dyes = step.get("dyes") or []
    if dyes == "reference_dyes":
        return [d["name"] for d in load_reference_dyes()]
    return list(dyes)


def _cie_xyz(nm):
    """CIE 1931 2-degree colour-matching functions, the multi-lobe analytic fit of Wyman, Sloan
    & Shirley (2013), JCGT 2(2):1-11."""
    import numpy as np

    def g(x, mu, s1, s2):
        sigma = np.where(x < mu, s1, s2)
        return np.exp(-0.5 * ((x - mu) / sigma) ** 2)

    x = (
        1.056 * g(nm, 599.8, 37.9, 31.0)
        + 0.362 * g(nm, 442.0, 16.0, 26.7)
        - 0.065 * g(nm, 501.1, 20.4, 26.2)
    )
    y = 0.821 * g(nm, 568.8, 46.9, 40.5) + 0.286 * g(nm, 530.9, 16.3, 31.1)
    z = 1.217 * g(nm, 437.0, 11.8, 36.0) + 0.681 * g(nm, 459.0, 26.0, 13.8)
    return x, y, z


def wavelength_rgb(nm: float | None, fwhm_nm: float = 40.0) -> tuple[float, float, float]:
    """The colour of an emission band at *nm* (Gaussian, *fwhm_nm* wide, about a dye's): its
    CIE 1931 tristimulus values, converted to sRGB (out-of-gamut colours clipped, brightest
    channel at 1). Grey without a wavelength."""
    if not nm:
        return (0.45, 0.45, 0.45)
    import numpy as np

    lam = np.arange(380.0, 781.0, 1.0)
    band = np.exp(-0.5 * ((lam - float(nm)) / (float(fwhm_nm) / 2.3548)) ** 2)
    X, Y, Z = (float(np.sum(band * c)) for c in _cie_xyz(lam))
    rgb = np.array(
        [[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]]
    ) @ np.array([X, Y, Z])
    rgb = np.clip(rgb, 0.0, None)
    rgb = rgb / rgb.max() if rgb.max() > 0 else rgb
    srgb = np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * rgb ** (1 / 2.4) - 0.055)
    red, green, blue = (float(c) for c in np.clip(srgb, 0.0, 1.0))
    return red, green, blue


class CalibrationMixin(RecordHost):
    """The Calibration dock's model (mixed into the Record tool's model)."""

    calibration_step = ""
    #: override of the routine references: real measurements without them (until restart)
    references_override = False
    #: the gate on the simulator too (screenshots, tests); a real device is always gated
    references_for_simulator = False
    #: the reference the user is being led through: {"step", "phase" (prepare | running |
    #: result), "ok", "message", "watch"}; None when no reference is open
    ref_flow: dict | None = None

    # -- the steps and their results ---------------------------------------------------------
    def calibration_steps(self) -> list[dict]:
        return load_steps(getattr(self.ui, "calibration", "") or "calibration_steps.json")

    def _calibration_path(self) -> Path:
        return Path(self.output_dir) / "calibration" / CALIBRATION_FILE

    def calibration_results(self) -> dict:
        """The calibration file's results (read again only when it changed; shared -- a caller
        that changes them works on a copy)."""
        from chisurf.plugins.core.acq.live.file_cache import read_json

        return read_json(self._calibration_path(), {}) or {}

    def _selected_step(self) -> dict | None:
        steps = self.calibration_steps()
        if not steps:
            return None
        return next((s for s in steps if s.get("id") == self.calibration_step), steps[0])

    def calibration_rows(self) -> list[dict]:
        results = self.calibration_results()
        rows = []
        for s in self.calibration_steps():
            r = results.get(s["id"]) or {}
            rows.append(
                {
                    "id": s["id"],
                    "step": tr(s.get("title", s["id"])),
                    "result": ("✗ " + "; ".join(r["failures"]))
                    if r.get("failures")
                    else r.get("summary", "—"),
                    "when": (r.get("time") or "")[:16].replace("T", " "),
                    "selected": s["id"] == (self._selected_step() or {}).get("id"),
                }
            )
        return rows

    def select_calibration_step(self, row: dict) -> None:
        if isinstance(row, dict) and row.get("id"):
            self.calibration_step = row["id"]

    # -- routine references (Simple mode's daily check) ----------------------------------------
    def routine_steps(self) -> list[dict]:
        return [s for s in self.calibration_steps() if s.get("routine")]

    # -- the reference dye: the user's pick from the step's list ---------------------------------
    def reference_dye(self, step: dict) -> str:
        """The dye of a step with ``dyes``: the user's last pick, else the step's default."""
        chosen = (self.calibration_results().get("_dye_choice") or {}).get(
            step.get("dye_of") or step["id"]
        )
        dyes = step_dyes(step)
        return chosen if chosen in dyes else (step.get("dye") or (dyes[0] if dyes else ""))

    def set_reference_dye(self, step_id: str, name: str) -> None:
        """Remember the pick (the calibration file); an open reference takes it at once."""
        everything = copy.deepcopy(self.calibration_results())
        owner = next(
            (s.get("dye_of") or s["id"] for s in self.routine_steps() if s["id"] == step_id),
            step_id,
        )
        everything.setdefault("_dye_choice", {})[owner] = name
        path = self._calibration_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(everything, indent=1), encoding="utf-8")
        _forget(path)
        flow = self.ref_flow
        if flow and flow["phase"] == "prepare":
            step_id = flow["step"]["id"]
            raw = next((s for s in self.routine_steps() if s["id"] == step_id), None)
            if raw is not None:
                flow["step"] = self.dye_step(raw)

    def dye_step(self, step: dict) -> dict:
        """The step for its chosen dye: the name in title, sample and first prepare line; the
        dye database's lifetime +- ``lifetime_tolerance`` as the lifetime spec (no lifetime
        known: no lifetime spec)."""
        if not step.get("dyes"):
            return step
        import copy

        name = self.reference_dye(step)
        entry = _dye_entry(name)
        short = name.split(" (", 1)[0]  # "ATTO 655 (COOH)" -> "ATTO 655"
        out = copy.deepcopy(step)
        out["dye_name"] = name
        out["title"] = f"{tr(step.get('title', step['id']))} ({short})"
        out["sample"] = tr("{dye} in water, about 1 nM").format(dye=name)
        if out.get("prepare"):
            out["prepare"][0] = tr("Dilute the {dye} stock in water to about 1 nM.").format(
                dye=name
            )
        spec = dict(out.get("spec") or {})
        tau = entry.get("tau_ns")
        tol = float(step.get("lifetime_tolerance", 0.1))
        spec.pop("tail_lifetime/*.tau_ns", None)
        if tau:
            spec["tail_lifetime/*.tau_ns"] = [round(tau * (1 - tol), 3), round(tau * (1 + tol), 3)]
        out["spec"] = spec
        out["dye_info"] = {
            "tau_ns": tau,
            "d25_um2_s": entry.get("d25_um2_s"),
            "abs_nm": entry.get("abs_nm"),
            "em_nm": entry.get("em_nm"),
        }
        return out

    def reference_state(self, step: dict) -> tuple[str, str]:
        """``ok`` (in spec, recent), ``fail`` (out of spec), ``due`` (none or too old, or
        measured with another dye than the one picked), with what the user reads."""
        r = self.calibration_results().get(step["id"]) or {}
        if not r:
            return "due", tr("Not measured yet")
        if step.get("power_uw") == "current":
            then = (r.get("live") or {}).get("power_uw")
            now = self.reference_power_now(step)
            tol = float(step.get("power_tolerance", 0.1))
            if then and now is not None and abs(now - then) > tol * then:
                return "due", tr("Measured at {then:.3g} µW; the power is now {now:.3g} µW").format(
                    then=then, now=now
                )
        if step.get("dyes") and r.get("dye") and r["dye"] != self.reference_dye(step):
            return "due", tr("Measured with {old}; now {new}").format(
                old=r["dye"], new=self.reference_dye(step)
            )
        try:
            age_h = (
                datetime.datetime.now() - datetime.datetime.fromisoformat(r["time"])
            ).total_seconds() / 3600.0
        except (KeyError, ValueError):
            age_h = float("inf")
        if age_h > float(step.get("max_age_h", 24)):
            return "due", tr("Measured {when}; due again").format(
                when=r.get("time", "")[:16].replace("T", " ")
            )
        if r.get("failures"):
            return "fail", "; ".join(r["failures"])
        return "ok", r.get("summary", "")

    @property
    def references_required(self) -> bool:
        return bool(getattr(self.ui, "requires_references", False)) and (
            getattr(self, "source_kind", "") == "device" or self.references_for_simulator
        )

    @property
    def references_ok(self) -> bool:
        return all(self.reference_state(s)[0] == "ok" for s in self.routine_steps())

    @property
    def references_hidden(self) -> bool:
        return not getattr(self.ui, "requires_references", False) or not self.routine_steps()

    def references_block_start(self) -> bool:
        return (
            self.references_required
            and not self.references_ok
            and not self.references_override
            and getattr(self, "_calibrating", None) is None
        )

    def reference_verdict(self) -> tuple[str, str]:
        """(``ok``|``fail``|``due``, the line above the buttons)."""
        states = [(s, *self.reference_state(s)) for s in self.routine_steps()]
        failed = [(s, why) for s, st, why in states if st == "fail"]
        if failed:
            return "fail", tr("Needs maintenance — call service: {what}").format(
                what=", ".join(tr(s.get("title", s["id"])) for s, _ in failed)
            )
        due = [s for s, st, _ in states if st == "due"]
        if due:
            return "due", tr("Measure the references first")
        return "ok", tr("All OK — the instrument is in spec")

    def measure_reference(self, step_id: str) -> bool:
        """Open the reference *step_id*: first what to prepare; its Start measures."""
        step = next((s for s in self.routine_steps() if s["id"] == step_id), None)
        if step is None or self.running:
            return False
        if getattr(self, "operator_missing", False):  # Standard: who measures, first
            self.status_text = tr("Operator needed")
            self.status_detail = self.operator_block_text()
            return False
        self.ref_flow = {
            "step": self.dye_step(step),
            "phase": "prepare",
            "ok": False,
            "message": "",
            "watch": None,
        }
        return True

    # -- the room temperature (a CMC probe, when the hardware gives one) ------------------------
    def room_temperature(self) -> float | None:
        """The room temperature (degC) from whatever connected hardware reports one -- the laser
        or shutter unit's ``room_temperature()`` (the CMC room probe); None without a probe."""
        for unit in (
            getattr(self, "laser", None),
            getattr(self, "shutters", None),
            getattr(self, "device", None),
        ):
            read = getattr(unit, "room_temperature", None)
            if callable(read):
                try:
                    value = read()
                except Exception:  # noqa: BLE001 - a probe that fails gives no temperature
                    continue
                if isinstance(value, (int, float)) and value == value:
                    return float(value)
        return None

    # -- the standard power of a dye reference ------------------------------------------------
    def reference_head(self, step: dict):
        """The laser of a dye step's colour: green the shortest wavelength head, red the
        longest; None without a laser or wavelengths."""
        heads = [
            h
            for h in getattr(self, "_power_heads", None) or []
            if getattr(h, "wavelength_nm", None)
        ]
        if not heads:
            return None
        heads.sort(key=lambda h: float(h.wavelength_nm))
        return heads[-1] if step.get("colour") == "R" else heads[0]

    def reference_power_now(self, step: dict) -> float | None:
        """The calibrated power (uW) of the step's laser now, from the power diode; None
        without a calibration or a reading."""
        head = self.reference_head(step)
        if head is None or not getattr(self, "laser_connected", False):
            return None
        laser = getattr(self, "laser", None)
        if laser is not None and getattr(laser, "heads_stopped", False):
            return None  # the user's laser off (the sync runs on): no power to read
        try:
            raw = (
                float(self.shutters.get_parameter("diode_raw", -1))
                if self.shutters is not None
                else -1.0
            )
            if raw < 0 and laser is not None and hasattr(laser, "get_parameter"):
                raw = float(laser.get_parameter("diode_raw", -1))
            if raw < 0:
                return None
            offset = self.calculate_diode_offset(exclude_slot=head.slot)
            return float(self.power_book.power(self._power_label(head), max(0.0, raw - offset)))
        except Exception:  # noqa: BLE001 - no calibration, no diode: no power
            return None

    def reference_power_state(self, step: dict) -> tuple[str, str]:
        """(green|red|grey, the line): the step's standard power against the measured one."""
        target = step.get("power_uw")
        if not target:
            return "green", ""
        head = self.reference_head(step)
        where = self._power_label(head) if head is not None else tr("its laser")
        now = self.reference_power_now(step)
        if target == "current":  # the user's own power: whatever is set, kept with the result
            if now is None:
                return "grey", tr(
                    "At your power on {head}: no calibrated reading -- set the power "
                    "you measure with; it is not known here."
                ).format(head=where)
            return "green", tr(
                "At your power on {head}: now {now:.3g} µW (kept with the result)"
            ).format(head=where, now=now)
        if now is None:
            return "grey", tr(
                "Standard power {target:g} µW on {head}: no calibrated reading -- "
                "brightness will not compare across days."
            ).format(target=target, head=where)
        tol = float(step.get("power_tolerance", 0.1))
        ok = abs(now - target) <= tol * target
        return ("green" if ok else "red"), tr(
            "Standard power {target:g} µW on {head}: now {now:.3g} µW"
        ).format(target=target, head=where, now=now)

    def set_reference_power(self, step: dict) -> bool:
        """Ask the power calibration for the step's standard power on its laser."""
        head = self.reference_head(step)
        if head is None or not step.get("power_uw"):
            return False
        self.power_selected_slot = head.slot
        return bool(self.request_power_target(float(step["power_uw"])))

    def ref_flow_start(self) -> bool:
        flow = self.ref_flow
        if not flow or flow["phase"] != "prepare":
            return False
        from chisurf.plugins.core.acq.live.calibration.reference_watch import ReferenceWatch

        step = flow["step"]
        self.calibration_step = step["id"]
        if not self.calibration_measure():
            flow.update(
                phase="result",
                ok=False,
                message=self.status_detail or tr("The measurement could not start."),
            )
            return False
        assert self.session is not None  # calibration_measure started it
        info = self.session.source.info
        colour = str(getattr(self.session.experiment, "donor", "") or "G").split("|", 1)[0] or "G"
        watch_power = self.reference_power_now(step)
        flow.update(
            phase="running",
            watch=ReferenceWatch(
                step,
                float(info.micro_res_s) * 1e9,
                colour,
                setup=self.session.experiment.setup,
                reference=self.irf_reference() if step.get("analysis") == "irf" else None,
                background_khz=self.buffer_background_khz(step.get("colour")),
            ),
        )
        flow["watch"].power_uw = watch_power
        return True

    def buffer_background_khz(self, colour: str | None = None) -> float:
        """The buffer's rate (kHz) from today's Buffer reference, when the buffer is a routine
        reference (it is not by default: the dyes' G and N take all photons) -- of *colour*
        (their labels start with it), else all; 0 without one."""
        step = next((s for s in self.routine_steps() if s.get("analysis") == "background"), None)
        if step is None or self.reference_state(step)[0] != "ok":
            return 0.0
        rows = (self.calibration_results().get(step["id"]) or {}).get("results") or {}
        return (
            sum(
                float(r.get("rate_hz", 0.0))
                for k, r in rows.items()
                if isinstance(r, dict) and (not colour or str(k).startswith(colour))
            )
            / 1e3
        )

    def irf_reference(self) -> dict | None:
        """The reference IRFs (label -> shape) new IRFs are compared with: the first IRF that
        was in spec, kept until the instrument is serviced (Maintenance mode resets it)."""
        return (self.calibration_results().get("_irf_reference") or {}).get("results")

    def irf_rows(self) -> list[dict]:
        """The popup's IRF table: one row per used detector and PIE window."""
        watch = (self.ref_flow or {}).get("watch")
        if watch is None:
            return []
        rows = [
            {
                "irf": k,
                "fwhm": f"{r['fwhm_ns']:.3f}",
                "fw10": f"{r['fw10_ns']:.2f}",
                "side": f"{100 * r['side_peak']:.1f}",
                "shift": "—" if r["shift_ns"] is None else f"{r['shift_ns']:+.3f}",
                "shape": "—" if r["shape_dev"] is None else f"{100 * r['shape_dev']:.0f}",
                "peak": f"{r['peak_counts']:,.0f}",
                "offset": f"{r['offset_per_bin']:.1f}",
            }
            for k, r in watch.irfs.items()
        ]
        rows += [
            {
                "irf": f"{name}: no IRF",
                "fwhm": "—",
                "fw10": "—",
                "side": "—",
                "shift": "—",
                "shape": "—",
                "peak": "0",
                "offset": "—",
            }
            for name in watch.irf_missing
        ]
        return rows

    def ref_flow_cancel(self) -> None:
        """Stop (a running reference: nothing stored) or close."""
        flow = self.ref_flow
        if flow and flow["phase"] == "running":
            flow["watch"].state, flow["watch"].message = (
                "abort",
                tr("Stopped -- nothing was stored."),
            )
            self.stop()
            return
        self.ref_flow = None

    def ref_flow_again(self) -> None:
        if self.ref_flow and not self.running:
            self.ref_flow.update(phase="prepare", ok=False, message="", watch=None)

    def _reference_look(self, session) -> None:
        """While a reference runs: its quality, and Stop when good or when the sample is wrong."""
        flow = self.ref_flow
        if not flow or flow["phase"] != "running" or flow.get("watch") is None:
            return
        snap = self.snapshot or {}
        elapsed = float(snap.get("received_elapsed_s") or snap.get("elapsed_s") or 0.0)
        decays = {c: h.copy() for c, h in list(session._channel_decays.items())}
        if flow["watch"].look(snap, decays, elapsed):
            self.stop()

    def override_references(self) -> None:
        """Measure without today's references: allowed, and written down."""
        self.references_override = True
        self._append_history(
            {
                "time": datetime.datetime.now().isoformat(timespec="seconds"),
                "override": True,
                "verdict": self.reference_verdict()[1],
            }
        )
        self.status_text = tr("References overridden")
        self.status_detail = tr(
            "Measurements are allowed without in-spec references; noted in the log."
        )

    def _append_history(self, entry: dict) -> None:
        path = self._calibration_path().with_name(HISTORY_FILE)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry) + "\n")
            _forget(path)
        except OSError:
            pass

    # -- measuring -----------------------------------------------------------------------------
    def calibration_measure(self) -> bool:
        """Record the selected step's sample for its duration; analysed when the run ends."""
        step = self._selected_step()
        if step is None or self.running:
            return False
        self.calibration_step = step["id"]
        durations = getattr(self, "_calibration_durations", {})
        saved = (self.run_name, self.stop_after, self.duration_s)
        self.stop_after = True
        # a watched reference runs until its quality is good; max_s is the limit
        default = (step.get("until") or {}).get("max_s") or step.get("duration_s", 60)
        self.duration_s = float(durations.get(step["id"], default))
        self.run_name = f"calibration_{step['id']}_{{date}}"
        if self.laser_connected:
            if step.get("laser", True):
                if not self.laser_applied:
                    self.apply_laser_program()
                if not self._emission_on:
                    self.laser_emission_on()
            else:  # uncorrelated light, dark counts: no laser
                self.laser_off()
        # before Start: it lets the reference run past the gate
        self._calibrating: dict | None = step
        self._run_temp_start = self.room_temperature()
        started = self.start()
        # the Run panel keeps the user's own name, Stop after and duration
        self.run_name, self.stop_after, self.duration_s = saved
        if not started:
            self._calibrating = None
            return False
        return True

    def calibration_poll(self) -> None:
        """A calibration run that ended: analyse it, store the result."""
        step = getattr(self, "_calibrating", None)
        session = getattr(self, "session", None)
        if step is None or session is None:
            return
        if session.running:
            self._reference_look(session)
            return
        self._calibrating = None
        flow = (
            self.ref_flow if (self.ref_flow or {}).get("step", {}).get("id") == step["id"] else None
        )
        watch = (flow or {}).get("watch")
        if watch is not None and watch.state == "running":
            if watch.until.get("done"):  # ended by its time limit, the quality not reached
                watch.expire()
            else:  # a fixed-time reference (buffer): complete
                watch.state, watch.progress = "done", 1.0
        if flow is not None and watch is not None and watch.state in ("abort", "timeout"):
            # the sample (or the quality) was not right: nothing stored, the user is told why
            self._append_history(
                {
                    "time": datetime.datetime.now().isoformat(timespec="seconds"),
                    "step": step["id"],
                    "stopped": watch.state,
                    "message": watch.message,
                    "metrics": watch.metrics,
                    "recording": str(self.saved_path or ""),
                }
            )
            flow.update(phase="result", ok=False, message=watch.message, kind=watch.state)
            self.status_text, self.status_detail = tr("Reference not finished"), watch.message
            return
        from chisurf.plugins.core.acq.live.calibration.live_steps import check_spec, run_analyses

        snap = session.snapshot() or {}
        info = session.source.info
        exp = session.experiment
        run = {
            "channel_decays": {c: h.copy() for c, h in session._channel_decays.items()},
            "elapsed_s": float(snap.get("received_elapsed_s") or snap.get("elapsed_s") or 0.0),
            "micro_res_ns": float(info.micro_res_s) * 1e9,
            "setup": exp.setup,
            "donor": exp.donor,
            "acceptor": exp.acceptor,
            "reference": self.irf_reference(),
        }
        names = step.get("analyses") or step.get("analysis", "")
        results, summary = run_analyses(names, run, step.get("params"))
        failures = check_spec(results, step.get("spec"))
        if isinstance(names, str):  # one analysis: its results as they always were
            results = results.get(names, {})
        record = {
            "time": datetime.datetime.now().isoformat(timespec="seconds"),
            "sample": step.get("sample", ""),
            "analysis": names,
            "params": step.get("params") or {},
            "summary": summary,
            "results": results,
            "spec": step.get("spec") or {},
            "failures": failures,
            "dye": step.get("dye_name"),
            "room_temp_c": _mean_temp(
                getattr(self, "_run_temp_start", None), self.room_temperature()
            ),
            "live": dict(watch.metrics) if watch is not None else {},
            "recording": str(self.saved_path or ""),
            "duration_s": run["elapsed_s"],
        }
        everything = copy.deepcopy(self.calibration_results())
        everything[step["id"]] = record
        if step.get("analysis") == "irf" and not failures and "_irf_reference" not in everything:
            everything["_irf_reference"] = {"time": record["time"], "results": results}
        path = self._calibration_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(everything, indent=1), encoding="utf-8")
        _forget(path)
        # every run, routine or maintenance, with all its numbers: the process control's data
        self._append_history(
            {
                "step": step["id"],
                "values": flat_values(results, names),
                **{k: v for k, v in record.items() if k != "results"},
            }
        )
        title = tr(step.get("title", step["id"]))
        if flow is not None:
            live = (watch.metrics if watch is not None else {}) or {}
            extra = (
                f" · N {live['fcs_n']:.2g}, τD {live['fcs_tau_d_ms']:.3g} ms"
                if live.get("fcs_n") and live.get("fcs_tau_d_ms")
                else ""
            )
            flow.update(
                phase="result",
                ok=not failures,
                kind="spec",
                message=("; ".join(failures) if failures else summary + extra),
            )
        if failures:
            self.status_text = tr("Out of spec: {step} -- call service").format(step=title)
            self.status_detail = "; ".join(failures)
        else:
            self.status_text = tr("Calibrated: {step}").format(step=title)
            self.status_detail = summary


def draw_calibration_dock(app, model, width: float) -> None:
    """The steps as a table (step, result, when), then the selected step: its sample and
    instruction (the rest in the tooltip), the duration, Measure."""
    from emtk.widgets.data_table import TableBinding, draw_table

    state = app.form
    spec = {
        "type": "custom",
        "key": "data_table",
        "options": {
            "source": "calibration_rows",
            "fit_rows": True,
            "selection_note": False,
            "activated_call": "select_calibration_step",
            "selected_call": "select_calibration_step",
            "highlight_attr": "selected",
            "columns": [
                {"key": "step", "title": "Step", "width": 200},
                {"key": "result", "title": "Result", "width": 320},
                {"key": "when", "title": "Measured", "width": 120},
            ],
        },
    }
    binding = state.tables.get("calibration_rows")
    if binding is None:
        binding = state.tables["calibration_rows"] = TableBinding(spec, model)
    draw_table(binding, "calibration_rows", width=width)
    step = model._selected_step()
    if step is None:
        im.text_disabled(tr("No calibration steps (calibration_steps.json)."))
        return
    im.separator()
    im.text(tr(step.get("title", step["id"])))
    im.text_disabled(tr(step.get("sample", "")))
    im.set_item_tooltip(tr(step.get("description", "")))
    im.text_wrapped(tr(step.get("instruction", "")))
    im.set_item_tooltip(tr(step.get("description", "")))
    durations = model.__dict__.setdefault("_calibration_durations", {})
    im.set_next_item_width(90.0)
    changed, value = im.input_float(
        tr("s##calib_duration"), float(durations.get(step["id"], step.get("duration_s", 60)))
    )
    if changed and value > 0:
        durations[step["id"]] = value  # this session only; the JSON file keeps its default
    im.same_line()
    can = not model.running
    if not can:
        im.begin_disabled()
    if im.button(tr("Measure") + "##calibration_measure", role="success"):
        model.calibration_measure()
    state.rects["calibration_measure"] = im.get_item_rect()
    if not can:
        im.end_disabled()
    im.set_item_tooltip(
        tr(
            "Record the sample for the step's time; its result is stored when "
            "the run ends (laser: {laser})."
        ).format(laser=tr("on") if step.get("laser", True) else tr("off"))
    )
    result = model.calibration_results().get(step["id"]) or {}
    if result:
        im.text_disabled(result.get("summary", ""))
        im.set_item_tooltip(
            json.dumps({k: v for k, v in result.items() if k != "results"}, indent=1)[:1500]
        )


_GREEN, _RED, _AMBER = (0.30, 0.80, 0.40, 1.0), (0.95, 0.30, 0.30, 1.0), (0.95, 0.70, 0.20, 1.0)


def draw_reference_buttons(app, model, width: float) -> None:
    """Simple mode's daily references: the verdict and one button per routine step (its state
    in its colour, its last result in the tooltip), and Override -- or, once a button was
    pressed, that reference step by step (:func:`_draw_reference_flow`)."""
    if model.ref_flow is not None:
        im.text_disabled(tr("Measuring a reference …"))
        return
    if getattr(model, "operator_missing", False):
        im.text_colored(_AMBER, "● " + model.operator_block_text())
    level, verdict = model.reference_verdict()
    if level != "fail":  # out of spec: the red badge top right says it (beside IDLE)
        im.text_colored({"ok": _GREEN, "due": _AMBER}[level], "● " + verdict)
    im.set_item_tooltip(
        tr(
            "Green dye, red dye and IRF, measured within a day and in "
            "spec, let real measurements start. Out of spec: call service -- the "
            "reference recordings and calibration/reference_history.jsonl are "
            "kept for inspection."
        )
    )
    running = model.running
    groups = load_groups()
    steps = model.routine_steps()
    order = list(dict.fromkeys(st.get("group", "") for st in steps))
    for g in order:
        im.align_text_to_frame_padding()
        if groups.get(g):
            im.text_disabled(tr(groups[g]))
            im.same_line()
        for k, step in enumerate(st for st in steps if st.get("group", "") == g):
            state, why = model.reference_state(step)
            mark = {"ok": "✓", "fail": "✗", "due": "○"}[state]
            if k:
                im.same_line()
            if running:
                im.begin_disabled()
            role = {"ok": None, "fail": "danger", "due": "primary"}[state]
            label = tr(step.get("button") or step.get("title", step["id"]))
            if im.button(f"{mark} {label}##ref_{step['id']}", role=role):
                model.measure_reference(step["id"])
            app.form.rects[f"ref_{step['id']}"] = im.get_item_rect()
            if running:
                im.end_disabled()
            im.set_item_tooltip(
                f"{tr(step.get('title', step['id']))}: {tr(step.get('sample', ''))}\n\n{why}"
            )
    if level != "ok":
        im.same_line()
        if model.references_override:
            im.text_disabled(tr("overridden"))
        else:
            if im.button(tr("Override") + "##ref_override", role="warning"):  # as high as its row
                model.override_references()
            app.form.rects["ref_override"] = im.get_item_rect()
            im.set_item_tooltip(
                tr("Measure without in-spec references. Allowed, and written to the reference log.")
            )


class ReferenceWizard:
    """The open reference as a popup (emtk's modal :class:`~emtk.Wizard`, as Guided mode's):
    1 prepare (what to put on the stage; Start), 2 measuring (progress, the quality criteria,
    the step's plots, the IRF table; Stop), 3 the result and what to do (Measure again,
    Close). Nothing behind it can be touched while it is open."""

    PHASES = ("prepare", "running", "result")

    def __init__(self, app) -> None:
        from emtk import Wizard, WizardStep
        from emtk.view_form import FormState

        self.app, self.model = app, app.model
        self.form = FormState()
        self._focused = None
        self.navigation = Wizard(
            tr("Reference"),
            [
                WizardStep("prepare", tr("Prepare the sample"), "", can_next=self._prepare_ready),
                WizardStep(
                    "running",
                    tr("Measuring"),
                    "",
                    can_next=lambda: (False, tr("It stops by itself when the quality is good.")),
                ),
                WizardStep("result", tr("Result"), ""),
            ],
            index_source=self._index,
            on_next=self._next,
            on_cancel=self._cancel,
            allow_back=False,
            size=(1100, 820),
        )
        self.window = self.navigation.window

    def _prepare_ready(self):
        """Start: the standard power set (within its tolerance), when the laser is calibrated."""
        flow = self.model.ref_flow
        if not flow:
            return False
        level, text = self.model.reference_power_state(flow["step"])
        if level == "red":
            return False, text + " -- " + tr("press Set first.")
        return True

    def _index(self) -> int:
        flow = self.model.ref_flow
        return self.PHASES.index(flow["phase"]) if flow else 0

    def _next(self):
        if self.model.ref_flow and self.model.ref_flow["phase"] == "prepare":
            self.model.ref_flow_start()
        return False  # the flow moves the index

    def _cancel(self):
        flow = self.model.ref_flow
        if flow and flow["phase"] == "running":
            self.model.ref_flow_cancel()  # Stop: the popup stays, its result says so
            return False
        self.model.ref_flow = None
        return True

    @property
    def open(self) -> bool:
        return self.model.ref_flow is not None

    def draw(self, box) -> None:
        flow = self.model.ref_flow
        if flow is None:
            self.window.hide()
            self._focused = None
            return
        step = flow["step"]
        phase = flow["phase"]
        nav = self.navigation
        nav.next_label = f"▶ {tr('Start')}" if phase == "prepare" else tr("Next")
        nav.cancel_label = {
            "prepare": tr("Cancel"),
            "running": f"⏹ {tr('Stop')}",
            "result": tr("Close"),
        }[phase]
        self.window.title = tr(step.get("title", step["id"]))
        # nearly the whole window: the plots are what the user judges the sample by
        self.window.size = (max(600.0, box[2] * 0.96), max(400.0, box[3] * 0.94))
        if phase == "running" and self._focused != step["id"]:
            for key in reversed(step.get("plots") or []):  # the step's displays to the front
                self.app.focus_dock(key)
            self._focused = step["id"]
        self.window.show()
        self.form.rects.clear()
        nav.draw(box, self._body)
        rects = self.app.form.rects
        rects.update(
            {
                "ref_flow_start" if phase == "prepare" else "ref_flow_next": nav.rects.get(
                    "wizard_next"
                ),
                {
                    "prepare": "ref_flow_cancel",
                    "running": "ref_flow_stop",
                    "result": "ref_flow_done",
                }[phase]: nav.rects.get("wizard_cancel"),
            }
        )
        rects.update(self.form.rects)

    # -- the body -----------------------------------------------------------------------------
    def _body(self, _step) -> None:
        flow = self.model.ref_flow
        if flow is None:
            return
        step, phase = flow["step"], flow["phase"]
        width = im.get_content_region_avail()[0]
        if phase == "prepare":
            if step.get("dyes"):
                self._dye_choice(step)
            if step.get("power_uw"):
                self._power_line(step)
            im.text_disabled(tr(step.get("sample", "")))
            for k, line in enumerate(step.get("prepare") or [step.get("instruction", "")]):
                im.text_wrapped(f"{k + 1}. {tr(line)}")
            im.spacing()
            im.text_wrapped(tr(step.get("description", "")))
            return
        watch = flow.get("watch")
        if phase == "running":
            elapsed = float((watch.metrics if watch else {}).get("elapsed_s", 0.0))
            frac = float(watch.progress if watch else 0.0)
            im.progress_bar(
                frac, (max(80.0, width - 8.0), 0.0), f"{100 * frac:.0f} %  ·  {elapsed:.0f} s"
            )
            self.form.rects["ref_flow_progress"] = im.get_item_rect()
        else:
            kind = flow.get("kind", "spec")
            if flow.get("ok"):
                im.text_colored(_GREEN, "✓ " + tr("In spec"))
            elif kind == "spec":
                im.text_colored(_RED, "✗ " + tr("Out of spec — needs maintenance, call service"))
            else:
                im.text_colored(_AMBER, "▲ " + tr("Not done — fix the sample and measure again"))
            im.text_wrapped(flow.get("message", ""))
            if not flow.get("ok"):
                again = im.button(tr("Measure again") + "##ref_flow_again", role="primary")
                self.form.rects["ref_flow_again"] = im.get_item_rect()
                im.set_item_tooltip(tr("Repeat this reference measurement."))
                if again:
                    self.model.ref_flow_again()
        for text, met in watch.lines() if watch else []:
            if met:
                im.text_colored(_GREEN, "✓ " + text)
            else:
                im.text_disabled("○ " + text)
        if watch is not None and watch.shown():  # the live values: G factor, N, tauD ...
            im.text("   ".join(f"{tr(label)}: {value}" for label, value in watch.shown()))
            self.form.rects["ref_flow_live"] = im.get_item_rect()
        lights = watch.lights if watch else []
        passed = [tr(label) for level, label, _ in lights if level == "green"]
        if passed:  # the green ones on one line; each yellow or red one with what to do
            im.text_colored(_GREEN, "● " + "   ● ".join(passed))
        for level, label, advice in lights:
            if level == "green":
                continue
            im.push_style_color(im.Col.TEXT, _AMBER if level == "yellow" else _RED)
            im.text_wrapped(f"● {tr(label)}: {advice}")
            im.pop_style_color()
        if watch is not None and watch.until.get("irf"):
            self._irf_table(width)
        if watch is not None and "plot_correlation" in (step.get("plots") or []):
            # the plot shows the curve the watch judges: the dye colour's own cross-correlation
            from chisurf.plugins.core.acq.live.calibration.reference_watch import (
                colour_correlation_key,
            )

            key = colour_correlation_key(
                (self.model.snapshot or {}).get("correlations") or {}, watch.colour
            )
            if key is not None:
                self.app._fcs_corr_key = key
        plots = [k for k in (step.get("plots") or []) if k in _PLOT_DRAWERS]
        if not plots:
            return
        # 2 x 2, the same for every reference: decays | trace, correlation | bursts
        avail = max(320.0, im.get_content_region_avail()[1] - 4.0)
        gap = im.get_style().item_spacing
        cell_w, cell_h = (width - gap[0]) / 2.0, (avail - gap[1]) / 2.0
        for k, key in enumerate(plots[:4]):
            if k % 2:
                im.same_line()
            self._plot(key, cell_w, cell_h)

    def _plot(self, key: str, width: float, height: float) -> None:
        im.begin_child(f"ref_plot_{key}", (width, max(150.0, height)))
        self.app._in_popup = True  # drawn here whatever the experiment shows in its docks
        try:
            getattr(self.app, _PLOT_DRAWERS[key])(None, self.model, self.app.form, width)
        finally:
            self.app._in_popup = False
        im.end_child()

    def _power_line(self, step: dict) -> None:
        """The standard power: target, measured, and Set."""
        level, text = self.model.reference_power_state(step)
        colour = {"green": _GREEN, "red": _RED, "grey": (0.6, 0.6, 0.6, 1.0)}[level]
        im.text_colored(colour, ("● " if level != "grey" else "○ ") + text)
        im.set_item_tooltip(
            tr(
                "Brightness scales with the excitation power: references compare "
                "only at the same power. Set asks the power calibration for the "
                "standard power on this colour's laser; Start waits until it is "
                "within ±{tol:.0f} %. Each reference keeps the power it had and its "
                "brightness per µW."
            ).format(tol=100 * float(step.get("power_tolerance", 0.1)))
        )
        if self.model.reference_head(step) is not None and step["power_uw"] != "current":
            im.same_line()
            if im.small_button(
                tr("Set {p:g} µW").format(p=float(step["power_uw"])) + "##ref_power", role="primary"
            ):
                self.model.set_reference_power(step)
            im.set_item_tooltip(
                tr("Set this colour's laser to the standard power, from its power calibration.")
            )
            self.form.rects["ref_power_set"] = im.get_item_rect()

    def _dye_choice(self, step: dict) -> None:
        """The reference dye: one chip per dye, its background the dye's emission colour (a
        spectral indicator), the chosen one marked; its lifetime, D and spectrum beside."""
        name = step.get("dye_name")
        im.text(tr("Dye"))
        width = im.get_content_region_avail()[0]
        x_used = 0.0
        style = im.get_style()
        choices = step_dyes(step)
        for k, dye in enumerate(choices):
            spectrum = _dye_entry(dye)
            em, ex = spectrum.get("em_nm"), spectrum.get("abs_nm")
            short = dye.split(" (", 1)[0]
            r, g, b = wavelength_rgb(em)
            chosen = dye == name
            label = ("● " if chosen else "") + short + (f"  {ex:g}/{em:g} nm" if em and ex else "")
            w = im.calc_text_size(label)[0] + 2 * style.frame_padding[0]
            if k and x_used + w + style.item_spacing[0] < width:
                im.same_line()
                x_used += w + style.item_spacing[0]
            else:
                x_used = w
            scale = 1.0 if chosen else 0.75  # the chosen chip at full colour
            chip = tuple(255 * scale * v for v in (r, g, b))
            im.push_style_color(im.Col.BUTTON, (r * scale, g * scale, b * scale, 1.0))
            im.push_style_color(
                im.Col.BUTTON_HOVERED,
                (min(1, r * 1.1 + 0.1), min(1, g * 1.1 + 0.1), min(1, b * 1.1 + 0.1), 1.0),
            )
            im.push_style_color(im.Col.BUTTON_ACTIVE, (r, g, b, 1.0))
            im.push_style_color(
                im.Col.TEXT, _style.most_readable(chip, (13, 13, 13), (247, 247, 247))
            )
            if im.button(f"{label}##ref_dye_{k}"):
                self.model.set_reference_dye(step["id"], dye)
            im.pop_style_color(4)
            self.form.rects[f"ref_dye_{k}"] = im.get_item_rect()
            im.set_item_tooltip(
                dye
                + (
                    tr("\nexcitation (absorption) {ex:g} nm, emission {em:g} nm").format(
                        ex=ex, em=em
                    )
                    if em and ex
                    else ""
                )
            )
        info = step.get("dye_info") or {}
        tau, d25 = info.get("tau_ns"), info.get("d25_um2_s")
        im.text_disabled(
            "   ".join(
                x
                for x in (
                    name or "",
                    f"τ {tau:g} ns" if tau else tr("lifetime unknown: not checked"),
                    f"D {d25:g} µm²/s" if d25 else "",
                    f"abs {info['abs_nm']:g} / em {info['em_nm']:g} nm"
                    if info.get("em_nm")
                    else "",
                )
                if x
            )
        )
        im.set_item_tooltip(
            tr(
                "From ChiSurf's dye database. The measured lifetime must be within "
                "±{tol:.0f} % of it."
            ).format(tol=100 * float(step.get("lifetime_tolerance", 0.1)))
        )

    def _irf_table(self, width: float) -> None:
        from emtk.widgets.data_table import TableBinding, draw_table

        spec = {
            "type": "custom",
            "key": "data_table",
            "options": {
                "source": "irf_rows",
                "fit_rows": True,
                "selection_note": False,
                "columns": [
                    {"key": "irf", "title": "IRF (detector, window)", "width": 220},
                    {"key": "fwhm", "title": "FWHM ns", "width": 80},
                    {"key": "fw10", "title": "10 % ns", "width": 80},
                    {"key": "side", "title": "Side %", "width": 70},
                    {"key": "shift", "title": "Shift ns", "width": 80},
                    {"key": "shape", "title": "Shape Δ %", "width": 90},
                    {"key": "peak", "title": "Peak", "width": 90},
                    {"key": "offset", "title": "Offset/bin", "width": 90},
                ],
            },
        }
        binding = self.form.tables.get("irf_rows")
        if binding is None:
            binding = self.form.tables["irf_rows"] = TableBinding(spec, self.model)
        draw_table(binding, "irf_rows", width=width)


#: a step's ``plots`` -> the Record tool's dock drawing
_PLOT_DRAWERS = {
    "plot_decays": "_draw_decays",
    "plot_trace": "_draw_trace",
    "plot_correlation": "_draw_correlation_dock",
    "plot_hist": "_draw_hist",
}


__all__ = [
    "CALIBRATION_FILE",
    "HISTORY_FILE",
    "CalibrationMixin",
    "ReferenceWizard",
    "draw_calibration_dock",
    "draw_reference_buttons",
    "load_steps",
]
