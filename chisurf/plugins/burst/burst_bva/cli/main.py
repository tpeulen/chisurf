"""CLI entrypoint for BVA analysis."""

from __future__ import annotations

import json
import pathlib
from dataclasses import asdict

import click

from chisurf.core.cli.support import BurstTableParam, explicit_options
from chisurf.core.datastore import numeric_column, row_count
from chisurf.core.fluorescence.burst.streams import FretPairMissing
from chisurf.plugins.burst.burst_bva.api.models import BvaSettings
from chisurf.plugins.burst.burst_bva.core.computation import (
    compute_bva,
    read_burst_analysis,
    write_bva_container,
)
from chisurf.plugins.burst.workspace_io import plain_errors
from chisurf.plugins.core.formats.address import split_address


@click.group(name="bva")
def cli():
    """Burst Variance Analysis."""


@cli.command()
@click.argument("analysis_folder", type=BurstTableParam(exists=True))
@click.option(
    "--file-type", default="SPC-130", help="tttrlib container name (default: the run's own)"
)
@click.option("--pattern", default="bi4_bur", help="Glob pattern for burst data dirs")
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
@click.option("--donor-mtr-start", default=0, type=int)
@click.option("--donor-mtr-end", default=32768, type=int)
@click.option("--acceptor-mtr-start", default=0, type=int)
@click.option("--acceptor-mtr-end", default=32768, type=int)
@click.option(
    "--micro-time-resolution-ps",
    type=float,
    default=None,
    help="Channel width of the supplied micro-time ranges (ps).",
)
@click.option("--window-length", default=0.01, type=float, help="Minimum window length (s)")
@click.option("--photons-per-slice", default=10, type=int, help="Photons per slice")
@click.option("--output", "-o", type=click.Path(), help="Output directory for bv4 files")
@click.option(
    "--fold-alternation/--no-fold-alternation",
    default=True,
    show_default=True,
    help="µs-ALEX: time windows on the folded clock (no effect on PIE/TCSPC).",
)
@click.option("--save-settings", is_flag=True, help="Save settings to bv4/bva_settings.json")
@plain_errors(FretPairMissing)
def compute(
    analysis_folder,
    file_type,
    pattern,
    donor_channels,
    acceptor_channels,
    donor_mtr_start,
    donor_mtr_end,
    acceptor_mtr_start,
    acceptor_mtr_end,
    micro_time_resolution_ps,
    window_length,
    photons_per_slice,
    output,
    save_settings,
    fold_alternation,
):
    """Run BVA analysis on burst data in ANALYSIS_FOLDER.

    ANALYSIS_FOLDER is a run of a measurement container (``m.pto/<run>``) or a legacy burst folder.
    Channels and micro-time gates are the ones the run was searched with; an option given here
    wins.
    """
    try:
        donor_chs = [int(x.strip()) for x in donor_channels.split(",")]
        acceptor_chs = [int(x.strip()) for x in acceptor_channels.split(",")]
    except ValueError as e:
        click.echo(f"Error parsing channels: {e}", err=True)
        raise click.Abort()

    af = pathlib.Path(analysis_folder)
    out_dir = pathlib.Path(output) if output else af / "bv4"
    if save_settings and not output and split_address(str(af))[0] is not None:
        raise click.UsageError("--save-settings on a container run needs --output")

    from chisurf.plugins.burst.workspace_io import run_fret_streams

    given = explicit_options()
    streams = {
        "donor_channels": donor_chs,
        "donor_micro_time_ranges": [(donor_mtr_start, donor_mtr_end)],
        "acceptor_channels": acceptor_chs,
        "acceptor_micro_time_ranges": [(acceptor_mtr_start, acceptor_mtr_end)],
        "file_type": file_type,
        "micro_time_resolution_ps": micro_time_resolution_ps,
    }
    options = {
        "donor_micro_time_ranges": {"donor_mtr_start", "donor_mtr_end"},
        "acceptor_micro_time_ranges": {"acceptor_mtr_start", "acceptor_mtr_end"},
    }
    try:
        recorded = run_fret_streams(af)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc)) from exc
    for key, value in recorded.items():
        if not given & options.get(key, {key}):
            streams[key] = value

    settings = BvaSettings(
        **streams,
        minimum_window_length=window_length,
        number_of_photons_per_slice=photons_per_slice,
        fold_alternation=fold_alternation,
    )

    click.echo(f"Reading burst data from {af} ...")
    df, tttrs = read_burst_analysis(af, settings.file_type, pattern=pattern)
    files = len({id(t) for t in tttrs.values()})  # a container's photons have two names
    click.echo(f"Found {row_count(df)} bursts across {files} TTTR file(s)")

    click.echo("Computing BVA ...")
    df_v = compute_bva(
        df,
        tttrs,
        donor_channels=settings.donor_channels,
        donor_micro_time_ranges=settings.donor_micro_time_ranges,
        acceptor_channels=settings.acceptor_channels,
        acceptor_micro_time_ranges=settings.acceptor_micro_time_ranges,
        minimum_window_length=settings.minimum_window_length,
        number_of_photons_per_slice=settings.number_of_photons_per_slice,
        micro_time_resolution_ps=settings.micro_time_resolution_ps,
        fold_alternation=settings.fold_alternation,
    )

    from chisurf.core.fluorescence.burst.streams import (
        gates_record,
        stream_detectors,
        window_warnings,
    )

    detectors = stream_detectors(
        {
            "donor": (settings.donor_channels, settings.donor_micro_time_ranges),
            "acceptor": (settings.acceptor_channels, settings.acceptor_micro_time_ranges),
        }
    )
    for line in window_warnings(
        tttrs, gates_record(detectors, settings.micro_time_resolution_ps), detectors
    ):
        click.echo(f"warning: {line}", err=True)

    n_valid = int((numeric_column(df_v, "SD(Proximity Ratio)") > 0.0).sum())
    click.echo(f"Valid bursts (Std > 0): {n_valid} / {row_count(df_v)} total")

    source = out_dir.parent if output else af
    click.echo(f"Writing the BVA result into the measurement containers (from {source}) ...")
    write_bva_container(df_v, parameters=asdict(settings), analysis_folder=source)

    if save_settings:
        settings_path = out_dir / "bva_settings.json"
        out_dir.mkdir(parents=True, exist_ok=True)
        from chisurf.plugins.burst.burst_bva.api.serialization import to_jsonable

        with open(settings_path, "w", encoding="utf-8") as f:
            json.dump(to_jsonable(settings), f, indent=4)
        click.echo(f"Settings saved to {settings_path}")

    click.echo("Done")
