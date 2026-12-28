"""The ALEX Suite's Simple mode: µs-ALEX files in, a cleaned FRET population out.

No input is asked. Every step runs with the choices the headless µs-ALEX batch makes, and every
choice is recorded in the report (:attr:`AutoResult.choices`) so it is shown rather than asked:

1. **alternation** -- period, channel assignment and both laser gates measured; the alternation
   folded into the micro time; one ``<first stem>_alex.pto`` for all files
   (:func:`..convert.detect_and_convert`);
2. **burst search** -- CUSUM-SPRT inside the container, S/B 20, alpha = beta = 0.05, >= 60 photons,
   dT_max filter 0.15 ms, the background rate from the inter-photon tail (> 0.5 ms) of the
   measurement (:data:`SEARCH`, ``auto_search.json``);
3. **background** -- the strict-selection rate of every gated stream, stored beside the run;
4. **accurate FRET** -- alpha, beta, gamma, delta from the donor-only, acceptor-only and FRET
   populations (20 bootstrap resamples), stored beside the run;
5. **burst variance** -- every analysis of ``variance_analyses.yaml`` the setup allows, with its
   declared settings (BVA, SVA, AVA; stored beside the bursts);
6. **cleanup** -- 0.3 <= S <= 0.75 on the accurate S; Tukey fences on |T_GX - T_RR|, ALEX-2CDE,
   log photons and duration; the bursts with SVA class 0 (stored, ``<run>/cleanup``);

The Advanced mode is the same pipeline step by step with every control.
"""

from __future__ import annotations

import copy
import dataclasses
import json
import pathlib
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np

__all__ = [
    "ACCURATE",
    "SEARCH",
    "SELECTION",
    "AutoResult",
    "burst_search",
    "run_auto",
    "tail_background_cps",
]

HERE = pathlib.Path(__file__).resolve().parent

#: The burst search (the settings file is the full declaration; these are what the report names).
SEARCH = {
    "method": "CUSUM-SPRT",
    "sb_ratio": 20.0,
    "min_photons": 60,
    "alpha": 0.05,
    "beta": 0.05,
    "dt_max_ms": 0.15,
    "background": "inter-photon tail > 0.5 ms",
}
#: Accurate FRET.
ACCURATE = {"bootstrap": 20, "forster_radius": 52.0}
#: The FRET selection the cleanup is measured in.
SELECTION = {"s_range": (0.3, 0.75)}
#: Inter-photon times above this are background (seconds).
TAIL_S = 5e-4


def search_settings() -> dict:
    """The declared burst-search settings (``auto_search.json``), without the comment."""
    data = json.loads((HERE / "auto_search.json").read_text(encoding="utf-8"))
    data.pop("_comment", None)
    return data


def tail_background_cps(tttr, tail_s: float = TAIL_S) -> float:
    """Total background count rate from the exponential tail of the inter-photon times.

    Gaps longer than *tail_s* are between bursts; for a Poisson background their excess over
    *tail_s* is exponential with mean ``1 / rate``. NaN when no gap is that long.
    """
    macro = np.asarray(tttr.macro_times, dtype=np.int64)
    dt = np.diff(macro) * float(tttr.header.macro_time_resolution)
    tail = dt[dt > tail_s]
    if tail.size == 0:
        return float("nan")
    return float(1.0 / (tail.mean() - tail_s))


def burst_search(pto: str | pathlib.Path, setup: dict, background_cps: float | None = None) -> str:
    """Run the Simple-mode burst search into the container; return the run address."""
    from chisurf.core.fluorescence.burst.streams import gates_record
    from chisurf.plugins.burst.burst_selection.api.contract import analysis_request_from_payload
    from chisurf.plugins.burst.burst_selection.api.selection import analyze_request
    from chisurf.plugins.burst.burst_selection.api.serialization import settings_from_dict
    from chisurf.plugins.core.formats.staging import open_tttr

    pto = pathlib.Path(pto)
    base = copy.deepcopy(search_settings())
    if background_cps is None:
        background_cps = tail_background_cps(open_tttr(str(pto)))
    if not np.isfinite(background_cps):
        raise ValueError(
            f"no two photons are more than {TAIL_S * 1e3:g} ms apart, so the background rate the "
            "burst search needs cannot be estimated; this is not a measurement of single molecules"
        )
    base["photon_filter"]["cusum_filter"]["background_rate"] = int(round(background_cps))
    request = analysis_request_from_payload(
        {
            "files": [str(pto)],
            "filetype": "PTO",
            "windows": gates_record(setup["detectors"], None, setup["windows"]),
            "detectors": setup["detectors"],
            "settings": settings_from_dict(base),
            "output_dir": None,
            "legacy_output": False,
        }
    )
    from chisurf.plugins.core.formats.analysis_path import run_path

    before = _runs(pto)
    analyze_request(request)
    new = {uid: name for uid, name in _runs(pto).items() if uid not in before}
    names = sorted(set(new.values())) or sorted(set(before.values()))
    if not names:
        raise RuntimeError("the burst search wrote no run")
    return run_path(pto, names[-1])


def _runs(pto: pathlib.Path) -> dict[int, str]:
    """``{uid: run name}`` of the container's burst tables."""
    from chisurf.plugins.core.formats.pto import Measurement

    names = {}
    with Measurement.open(pto, writable=False) as m:
        for a in m.artifacts():
            p = m.provenance(a.uid)
            if p.get("kind") == "burst_table" and "/bi4_bur/" in str(p.get("name", "")):
                names[int(p["uid"])] = str(p["name"]).split("/bi4_bur/")[0]
    return names


#: Donor-only bursts with a lifetime needed for the donor's lifetime without FRET.
MIN_DONOR_ONLY = 20


def accurate_fret(run: str, forster_radius: float, bootstrap: int) -> tuple[dict, str]:
    """Calibrate accurate FRET on *run* (as ``csc accurate-fret <run> --store``).

    The donor's lifetime without FRET is the median burst lifetime of the donor-only
    population. A run without burst lifetimes, or with fewer than :data:`MIN_DONOR_ONLY`
    donor-only bursts, is calibrated from the intensities alone: a detector setup holds no
    donor lifetime, and an assumed one would shift gamma without a sign of it.

    Returns
    -------
    tuple
        ``(factors, note)``: the correction factors, and what was used for the donor
        lifetime and the background with the calibration's own messages.
    """
    from chisurf.plugins.burst.accurate_fret import core
    from chisurf.plugins.ndxplorer.calibration_bridge import background_from_container

    columns = core.read_burst_table(run)
    guess = core.guess_columns(list(columns))

    def column(role):
        name = guess.get(role)
        return None if not name or name not in columns else np.asarray(columns[name], float)

    stored = background_from_container(run)
    background = [stored.get(name, 0.0) for name, _detector in core.BACKGROUND_RATES]
    measured = [column("i_dd"), column("i_da"), column("i_aa")]
    left, missing = core.subtract_background(measured, background, columns)
    i_dd, i_da, i_aa = left

    def calibrate(tau_f, donor_lifetime):
        return core.calibrate(
            i_dd,
            i_da,
            i_aa,
            tau_f,
            donor_lifetime=donor_lifetime,
            forster_radius=float(forster_radius),
            linker_sigma=6.0,
            gamma_source="auto",
            n_bootstrap=int(bootstrap),
            lightpath=None,
            use_priors=True,
            max_fret_populations=3,
            removed=core.removed_background(measured, left),
        )

    # From the intensities; its donor-only bursts then give the lifetime without FRET.
    result = calibrate(None, float("nan"))
    tau_f, donor_lifetime = column("tau_f"), float("nan")
    if tau_f is None:
        note = "no burst lifetimes, calibrated from the intensities"
    else:
        donor_only = tau_f[(result.labels == -1) & np.isfinite(tau_f) & (tau_f > 0)]
        if donor_only.size < MIN_DONOR_ONLY:
            note = (
                f"burst lifetimes not used: {donor_only.size} donor-only bursts are too few for "
                "the donor's lifetime"
            )
        else:
            donor_lifetime = float(np.median(donor_only))
            result = calibrate(tau_f, donor_lifetime)
            note = (
                f"donor lifetime {donor_lifetime:.2f} ns (median of {donor_only.size} "
                "donor-only bursts)"
            )
    missing += [name for name, _detector in core.BACKGROUND_RATES if name not in stored]
    if missing:
        note += f"; no background or no burst duration for {', '.join(missing)}, none subtracted"
    # what the calibration could not determine, a retained gamma among it
    note += "".join(f"; {message}" for message in result.calibration.messages)
    core.write_container(
        run,
        result,
        parameters={
            "donor_lifetime": donor_lifetime if np.isfinite(donor_lifetime) else None,
            "forster_radius": float(forster_radius),
            "linker_sigma": 6.0,
            "background": [float(b) for b in background],
            "gamma_source": "auto",
            "n_bootstrap": int(bootstrap),
            "use_priors": True,
            "max_fret_populations": 3,
        },
    )
    return {k: float(v) for k, v in result.factors.items()}, note


@dataclasses.dataclass
class AutoResult:
    """What Simple mode did, and every choice it made."""

    container: str = ""
    setup: dict = dataclasses.field(default_factory=dict)
    run: str = ""
    choices: list[tuple[str, str]] = dataclasses.field(default_factory=list)
    numbers: dict = dataclasses.field(default_factory=dict)
    #: ``{analysis: {detector: AnalysisResult}}`` of the burst variance analyses.
    variance: Any = None
    cleanup: Any = None
    #: The accurate ``(E, S)`` of every burst, from the moment accurate FRET is done.
    es: tuple | None = None

    def report(self) -> str:
        """The choices and their outcome, one line each (shown in the results view)."""
        return "\n".join(f"{step}: {text}" for step, text in self.choices)


def run_auto(
    files: Sequence[str | pathlib.Path],
    *,
    out_dir: str | pathlib.Path | None = None,
    forster_radius: float = ACCURATE["forster_radius"],
    progress: Callable[[str], None] | None = None,
    result: AutoResult | None = None,
) -> AutoResult:
    """Run the whole µs-ALEX analysis on *files* with no input; see the module docstring.

    *result* is filled as the steps finish (a window shows it while it runs).
    """
    from chisurf.core.experiments.pda2c import burstwise as bw
    from chisurf.core.fluorescence.burst import cleanup, variance
    from chisurf.plugins.core.formats.fluorescence.run_background import write_strict_background
    from chisurf.plugins.core.formats.pto import Measurement
    from chisurf.plugins.core.formats.staging import open_tttr

    from ..gui.alternation_model import build_setup
    from .convert import detect_and_convert

    out = result if result is not None else AutoResult()
    say = progress or (lambda _text: None)
    files = [pathlib.Path(f) for f in files]

    say("1/6 Measuring the alternation and converting...")
    outcome = detect_and_convert(files, out_dir=out_dir)
    setup = build_setup(
        outcome["windows"],
        outcome["donor_channels"],
        outcome["acceptor_channels"],
        outcome["period"],
    )
    out.container, out.setup = str(outcome["converted"][0]), setup
    g, r = outcome["windows"]["green"], outcome["windows"]["red"]
    out.choices.append(
        (
            "Alternation",
            (
                f"period {outcome['period']} macro-time units, contrast {outcome['confidence']:.0f}x; donor channel "
                f"{list(outcome['donor_channels'])}, acceptor {list(outcome['acceptor_channels'])}; donor-excitation gate "
                f"{g[0]:.0f}:{g[1]:.0f}, acceptor-excitation {r[0]:.0f}:{r[1]:.0f} (measured); "
                f"{len(files)} file(s) -> {pathlib.Path(out.container).name}"
            ),
        )
    )

    say("2/6 Burst search (CUSUM-SPRT)...")
    tttr = open_tttr(out.container)
    background_cps = tail_background_cps(tttr)
    out.run = burst_search(out.container, setup, background_cps)
    n_bursts = int(np.asarray(bw._run_columns(out.run)["First Photon"]).size)
    out.numbers["bursts"] = n_bursts
    out.choices.append(
        (
            "Burst search",
            (
                f"CUSUM-SPRT, S/B {SEARCH['sb_ratio']:g}, alpha = beta = {SEARCH['alpha']:g}, >= {SEARCH['min_photons']} "
                f"photons, dT_max {SEARCH['dt_max_ms']:g} ms; background {background_cps / 1e3:.2f} kHz from the "
                f"inter-photon tail (> {TAIL_S * 1e3:g} ms): {n_bursts} bursts"
            ),
        )
    )

    say("3/6 Background of every stream...")
    member = out.run.split(".pto/", 1)[1]
    with Measurement.open(out.container, writable=True) as m:
        rates = write_strict_background(m, tttr, setup["detectors"], run=member)
    shown = ", ".join(f"{k} {v:.2f} kHz" for k, v in rates.items())
    out.choices.append(
        ("Background", rates.note() or f"strict selection around the bursts: {shown}")
    )

    say("4/6 Accurate FRET...")
    factors, note = accurate_fret(out.run, forster_radius, int(ACCURATE["bootstrap"]))
    out.numbers["factors"] = factors
    out.choices.append(
        (
            "Accurate FRET",
            (
                "alpha {alpha:.3f}, beta {beta:.3f}, gamma {gamma:.3f}, delta {delta:.3f} from the donor-only, "
                "acceptor-only and FRET populations ({b} bootstrap resamples); R0 {r0:g} Å; {note}".format(
                    b=ACCURATE["bootstrap"],
                    note=note,
                    r0=forster_radius,
                    **{
                        k: factors.get(k, float("nan")) for k in ("alpha", "beta", "gamma", "delta")
                    },
                )
            ),
        )
    )

    stored = bw.accurate_calibration(out.run)
    if "E" in stored and "S" in stored:
        out.es = (np.asarray(stored["E"], float), np.asarray(stored["S"], float))

    say("5/6 Burst variance...")
    out.variance, notes = variance.analyse_run(out.run, setup)
    for name, per_det in out.variance.items():
        for det, r in per_det.items():
            v = r.summary()
            label = variance.analysis(name).get("label", name) + (f" {det}" if det else "")
            out.choices.append(
                (
                    label,
                    (
                        f"{v['dynamic']} of {v['tested']} tested bursts dynamic at the "
                        f"{100 * v['quantile']:g} % static bound"
                        + (
                            f"; phi0 {v['dispersion']:.2f}"
                            if abs(v["dispersion"] - 1) > 1e-12
                            else ""
                        )
                    ),
                )
            )
    for note in notes:
        out.choices.append(("Burst variance", note))

    say("6/6 Burst cleanup...")
    out.cleanup = cleanup.compute_cleanup(out.run, setup, s_range=SELECTION["s_range"])
    cleanup.write_cleanup(out.run, out.cleanup)
    c = out.cleanup.summary()
    fences = "; ".join(f"{k} > {v:.3g}" for k, v in c["thresholds"].items() if k != "SVA")
    out.choices.append(
        (
            "Cleanup",
            (
                f"{SELECTION['s_range'][0]:g} <= S <= {SELECTION['s_range'][1]:g} on the accurate S: {c['selected']} bursts; "
                f"Tukey fences (Q3 + 1.5 IQR) {fences}; SVA class 0 removed; kept {c['kept']} "
                f"({100 * c['kept_of_selected']:.1f} %)"
            ),
        )
    )

    say("Done.")
    return out
