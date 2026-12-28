"""IRF extraction workflow and plot data, independent of any GUI toolkit.

The tool extracts an IRF from what it is given -- a fluorescence decay (blind), a reference dye of
known lifetime, a scatter, or the photons outside the bursts -- with
:mod:`..core.extraction`, the implementation Burst MLE and Burst IRF & Background call too. A
tool that took its IRF from here hands its histograms over (:meth:`IRFViewModel.receive_source`),
so this window shows and tunes the same extraction.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from chisurf.core.support.i18n import tr

from ..api.models import IRFEstimationResult, IRFEstimationSettings
from ..core.estimation import estimate_irf

#: Where the IRF is taken from, as the Source field offers them.
SOURCES = [
    ("blind", "Blind"),
    ("reference", "Reference dye"),
    ("scatter", "Scattered light"),
    ("non_burst", "Non-burst"),
]


def reference_dye_remarks(info: dict) -> list[str]:
    """What the user should know about a reference dye's response (*info* of
    :func:`..core.extraction.irf_from_reference`): an initial anisotropy taken from the data, and
    a dye that is not described. Shown here and by Burst MLE."""
    from ..core.extraction import R0, REFERENCE_POOR_CHI2R

    remarks = []
    if info.get("r0_from_data"):
        remarks.append(
            str(
                tr(
                    "The dye is described clearly better with an initial anisotropy r0 of {r0:.2f} "
                    "than with {ideal:.2f}; {r0:.2f} is used."
                )
            ).format(r0=float(info["r0"]), ideal=R0)
        )
    chi2r = info.get("fit_chi2r")
    if chi2r is not None and chi2r > REFERENCE_POOR_CHI2R:
        remarks.append(
            str(
                tr(
                    "The reference dye is not described by one lifetime and one rotation "
                    "(χ²ᵣ {chi2r:.1f}), so the IRF and the lifetimes fitted with it are uncertain. "
                    "Check the G factor, or measure the IRF with a scatterer on the same setup."
                )
            ).format(chi2r=float(chi2r))
        )
    elif info.get("width_at_limit"):
        remarks.append(
            str(
                tr(
                    "The VV and VH detectors seem to respond with very different widths, so the "
                    "rotation of the dye is uncertain. Compare the IRF with a scatterer measured on "
                    "the same setup."
                )
            )
        )
    return remarks


PROMPT_MODELS = [("gaussian", "Gaussian"), ("skewed", "Skewed"), ("experimental", "Measured")]


class IRFViewModel:
    def __init__(self):
        self.dt = 1.0
        self.max_lifetimes = 3
        self.rl_iterations = 500
        self.regularization = 3
        self.manual_background = 0.0
        self.use_range_selection = False
        self.range_bounds = [0.0, 100.0]
        self.auto_update_enabled = False
        self.decay_data_original = None
        self.channel_axis = None
        self.result = None
        self.current_file_path = None
        self.current_dataset = None
        self.source_text = "No data loaded"
        self.status = "Pick a decay in the Input section, or load the example."
        #: Where the IRF goes back to (a tool that opened this window with its source, Burst
        #: MLE): ``reply(irf, text, inputs)`` after each estimate the user makes here.
        self.reply = None
        #: The automatic estimate on receiving a source is not the user's: it is not sent back.
        self.reply_armed = False
        #: Simple: the source and the estimate; Advanced: every setting of the extraction.
        self.advanced = False
        #: The IRF's time shifts against the reference dye, VV and VH in bins (as the tool that
        #: opened this window calibrated them); changed here, they go back with the IRF.
        self.shift_vv = 0.0
        self.shift_vh = 0.0
        self.received_shifts = None
        self.shift_text = ""
        #: What the decay is (:data:`SOURCES`): the extraction that runs on it.
        self.source = "blind"
        #: The data holds two halves, VV then VH (a reference dye's rotation is read from them).
        self.vv_vh = False
        #: Reference dye: its lifetime (0: fitted to its tail) and the listed one the fit is
        #: checked against; its rotational correlation time (0: from the two polarisations).
        self.reference_tau_ns = 0.0
        self.listed_tau_ns = 4.0
        self.reference_rho_ns = 0.0
        #: Its initial anisotropy (0: the ideal 0.38, or from the data when it fits badly at G).
        self.reference_r0 = 0.0
        #: How the given lifetime was decided (the source line says it as the sender did).
        self.reference_tau_how = "given"
        self.dye = ""
        #: The measurement(s) the received source is of (its source line names them).
        self.source_name = ""
        #: Photons outside the bursts: the pulse fitted to the prompt.
        self.irf_model = "gaussian"
        #: ``[start, stop)`` bins of the detector's gate in each half (``None``: all of it).
        self.gate = None
        #: A scatter's buffer, counts on the same bins at the scatter's time (``None``: the floor).
        self.buffer = None
        #: The extraction of the last estimate (:class:`..core.extraction.IrfResult`).
        self.extraction = None
        #: The reference dye fitted with the extracted IRF and the burst model, its lifetime
        #: fixed (:func:`..core.extraction.reference_fit`): the Reference fit view.
        self.reference_fit = None
        #: The detector's polarisation factors as the tool that opened this window has them
        #: (``None``: G fitted to the reference).
        self.g_factor = None
        self.l1 = 0.0
        self.l2 = 0.0

    @property
    def has_shifts(self) -> bool:
        """Whether the tool that opened this window calibrated the IRF's time shifts."""
        return self.received_shifts is not None

    def source_choices(self):
        """(value, label) pairs of the Source field."""
        return list(SOURCES)

    def irf_model_choices(self):
        """(value, label) pairs of the IRF model field."""
        return list(PROMPT_MODELS)

    @property
    def decay_data(self):
        if self.decay_data_original is None:
            return None
        return np.maximum(self.decay_data_original - self.manual_background, 0.0)

    @property
    def irf_data(self):
        return np.asarray(self.result.irf) if self.result is not None else None

    def set_bin_width(self, value):
        """Recalibrate time units without changing the estimated per-channel IRF."""
        value = float(value)
        if not np.isfinite(value) or value <= 0:
            raise ValueError("Bin width must be finite and positive.")
        self.dt = value
        if self.channel_axis is not None:
            self.channel_axis = self.channel_axis[0] + np.arange(len(self.channel_axis)) * value
        if self.result is not None:
            ratio = value / self.result.dt
            self.result.lifetime_ns *= ratio
            self.result.decay_rate_ns /= ratio
            self.result.lifetimes_ns = [tau * ratio for tau in self.result.lifetimes_ns]
            self.result.params["k_per_ns"] /= ratio
            self.result.dt = value
            self.result.time_axis = (np.arange(len(self.result.irf)) * value).tolist()

    def time_axis_text(self):
        """The status line's time-axis label: range, span, bin width and channel count."""
        axis = self.channel_axis
        if axis is None or len(axis) < 2:
            return "Time axis: Not available"
        lo, hi = float(np.min(axis)), float(np.max(axis))
        return f"Time: {lo:.2f} to {hi:.2f} ns (\u0394 = {hi - lo:.2f} ns, dt = {self.dt:.4f} ns, {len(axis)} pts)"

    def pulses_ns(self) -> list[float]:
        """The times of the pulses a blind estimate met; it describes the highest of them."""
        if self.result is None or self.source != "blind":
            return []
        if self.extraction is None:
            return list(self.result.pulses_ns)
        halves = self.extraction.info.get("pulses_bins") or [[]]
        return [pulse * self.dt for pulse in max(halves, key=len)]

    def result_rows(self):
        """``(label, text)`` of the results panel, ``N/A`` before an estimate."""
        r = self.result
        x = self.extraction
        if self.source != "blind":
            info = x.info if x is not None else {}
            kind = dict(SOURCES)[self.source] + (f", {self.dye}" if self.dye else "")
            rows = [
                (
                    "Source",
                    "N/A" if x is None else f"{kind}: {self.source_name or self.source_text}",
                )
            ]
            if self.source == "reference":
                rows.append(
                    (
                        "Dye lifetime",
                        "N/A" if x is None else f"{info['tau_ns']:.3f} ns ({info['tau_how']})",
                    )
                )
                rho = info.get("rho_ns")
                rows.append(
                    (
                        "Rotation (ρ)",
                        "N/A"
                        if x is None
                        else ("none" if rho is None else f"{rho:.3f} ns (r0 {info['r0']:.2f})"),
                    )
                )
            rows.append(
                ("IRF counts", "N/A" if x is None else " | ".join(f"{c:.0f}" for c in x.counts))
            )
            if self.received_shifts is not None:
                rows.append(
                    ("Time shift", f"VV {self.shift_vv:+.2f} | VH {self.shift_vh:+.2f} bins")
                )
            return rows
        from chisurf.core.fluorescence.tcspc.blind_irf import lifetime_text

        taus = [] if r is None else (r.lifetimes_ns or [r.lifetime_ns])
        rates = " + ".join(f"{1.0 / tau:.4f}" for tau in taus)
        return [
            (
                "Lifetime (\u03c4)",
                "N/A" if r is None else lifetime_text(taus, r.fractions or [1.0]),
            ),
            ("Decay Rate (k)", "N/A" if r is None else f"{rates} ns\u207b\u00b9"),
            ("Amplitude (A)", "N/A" if r is None else f"{r.amplitude:.2f}"),
            ("Offset (C)", "N/A" if r is None else f"{r.offset:.2f}"),
        ]

    def settings(self, quick=False):
        return IRFEstimationSettings(
            max_lifetimes=int(self.max_lifetimes),
            rl_iterations=50 if quick else int(self.rl_iterations),
            regularization=int(self.regularization),
            manual_background=float(self.manual_background),
            use_range_selection=self.use_range_selection,
            range_bounds=list(self.range_bounds),
        )

    def load_data(self, values, dt=1.0, time_axis=None, source="Dataset"):
        values = np.asarray(values, dtype=float)
        if values.ndim == 2 and values.shape[1] >= 2:
            time_axis, values = values[:, 0], values[:, 1]
        if values.ndim != 1 or len(values) < 2 or not np.isfinite(values).all():
            raise ValueError("Expected at least two finite intensity samples.")
        if time_axis is None:
            time_axis = np.arange(len(values)) * float(dt)
        axis = np.asarray(time_axis, dtype=float)
        if axis.shape != values.shape or not np.isfinite(axis).all() or np.any(np.diff(axis) <= 0):
            raise ValueError("Time values must be finite and strictly increasing.")
        self.dt = float(np.mean(np.diff(axis)))
        if self.dt <= 0:
            raise ValueError("Bin width must be positive.")
        self.decay_data_original = values.copy()
        self.channel_axis = axis.copy()
        self.source_name = ""
        self.result = None
        self.range_bounds = [0.0, float(len(values) - 1)]
        self.status = f"Loaded {len(values)} channels."

    def load_example(self) -> None:
        """The demo affordance: the seeded VV/VH decay, loaded and estimated."""
        from chisurf.plugins.fluorescence_decay.irf_estimator.demo import load_into

        load_into(self)

    def load_file(self, path):
        from ..backend.services import load_decay_handler

        response = load_decay_handler(str(path))
        if not response["ok"]:
            raise ValueError(response["error"])
        data = response["result"]
        values = data["intensity"]
        self.load_data(values, dt=data["dt"], source=Path(path).name)
        self.current_file_path = str(path)
        # the name only: a whole folder path wraps over four lines of the narrow dock, and the
        # scroll bar it causes moves every caption above its field
        self.source_text = Path(path).name
        self.manual_background = 0.0

    def load_dataset(self, dataset: Any):
        if hasattr(dataset, "x") and hasattr(dataset, "y"):
            self.load_data(
                dataset.y, time_axis=dataset.x, source=getattr(dataset, "name", "Dataset")
            )
        elif hasattr(dataset, "data"):
            self.load_data(
                dataset.data,
                dt=getattr(dataset, "dt", 1.0),
                source=getattr(dataset, "name", "Dataset"),
            )
        else:
            raise ValueError("Dataset needs x/y or data arrays.")
        self.current_dataset = dataset
        self.current_file_path = getattr(dataset, "filename", None)
        experiment = getattr(dataset, "experiment", None)
        experiment = getattr(experiment, "name", "Uncategorized") if experiment else "Uncategorized"
        self.source_text = f"Dataset: {experiment} - {getattr(dataset, 'name', 'Unnamed')}"

    def estimate(self, quick=False):
        if self.decay_data_original is None:
            raise ValueError("Load a decay before estimating an IRF.")
        self.take(self.compute(quick))
        self.status = "IRF estimation completed."
        return self.result

    def take(self, result):
        """Keep *result* of :meth:`compute` as the estimate shown, saved and transferred; an
        estimate the user made goes back to the tool that opened this window (:attr:`reply`)."""
        self.result = result
        self.extraction = getattr(result, "extraction", None)
        self.reference_fit = getattr(result, "reference_fit", None)
        if self.reply is not None and self.reply_armed:
            self.send_back()
        self.reply_armed = True

    def send_back(self) -> bool:
        """Give the current IRF to the tool that opened this window (``reply``)."""
        if self.reply is None or self.result is None:
            return False
        x = self.extraction
        text = x.text if x is not None else "blind estimate"
        parts = self.halves()
        inputs = {
            "kind": self.source,
            "vv": parts[0],
            "vh": parts[-1],
            "dt_ns": self.dt,
            "window": self.gate,
            "name": self.source_name,
            "dye": self.dye,
            "listed_tau_ns": self.listed_tau_ns,
            "tau_ns": self.reference_tau_ns,
            "rho_ns": self.reference_rho_ns,
            "r0": self.reference_r0,
            "model": self.irf_model,
            "buffer": self.buffer,
        }
        shifts = (float(self.shift_vv), float(self.shift_vh))
        if self.received_shifts is not None and shifts != self.received_shifts:
            inputs["shifts"] = shifts  # set here: they replace the calibrated ones
        self.reply(np.asarray(self.result.irf, dtype=float), text, inputs)
        self.status = "IRF sent back to Burst MLE."
        return True

    def halves(self):
        """The loaded data as its polarisations: VV and VH, or the one curve."""
        data = np.asarray(self.decay_data_original, dtype=float)
        if self.vv_vh and data.size >= 2 and data.size % 2 == 0:
            return [data[: data.size // 2], data[data.size // 2 :]]
        return [data]

    def compute(self, quick=False):
        """The IRF of the loaded data by :attr:`source` (thread-safe: reads, never writes, the model).

        ``blind`` is the estimate with the parameters above; the others are
        :mod:`..core.extraction`, the IRF every consumer takes. Returns an :class:`~..api.models.IRFEstimationResult` (the IRF, both halves when
        the data has two) carrying the extraction as ``extraction``.
        """
        if self.source == "blind" and not self.vv_vh:
            # The counts as measured: the background is part of the estimate's model.
            return estimate_irf(
                self.decay_data_original.copy(),
                self.dt,
                self.settings(quick),
                self.channel_axis.copy(),
            )
        from ..core import extraction as X

        parts = self.halves()
        name = self.source_name or self.source_text or "the loaded data"
        if self.source == "reference":
            found = X.irf_from_reference(
                parts[0],
                parts[1] if len(parts) > 1 else None,
                self.dt,
                tau_ns=float(self.reference_tau_ns) or None,
                listed_tau_ns=float(self.listed_tau_ns) or None,
                rho_ns=float(self.reference_rho_ns) or None,
                window=self.gate,
                name=name,
                dye=self.dye,
                r0=float(self.reference_r0) or X.R0,
                tau_how=self.reference_tau_how,
                g_factor=None if self.reference_r0 else self.g_factor,
                l1=float(self.l1),
                l2=float(self.l2),
            )
        elif self.source == "scatter":
            found = X.irf_from_scatter(parts, buffer=self.buffer, window=self.gate, name=name)
        elif self.source == "blind":  # VV | VH halves: the blind extraction every consumer calls
            found = X.irf_from_decay(parts, window=self.gate, name=name)
        elif self.source == "non_burst":
            found = X.irf_from_prompt(
                parts, model=self.irf_model, window=self.gate, baseline_quantile=0.2, name=name
            )
        else:
            raise ValueError(f"Unknown IRF source {self.source!r}.")
        tau = float(found.info.get("tau_ns") or 0.0)
        result = IRFEstimationResult(
            irf=np.hstack(found.halves).tolist(),
            params={"A": 0.0, "C": 0.0, "k": 0.0, "k_per_ns": 1.0 / tau if tau else 0.0},
            time_axis=(np.arange(len(found.irf)) * self.dt).tolist(),
            dt=self.dt,
            lifetime_ns=tau,
            decay_rate_ns=1.0 / tau if tau else 0.0,
            amplitude=0.0,
            offset=0.0,
        )
        result.extraction = found
        result.reference_fit = None
        if self.source == "reference" and any(np.any(h > 0) for h in found.halves):
            # the dye fitted with what it gave: the IRF, the listed lifetime fixed, the rotation
            # read from it, the detector's G / l1 / l2 -- what a burst fit takes for granted
            # the lifetime, rotation and r0 the IRF was deconvolved with: one description of the dye
            tau = float(found.info.get("tau_ns") or 0.0) or float(self.listed_tau_ns)
            two = len(parts) > 1
            result.reference_fit = X.reference_fit(
                parts,
                found.halves[: len(parts)],
                self.dt,
                tau_ns=tau,
                rho_ns=found.info.get("rho_ns") if two else None,
                r0=float(found.info.get("r0") or X.R0),
                g_factor=self.g_factor,
                l1=float(self.l1),
                l2=float(self.l2),
                window=self.gate,
                shifts=(float(self.shift_vv), float(self.shift_vh)),
            )
        return result

    def reference_fit_rows(self):
        """``(label, text)`` of the reference fit: chi-square, G, shifts, background."""
        fit = self.reference_fit
        if fit is None:
            return []
        rows = [("Reference fit χ²ᵣ", f"{fit.chi2r:.3f} (lifetime {fit.tau_ns:.2f} ns fixed)")]
        if self.vv_vh:
            g = f"{fit.g_factor:.3f}" + (" (fitted)" if self.g_factor is None else " (setup)")
            if self.g_factor is not None:
                g += f"; free: {fit.g_fitted:.3f}, χ²ᵣ {fit.chi2r_g_free:.3f}"
            rows.append(("G", g))
        rows.append(("Shift (fit)", f"VV {fit.shift_vv:+.2f} | VH {fit.shift_vh:+.2f} bins"))
        return rows

    def reference_remarks(self) -> list[str]:
        """Remarks on the reference dye under the results (:func:`reference_dye_remarks`)."""
        if self.source != "reference" or self.extraction is None:
            return []
        return reference_dye_remarks(self.extraction.info)

    def receive_source(self, payload: dict) -> None:
        """Take what another tool extracted its IRF from (Burst MLE's ``irf_inputs``): the same
        histograms, bin width, gate and source, so :meth:`estimate` gives the same IRF.

        ``kind`` (``reference`` / ``scatter`` / ``non_burst``), ``vv``, ``vh``, ``dt_ns``,
        ``window``; ``name``, ``dye``, ``listed_tau_ns``, ``model``, ``buffer`` where they apply.
        """
        vv = np.asarray(payload["vv"], dtype=float)
        vh = np.asarray(payload.get("vh", vv), dtype=float)
        dt = float(payload.get("dt_ns") or 1.0)
        self.load_data(np.hstack([vv, vh]), dt=dt, source=str(payload.get("name") or ""))
        self.vv_vh = True
        kind = str(payload.get("kind") or "reference")
        self.source = kind if kind in dict(SOURCES) else "reference"
        self.reply = payload.get("reply") if callable(payload.get("reply")) else None
        self.reply_armed = False
        shifts = payload.get("shifts")
        self.received_shifts = (float(shifts[0]), float(shifts[1])) if shifts is not None else None
        self.shift_vv, self.shift_vh = self.received_shifts or (0.0, 0.0)
        self.shift_text = str(payload.get("shift_text") or "")
        window = payload.get("window")
        self.gate = tuple(int(v) for v in window) if window is not None else None
        self.buffer = (
            [np.asarray(b, dtype=float) for b in payload["buffer"]]
            if payload.get("buffer")
            else None
        )
        self.dye = str(payload.get("dye") or "")
        self.source_name = str(payload.get("name") or "")
        self.listed_tau_ns = float(payload.get("listed_tau_ns") or self.listed_tau_ns)
        self.reference_tau_ns = float(payload.get("tau_ns") or 0.0)
        self.reference_rho_ns = float(payload.get("rho_ns") or 0.0)
        self.reference_r0 = float(payload.get("r0") or 0.0)
        self.reference_tau_how = str(payload.get("tau_how") or "given")
        g = payload.get("g_factor")
        self.g_factor = float(g) if g is not None else None
        self.l1, self.l2 = float(payload.get("l1") or 0.0), float(payload.get("l2") or 0.0)
        self.irf_model = str(payload.get("model") or self.irf_model)
        self.manual_background = 0.0
        self.current_file_path = None
        origin = str(payload.get("origin") or "Burst MLE")
        detector = payload.get("detector")
        self.source_text = f"{origin}{' ' + str(detector) if detector else ''}: {payload.get('name') or self.source}"
        self.status = f"Loaded the {dict(SOURCES)[self.source].lower()} of {origin}."

    #: The curve a residual is taken against, best first: the reference dye's fitted model,
    #: the blind estimate's forward model, the IRF itself (scatter, non-burst).
    RESIDUAL_MODELS = (
        "Reference fit",
        "IRF \u2297 Exp (Forward Model)",
        "Extracted IRF (scaled)",
        "Estimated IRF (scaled)",
    )

    def residual_series(self):
        """The weighted residuals of the plotted model against the data it describes, or ``None``.

        ``{"name", "model", "x", "y", "chi2r"}`` on :attr:`channel_axis`, NaN where the model
        does not describe the data (outside the fitted window, an IRF below one count). With a
        reference fit that fit's residuals, both polarisations (``(data - model) / sqrt(model)``,
        as :func:`..core.extraction.reference_fit` gives them); otherwise ``(data - model) /
        sqrt(max(model, 1))`` of the first of :attr:`RESIDUAL_MODELS` the plot shows.
        """
        if self.decay_data_original is None or self.result is None:
            return None
        axis = np.asarray(self.channel_axis, dtype=float)
        fit = self.reference_fit
        if fit is not None and np.size(fit.residuals) == axis.size:
            return {
                "name": "Reference fit",
                "model": "Reference fit",
                "x": axis,
                "y": np.asarray(fit.residuals, dtype=float),
                "chi2r": float(fit.chi2r),
            }
        curves = {c["name"]: c for c in self.plot_series()}
        name = next((n for n in self.RESIDUAL_MODELS if n in curves), None)
        if name is None:
            return None
        model = np.asarray(curves[name]["y"], dtype=float)
        data = np.asarray(self.decay_data_original, dtype=float)
        if model.size != data.size:
            return None
        usable = np.isfinite(model) & (model > 0.0)
        if self.use_range_selection:
            lower, upper = sorted(int(np.clip(b, 0, data.size - 1)) for b in self.range_bounds)
            inside = np.zeros(data.size, dtype=bool)
            inside[lower : upper + 1] = True
            usable &= inside
        wres = np.full(data.size, np.nan)
        wres[usable] = (data[usable] - model[usable]) / np.sqrt(np.maximum(model[usable], 1.0))
        shown = wres[usable]
        chi2r = float(np.mean(shown * shown)) if shown.size else float("nan")
        return {"name": f"Data \u2212 {name}", "model": name, "x": axis, "y": wres, "chi2r": chi2r}

    def plot_series(self):
        if self.decay_data_original is None:
            return []
        result = [{"name": "Measured Decay", "x": self.channel_axis, "y": self.decay_data_original}]
        fit = self.reference_fit
        if fit is not None and np.size(fit.model) == np.size(self.decay_data_original):
            # the model the reference dye was fitted with, over its fitted windows: what the
            # residuals above the plot are taken against
            model = np.asarray(fit.model, dtype=float)
            shown = np.where(np.isfinite(np.asarray(fit.residuals, dtype=float)), model, np.nan)
            result.append({"name": "Reference fit", "x": self.channel_axis, "y": shown})
        if self.manual_background > 0:
            result.append(
                {
                    "name": f"BG Corrected (BG={self.manual_background:.1f})",
                    "x": self.channel_axis,
                    "y": np.maximum(self.decay_data, 0.1),
                    "dashed": True,
                }
            )
        if self.result is not None:
            irf = np.asarray(self.result.irf)
            if self.source != "blind":
                # each half scaled to its data's peak, both on the loaded axis
                parts, out = self.halves(), []
                for data, part in zip(parts, np.split(irf, len(parts))):
                    out.append(
                        part * (float(data.max()) / float(part.max())) if part.max() > 0 else part
                    )
                scaled = np.hstack(out)
                result.append(
                    {
                        "name": "Extracted IRF (scaled)",
                        "x": self.channel_axis,
                        "y": np.where(scaled >= 1.0, scaled, np.nan),
                    }
                )
                return result
            maximum = float(irf.max())
            if maximum > 0:
                scaled = irf * float(self.decay_data.max()) / maximum
                # Below one count the scaled IRF is not drawn, so the log axis
                # is not stretched down to the deconvolution's vanishing tails.
                result.append(
                    {
                        "name": "Estimated IRF (scaled)",
                        "x": self.channel_axis,
                        "y": np.where(scaled >= 1.0, scaled, np.nan),
                    }
                )
            if self.result.model:
                result.append(
                    {
                        "name": "IRF \u2297 Exp (Forward Model)",
                        "x": self.channel_axis,
                        "y": np.array(self.result.model, dtype=float),
                        "dashed": True,
                    }
                )
        return result

    def save(self, path):
        if self.result is None:
            raise ValueError("Estimate an IRF before saving.")
        from ..backend.services import save_irf_handler

        response = save_irf_handler(str(path), self.result.irf, self.result.dt)
        if not response["ok"]:
            raise ValueError(response["error"])
        saved = response["result"]["path"]
        self.status = f"IRF saved to {saved}."
        return Path(saved)

    def transfer(self, sink=None):
        if self.result is None:
            raise ValueError("Estimate an IRF before transferring it.")
        from chisurf.core.data import DataCurve, ExperimentDataCurveGroup
        from chisurf.core.experiments.tcspc.reader import TCSPCReader
        from chisurf.emtk.datasets import register_dataset

        reader = TCSPCReader(
            dt=self.result.dt,
            rep_rate=10.0,
            is_vv_vh=True,
            g_factor=1.0,
            polarization="V",
            use_header=False,
            matrix_columns=(),
            rebin=(1, 1),
        )
        metadata = {
            "source": "irf_estimator",
            "dt": self.result.dt,
            "g_factor": 1.0,
            "polarization": "V",
        }
        curves = []
        for channel in ("VV", "VH"):
            curve = DataCurve(
                x=self.channel_axis.copy(),
                y=self.irf_data.copy(),
                name=f"Estimated IRF {channel}",
                load_filename_on_init=False,
            )
            curve.meta_data.update(metadata)
            curve.data_reader = reader
            curves.append(curve)
        group = ExperimentDataCurveGroup(curves)
        group.name = "Estimated IRF"
        group.meta_data.update(metadata)
        group.data_reader = reader
        (sink or register_dataset)(group)
        self.status = "Estimated IRF registered as a ChiSurf dataset."
        return group
