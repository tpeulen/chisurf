"""χ² against one parameter, drawn in immediate mode with ``emtk.implot`` (:mod:`..native`)."""

from __future__ import annotations

import re
import time

import numpy as np

import chisurf as cs
import chisurf.core.fitting
import chisurf.core.models
import chisurf.core.parameter
import chisurf.core.settings
import chisurf.core.support.decorators
from chisurf import typing
from chisurf.core.api.fitting_client import get_fitting_client
from chisurf.core.plotting import appearance
from chisurf.core.support.messages import plain_message
from chisurf.emtk.fit_pages.pages import native, plotbase

color_scheme = cs.core.settings.colors

#: The p-value thresholds (horizontal) and where the curve crosses them (vertical).
OVERLAY_COLOUR, CROSSING_COLOUR = (255, 128, 0), (0, 180, 0)
P_VALUE_LEVELS = (0.68, 0.95, 0.99)


def parse_p_values(text: str) -> tuple[float, ...]:
    """The p-value levels in *text*: valid values in input order, no repeats.

    Parameters
    ----------
    text : str
        Comma/space/semicolon separated numbers, optionally bracketed.

    Returns
    -------
    tuple of float
        The values in (0, 1); :data:`P_VALUE_LEVELS` when there are none.
    """
    levels: list[float] = []
    for token in re.split(r"[\s,;]+", str(text).strip("[](){} ")):
        if not token:
            continue
        try:
            value = float(token)
        except ValueError:
            continue
        if 0.0 < value < 1.0 and value not in levels:
            levels.append(value)
    return tuple(levels) if levels else P_VALUE_LEVELS


class ParameterScanPlot(plotbase.Plot):
    """χ² against one parameter, re-fitting the others at each step.

    The settings (``parameter_scan.settings.view.json``) choose the parameter,
    the relative scan range and steps, the p-value levels, and start a scan or
    an adaptive (smart) scan. A scan run as a server job is polled from the
    frame, so the window stays responsive while it runs.
    """

    name = "Parameter scan"
    settings_view = "parameter_scan.settings.view.json"

    def __init__(self, fit: cs.core.fitting.fit.FitGroup, *args, **kwargs):
        super().__init__(fit)
        self.model = fit.model
        self.data_x, self.data_y = None, None

        # Settings.
        self._parameter_names: list[str] = []
        self._parameter_name = ""
        self.scan_lower = 0.1
        self.scan_upper = 0.1
        self.scan_steps = 50
        self.p_values = ", ".join(f"{v:g}" for v in P_VALUE_LEVELS)
        self.bound_range = False
        #: ``(job_id, parameter)`` of a server scan being polled.
        self._job: tuple[str, cs.core.fitting.parameter.FittingParameter] | None = None
        self._next_poll = 0.0

        # One panel; its title is what the single-tab dock around it used to say.
        self.distribution_curve = native.Trace(
            "Data", colour=appearance.curve_color("data"), width=appearance.line_width()
        )
        #: The thresholds and their crossings of the last smart scan.
        self.overlays: list[native.Trace] = []
        self.distribution_plot = native.Panel(
            self._render,
            lambda: native.trace_series([self.distribution_curve]),
        )
        self.panel_items = [self.distribution_plot]
        self._fit_axes = False
        self.refresh_parameters()
        self._update_range()

    # -- page body ----------------------------------------------------------

    def emtk_draw(self, box) -> None:
        """The χ² surface; a running server scan is polled first."""
        self._poll_job()
        self.distribution_plot.draw()

    def _render(self, size) -> None:
        """The scan curve under the p-value thresholds and their crossings."""
        from emtk import implot

        if self._fit_axes:
            self._fit_axes = False  # a new scan: show all of it
            implot.set_next_axes_to_fit()
        with native.plot(
            "Chi2-Surface##chi2-surface", size, x_label=self._parameter_name, y_label="χ²ᵣ"
        ) as shown:
            if shown:
                native.draw([self.distribution_curve, *self.overlays])

    # -- settings -----------------------------------------------------------

    def parameter_names(self) -> list[str]:
        """The parameters that can be scanned."""
        return list(self._parameter_names)

    @property
    def parameter_name(self) -> str:
        """The parameter scanned."""
        return self._parameter_name

    @parameter_name.setter
    def parameter_name(self, value: str) -> None:
        self._parameter_name = str(value)
        self._update_range()
        self.update()

    def refresh_parameters(self) -> None:
        """Re-read the model's parameter names, keeping the selection if it is still there."""
        self._parameter_names = [
            str(n) for n in list(getattr(self.model, "parameter_names", []) or [])
        ]
        if self._parameter_name not in self._parameter_names:
            self._parameter_name = self._parameter_names[0] if self._parameter_names else ""
        update_plots = getattr(self.model, "update_plots", None)
        if callable(update_plots):
            update_plots()

    def _p_value_levels(self) -> typing.Tuple[float, ...]:
        """The p-value levels typed in the settings (the defaults when none is valid)."""
        levels = parse_p_values(self.p_values)
        if levels == P_VALUE_LEVELS:
            # nothing valid typed: show the levels that are used
            self.p_values = ", ".join(f"{v:g}" for v in levels)
        return levels

    def _update_range(self) -> None:
        """Set the relative scan range from the selected parameter's error estimate."""
        p = self.parameter
        if p is None or p.value is None:
            return
        v = float(p.value)
        if abs(v) < 1e-15:
            v = 1.0
        err = p.error_estimate
        if isinstance(err, float) and not np.isnan(err) and err > 0:
            rel_range = min(max(3.0 * err / abs(v), 0.05), 2.0)
        else:
            rel_range = 0.1
        self.scan_lower = rel_range
        self.scan_upper = rel_range

    @property
    def parameter(self) -> cs.core.fitting.parameter.FittingParameter | None:
        """The selected parameter object, or ``None``."""
        name = self._parameter_name
        if not name:
            return None
        try:
            # By the fit: the members of a global fit call a parameter alike.
            return self.fit.parameter_named(name)
        except (AttributeError, KeyError):
            return None

    def enabled(self, name: str) -> bool:
        """Whether a settings action is usable (none while a job scans or samples this fit)."""
        if name in ("scan_parameter", "smart_scan_parameter"):
            return self._job is None and self.parameter is not None and not self._in_use()
        return True

    def _in_use(self) -> bool:
        """Whether a job of the server moves this fit's parameters now."""
        from chisurf.server.services.fits import fit_in_use

        return bool(fit_in_use(self.fit))

    def get_settings_state(self) -> dict:
        """The settings, for the project file."""
        return {
            "parameter": self._parameter_name,
            "scan_lower": float(self.scan_lower),
            "scan_upper": float(self.scan_upper),
            "scan_steps": int(self.scan_steps),
            "p_values": str(self.p_values),
            "bound_range": bool(self.bound_range),
        }

    def set_settings_state(self, state: dict) -> None:
        """Restore :meth:`get_settings_state`."""
        if not isinstance(state, dict):
            return
        if state.get("parameter") in self._parameter_names:
            self._parameter_name = state["parameter"]
        for key, kind in (
            ("scan_lower", float),
            ("scan_upper", float),
            ("scan_steps", int),
            ("p_values", str),
            ("bound_range", bool),
        ):
            if key in state:
                setattr(self, key, kind(state[key]))
        self.update()

    # -- scans --------------------------------------------------------------

    def scan_parameter(self) -> None:
        """Scan the selected parameter over the scan range (a server job when one is available)."""
        p = self.parameter
        if p is None or p.value is None or self._in_use():
            return
        n_steps = int(self.scan_steps)
        value = float(p.value)
        # Relative to the size of the value; of one that is zero, absolute.
        size = abs(value) or 1.0
        scan_range = (
            value - float(self.scan_lower) * size,
            value + float(self.scan_upper) * size,
        )

        fc = get_fitting_client()
        if fc is not None:
            try:
                fit_uid = str(getattr(self.fit, "unique_identifier", "") or "")
                result = fc.start_parameter_scan(
                    parameter_name=self._parameter_name,
                    n_steps=n_steps,
                    scan_min=min(scan_range),
                    scan_max=max(scan_range),
                    fit_uid=fit_uid,
                )
                job_id = result.get("job_id")
                if job_id:
                    self._job = (job_id, p)
                    self.request_redraw()
                    return
            except Exception:
                pass
        try:
            self.fit.chi2_scan(parameter_name=p, scan_range=scan_range, n_steps=n_steps)
        except Exception as exc:
            cs.logging.warning(f"The scan of {p.name} failed: {plain_message(exc)}")
        self.update()

    def _poll_job(self) -> None:
        """Check a running server scan once (at most every 50 ms) and store its result."""
        if self._job is None:
            return
        now = time.monotonic()
        if now < self._next_poll:
            self.request_redraw()
            return
        self._next_poll = now + 0.05
        job_id, param = self._job
        fc = get_fitting_client()
        done = fc is None
        if fc is not None and not done:
            try:
                result = fc.parameter_scan_result(job_id)
                status = result.get("status", "")
                if status == "completed":
                    values = result.get("values", [])
                    chi2r = result.get("chi2r", result.get("chi2", []))
                    if values and chi2r:
                        self.fit.store_scan(param, values, chi2r)
                    done = True
                elif status in ("failed", "cancelled"):
                    done = True
            except Exception:
                done = True
        if done:
            self._job = None
            self.update()
        self.request_redraw()

    def smart_scan_parameter(self) -> None:
        """Walk out from the optimum until each p-value threshold is crossed."""
        p = self.parameter
        if p is None or p.value is None or self._in_use():
            return
        scan_range: tuple[float | None, float | None]
        if self.bound_range:
            value = float(p.value)
            size = abs(value) or 1.0
            scan_range = (
                value - float(self.scan_lower) * size,
                value + float(self.scan_upper) * size,
            )
        else:
            scan_range = (None, None)

        p_value_levels = self._p_value_levels()
        try:
            result = self.fit.adaptive_chi2_scan(
                parameter_name=p,
                scan_range=scan_range,
                p_value=max(p_value_levels),
                max_points_per_side=int(self.scan_steps),
            )
            result["confidence_intervals"] = (
                cs.core.fitting.support_plane.confidence_intervals_from_scan_result(
                    result,
                    p_values=p_value_levels,
                )
            )
            self.fit.store_scan(p, result["parameter_values"], result["chi2r"], result)
        except Exception as exc:
            cs.logging.warning(f"The scan of {p.name} failed: {plain_message(exc)}")
        self.update()

    # -- drawing ------------------------------------------------------------

    @staticmethod
    def _format_interval_label(interval) -> str:
        """Return a compact label for a p-value interval overlay.

        Parameters
        ----------
        interval : dict
            Interval data with ``p_value`` and ``crossings`` entries.

        Returns
        -------
        str
            Label for the horizontal threshold line.
        """
        p_value = float(interval.get("p_value", 0.0))
        lower, upper = interval.get("crossings", (None, None))
        if lower is None or upper is None:
            return f"p={p_value:.2f}"
        return f"p={p_value:.2f} [{lower:.4g}, {upper:.4g}]"

    def restyle(self, name: str = "") -> None:
        """Re-read the plot settings into the scan curve."""
        self.distribution_curve.colour = appearance.curve_color("data")
        self.distribution_curve.width = appearance.line_width()
        self.request_redraw()

    def update(self, *args, **kwargs) -> None:
        super().update(*args, **kwargs)
        try:
            p = self.parameter
            if p is None:
                return

            x, y = p.parameter_scan
            if x is None or y is None:
                return

            x = np.asarray(x)
            y = np.asarray(y)
            if x.size == 0 or y.size == 0:
                return

            # Avoid feeding all-NaN arrays into the plot, which leads to
            # RuntimeWarnings about NaN slices.
            if not np.any(np.isfinite(x)) or not np.any(np.isfinite(y)):
                return

            self.distribution_curve.set_data(x, y)
            self._fit_axes = True

            # Draw overlays from smart-scan result
            self.overlays = []
            result = getattr(p, "scan_result", None)
            if result is not None:
                intervals = result.get("confidence_intervals")
                if not intervals:
                    intervals = [
                        {
                            "p_value": result.get("p_value", 0.99),
                            "threshold": result.get("threshold"),
                            "crossings": result.get("crossings", (None, None)),
                        }
                    ]
                for interval in intervals:
                    threshold = interval.get("threshold")
                    if threshold is None:
                        continue
                    # The legend names each threshold with its interval; the crossings it
                    # brackets are its vertical lines.
                    level = native.Trace(
                        self._format_interval_label(interval),
                        colour=OVERLAY_COLOUR,
                        width=1.5,
                        kind="hline",
                        dash="dash",
                    )
                    level.set_data([threshold], [threshold])
                    self.overlays.append(level)
                    crossings = [
                        c for c in interval.get("crossings", (None, None)) if c is not None
                    ]
                    if crossings:
                        edges = native.Trace(
                            f"##crossings {interval.get('p_value')}",
                            colour=CROSSING_COLOUR,
                            width=1.5,
                            kind="vline",
                            dash="dashdot",
                        )
                        edges.set_data(crossings, crossings)
                        self.overlays.append(edges)
            self.request_redraw()
        except Exception as e:
            cs.logging.warning(f"ParameterScanPlot: update failed: {e}")
