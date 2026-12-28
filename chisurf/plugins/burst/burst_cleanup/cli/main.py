"""``csc burst-cleanup``: the burst cleanup of a container burst run."""

from __future__ import annotations

import json
import pathlib

import click

from chisurf.core.cli.support import BurstTableParam
from chisurf.plugins.burst.workspace_io import plain_errors


@click.group(name="burst-cleanup")
def cli():
    """Burst cleanup (Tukey fences, SVA flag) of a selected population."""


def _setup(setup_file):
    return json.loads(pathlib.Path(setup_file).read_text(encoding="utf-8")) if setup_file else None


@cli.command("cleanup")
@click.argument("run", type=BurstTableParam(exists=True))
@click.option(
    "--s-range",
    nargs=2,
    type=float,
    default=(0.3, 0.75),
    show_default=True,
    help="S selection the fences are measured in (accurate S when stored).",
)
@click.option(
    "--cuts",
    default="tgx_trr,alex_2cde,photons,duration",
    show_default=True,
    help="Fenced quantities, comma separated (tgx_trr, alex_2cde, photons, duration).",
)
@click.option("--no-sva", is_flag=True, help="Do not cut on the SVA static region.")
@click.option(
    "--k", "fence_k", type=float, default=1.5, show_default=True, help="Fence Q3 + k IQR."
)
@click.option(
    "--setup",
    "setup_file",
    type=click.Path(exists=True),
    default=None,
    help="Detector setup JSON (default: the one the container stores).",
)
@click.option("--as-json", is_flag=True, help="Print the summary as JSON.")
@plain_errors()
def cleanup_command(run, s_range, cuts, no_sva, fence_k, setup_file, as_json) -> None:
    """Fence the cut quantities of RUN and store the keep mask beside the bursts (<run>/cleanup)."""
    from chisurf.core.fluorescence.burst import cleanup

    try:
        result = cleanup.compute_cleanup(
            str(run),
            _setup(setup_file),
            s_range=tuple(s_range),
            cuts=[c.strip() for c in cuts.split(",") if c.strip()],
            use_sva=not no_sva,
            k=fence_k,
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
