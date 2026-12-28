from __future__ import annotations

import click
import numpy as np

from chisurf.plugins.core.formats import read_vv_vh, write_vv_vh

from ..api.models import IRFEstimationSettings
from ..core.estimation import estimate_irf


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.option(
    "--file",
    "file_path",
    type=click.Path(exists=True, dir_okay=False),
    required=True,
    help="Path to a VV/VH decay file.",
)
@click.option("--dt", default=1.0, show_default=True, type=float, help="Time per channel in ns.")
@click.option(
    "--max-lifetimes",
    default=3,
    show_default=True,
    type=click.IntRange(1, 3),
    help="The most lifetimes tried; the counts decide how many are taken.",
)
@click.option(
    "--rl-iterations",
    default=500,
    show_default=True,
    type=int,
    help="The most Richardson-Lucy deconvolution iterations.",
)
@click.option(
    "--regularization",
    default=3,
    show_default=True,
    type=int,
    help="Channels of a running median over the IRF (1: none).",
)
@click.option("--output", type=click.Path(dir_okay=False), help="Output path for estimated IRF.")
def cli(
    file_path: str,
    dt: float,
    max_lifetimes: int,
    rl_iterations: int,
    regularization: int,
    output: str | None,
) -> None:
    """Estimate an IRF from a VV/VH-format fluorescence decay file."""
    from chisurf.core.fluorescence.tcspc.blind_irf import lifetime_text

    data = read_vv_vh(file_path)
    data = np.asarray(data, dtype=np.float32)
    intensity = data[: len(data) // 2] if len(data) % 2 == 0 else data

    settings = IRFEstimationSettings(
        max_lifetimes=max_lifetimes,
        rl_iterations=rl_iterations,
        regularization=regularization,
    )

    result = estimate_irf(intensity, dt, settings)

    click.echo(f"Estimated lifetime: {lifetime_text(result.lifetimes_ns, result.fractions)}")
    if len(result.lifetimes_ns) > 1:
        click.echo(f"Mean lifetime: {result.lifetime_ns:.4f} ns")
    click.echo(f"Decay rate: {result.decay_rate_ns:.6f} ns⁻¹")
    click.echo(f"Amplitude: {result.amplitude:.2f}")
    click.echo(f"Offset: {result.offset:.2f}")
    click.echo(f"Reduced chi-square: {result.chi2r:.3f}")
    if len(result.pulses_ns) > 1:
        times = ", ".join(f"{t:.1f}" for t in result.pulses_ns)
        click.echo(f"Pulses at {times} ns: the estimate describes the highest one.")

    if output:
        write_vv_vh(output, np.array(result.irf), np.array(result.irf))
        click.echo(f"IRF saved to: {output}")


if __name__ == "__main__":
    cli()
