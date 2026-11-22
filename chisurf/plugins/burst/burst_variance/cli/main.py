"""``csc variance``: BVA and SVA of a container burst run on the shared burst-variance engine."""

from __future__ import annotations

import json
import pathlib

import click

from chisurf.core.cli.support import BurstTableParam


@click.group(name="variance")
def cli():
    """Burst variance analysis: FRET (BVA), stoichiometry (SVA) and anisotropy (AVA) variance."""


@cli.command("run")
@click.argument("run", type=BurstTableParam(exists=True))
@click.option("--photons-per-slice", type=int, default=5, show_default=True,
              help="BVA: donor-excitation photons per slice (0: time slices of --bva-window-ms).")
@click.option("--bva-window-ms", type=float, default=1.0, show_default=True,
              help="BVA time slices (ms), when --photons-per-slice is 0.")
@click.option("--bva-quantile", type=float, default=0.95, show_default=True,
              help="BVA static bound: quantile of static simulations of each burst.")
@click.option("--periods", type=int, default=2, show_default=True,
              help="SVA, µs-ALEX: alternation periods per window when --sva-window-ms is 0.")
@click.option("--sva-window-ms", type=float, default=1.0, show_default=True,
              help="SVA window (ms; 0 = --periods); µs-ALEX rounds it up to whole periods.")
@click.option("--n-min", type=int, default=5, show_default=True, help="SVA: fewest photons per window.")
@click.option("--s-range", nargs=2, type=float, default=(-0.2, 1.2), show_default=True,
              help="SVA: population the dispersion phi0 is measured on.")
@click.option("--sva-quantile", type=float, default=0.95, show_default=True,
              help="SVA static bound: quantile of static simulations x sqrt(phi0).")
@click.option("--fold-alternation/--no-fold-alternation", default=True, show_default=True,
              help="µs-ALEX: windows on the folded clock (no effect on PIE).")
@click.option("--ava-photons-per-slice", type=int, default=10, show_default=True,
              help="AVA: parallel + perpendicular photons per slice.")
@click.option("--ava-quantile", type=float, default=0.95, show_default=True,
              help="AVA static bound: quantile of static simulations of each burst.")
@click.option("--ava-detector", "ava_detectors", multiple=True, default=("G|G", "R|G", "R|R"),
              show_default=True, help="AVA: detectors (repeat); each needs parallel and perpendicular channels.")
@click.option("--no-bva", is_flag=True, help="Skip BVA.")
@click.option("--no-sva", is_flag=True, help="Skip SVA.")
@click.option("--no-ava", is_flag=True, help="Skip the anisotropy variance.")
@click.option("--no-background", is_flag=True,
              help="Shot-noise bounds only (do not mix the run's stored background in).")
@click.option("--setup", "setup_file", type=click.Path(exists=True), default=None,
              help="Detector setup JSON (default: the one the container stores).")
@click.option("--no-store", is_flag=True, help="Do not write <run>/bva and <run>/sva.")
@click.option("--as-json", is_flag=True, help="Print the summary as JSON.")
def run_command(run, photons_per_slice, bva_window_ms, bva_quantile, periods, sva_window_ms, n_min,
                s_range, sva_quantile, fold_alternation, ava_photons_per_slice, ava_quantile,
                ava_detectors, no_bva, no_sva, no_ava, no_background, setup_file, no_store,
                as_json) -> None:
    """BVA, SVA and AVA of every burst of a container RUN (``m.pto/<run>``).

    Stores ``SD(Proximity Ratio)`` and ``BVA Class`` (``<run>/bva``), ``SD(Sapp)`` and
    ``SVA Class`` (``<run>/sva``), ``SD(r <det>)`` and ``AVA Class <det>`` (``<run>/ava``):
    1 static, 0 dynamic (above the burst's own static bound), -1 untested.
    """
    from chisurf.plugins.burst.burst_variance.core import compute_variance

    setup = json.loads(pathlib.Path(setup_file).read_text()) if setup_file else None
    bva = {"photons_per_slice": max(int(photons_per_slice), 1), "by_photons": photons_per_slice > 0,
           "window_ms": bva_window_ms, "quantile": bva_quantile, "fold_alternation": fold_alternation}
    sva = {"periods": periods, "window_ms": sva_window_ms if sva_window_ms > 0 else None,
           "n_min": n_min, "s_range": tuple(s_range), "quantile": sva_quantile,
           "fold_alternation": fold_alternation}
    try:
        ava = {"photons_per_slice": ava_photons_per_slice, "quantile": ava_quantile,
               "detectors": tuple(ava_detectors)}
        result = compute_variance(str(run), setup, bva=bva, sva=sva, ava=ava, do_bva=not no_bva,
                                  do_sva=not no_sva, do_ava=not no_ava,
                                  use_background=not no_background, store=not no_store)
    except (ValueError, KeyError) as exc:
        raise click.ClickException(str(exc)) from exc
    summary = {**result.summary(), "notes": result.notes, "stored": not no_store}
    if as_json:
        click.echo(json.dumps(summary, indent=2, default=float))
        return
    for name in [k for k in summary if k.startswith(("bva", "sva", "ava"))]:
        if name in summary:
            s = summary[name]
            click.echo(f"{name.upper()}  tested {s['tested']} of {s['bursts']}, dynamic {s['dynamic']} "
                       f"({100 * s['dynamic_fraction']:.1f} %)")
    for note in result.notes:
        click.echo(note)
