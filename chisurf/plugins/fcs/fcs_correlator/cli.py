"""Command line of the FCS correlator: photon files in, one merged correlation curve out.

The steps are those of the program: the workflow reads the files, the correlator model correlates
them in chunks, the merger averages the chunks and writes the curve with its settings record.
"""

from __future__ import annotations

import pathlib

import click


def correlate_files(
    files,
    channel_a: str,
    channel_b: str,
    output,
    *,
    setup: str = "",
    reading_routine: str = "",
    gate_a: str = "",
    gate_b: str = "",
    filters=None,
    species: tuple[int, int] = (0, 0),
    chunks: int = 8,
    per_file: bool = False,
    method: str | None = None,
    n_bins: int | None = None,
    n_casc: int | None = None,
) -> tuple[pathlib.Path, str]:
    """Correlate *files* and write the mean curve to *output*.

    Parameters
    ----------
    files : sequence of path
        Photon files, or folders of them.
    channel_a, channel_b : str
        Routing channels (``"0,2"``), or with *setup* the name of one of its channels.
    output : path
        The ``.cor`` file; its settings record is written beside it.
    setup : str, optional
        Name of a stored detector setup.
    reading_routine : str, optional
        Container type (``"PTU"``, ``"SPC-130"``); empty: recognised from the file.
    gate_a, gate_b : str, optional
        Micro time ranges in channels (``"0-1000;2000-3000"``).
    filters : path, optional
        Lifetime filters of the FCS Filter Calculator; the curve is then that of *species*.
    species : tuple of int, optional
        Rows of the filters to correlate, counted from 0.
    chunks : int, optional
        Pieces the measurement is cut into; their scatter gives the error bars.
    per_file : bool, optional
        Correlate every file on its own instead of one after the other as one measurement.
    method : str, optional
        Correlation algorithm; the settings' one when left out.
    n_bins, n_casc : int, optional
        Points per cascade and number of cascades; the settings' ones when left out.

    Returns
    -------
    tuple
        The written file and what the correlator says about the run.
    """
    from chisurf.core.data_io.detector_setups import load_detector_setups
    from chisurf.plugins.fcs.fcs_correlator.correlator_model import (
        CorrelatorSettingsModel,
        apply_channel_key,
    )
    from chisurf.plugins.fcs.fcs_correlator.workflow import FcsWorkflow
    from chisurf.plugins.fcs.fcs_merger.gui.model import MergerModel

    workflow, model, merger = FcsWorkflow(), CorrelatorSettingsModel(), MergerModel()
    if setup:
        setups = load_detector_setups().get("setups", {})
        if setup not in setups:
            raise ValueError(f"no detector setup '{setup}'; there are: {', '.join(setups)}")
        workflow.set_setup(setup, setups)
    if reading_routine:
        workflow.context.detector_settings["tttr_reading"] = {"file_type": reading_routine}
    workflow.set_files([str(f) for f in files], False, True, per_file)
    if filters is not None:
        n_species = model.load_lifetime_filter_file(filters)
        if not all(0 <= s < n_species for s in species):
            raise ValueError(f"the filters hold {n_species} species, counted from 0")
        model._species_a, model._species_b = species
    model.n_splits = int(chunks)
    model.method = method or model.method
    model.n_bins, model.n_casc = int(n_bins or model.n_bins), int(n_casc or model.n_casc)
    workflow.apply_to_correlator(model)
    for side, channel, gate in (("a", channel_a, gate_a), ("b", channel_b, gate_b)):
        if channel in model._channel_defs:
            apply_channel_key(model, side, channel)
        else:
            setattr(model, f"channel_{side}", channel)
        if gate:
            setattr(model, f"microtime_range_{side}", gate)
    message = model.correlate_data()
    curves, source = workflow.merger_input(model)
    if not curves:
        raise ValueError(message)
    merger.set_correlations(
        curves,
        source,
        paths=workflow.merger_labels(curves),
        provenance=workflow.merger_provenance(model),
    )
    return merger.save(str(output)), message


@click.command(name="fcs-correlate", context_settings={"help_option_names": ["-h", "--help"]})
@click.argument("files", nargs=-1, required=True, type=click.Path(exists=True))
@click.option("-a", "--channel-a", default="", help="Routing channels of side A, e.g. 0,2.")
@click.option("-b", "--channel-b", default="", help="Routing channels of side B; default: A.")
@click.option(
    "-o", "--output", required=True, type=click.Path(dir_okay=False), help="The .cor file."
)
@click.option("--setup", default="", help="Stored detector setup; A and B may name its channels.")
@click.option("--reading", "reading_routine", default="", help="Container type, e.g. PTU, SPC-130.")
@click.option("--gate-a", default="", help="Micro time channels of side A, e.g. 0-1000;2000-3000.")
@click.option("--gate-b", default="", help="Micro time channels of side B; default: none.")
@click.option(
    "--filters", type=click.Path(exists=True), help="Lifetime filters (.json, .npy, .npz)."
)
@click.option(
    "--species", nargs=2, type=int, default=(0, 0), help="Filter rows of A and B, from 0."
)
@click.option("--chunks", default=8, show_default=True, type=click.IntRange(1), help="Pieces.")
@click.option("--per-file", is_flag=True, help="Correlate every file on its own, then average.")
@click.option("--method", type=click.Choice(["laurence", "wahl", "felekyan"]), help="Algorithm.")
@click.option("--n-bins", type=click.IntRange(1), help="Points per cascade.")
@click.option("--n-casc", type=click.IntRange(1), help="Number of cascades.")
def cli(files, channel_a, channel_b, output, filters, **options):
    """Correlate photon FILES and write the mean curve with its error bars.

    The measurement is cut into pieces; the scatter of their curves gives the error bars. Lag times
    in the file are in ms. The settings are recorded beside the curve.
    """
    if not channel_a and filters is None:
        raise click.UsageError("Name the channels to correlate with --channel-a (and --channel-b).")
    try:
        path, message = correlate_files(
            files, channel_a, channel_b or channel_a, output, filters=filters, **options
        )
    except (ValueError, RuntimeError, OSError) as error:
        raise click.ClickException(str(error)) from error
    click.echo(f"{message}\n{path}")


if __name__ == "__main__":
    cli()
