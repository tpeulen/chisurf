"""Headless CLI for two-channel image colocalization."""

from __future__ import annotations

import json

import click

from .. import core as _core


def _channel(value: str):
    """Return *value* as an int channel index when numeric, else as a channel name."""
    try:
        return int(value)
    except ValueError:
        return value


@click.command()
@click.argument("filename", type=click.Path(exists=True))
@click.option("--channel-a", "-a", default="0", help="First channel (index or name).")
@click.option("--channel-b", "-b", default="1", help="Second channel (index or name).")
@click.option("--frame", type=int, default=None, help="Single frame; default sums all frames.")
@click.option(
    "--channel-axis", default=None, help="Images: force the channel axis (index or label)."
)
@click.option("--auto-background", is_flag=True, help="Estimate background as the 5% quantile.")
@click.option("--background-a", type=float, default=0.0, help="Background of channel A.")
@click.option("--background-b", type=float, default=0.0, help="Background of channel B.")
@click.option("--threshold-a", type=float, default=0.0, help="Intensity threshold of channel A.")
@click.option("--threshold-b", type=float, default=0.0, help="Intensity threshold of channel B.")
@click.option("--costes-threshold", is_flag=True, help="Use Costes automatic thresholds.")
@click.option("--costes-test", is_flag=True, help="Run the Costes randomization significance test.")
@click.option("--randomizations", type=int, default=200, help="Costes randomization count.")
@click.option("--block", type=int, default=4, help="Costes scramble block size (PSF width, px).")
@click.option("--seed", type=int, default=0, help="Random seed of the Costes test.")
@click.option("--ccf-shift", type=int, default=0, help="van Steensel max shift (0 disables).")
@click.option("--ccf-2d", is_flag=True, help="Also compute the 2-D cross-correlation plane.")
@click.option("--profiles", is_flag=True, help="Also compute PCC-vs-intensity profiles.")
@click.option("--profile-bins", type=int, default=30, help="Bins in those profiles.")
@click.option("--objects", "object_analysis", is_flag=True, help="Run the object-based analysis.")
@click.option("--object-min-size", type=int, default=4, help="Minimum object size (px).")
@click.option(
    "--object-smoothing", type=float, default=0.0, help="Gaussian sigma before segmenting."
)
@click.option("--object-split", is_flag=True, help="Split touching objects (watershed).")
@click.option("--object-distance", type=float, default=3.0, help="Coincidence tolerance (px).")
@click.option("--json", "as_json", is_flag=True, help="Print the metrics as JSON.")
@click.option(
    "--output", "-o", type=click.Path(), default=None, help="Write the metrics to a JSON file."
)
def cli(
    filename,
    channel_a,
    channel_b,
    frame,
    channel_axis,
    auto_background,
    background_a,
    background_b,
    threshold_a,
    threshold_b,
    costes_threshold,
    costes_test,
    randomizations,
    block,
    seed,
    ccf_shift,
    ccf_2d,
    profiles,
    profile_bins,
    object_analysis,
    object_min_size,
    object_smoothing,
    object_split,
    object_distance,
    as_json,
    output,
):
    """Compute colocalization coefficients for two channels of an image FILENAME.

    FILENAME is a TIFF stack or a photon-stream
    file (PTU/HT3/…), which is reconstructed into a confocal-scan image.
    """
    try:
        result = _core.compute_colocalization(
            filename,
            channel_a=_channel(channel_a),
            channel_b=_channel(channel_b),
            frame=frame,
            channel_axis=channel_axis,
            auto_background=auto_background,
            background_a=background_a,
            background_b=background_b,
            threshold_a=threshold_a,
            threshold_b=threshold_b,
            auto_threshold=costes_threshold,
            costes_test=costes_test,
            costes_block=block,
            costes_randomizations=randomizations,
            costes_seed=seed,
            ccf_max_shift=ccf_shift,
            ccf_2d=ccf_2d,
            profiles=profiles,
            profile_bins=profile_bins,
            object_analysis=object_analysis,
            object_min_size=object_min_size,
            object_smoothing=object_smoothing,
            object_split=object_split,
            object_distance=object_distance,
        )
    except (KeyError, IndexError, ValueError) as error:
        # A KeyError prints its message in quotes: take the message itself.
        raise click.ClickException(str(error.args[0]) if error.args else str(error)) from error
    metrics = {k: (list(v) if isinstance(v, tuple) else v) for k, v in result["metrics"].items()}
    if as_json:
        click.echo(json.dumps(metrics, indent=2, default=float))
    else:
        ny, nx = result["shape"]
        click.echo(f"{filename}: {nx}x{ny} px | channels {result['channel_names']}")
        for row in _core.metric_rows(metrics):
            click.echo(f"  {row['name']:<32} {row['value']}")
        if metrics.get("warning"):
            click.echo(f"  warning: {metrics['warning']}")
    if output:
        with open(output, "w", encoding="utf-8") as fp:
            json.dump(metrics, fp, indent=2, default=float)
        click.echo(f"wrote {output}")


if __name__ == "__main__":
    cli()
