"""User-entered and FCS-derived reference fits for setup quality and cross-day monitoring."""

import math
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from chisurf.plugins.core.acq.live.reference_history import ReferenceHistory, ReferenceHistoryError

REFERENCE_DYES = [
    ("Rh110", "Rhodamine 110 (Rh110)"),
    ("Rh6G", "Rhodamine 6G (Rh6G)"),
    ("Atto488", "ATTO 488 (COOH)"),
    ("Fluorescein", "Fluorescein (FITC)"),
    ("Alexa647", "Alexa Fluor 647 (AF647)"),
    ("Cy5", "Cyanine 5 (Cy5)"),
]

DYE_D25_UM2_S = {
    "Rh110": 470.0,
    "Rhodamine 110": 470.0,
    "Rh6G": 414.0,
    "Rhodamine 6G": 414.0,
    "Atto488": 400.0,
    "ATTO 488 (COOH)": 400.0,
    "Fluorescein": 425.0,
    "Alexa647": 330.0,
    "Alexa Fluor 647": 330.0,
    "Cy5": 360.0,
}


def compute_confocal_parameters(
    dye: str, temp_c: float, tau_d_ms: float, s: float
) -> tuple[float, float, float]:
    """Compute (D in µm²/s, w0 in nm, V_eff in fL) for a known dye diffusion and FCS fit."""
    d25 = DYE_D25_UM2_S.get(dye, 430.0)
    T_K = float(temp_c) + 273.15
    T_ref = 298.15
    try:
        from chisurf.core.fluorescence import diffusion

        eta_ref = diffusion.water_viscosity(T_ref)
        eta_T = diffusion.water_viscosity(T_K)
        D_T = d25 * (T_K / T_ref) * (eta_ref / eta_T)
    except Exception:
        D_T = d25 * (T_K / T_ref)

    if tau_d_ms <= 0 or not math.isfinite(tau_d_ms):
        return D_T, float("nan"), float("nan")

    # tau_D = w0^2 / (4 D)  =>  w0 = sqrt(4 * D * tau_D)
    tau_s = float(tau_d_ms) * 1e-3
    w0_um = math.sqrt(4.0 * D_T * tau_s)
    w0_nm = w0_um * 1e3

    # V_eff = pi^(3/2) * s * w0^3 (w0 in um gives V_eff directly in um^3 = fL)
    s_val = max(0.1, float(s))
    v_eff_fl = (math.pi**1.5) * s_val * (w0_um**3)
    return D_T, w0_nm, v_eff_fl


def _dotted(record: dict, path: str):
    """``a.b.c`` in nested dicts; None where a part is missing."""
    value: Any = record
    for part in str(path).split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value


def spc_times(series: dict):
    """A series' run times as Unix seconds (None where a time is missing or unreadable)."""
    out: list[float | None] = []
    for t in series.get("times") or []:
        try:
            dt = datetime.fromisoformat(str(t))
            out.append((dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp())
        except ValueError:
            out.append(None)
    return out


def spc_days(series: dict):
    """The runs' days since the first (the run number where a time is missing)."""
    import numpy as np

    t = spc_times(series)
    if not t or any(v is None for v in t):
        return np.arange(1, series["n"] + 1, dtype=float)
    return (np.asarray(t, float) - t[0]) / 86400.0


def _per(record: dict, metric: dict):
    """The metric's value of a record: its field, divided by its ``per`` field when it has one
    (brightness per uW); None where either is missing or the divisor is not positive."""
    value = _dotted(record, metric["field"])
    if metric.get("per") and value is not None:
        div = _dotted(record, metric["per"])
        if not isinstance(div, (int, float)) or not div > 0:
            return None
        value = float(value) / float(div)
    return value


class SetupQualityModel:
    #: the control charts and their table as last computed (:meth:`spc_series`, :meth:`spc_rows`)
    _spc_value: list[dict]
    _spc_rows_value: list[dict]

    def __init__(self, model):
        self.model = model
        self.dye = "Rh110"
        self.temperature_c = 22.0
        self.lifetime_ns = "4.0"
        self.diffusion_ms = ""
        self.brightness_khz = ""
        self.cpm_total_khz = ""
        self.kappa_s = 5.0
        self.laser_nm = self.power_uw = self.optics = self.detector = ""
        self.excitation = "cw"
        self.rep_rate_mhz = self.file = self.fit_notes = ""
        self.message = ""
        self._rows_cache_key = None
        self._rows_cache = None
        #: the process control: its series of the last table draw, and the row picked for a chart
        self._spc_cache: list[dict] = []
        self.spc_selected: str | None = None

    @property
    def simulated(self):
        return self.model.source_kind == "simulator" or self.model.simulation_connected

    @property
    def history(self):
        # Settings can redirect output_dir while the simulated rig remains attached, and the
        # photon simulator can run without a rig. Keep simulation in a separate namespace in
        # either case, independently of the directory name or how it was chosen.
        filename = (
            "setup-reference-history-simulation.json"
            if self.simulated
            else "setup-reference-history.json"
        )
        return ReferenceHistory(Path(self.model.output_dir) / filename)

    def pull_from_live_fcs(self, fcs_data: dict | None = None) -> bool:
        """Populate setup quality parameters from live FCS analysis results."""
        if not fcs_data:
            return False
        tau_d_s = fcs_data.get("tau_d_s")
        if tau_d_s and tau_d_s > 0:
            self.diffusion_ms = f"{tau_d_s * 1e3:.3f}"
        s = fcs_data.get("s")
        if s and s > 0:
            self.kappa_s = float(s)
        cpm_b = fcs_data.get("cpm_bright")
        if cpm_b and cpm_b > 0:
            self.brightness_khz = f"{cpm_b:.2f}"
        cpm_t = fcs_data.get("cpm_total")
        if cpm_t and cpm_t > 0:
            self.cpm_total_khz = f"{cpm_t:.2f}"
        if hasattr(self.model, "laser_effective_wavelength"):
            self.laser_nm = str(getattr(self.model, "laser_effective_wavelength", "488"))
        return True

    def save_reference(self):
        try:
            lifetime = float(self.lifetime_ns) if self.lifetime_ns else 4.0
            if not math.isfinite(lifetime) or lifetime <= 0:
                raise ValueError("Lifetime must be positive and finite")
            tau_diff_s = float(self.diffusion_ms) / 1000.0 if self.diffusion_ms else float("nan")
            brightness_cps = (
                float(self.brightness_khz) * 1000.0 if self.brightness_khz else float("nan")
            )
            if not math.isfinite(tau_diff_s) or tau_diff_s <= 0:
                raise ValueError("Diffusion time must be positive and finite")
            if not math.isfinite(brightness_cps) or brightness_cps <= 0:
                raise ValueError("Brightness must be positive and finite")

            _, w0_nm, v_eff_fl = compute_confocal_parameters(
                self.dye, self.temperature_c, float(self.diffusion_ms), self.kappa_s
            )

            cpm_tot_khz = (
                float(self.cpm_total_khz) if self.cpm_total_khz else float(self.brightness_khz)
            )
            self.history.add(
                timestamp_utc=datetime.now(timezone.utc),
                dye=self.dye,
                laser_nm=float(self.laser_nm or 488.0),
                power_uw=float(self.power_uw or 5.0),
                power_verified=False,
                excitation_mode=self.excitation,
                rep_rate_mhz=None if self.excitation == "cw" else float(self.rep_rate_mhz or 20.0),
                optical_configuration=self.optics or "confocal",
                detector=self.detector or "det0",
                tau_diff_s=tau_diff_s,
                brightness_cps=brightness_cps,
                provenance={
                    "lifetime_ns": lifetime,
                    "file": self.file,
                    "fit_notes": self.fit_notes,
                    "timestamp_kind": "entry_time",
                    "measurement_time": None,
                    "w0_nm": w0_nm,
                    "v_eff_fl": v_eff_fl,
                    "kappa_s": self.kappa_s,
                    "cpm_total_khz": cpm_tot_khz,
                },
            )
        except (ValueError, ReferenceHistoryError, OSError) as exc:
            self.message = str(exc)
            return False
        self.message = "Reference saved; setup quality record updated."
        self._rows_cache_key = None
        return True

    def check_quality_bounds(self) -> tuple[bool, str]:
        """Verify whether setup metrics across days have exceeded maintenance bounds."""
        records = self.history.records()
        if not records:
            return False, ""
        for dye in ("Rh110", "Alexa647", self.dye):
            matches = [r for r in records if r.get("dye") == dye]
            if len(matches) >= 2:
                latest = matches[-1]
                prev = matches[:-1]
                base_cpm = statistics.median(r.get("brightness_cps", 0) for r in prev)
                cur_cpm = latest.get("brightness_cps", 0)
                if base_cpm > 0 and cur_cpm < 0.80 * base_cpm:
                    pct = (1.0 - cur_cpm / base_cpm) * 100.0
                    return True, f"{dye} brightness dropped {pct:.1f}% below baseline."
                verdict = self.history.evaluate(latest)
                if verdict.get("status") == "recommend_inspection":
                    return True, f"{dye} out of established bounds."
        return False, ""

    def quality_rows(self):
        history = self.history
        path = Path(self.model.output_dir) / (
            "setup-reference-history-simulation.json"
            if self.simulated
            else "setup-reference-history.json"
        )
        try:
            stat = path.stat()
            key = (path, stat.st_ino, stat.st_mtime_ns, stat.st_size)
        except FileNotFoundError:
            key = (path, None)
        if key == self._rows_cache_key:
            return [dict(row) for row in self._rows_cache]
        records = history.records()
        rows = []
        for dye in ("Rh110", "Alexa647"):
            matches = [r for r in records if r["dye"] == dye]
            if not matches:
                rows.extend(
                    {"dye": dye, "metric": metric, "value": "—", "status": "missing"}
                    for metric in ("Lifetime", "Diffusion time", "Brightness")
                )
                continue
            record = matches[-1]
            verdict = history.evaluate(record)
            checks = {check["metric"]: check for check in verdict["checks"]}

            def metric_status(metric):
                check = checks.get(metric)
                if check is not None:
                    return (
                        "within_reference" if check["level"] == "within" else "recommend_inspection"
                    )
                if verdict["status"] in ("within_reference", "recommend_inspection"):
                    return "no_bounds"
                return verdict["status"]

            rows.extend(
                [
                    {
                        "dye": dye,
                        "metric": "Lifetime",
                        "value": record["provenance"].get("lifetime_ns", "—"),
                        "status": "no_verdict",
                    },
                    {
                        "dye": dye,
                        "metric": "Diffusion time",
                        "value": record["tau_diff_s"] * 1000,
                        "status": metric_status("tau_diff_s"),
                    },
                    {
                        "dye": dye,
                        "metric": "Brightness",
                        "value": record["brightness_cps"] / 1000,
                        "status": metric_status("brightness_cps"),
                    },
                ]
            )
        self._rows_cache_key, self._rows_cache = key, rows
        return [dict(row) for row in rows]

    # -- statistical process control (live/spc.py, gui/quality_control.json) ---------------------
    def spc_series(self) -> list[dict]:
        """One control chart per tracked quantity and dye (Setup quality references) or step
        (the daily references): its values over the references, times, and the assessment.
        Computed again only when one of its files changed (a frame draws, it does not compute)."""
        from chisurf.plugins.core.acq.live.file_cache import stamp

        key = (
            str(self.history.path),
            stamp(self.history.path),
            stamp(Path(self.model.output_dir) / "calibration" / "reference_history.jsonl"),
            stamp(Path(__file__).parent / "quality_control.json"),
        )
        cached = getattr(self, "_spc_key", None)
        if cached == key and getattr(self, "_spc_value", None) is not None:
            return self._spc_value
        self._spc_value = self._spc_series_now()
        self._spc_key = key
        return self._spc_value

    def _spc_series_now(self) -> list[dict]:
        import json as _json

        from chisurf.plugins.core.acq.live.spc import assess

        try:
            config = _json.loads(
                (Path(__file__).parent / "quality_control.json").read_text(encoding="utf-8")
            )
        except (OSError, ValueError):
            return []
        setup_records = self.history.records()
        daily = self._daily_references()
        out = []
        for metric in config.get("metrics") or []:
            if metric.get("source") == "setup":
                groups: dict[str, list[dict]] = {}
                for r in setup_records:
                    groups.setdefault(str(r.get("dye", "")), []).append(r)
                time_key = "timestamp_utc"
            elif metric.get("values"):  # one series per matched item: every IRF, every detector
                import fnmatch
                import re

                pattern = str(metric["values"])
                rx = re.compile("^" + re.escape(pattern).replace(r"\*", "(.*)") + "$")
                groups = {}
                for r in daily:
                    if r.get("step") != metric.get("step"):
                        continue
                    for key, value in (r.get("values") or {}).items():
                        if fnmatch.fnmatchcase(key, pattern):
                            m = rx.match(key)
                            item = (m.group(1) if m and m.groups() else "") or metric.get(
                                "step", ""
                            )
                            groups.setdefault(item, []).append(
                                {"time": r.get("time", ""), "_v": value}
                            )
                metric = {**metric, "field": "_v"}
                time_key = "time"
            else:
                step = metric.get("step", "")
                groups = {
                    (step if step != "*" else "all runs"): [
                        r for r in daily if step == "*" or r.get("step") == step
                    ]
                }
                time_key = "time"
            for group, records in groups.items():
                pairs = [(r.get(time_key, ""), _per(r, metric)) for r in records]
                pairs = [
                    (t, float(v) * float(metric.get("scale", 1.0)))
                    for t, v in pairs
                    if isinstance(v, (int, float)) and math.isfinite(v)
                ]
                if not pairs:
                    continue
                values = [v for _, v in pairs]
                lsl, usl = self._spec(metric, values, int(config.get("baseline_n", 8)))
                a = assess(
                    values,
                    baseline_n=int(config.get("baseline_n", 8)),
                    min_n=int(config.get("min_n", 5)),
                    lsl=lsl,
                    usl=usl,
                )
                out.append(
                    {
                        "id": f"{metric['id']}:{group}",
                        "label": metric["label"],
                        "group": group,
                        "unit": metric.get("unit", ""),
                        "times": [t for t, _ in pairs],
                        **a,
                    }
                )
        return out

    @staticmethod
    def _spec(metric: dict, values: list[float], baseline_n: int) -> tuple:
        if metric.get("spec"):
            lo, hi = metric["spec"]
            return lo, hi
        if metric.get("spec_rel"):
            centre = statistics.fmean(values[: max(1, min(baseline_n, len(values) - 1))])
            lo, hi = metric["spec_rel"]
            return (None if lo is None else lo * centre), (None if hi is None else hi * centre)
        return None, None

    def _daily_references(self) -> list[dict]:
        """The Standard mode's finished references (``calibration/reference_history.jsonl``)."""
        import json as _json

        from chisurf.plugins.core.acq.live.file_cache import read_json_lines

        path = Path(self.model.output_dir) / "calibration" / "reference_history.jsonl"
        return [
            r
            for r in read_json_lines(path)
            if r.get("step") and not r.get("stopped") and not r.get("override")
        ]

    def spc_preview(self, record):
        """The hovered row's series (x: reference number, y: value), the table's tooltip plot."""
        series = next(
            (s for s in self._spc_cache or [] if s["id"] == (record or {}).get("id")), None
        )
        if series is None or not series["n"]:
            return None
        import numpy as np

        return (spc_days(series), np.asarray(series["values"], float))

    def select_spc(self, record) -> None:
        if isinstance(record, dict) and record.get("id"):
            self.spc_selected = record["id"]

    def spc_rows(self) -> list[dict]:
        """The control charts as a table: metric, dye or step, n, centre line, sigma, latest,
        z, Cpk, the rules the latest reference breaks, the light."""
        rows = []
        self._spc_cache = self.spc_series()
        key = (id(self._spc_cache), getattr(self, "spc_selected", None))
        if getattr(self, "_rows_key", None) == key:
            return self._spc_rows_value
        if not getattr(self, "spc_selected", None) and self._spc_cache:
            worst = {"red": 0, "yellow": 1, "green": 2, "grey": 3}
            self.spc_selected = min(self._spc_cache, key=lambda x: worst.get(x["level"], 4))["id"]
        worst_first = {"red": 0, "yellow": 1, "grey": 2, "green": 3}
        for s in sorted(self._spc_cache, key=lambda x: worst_first.get(x["level"], 4)):

            def f(v, fmt="{:.3g}"):
                return (
                    "—"
                    if v is None or (isinstance(v, float) and not math.isfinite(v))
                    else fmt.format(v)
                )

            last = str((s.get("times") or [""])[-1])
            try:
                when = datetime.fromisoformat(last).strftime("%d %b")
            except ValueError:
                when = last[:10]
            rows.append(
                {
                    "id": s["id"],
                    "selected": s["id"] == getattr(self, "spc_selected", None),
                    "when": when,
                    "metric": s["label"] + (f" ({s['unit']})" if s["unit"] else ""),
                    "group": s["group"],
                    "n": s["n"],
                    "cl": f(s["cl"]),
                    "sigma": f(s["sigma"]),
                    "last": f(s["last"]),
                    "z": f(s["z"], "{:+.1f}"),
                    "cpk": f(s["cpk"], "{:.2f}"),
                    "status": s["level"],
                    "why": s["why"]
                    + (f" -- last run {last[:16].replace('T', ' ')}" if last else ""),
                }
            )
        self._rows_key, self._spc_rows_value = (
            (id(self._spc_cache), getattr(self, "spc_selected", None)),
            rows,
        )
        return rows

    def table_rows(self) -> list[dict]:
        """One row per reference dye: its latest saved reference and the verdict against the
        dye's history (Rh110 and Alexa647 always listed; another dye once it has a record)."""
        records = self.history.records()
        dyes = ["Rh110", "Alexa647"] + sorted(
            {r.get("dye", "") for r in records} - {"Rh110", "Alexa647", ""}
        )
        rows = []
        for dye in dyes:
            matches = [r for r in records if r.get("dye") == dye]
            if not matches:
                rows.append(
                    {
                        "dye": dye,
                        "lifetime_ns": None,
                        "tau_d_ms": None,
                        "cpm_khz": None,
                        "w0_nm": None,
                        "n": 0,
                        "status": "no reference",
                    }
                )
                continue
            r = matches[-1]
            prov = r.get("provenance") or {}
            verdict = self.history.evaluate(r).get("status", "")
            status = {"within_reference": "within", "recommend_inspection": "inspect"}.get(
                verdict, "first" if len(matches) < 2 else verdict.replace("_", " ")
            )
            rows.append(
                {
                    "dye": dye,
                    "lifetime_ns": prov.get("lifetime_ns"),
                    "tau_d_ms": r.get("tau_diff_s", 0) * 1e3,
                    "cpm_khz": r.get("brightness_cps", 0) / 1e3,
                    "w0_nm": prov.get("w0_nm"),
                    "n": len(matches),
                    "status": status,
                    "when": (r.get("timestamp_utc") or "")[:10],
                }
            )
        return rows

    def history_graph_data(self):
        """Extract historical calibration metrics across dates for plotting."""
        records = self.history.records()
        dates, cpm_bright, v_eff, dyes = [], [], [], []
        for i, r in enumerate(records):
            ts = r.get("timestamp_utc", "")[:10]
            dates.append(f"{ts} (#{i + 1})")
            cpm_bright.append(r.get("brightness_cps", 0) / 1000.0)
            prov = r.get("provenance", {})
            v = prov.get("v_eff_fl")
            if v is None:
                tau_ms = r.get("tau_diff_s", 0) * 1000.0
                _, _, v = compute_confocal_parameters(r.get("dye", "Rh110"), 22.0, tau_ms, 5.0)
            v_eff.append(float(v) if v is not None and math.isfinite(v) else 0.0)
            dyes.append(r.get("dye", ""))
        return dates, cpm_bright, v_eff, dyes
