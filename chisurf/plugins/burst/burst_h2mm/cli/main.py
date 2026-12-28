"""CLI entrypoint for H2MM burst analysis."""

from __future__ import annotations

import pathlib

import click

from chisurf.core.cli.support import BurstTableParam, explicit_options
from chisurf.core.fluorescence.burst.streams import FretPairMissing
from chisurf.core.fluorescence.detector_names import ACCEPTOR, DONOR
from chisurf.plugins.burst.burst_h2mm.api.models import H2mmSettings, StreamSettings
from chisurf.plugins.burst.burst_h2mm.backend.services import (
    run_analysis,
    write_result_tables,
)
from chisurf.plugins.burst.burst_h2mm.core.engines import DECODERS, ENGINES
from chisurf.plugins.burst.workspace_io import plain_errors


@click.group(name="h2mm")
def cli():
    """Photon-by-photon Hidden Markov Model (H2MM) burst analysis."""


@cli.command()
@click.argument("analysis_folder", type=BurstTableParam(exists=True))
@click.option(
    "--file-type",
    default="SPC-130",
    help="tttrlib container name, or 'auto' (default: the run's own)",
)
@click.option("--pattern", default="*.bur", help="Glob for .bur files")
@click.option(
    "--donor-channels",
    default="0,8",
    help="Comma-separated donor routing channels (default: the run's own G|G, else 0,8)",
)
@click.option(
    "--acceptor-channels",
    default="1,9",
    help="Comma-separated acceptor routing channels (default: the run's own R|G, else 1,9)",
)
@click.option("--min-states", default=1, type=int, help="Smallest state count to scan")
@click.option("--max-states", default=3, type=int, help="Largest state count to scan")
@click.option("--criterion", default="bic", type=click.Choice(["bic", "icl"]))
@click.option(
    "--engine",
    default="em",
    type=click.Choice(list(ENGINES)),
    help="Compute engine (exact EM vs fast/approximate variants)",
)
@click.option(
    "--surrogate",
    "surrogate_path",
    type=click.Path(exists=True),
    help="Trained surrogate .pkl (for the surrogate engines)",
)
@click.option("--refine-iters", default=20, type=int, help="EM polish maps for surrogate-refine")
@click.option(
    "--patience",
    default=None,
    type=int,
    help="Early-stop the state scan after the criterion rises (safe speed-up)",
)
@click.option("--restarts", default=2, type=int, help="Random restarts per state count")
@click.option("--max-iter", default=500, type=int, help="Max EM iterations per fit")
@click.option("--time-scale", default=1, type=int, help="Macro-time down-scaling")
@click.option("--min-photons", default=5, type=int, help="Min stream photons per burst")
@click.option(
    "--decoder",
    default="viterbi",
    type=click.Choice(list(DECODERS)),
    help="Per-photon state decoder: viterbi (most likely path), "
    "jitter (draw from the posterior - faithful photon "
    "distribution), ffbs (draw whole paths - faithful and keeps "
    "dwells)",
)
@click.option(
    "--decoder-seed",
    default=0,
    type=int,
    help="Seed for the sampling decoders (reproducible, thread-count independent)",
)
@click.option(
    "--state-tttr",
    is_flag=True,
    help="Write the decoded assignment back into the photon stream: a "
    "PTU whose routing channels encode (stream, state) plus a "
    "msgpack state sidecar, beside each source measurement",
)
@click.option("--no-photons", is_flag=True, help="Skip the per-photon (ndX) table output")
@click.option(
    "--fold-alternation/--no-fold-alternation",
    default=True,
    show_default=True,
    help="µs-ALEX: fold the laser alternation out of the arrival times (no effect on PIE/TCSPC).",
)
@click.option("--output", "-o", type=click.Path(), help="Output directory (default <folder>/h2mm)")
@plain_errors(FretPairMissing)
def compute(
    analysis_folder,
    file_type,
    pattern,
    donor_channels,
    acceptor_channels,
    min_states,
    max_states,
    criterion,
    engine,
    surrogate_path,
    refine_iters,
    patience,
    restarts,
    max_iter,
    time_scale,
    min_photons,
    decoder,
    decoder_seed,
    state_tttr,
    no_photons,
    fold_alternation,
    output,
):
    """Fit H2MM models to burst data in ANALYSIS_FOLDER.

    ANALYSIS_FOLDER is a run of a measurement container (``m.pto/<run>``) or a legacy burst folder.
    Channels and micro-time gates are the ones the run was searched with; a channel option given
    here wins.
    """
    try:
        donor = [int(x) for x in donor_channels.split(",") if x.strip()]
        acceptor = [int(x) for x in acceptor_channels.split(",") if x.strip()]
    except ValueError as exc:
        raise click.ClickException(f"Error parsing channels: {exc}")

    from chisurf.plugins.burst.workspace_io import run_fret_streams

    given = explicit_options()
    try:
        recorded = run_fret_streams(analysis_folder)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc)) from exc
    if "donor_channels" not in given:
        donor = recorded.get("donor_channels", donor)
    if "acceptor_channels" not in given:
        acceptor = recorded.get("acceptor_channels", acceptor)
    if "file_type" not in given:
        file_type = recorded.get("file_type", file_type)

    settings = H2mmSettings(
        streams=[
            StreamSettings(DONOR, donor, recorded.get("donor_micro_time_ranges", [])),
            StreamSettings(ACCEPTOR, acceptor, recorded.get("acceptor_micro_time_ranges", [])),
        ],
        micro_time_resolution_ps=recorded.get("micro_time_resolution_ps"),
        min_states=min_states,
        max_states=max_states,
        criterion=criterion,
        n_restarts=restarts,
        max_iter=max_iter,
        time_scale=time_scale,
        fold_alternation=fold_alternation,
        min_photons=min_photons,
        file_type=file_type,
        engine=engine,
        refine_iters=refine_iters,
        patience=patience,
        surrogate_path=surrogate_path or "",
        decoder=decoder,
        decoder_seed=decoder_seed,
        write_state_tttr=state_tttr,
        write_photons=not no_photons,
    )

    click.echo(f"Reading bursts from {analysis_folder} (engine={engine}) ...")
    result, bundle = run_analysis(settings, analysis_folder=analysis_folder, pattern=pattern)
    for line in filter(None, [*result.warnings, result.convergence_warning()]):
        click.echo(f"warning: {line}", err=True)

    click.echo(
        f"Analysed {result.n_bursts} bursts / {result.n_photons} photons; "
        f"selected {result.n_states} states by {criterion.upper()}."
    )
    for f in result.scan:
        click.echo(f"  states={f.n_states}  logL={f.loglik:.1f}  BIC={f.bic:.1f}  ICL={f.icl:.1f}")
    click.echo(f"  FRET per state: {[round(x, 3) for x in result.fret]}")
    click.echo(
        f"  populations:    {[round(x, 3) for x in result.populations]}"
        f"   (decoder={result.decoder})"
    )
    if result.posterior_populations:
        # The unbiased number, printed next to the counted one so the difference
        # is visible rather than something the reader has to know to look for.
        click.echo(
            f"  posterior:      {[round(x, 3) for x in result.posterior_populations]}"
            f"   (unbiased occupancy)"
        )
    if result.n_underflow:
        click.echo(
            f"  WARNING: {result.n_underflow} photons had no posterior "
            f"information (drawn uniformly) - the model gives part of the data "
            f"(near-)zero probability."
        )

    # The run goes into the measurements' containers; --output also exports the tables as files.
    out_dir = pathlib.Path(output) if output else pathlib.Path(analysis_folder)
    write_result_tables(result, bundle, out_dir, files=bool(output))
    for label, path in result.output_paths.items():
        click.echo(f"  wrote {label}: {path}")
