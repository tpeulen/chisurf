"""``csc burst-pda``: the burst cleanup and the burst-wise PDA of a container burst run."""

from __future__ import annotations

import json
import pathlib

import click

from chisurf.core.cli.support import BurstTableParam


@click.group(name="burst-pda")
def cli():
    """Burst cleanup (Tukey fences, SVA flag) and burst-wise PDA of a selected population."""


def _setup(setup_file):
    return json.loads(pathlib.Path(setup_file).read_text()) if setup_file else None


@cli.command("cleanup")
@click.argument("run", type=BurstTableParam(exists=True))
@click.option("--s-range", nargs=2, type=float, default=(0.3, 0.75), show_default=True,
              help="S selection the fences are measured in (accurate S when stored).")
@click.option("--cuts", default="tgx_trr,alex_2cde,photons,duration", show_default=True,
              help="Fenced quantities, comma separated (tgx_trr, alex_2cde, photons, duration).")
@click.option("--no-sva", is_flag=True, help="Do not cut on the SVA static region.")
@click.option("--k", "fence_k", type=float, default=1.5, show_default=True, help="Fence Q3 + k IQR.")
@click.option("--setup", "setup_file", type=click.Path(exists=True), default=None,
              help="Detector setup JSON (default: the one the container stores).")
@click.option("--as-json", is_flag=True, help="Print the summary as JSON.")
def cleanup_command(run, s_range, cuts, no_sva, fence_k, setup_file, as_json) -> None:
    """Fence the cut quantities of RUN and store the keep mask beside the bursts (<run>/cleanup)."""
    from chisurf.core.fluorescence.burst import cleanup

    try:
        result = cleanup.compute_cleanup(
            str(run), _setup(setup_file), s_range=tuple(s_range),
            cuts=[c.strip() for c in cuts.split(",") if c.strip()],
            use_sva=not no_sva, k=fence_k,
        )
    except (ValueError, KeyError) as exc:
        raise click.ClickException(str(exc)) from exc
    cleanup.write_cleanup(str(run), result)
    summary = result.summary()
    if as_json:
        click.echo(json.dumps(summary, indent=2, default=float))
        return
    click.echo(f"selected    {summary['selected']} of {summary['bursts']} bursts")
    click.echo(f"kept        {summary['kept']} ({100 * summary['kept_of_selected']:.1f} %)")
    for name, value in summary["thresholds"].items():
        click.echo(f"  {name:<20} {value:>10.4g}  removes {summary['removed_by'].get(name, 0)}")
    click.echo("stored      <run>/cleanup")


@cli.command("fit")
@click.argument("run", type=BurstTableParam(exists=True))
@click.option("--s-range", nargs=2, type=float, default=(0.3, 0.75), show_default=True,
              help="Stoichiometry window of the selected population (accurate S when stored).")
@click.option("--window-ms", type=float, default=1.0, show_default=True,
              help="Observation time T of the PDA windows, cut inside each selected burst.")
@click.option("--fold-alternation/--no-fold-alternation", default=True, show_default=True,
              help="µs-ALEX: cut the windows on the folded clock (no effect on PIE).")
@click.option("--min-photons", type=int, default=10, show_default=True, help="Fewest photons per window.")
@click.option("--max-photons", type=int, default=120, show_default=True, help="Most photons per window.")
@click.option("--states", default="1,2,3", show_default=True,
              help="Numbers of Gaussian distance states to fit, comma separated.")
@click.option("--r0", type=float, default=None,
              help="Förster radius in Angstrom (default: the stored calibration's).")
@click.option("--no-cleanup", is_flag=True, help="Ignore a stored burst cleanup (<run>/cleanup).")
@click.option("--setup", "setup_file", type=click.Path(exists=True), default=None,
              help="Detector setup JSON (default: the one the container stores).")
@click.option("--session", type=click.Path(), default=None,
              help="ChiSurf session to write (default: <container>_pda.cs.pto beside it).")
@click.option("--as-json", is_flag=True, help="Print the fits as JSON.")
def fit_command(run, s_range, window_ms, fold_alternation, min_photons, max_photons, states, r0,
                no_cleanup, setup_file, session, as_json) -> None:
    """Fit PDA to the selected (and cleaned) burst population of a container RUN."""
    run_fit(run, s_range, window_ms, min_photons, max_photons, states, r0, not no_cleanup,
            _setup(setup_file), session, as_json, fold_alternation=fold_alternation)


def run_fit(run, s_range, window_ms, min_photons, max_photons, states, r0, use_cleanup, setup,
            session, as_json, fold_alternation=True) -> None:
    """The ``fit`` command's body (``csc alex-suite pda`` calls it too)."""
    from chisurf.plugins.burst.burst_pda.core import run_pda

    try:
        result = run_pda(
            str(run), setup, s_range=tuple(s_range), window_ms=window_ms,
            min_photons=min_photons, max_photons=max_photons,
            states=[int(v) for v in str(states).split(",") if v.strip()],
            r0=r0, use_cleanup=use_cleanup, session=session,
            fold_alternation=fold_alternation,
        )
    except (ValueError, KeyError) as exc:
        raise click.ClickException(str(exc)) from exc
    payload = result.payload()
    if as_json:
        click.echo(json.dumps(payload, indent=2, default=float))
        return
    sel = payload["selection"]
    click.echo(f"bursts      {sel['bursts_selected']} of {sel['bursts_in_run']} ({sel['stoichiometry_source']})")
    click.echo(f"windows     {sel['windows']} of {window_ms:g} ms")
    for fit in payload["fits"]:
        text = ", ".join(f"R={s['R']:.1f} s={s['sigma']:.1f} x={s['x']:.2f}" for s in fit["states"])
        click.echo(f"{fit['n_states']} state(s) chi2r {fit['chi2r']:.2f}  xD0 {fit['x_donor_only']:.2f}  {text}")
    click.echo(f"session     {payload['session']}")
