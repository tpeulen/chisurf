"""Headless CLI for the accurate-FRET calibration."""

from __future__ import annotations

import json

import click
import numpy as np

from chisurf.core.cli.support import BurstTableParam
from chisurf.plugins.burst.workspace_io import plain_errors

from .. import core as _core


@click.command("accurate-fret")
@click.argument("burst_table", type=BurstTableParam(exists=True), required=False)
@click.option(
    "--i-dd",
    "column_i_dd",
    default=None,
    help="Column of the donor signal under donor excitation (auto-detected).",
)
@click.option(
    "--i-da",
    "column_i_da",
    default=None,
    help="Column of the acceptor signal under donor excitation (auto-detected).",
)
@click.option(
    "--i-aa",
    "column_i_aa",
    default=None,
    help="Column of the acceptor signal under acceptor excitation (auto-detected).",
)
@click.option(
    "--tau",
    "column_tau",
    default=None,
    help="Column of the per-burst donor lifetime in ns (auto-detected).",
)
@click.option("--tau-d0", type=float, default=4.0, help="Donor-only lifetime tau_D(0) in ns.")
@click.option("--r0", type=float, default=52.0, help="Förster radius in Angstrom.")
@click.option(
    "--linker-sigma",
    type=float,
    default=6.0,
    help="Width of the linker distance distribution (Angstrom).",
)
@click.option(
    "--background",
    nargs=3,
    type=float,
    default=None,
    help="Background rates Bg_G|G Bg_R|G Bg_R|R in kHz, subtracted as rate x burst duration "
    "(default: the rates the measurement's container stores, else none).",
)
@click.option(
    "--gamma-source",
    type=click.Choice(["auto", "es", "lifetime", "combined"]),
    default="auto",
    help="Route that determines gamma.",
)
@click.option(
    "--lightpath", default=None, help="Operation id of a saved light path used as the optics prior."
)
@click.option("--no-priors", is_flag=True, help="Ignore the optics priors (data only).")
@click.option("--bootstrap", type=int, default=50, help="Bootstrap resamples (0 disables).")
@click.option(
    "--max-populations",
    type=int,
    default=3,
    help="Largest number of FRET sub-populations searched.",
)
@click.option(
    "--list-lightpaths",
    is_flag=True,
    help="List the saved light paths that can serve as the prior, then exit.",
)
@click.option("--list-columns", is_flag=True, help="List the table's columns, then exit.")
@click.option("--as-json", is_flag=True, help="Print the calibration as JSON.")
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    default=None,
    help="Write the per-burst accurate values to this CSV file.",
)
@click.option(
    "--store/--no-store",
    "store",
    default=None,
    help="Record the corrected values and the calibration in the measurement's container, "
    "beside the bursts (default: on when BURST_TABLE is a container run, as the window does).",
)
@click.option(
    "--estimate-background",
    is_flag=True,
    help="Estimate the background of BURST_TABLE, a container run, from the photons around its "
    "bursts, store it beside them and subtract it.",
)
@click.option(
    "--simulate",
    type=click.Path(),
    default=None,
    help="Simulate an ALEX measurement with known factors, write its burst "
    "table here and calibrate that instead of a file.",
)
@click.option(
    "--simulate-photons", type=int, default=350_000, help="Photon budget of the simulation."
)
@click.option("--simulate-seed", type=int, default=3, help="Seed of the simulation.")
@plain_errors()
def cli(
    burst_table,
    column_i_dd,
    column_i_da,
    column_i_aa,
    column_tau,
    tau_d0,
    r0,
    linker_sigma,
    background,
    gamma_source,
    lightpath,
    no_priors,
    bootstrap,
    max_populations,
    list_lightpaths,
    list_columns,
    as_json,
    output,
    store,
    estimate_background,
    simulate,
    simulate_photons,
    simulate_seed,
):
    """Calibrate accurate FRET from a per-burst table.

    Finds the donor-only, acceptor-only and FRET populations automatically,
    determines alpha, beta, gamma and delta from them (combined with the optics
    prior of a saved light path), and reports the accurate efficiency and
    distance of every population.
    """
    if list_lightpaths:
        for entry in _core.list_lightpaths():
            click.echo(f"{entry['operation_id']}\t{entry.get('name', '')}")
        return

    if simulate:
        burst_table = _write_simulated_table(
            simulate, simulate_photons, simulate_seed, tau_d0, r0, linker_sigma
        )
        click.echo(f"simulated burst table: {burst_table}", err=as_json)
    if not burst_table:
        raise click.UsageError("give a burst table, or --simulate a measurement")

    columns = _core.read_burst_table(burst_table)
    if list_columns:
        for name in columns:
            click.echo(name)
        return

    guess = _core.guess_columns(list(columns))
    mapping = {
        "i_dd": column_i_dd or guess.get("i_dd"),
        "i_da": column_i_da or guess.get("i_da"),
        "i_aa": column_i_aa or guess.get("i_aa"),
        "tau_f": column_tau or guess.get("tau_f"),
    }
    for role in ("i_dd", "i_da"):
        if not mapping[role] or mapping[role] not in columns:
            raise click.ClickException(
                f"column for {role} not found; pass --{role.replace('_', '-')} "
                f"(available: {', '.join(columns)})"
            )

    def _column(role):
        name = mapping[role]
        return None if not name or name not in columns else np.asarray(columns[name], float)

    prior = None
    if lightpath:
        prior = _core.lightpath_prior(lightpath)

    if estimate_background:
        from chisurf.plugins.burst.workspace_io import estimate_run_background, run_of

        if background is not None:
            raise click.UsageError("give --background or --estimate-background, not both")
        if not run_of(str(burst_table)):
            raise click.UsageError(
                "--estimate-background needs a burst run of a measurement container (m000.pto/<run>)"
            )
        rates = estimate_run_background(burst_table)
        if rates:
            shown = ", ".join(f"{k} {v:.3f} kHz" for k, v in rates.items())
            click.echo(f"background: {shown}", err=True)
        elif rates.kept:
            click.echo(rates.note(), err=True)
        elif not rates.reason:
            raise click.ClickException(
                f"no background could be estimated for {burst_table}: the run records no detectors"
            )
    if background is None:
        from chisurf.plugins.ndxplorer.calibration_bridge import background_from_container

        stored = background_from_container(burst_table)
        background = [stored.get(name, 0.0) for name, _detector in _core.BACKGROUND_RATES]
        if stored.reason:
            click.echo(
                f"{stored.note()} Without it alpha, delta, gamma and E are shifted; "
                "--background DD DA AA (kHz) takes the rates.",
                err=True,
            )
        elif stored.modelled:
            click.echo(stored.note(), err=True)
        elif not any(background):
            click.echo(
                "no background is stored with this table and none was given: nothing is subtracted, "
                "which shifts alpha, delta, gamma and E. Give --background DD DA AA (kHz) or, for a "
                "container run, --estimate-background.",
                err=True,
            )
    measured = [_column("i_dd"), _column("i_da"), _column("i_aa")]
    left, missing = _core.subtract_background(measured, background, columns)
    i_dd, i_da, i_aa = left
    if missing:
        click.echo(
            f"no burst duration or no finite rate: {', '.join(missing)} not subtracted", err=True
        )

    result = _core.calibrate(
        i_dd,
        i_da,
        i_aa,
        _column("tau_f"),
        donor_lifetime=tau_d0,
        forster_radius=r0,
        linker_sigma=linker_sigma,
        gamma_source=gamma_source,
        n_bootstrap=bootstrap,
        lightpath=prior,
        use_priors=not no_priors,
        max_fret_populations=max_populations,
        removed=_core.removed_background(measured, left),
    )

    if as_json:
        for message in result.calibration.messages:
            click.echo(message, err=True)
        click.echo(
            json.dumps(
                {
                    "factors": result.factors,
                    "uncertainties": result.calibration.uncertainties,
                    "gamma_estimates": result.calibration.gamma_estimates,
                    "populations": result.calibration.populations,
                    "messages": result.calibration.messages,
                    "converged": result.calibration.converged,
                },
                indent=2,
                default=float,
            )
        )
    else:
        click.echo(result.calibration.report())

    if output:
        _core.export_csv(output, result)
        click.echo(f"wrote {output}", err=as_json)  # the JSON stays alone on stdout

    if store is None:
        from chisurf.plugins.core.formats.address import split_address

        container, member = split_address(str(burst_table))
        store = container is not None and bool(member)
    if store:
        # The same record the window writes after a run, keyed by the same inputs, so a
        # re-run with them replaces it and ndX / the ALEX Suite read it back.
        written = _core.write_container(
            burst_table,
            result,
            parameters={
                "donor_lifetime": tau_d0,
                "forster_radius": r0,
                "linker_sigma": linker_sigma,
                "background": [float(b) for b in background],
                "gamma_source": gamma_source,
                "n_bootstrap": bootstrap,
                "use_priors": not no_priors,
                "max_fret_populations": max_populations,
            },
        )
        click.echo(f"stored in {written}", err=as_json)


def _write_simulated_table(path, n_photons, seed, tau_d0, r0, linker_sigma):
    """Simulate an ALEX measurement with known factors and write its burst table.

    Lets the tool be tried — and its recovery checked — without any data: the
    factors that produced the file are written into its header.

    Parameters
    ----------
    path : str
        Destination CSV file.
    n_photons : int
        Photon budget of the simulation.
    seed : int
        Random seed.
    tau_d0, r0, linker_sigma : float
        Donor lifetime (ns), Förster radius (Å) and linker width (Å) to simulate.

    Returns
    -------
    str
        The path that was written.
    """
    import numpy as np

    from chisurf.core.fluorescence.burst.simulate import SmfretParameters, simulate_smfret

    parameters = SmfretParameters(
        n_photons=int(n_photons),
        seed=int(seed),
        tau_d0=float(tau_d0),
        r0=float(r0),
        linker_sigma=float(linker_sigma),
        alex_period=0.1,
    )
    simulation = simulate_smfret(parameters)
    bursts = simulation.burst_table(min_photons=50)
    header = [
        "# simulated ALEX measurement (tttrlib) — the declared truth:",
        f"#   gamma={parameters.gamma} alpha={parameters.alpha} "
        f"beta={parameters.beta} delta={parameters.delta}",
        f"#   E={parameters.efficiencies} tau_D0={parameters.tau_d0} "
        f"R0={parameters.r0} linker_sigma={parameters.linker_sigma}",
        "i_dd,i_da,i_aa,tau_f,n_photons,species",
    ]
    data = np.column_stack(
        [bursts[k] for k in ("i_dd", "i_da", "i_aa", "tau_f", "n_photons", "species")]
    )
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(header) + "\n")
        np.savetxt(fh, data, delimiter=",", fmt="%.6g")
    return str(path)


if __name__ == "__main__":  # pragma: no cover
    cli()
