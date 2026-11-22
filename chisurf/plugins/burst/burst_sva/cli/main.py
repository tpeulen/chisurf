"""``csc burst-sva``: stoichiometry variance analysis of a container burst run."""

from __future__ import annotations

import json
import pathlib

import click

from chisurf.core.cli.support import BurstTableParam


@click.group(name="sva")
def cli():
    """Stoichiometry variance analysis (SVA): bursts whose S changes inside the burst."""


@cli.command("run")
@click.argument("run", type=BurstTableParam(exists=True))
@click.option("--periods", type=int, default=2, show_default=True,
              help="µs-ALEX: alternation periods per window.")
@click.option("--window-ms", type=float, default=None,
              help="Window length (ms); µs-ALEX rounds it up to whole periods, PIE default 0.2 ms.")
@click.option("--fold-alternation/--no-fold-alternation", default=True, show_default=True,
              help="µs-ALEX: windows on the folded clock (still whole periods; no effect on PIE).")
@click.option("--n-min", type=int, default=5, show_default=True, help="Fewest photons per window.")
@click.option("--s-range", nargs=2, type=float, default=(-0.2, 1.2), show_default=True,
              help="Population the dispersion phi0 is measured on (accurate S when stored).")
@click.option("--quantile", type=float, default=0.95, show_default=True,
              help="Static region: quantile of the per-burst static simulations (flags a burst above it).")
@click.option("--alpha", type=float, default=0.01, show_default=True, help="Also count bursts with p below it.")
@click.option("--setup", "setup_file", type=click.Path(exists=True), default=None,
              help="Detector setup JSON (default: the one the container stores).")
@click.option("--no-store", is_flag=True, help="Do not write <run>/sva into the container.")
@click.option("--as-json", is_flag=True, help="Print the summary as JSON.")
def run_command(run, periods, window_ms, fold_alternation, n_min, s_range, quantile, alpha, setup_file, no_store, as_json) -> None:
    """SVA of every burst of a container RUN (``m.pto/<run>``).

    Every burst is cut into windows of whole alternation periods (µs-ALEX) or of a fixed time
    (PIE), aligned to its first photon; the donor-excitation photon fraction of the windows is
    tested against a binomial with the burst's own S (p-value against the dispersion the
    population shares, quasi-binomial), and held against the burst's static bound (the
    quantile of static simulations with its own window photon numbers). The result goes beside the bursts as
    ``<run>/sva`` (columns SD(Sapp) and SVA Class), which ndX shows; the diagnostics (phi0, the
    window settings) are the operation's parameters.
    """
    from chisurf.core.fluorescence.burst import sva

    setup = json.loads(pathlib.Path(setup_file).read_text()) if setup_file else None
    try:
        result = sva.compute_sva(str(run), setup, periods=periods, window_ms=window_ms,
                                 n_min=n_min, s_range=tuple(s_range), quantile=quantile,
                                 fold_alternation=fold_alternation)
    except (ValueError, KeyError) as exc:
        raise click.ClickException(str(exc)) from exc
    written = [] if no_store else sva.write_sva(str(run), result)
    summary = {**result.summary(alpha), "stored": written}
    if as_json:
        click.echo(json.dumps(summary, indent=2, default=float))
        return
    click.echo(f"bursts      {summary['bursts']} ({summary['selected']} in S {s_range[0]:g}-{s_range[1]:g})")
    click.echo(f"window      {summary['window_ms']:.4g} ms")
    click.echo(f"tested      {summary['tested']} of the population")
    click.echo(f"outside     {summary['flagged']} of the {100 * quantile:g} % static region ({100 * summary['flagged_fraction']:.1f} %)")
    click.echo(f"p < {alpha:g}    {summary['below_alpha']}")
    click.echo(f"phi0        {summary['phi0']:.3f}")
    for path in written:
        click.echo(f"stored      {path} (<run>/sva)")
