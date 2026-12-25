"""The count rates: which are listed, which are plotted, in which colour, over what span and unit.

The Settings' Count rates page (``record.view.json`` panel on the ``count_rate_settings`` dock)
works like the Correlation page: a preset (the setup's detectors, every split of the photons,
or the raw inputs) and a table of every rate the setup allows with three controls per rate --
*Table* (the Count rates dock lists it; the top bar too, if asked), *Plot* (the running trace
draws it: a rate and a trace curve are the same photons, these channels in this micro-time
window) and *Colour* (the curve's colour in every plot that draws that name: the trace, the
decays, the top bar). The two ticks are independent: a rate can be listed and not plotted, and
the other way round. Without a Plot tick set, the trace is the measurement type's own (PIE:
DD up, DA and AA down).
The span is the time the rates average over (the run's last seconds); the unit is automatic
(Hz, kHz or MHz as fits) or fixed, so columns of numbers line up when comparing.

The rates are counted from the photons the run already sorts (per input and micro time), so a
rate costs nothing to compute: what is listed is what is read, nothing else.
"""

from __future__ import annotations

from emtk.i18n import tr

from chisurf.plugins.core.acq.gui.curve_colours import CurveColoursMixin

#: the spans the rates can average over (s)
RATE_SPANS = (0.25, 0.5, 1.0, 2.0, 5.0)


def _is_pie_channel(name: str) -> bool:
    """A PIE channel's rate (excitation x detection: ``GG``, ``GR VV``)."""
    head = name.split(" ", 1)[0]
    return len(head) == 2 and head.isalpha() and head.isupper() and head[0] in "GRBYO"


class CountRateSettingsMixin(CurveColoursMixin):
    """The Record model's count-rate settings (mixed into it)."""

    #: what is listed without a pick: "all" (every split, as before), "detectors" (sync,
    #: detectors and their inputs) or "inputs" (sync and the unit's inputs)
    rates_preset = "all"
    #: the rates the user picked (Settings: Count rates); None: the preset
    rates_selected: list | None = None
    #: the rates the running trace draws; None: the measurement type's own curves
    rates_plot: list | None = None
    #: the span the rates average over (s)
    rate_window_s = 1.0
    #: "auto" (Hz, kHz or MHz as fits) or a fixed unit
    rates_unit = "auto"
    #: the top bar: "inputs" (sync and the setup's inputs, the unit's counters), "table"
    #: (the rates picked here) or "off"
    rates_in_bar = "inputs"

    def rates_preset_options(self) -> list:
        return [
            ("all", tr("Every split: detectors, inputs and the PIE channels")),
            ("detectors", tr("The detectors and their inputs")),
            ("inputs", tr("The unit's inputs only")),
        ]

    def rate_window_options(self) -> list:
        return [(s, f"{s:g} s" + (" " + tr("(default)") if s == 1.0 else "")) for s in RATE_SPANS]

    def rates_unit_options(self) -> list:
        return [
            ("auto", tr("Automatic (Hz, kHz or MHz)")),
            ("Hz", "Hz"),
            ("kHz", "kHz"),
            ("MHz", "MHz"),
        ]

    def rates_in_bar_options(self) -> list:
        return [
            ("inputs", tr("Sync and the setup's inputs")),
            ("table", tr("The rates picked here")),
            ("off", tr("None")),
        ]

    # -- what exists, what is chosen ------------------------------------------------------------
    def _rates_setup(self) -> dict | None:
        session = getattr(self, "session", None)
        try:
            return session.experiment.setup if session is not None else self.setup_editor_setup()
        except Exception:  # noqa: BLE001 - no setup: the inputs only
            return None

    def _rate_definitions(self) -> list[tuple[str, tuple, tuple | None, int]]:
        from chisurf.plugins.core.acq.live.setups import rate_definitions, unwrap

        setup = unwrap(self._rates_setup() or {})
        chs = sorted(
            {
                int(c)
                for d in (setup.get("detectors") or {}).values()
                for c in (d or {}).get("chs") or []
            }
        )
        n_inputs = max(len(getattr(self, "device_rates_hz", None) or []) - 1, 0)
        return rate_definitions(setup, chs or list(range(n_inputs or 4)))

    def available_rates(self) -> list[str]:
        """Every rate the setup allows, in the dock's order: the sync, every split of the
        photons (detectors, inputs, PIE channels) and the run's mean."""
        return [tr("Sync"), *[d[0] for d in self._rate_definitions()], tr("Mean recorded")]

    def _preset_rates(self, names: list[str]) -> list[str]:
        if self.rates_preset == "detectors":
            return [n for n in names if not _is_pie_channel(n)]
        if self.rates_preset == "inputs":
            return [
                n
                for n in names
                if n == tr("Sync")
                or n.startswith("input ")
                or "(" in n
                or n.startswith("Ch.")
                or n == tr("Mean recorded")
                or (len(n) >= 3 and n[1:] in ("VV", "VH"))
            ]
        return list(names)

    def chosen_rates(self) -> set[str]:
        names = self.available_rates()
        return (
            set(self.rates_selected)
            if self.rates_selected is not None
            else set(self._preset_rates(names))
        )

    def rate_name_of(self, channels, window) -> str | None:
        """The rate whose photons these are (a trace stream's channels and window)."""
        key = (
            tuple(sorted(int(c) for c in channels or ())),
            tuple(window) if window is not None else None,
        )
        for name, chs, win, _sign in self._rate_definitions():
            if (tuple(sorted(chs)), win) == key:
                return name
        return None

    def plotted_rates(self) -> set[str]:
        """The rates the trace draws: the picked ones, else those the measurement type's own
        curves are (PIE: DD = GG, DA = GR, AA = RR)."""
        if self.rates_plot is not None:
            return set(self.rates_plot)
        from chisurf.plugins.core.acq.live.setups import unwrap
        from chisurf.plugins.core.acq.live.trace import trace_streams

        setup = unwrap(self._rates_setup() or {})
        session = getattr(self, "session", None)
        preset = (
            session.experiment.preset
            if session is not None
            else str(getattr(self, "preset", "") or "")
        )
        if preset not in ("pie", "alex", "mfd", "single_color", "three_color_pie", "two_color"):
            preset = "pie" if len(setup.get("windows") or {}) >= 2 else "two_color"
        wins = list(setup.get("windows") or {})
        try:
            streams = trace_streams(
                setup, preset, **({"prompt": wins[0], "delay": wins[1]} if len(wins) >= 2 else {})
            )
        except Exception:  # noqa: BLE001 - no setup: nothing is plotted by name
            return set()
        names = {self.rate_name_of(st.channels, st.window) for st in streams if st.phase is None}
        return {n for n in names if n}

    def rate_choice_rows(self) -> list[dict]:
        """Every rate the setup allows, with its three controls: listed (Table), drawn in the
        running trace (Plot; not the sync nor the mean: they are no photons of their own) and
        its colour -- the page's table."""
        chosen, plotted = self.chosen_rates(), self.plotted_rates()
        plottable = {d[0] for d in self._rate_definitions()}
        return [
            {
                "id": n,
                "rate": n,
                "table": n in chosen,
                "plot": (n in plotted) if n in plottable else "",
                "colour": self.colour_name(n) or "",
                "selected": False,
            }
            for n in self.available_rates()
        ]

    def rate_cell_editable(self, record, key) -> bool:
        return not (key == "plot" and (record or {}).get("plot") == "")

    def edit_rate_cell(self, record, key, value) -> None:
        """A cell of the page's table changed: Table, Plot or Colour."""
        name = (record or {}).get("id")
        if not name:
            return
        if key == "table":
            if bool(value) != (name in self.chosen_rates()):
                self.toggle_rate_choice({"id": name})
        elif key == "plot":
            plotted = set(self.plotted_rates())
            plotted = plotted | {name} if value else plotted - {name}
            order = [d[0] for d in self._rate_definitions()]
            self.rates_plot = [n for n in order if n in plotted]
        elif key == "colour":
            self.set_curve_colour(name, str(value or ""))

    def toggle_rate_choice(self, row) -> None:
        key = (row or {}).get("id") if isinstance(row, dict) else None
        if not key:
            return
        chosen = [n for n in self.available_rates() if n in self.chosen_rates()]
        if key in chosen:
            if len(chosen) > 1:
                chosen.remove(key)
        else:
            chosen.append(key)
        self.rates_selected = chosen

    def rates_plot_reset(self) -> None:
        """The trace's own curves again (the measurement type's)."""
        self.rates_plot = None

    def run_trace_streams(self) -> list | None:
        """The running trace's curves for a run: one per plotted rate (the setup's first
        detector up, the others down), each in its colour; None for the measurement type's
        own."""
        if self.rates_plot is None:
            return None
        from chisurf.plugins.core.acq.gui.curve_colours import NAMED
        from chisurf.plugins.core.acq.live.trace import TraceStream

        fallback = list(NAMED.values())
        streams = []
        for k, (name, chs, window, sign) in enumerate(self._rate_definitions()):
            if name in self.rates_plot:
                colour = self.curve_colour(
                    name, _default_rate_colour(name, fallback[k % len(fallback)])
                )
                streams.append(TraceStream(name, tuple(chs), sign, colour, window=window))
        return streams or None

    def rate_default_colour(self, name: str) -> str | None:
        """A count rate's default palette colour (None for a name that is no rate): by its
        detection, darker for perpendicular; RR magenta (the trace's AA); the sync and the
        mean white."""
        from chisurf.plugins.core.acq.gui.curve_colours import NAMED

        if name in (tr("Sync"), tr("Mean recorded")):
            return "white"
        if name not in {d[0] for d in self._rate_definitions()}:
            return None
        hexes = {v: k for k, v in NAMED.items()}
        return hexes.get(_default_rate_colour(name, NAMED["slate"]), "slate")

    def recoloured_trace(self, trace: dict | None) -> dict | None:
        """The running trace's snapshot, each stream in the colour of the rate it is (DD: GG)."""
        if not trace:
            return trace
        out = dict(trace)
        streams = []
        for st in trace.get("streams") or []:
            name = (
                self.rate_name_of(st.get("channels"), st.get("window"))
                if st.get("phase") is None
                else None
            ) or st.get("name", "")
            streams.append({**st, "colour": self.curve_colour(name, st.get("colour"))})
        out["streams"] = streams
        return out

    def rates_preset_changed(self, _value=None) -> None:
        """A preset replaces the pick."""
        self.rates_selected = None

    # -- applied to what the dock and the bar show ----------------------------------------------
    def filter_rates(self, rates: list[tuple[str, float]]) -> list[tuple[str, float]]:
        """*rates* as listed: the chosen ones, in their order. A name the table does not know
        (a unit's input outside the setup) stays unless the user picked from the table."""
        known = set(self.available_rates())
        chosen = self.chosen_rates()
        return [
            (n, v)
            for n, v in rates
            if n in chosen or (n not in known and self.rates_selected is None)
        ]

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
                    rows.append(
                        (
                            str(r.get("channel", "")),
                            float(v)
                            * {"MHz": 1e6, "kHz": 1e3, "Hz": 1.0}.get(str(r.get("unit")), 1.0),
                        )
                    )
            return rows or inputs
        return inputs


def _default_rate_colour(name: str, fallback: str):
    """A rate's colour in the trace when none is set: by its detection (the last letter of a
    PIE channel, the first of a detector or input), darker for perpendicular; the directly
    excited acceptor (``RR``) magenta, as the trace's AA."""
    from chisurf.plugins.core.acq.gui.curve_colours import NAMED

    head = name.split(" ", 1)[0]
    if head == "RR":
        return NAMED["magenta"]
    det = head[1] if len(head) == 2 and head.isupper() else head[:1]
    dark = name.endswith("VH")
    return {
        "G": NAMED["dark green" if dark else "light green"],
        "R": NAMED["dark red" if dark else "light red"],
        "B": NAMED["indigo" if dark else "blue"],
        "Y": NAMED["yellow"],
    }.get(det, fallback)


__all__ = ["CountRateSettingsMixin", "RATE_SPANS"]
