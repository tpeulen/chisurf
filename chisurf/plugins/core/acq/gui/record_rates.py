"""The count rates: which are computed and shown, over what span, in which unit.

The Settings' Count rates page (``record.view.json`` panel on the ``count_rate_settings`` dock)
works like the Correlation page: a preset (the setup's detectors, every split of the photons,
or the raw inputs) or a pick from a table of every rate the setup allows -- a click switches
one. The pick decides what the Count rates dock lists and, if asked, what the top bar shows.
The span is the time the rates average over (the run's last seconds); the unit is automatic
(Hz, kHz or MHz as fits) or fixed, so columns of numbers line up when comparing.

The rates are counted from the photons the run already sorts (per input and micro time), so a
rate costs nothing to compute: what is listed is what is read, nothing else.
"""

from __future__ import annotations

import numpy as np

from emtk.i18n import tr

#: the spans the rates can average over (s)
RATE_SPANS = (0.25, 0.5, 1.0, 2.0, 5.0)


def _is_pie_channel(name: str) -> bool:
    """A PIE channel's rate (excitation x detection: ``GG``, ``GR VV``)."""
    head = name.split(" ", 1)[0]
    return len(head) == 2 and head.isalpha() and head.isupper() and head[0] in "GRBYO"


class CountRateSettingsMixin:
    """The Record model's count-rate settings (mixed into it)."""

    #: what is listed without a pick: "all" (every split, as before), "detectors" (sync,
    #: detectors and their inputs) or "inputs" (sync and the unit's inputs)
    rates_preset = "all"
    #: the rates the user picked (Settings: Count rates); None: the preset
    rates_selected: list | None = None
    #: the span the rates average over (s)
    rate_window_s = 1.0
    #: "auto" (Hz, kHz or MHz as fits) or a fixed unit
    rates_unit = "auto"
    #: the top bar: "inputs" (sync and the setup's inputs, the unit's counters), "table"
    #: (the rates picked here) or "off"
    rates_in_bar = "inputs"

    def rates_preset_options(self) -> list:
        return [("all", tr("Every split: detectors, inputs and the PIE channels")),
                ("detectors", tr("The detectors and their inputs")),
                ("inputs", tr("The unit's inputs only"))]

    def rate_window_options(self) -> list:
        return [(s, f"{s:g} s" + (" " + tr("(default)") if s == 1.0 else "")) for s in RATE_SPANS]

    def rates_unit_options(self) -> list:
        return [("auto", tr("Automatic (Hz, kHz or MHz)")), ("Hz", "Hz"), ("kHz", "kHz"),
                ("MHz", "MHz")]

    def rates_in_bar_options(self) -> list:
        return [("inputs", tr("Sync and the setup's inputs")),
                ("table", tr("The rates picked here")), ("off", tr("None"))]

    # -- what exists, what is chosen ------------------------------------------------------------
    def _rates_setup(self) -> dict | None:
        try:
            return (self.session.experiment.setup if getattr(self, "session", None) is not None
                    else self.setup_editor_setup())
        except Exception:  # noqa: BLE001 - no setup: the inputs only
            return None

    def available_rates(self) -> list[str]:
        """Every rate the setup allows, in the dock's order: the sync, every split of the
        photons (detectors, inputs, PIE channels) and the run's mean."""
        from chisurf.plugins.core.acq.live.setups import split_rates, unwrap

        setup = unwrap(self._rates_setup() or {})
        chs = sorted({int(c) for d in (setup.get("detectors") or {}).values()
                      for c in (d or {}).get("chs") or []})
        n_inputs = max(len(getattr(self, "device_rates_hz", None) or []) - 1, 0)
        chs = chs or list(range(n_inputs or 4))
        top = max([int(r[1]) for r in (setup.get("windows") or {}).values()] + [1])
        names = [n for n, _ in split_rates({c: np.ones(top) for c in chs}, 1.0, setup)]
        return [tr("Sync"), *names, tr("Mean recorded")]

    def _preset_rates(self, names: list[str]) -> list[str]:
        if self.rates_preset == "detectors":
            return [n for n in names if not _is_pie_channel(n)]
        if self.rates_preset == "inputs":
            return [n for n in names if n == tr("Sync") or n.startswith("input ")
                    or "(" in n or n.startswith("Ch.") or n == tr("Mean recorded")
                    or (len(n) >= 3 and n[1:] in ("VV", "VH"))]
        return list(names)

    def chosen_rates(self) -> set[str]:
        names = self.available_rates()
        return set(self.rates_selected) if self.rates_selected is not None else set(
            self._preset_rates(names))

    def rate_choice_rows(self) -> list[dict]:
        """Every rate the setup allows and whether it is listed: the page's table."""
        chosen = self.chosen_rates()
        return [{"id": n, "rate": n, "shown": "✓" if n in chosen else "—",
                 "selected": n in chosen} for n in self.available_rates()]

    def toggle_rate_choice(self, row) -> None:
        key = (row or {}).get("id") if isinstance(row, dict) else None
        if not key:
            return
        chosen = [r["id"] for r in self.rate_choice_rows() if r["selected"]]
        if key in chosen:
            if len(chosen) > 1:
                chosen.remove(key)
        else:
            chosen.append(key)
        self.rates_selected = chosen

    def rates_preset_changed(self, _value=None) -> None:
        """A preset replaces the pick."""
        self.rates_selected = None

    # -- applied to what the dock and the bar show ----------------------------------------------
    def filter_rates(self, rates: list[tuple[str, float]]) -> list[tuple[str, float]]:
        """*rates* as listed: the chosen ones, in their order. A name the table does not know
        (a unit's input outside the setup) stays unless the user picked from the table."""
        known = set(self.available_rates())
        chosen = self.chosen_rates()
        return [(n, v) for n, v in rates if n in chosen or (n not in known
                                                            and self.rates_selected is None)]

    def rate_unit(self, hz: float) -> tuple[float, str]:
        """The divisor and unit a rate is shown in."""
        fixed = {"Hz": 1.0, "kHz": 1e3, "MHz": 1e6}.get(str(self.rates_unit))
        if fixed:
            return fixed, str(self.rates_unit)
        return (1e6, "MHz") if hz >= 1e6 else (1e3, "kHz") if hz >= 1e3 else (1.0, "Hz")

    def bar_rates(self, inputs: list[tuple[str, float]]) -> list[tuple[str, float]]:
        """The top bar's rates: *inputs* (the unit's counters), the picked ones, or none."""
        if self.rates_in_bar == "off":
            return []
        if self.rates_in_bar == "table":
            rows = []
            for r in self.count_rate_rows():
                v = r.get("value")
                if isinstance(v, (int, float)):
                    rows.append((str(r.get("channel", "")), float(v) * {
                        "MHz": 1e6, "kHz": 1e3, "Hz": 1.0}.get(r.get("unit"), 1.0)))
            return rows or inputs
        return inputs


__all__ = ["CountRateSettingsMixin", "RATE_SPANS"]
