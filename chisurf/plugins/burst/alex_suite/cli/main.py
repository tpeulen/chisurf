"""Headless ALEX Suite: alternation conversion, histograms, titration, and the old format's converter.

Everything the window does that is not already another tool's command. The burst
search itself is ``csc burst-selection`` and the corrections are
``csc accurate-fret`` — those are not repeated here, because the pipeline is the
ordinary one. The pipeline writes ``.pto`` containers only; ``export-legacy``
is the converter for the five ALEX-Suite CSV files, for the scripts and
spreadsheets built on that layout.
"""

from __future__ import annotations

import json
import pathlib

import click
import numpy as np

from chisurf.core.cli.support import BurstTableParam


def _channels(text: str) -> list[int] | None:
    """Parse a ``"0,8"`` channel list; ``"auto"`` means "work it out"."""
    stripped = str(text).strip().lower()
    if not stripped or stripped == "auto":
        return None
    return [int(part) for part in stripped.replace(";", ",").split(",") if part.strip()]


@click.group("alex-suite")
def cli() -> None:
    """Run the ALEX Suite headlessly."""


@cli.command("alternation")
@click.argument("files", nargs=-1, type=click.Path(exists=True), required=True)
@click.option("--donor", default="auto", help="Donor routing channels, comma separated, or 'auto'.")
@click.option(
    "--acceptor", default="auto", help="Acceptor routing channels, comma separated, or 'auto'."
)
@click.option(
    "--out-dir",
    type=click.Path(),
    default=None,
    help="Where the converted .pto containers go (default: beside the source).",
)
@click.option(
    "--detect-only", is_flag=True, help="Report the period and the laser gates without converting."
)
@click.option("--as-json", is_flag=True, help="Print the result as JSON.")
def alternation(files, donor, acceptor, out_dir, detect_only, as_json) -> None:
    """Find the µs-ALEX alternation and fold it into the micro-time.

    After this the measurement is ordinary PIE data and the normal burst
    pipeline applies to it unchanged.
    """
    from chisurf.plugins.burst.alex_suite.api.convert import detect_and_convert

    donor_channels = _channels(donor)
    acceptor_channels = _channels(acceptor)

    if detect_only:
        # Same code path as the conversion, minus the writing, so what is
        # reported is what a real run would use.
        outcome = detect_and_convert(
            files[:1],
            donor_channels=donor_channels,
            acceptor_channels=acceptor_channels,
            dry_run=True,
        )
        payload = {
            "period": outcome["period"],
            "confidence": outcome["confidence"],
            "donor": outcome["donor_channels"],
            "acceptor": outcome["acceptor_channels"],
            "green": [float(v) for v in outcome["windows"]["green"]],
            "red": [float(v) for v in outcome["windows"]["red"]],
        }
    else:
        outcome = detect_and_convert(
            files,
            donor_channels=donor_channels,
            acceptor_channels=acceptor_channels,
            out_dir=out_dir,
            progress=lambda done, n, what: click.echo(f"  [{done}/{n}] {what}", err=True),
        )
        payload = {
            "period": outcome["period"],
            "confidence": outcome["confidence"],
            "donor": outcome["donor_channels"],
            "acceptor": outcome["acceptor_channels"],
            "green": [float(v) for v in outcome["windows"]["green"]],
            "red": [float(v) for v in outcome["windows"]["red"]],
            "converted": [str(p) for p in outcome["converted"]],
            "failed": [str(p) for p, _ in outcome["failed"]],
        }

    if as_json:
        click.echo(json.dumps(payload, indent=2))
        return
    click.echo(f"period      {payload['period']} macro-time units")
    click.echo(f"confidence  {payload['confidence']:.0f}x")
    click.echo(f"donor       channel(s) {payload['donor']}")
    click.echo(f"acceptor    channel(s) {payload['acceptor']}")
    click.echo(f"green gate  {payload['green'][0]:.0f} - {payload['green'][1]:.0f}")
    click.echo(f"red gate    {payload['red'][0]:.0f} - {payload['red'][1]:.0f}")
    for path in payload.get("converted", []):
        click.echo(f"wrote       {path}")


@cli.command("histogram")
@click.argument("burst_table", type=BurstTableParam(exists=True))
@click.option("--gamma", type=float, default=1.0, help="Detection/quantum-yield ratio.")
@click.option("--beta", type=float, default=1.0, help="Excitation-flux ratio.")
@click.option("--alpha", type=float, default=0.0, help="Donor leakage.")
@click.option("--delta", type=float, default=0.0, help="Direct acceptor excitation.")
@click.option("--min-photons", type=float, default=0.0, help="Minimum photons per burst.")
@click.option("--bins", type=int, default=101, help="Bins on both axes.")
def histogram(burst_table, gamma, beta, alpha, delta, min_photons, bins) -> None:
    """Report the E-S histogram of a burst table."""
    from chisurf.plugins.burst.alex_suite.api.histograms import (
        Corrections,
        Thresholds,
        es_histograms,
    )

    corrections = Corrections(gamma=gamma, beta=beta, alpha=alpha, delta=delta)
    result = es_histograms(
        burst_table,
        corrections=corrections,
        thresholds=Thresholds(total_min=min_photons),
        bins=(bins, bins),
    )
    click.echo(f"bursts      {result.e.size} of {result.n_bursts_total}")
    click.echo(f"columns     {result.columns}")
    if result.e.size:
        click.echo(f"E peak      {result.e_centres[int(np.argmax(result.e_hist))]:.3f}")
        finite = np.isfinite(result.s)
        if finite.any():
            click.echo(f"S peak      {result.s_centres[int(np.argmax(result.s_hist))]:.3f}")


#: The ``--parts`` names (the export file's suffix) and the :class:`LegacyExport` field each switches on.
_PART_FIELDS = {
    "meta": "metadata",
    "hist_E": "e_histogram",
    "hist_S": "s_histogram",
    "hist_2D": "histogram_2d",
    "original_bursts": "original_bursts",
}


@cli.command("export-legacy")
@click.argument("burst_table", type=BurstTableParam(exists=True))
@click.argument("stem", type=click.Path())
@click.option("--sample", default="", help="Sample description written into the _meta file.")
@click.option(
    "--buffer", "buffer_", default="", help="Buffer description written into the _meta file."
)
@click.option(
    "--parts",
    default="meta,hist_E,hist_S,hist_2D",
    show_default=True,
    help="Comma-separated subset of meta,hist_E,hist_S,hist_2D,original_bursts.",
)
def export_legacy(burst_table, stem, sample, buffer_, parts) -> None:
    """Write the five ALEX-Suite CSV files the old program wrote, beside STEM.

    The converter for the old export layout: the pipeline itself stores the
    analysis in the ``.pto`` container (pto end to end), so a script or
    spreadsheet built on the ALEX-Suite files gets them from here instead.
    BURST_TABLE is a ``.bur`` table or a ``.pto`` run
    (``m000.pto/sliding_window_All 0.1500#60``).
    """
    from chisurf.plugins.burst.alex_suite.api.histograms import es_histograms
    from chisurf.plugins.burst.alex_suite.api.legacy_export import (
        LegacyExport,
        Metadata,
        write_legacy_export,
    )

    requested = [part.strip() for part in parts.split(",") if part.strip()]
    unknown = [part for part in requested if part not in _PART_FIELDS]
    if unknown:
        raise click.ClickException(
            f"unknown part(s) {unknown}; the parts are {sorted(_PART_FIELDS)}"
        )
    selected = LegacyExport(**{field: part in requested for part, field in _PART_FIELDS.items()})

    path = pathlib.Path(burst_table)
    pathlib.Path(stem).parent.mkdir(parents=True, exist_ok=True)
    try:
        histograms = es_histograms(path)
        burst_table_columns = None
        if selected.original_bursts:
            from chisurf.core.fluorescence.burst.table import read_burst_table

            burst_table_columns = read_burst_table(path)
        written = write_legacy_export(
            stem,
            histograms,
            metadata=Metadata(sample_name=sample, buffer=buffer_),
            parts=selected,
            burst_table=burst_table_columns,
        )
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc
    for export_path in written:
        click.echo(f"wrote       {export_path}")


@cli.command("pda")
@click.argument("run", type=BurstTableParam(exists=True))
@click.option("--s-range", nargs=2, type=float, default=(0.3, 0.75), show_default=True,
              help="Stoichiometry window of the selected population (accurate S when stored).")
@click.option("--window-ms", type=float, default=1.0, show_default=True,
              help="Observation time T of the PDA windows, cut inside each selected burst.")
@click.option("--min-photons", type=int, default=10, show_default=True, help="Fewest photons per window.")
@click.option("--max-photons", type=int, default=120, show_default=True, help="Most photons per window.")
@click.option("--states", default="1,2,3", show_default=True,
              help="Numbers of Gaussian distance states to fit, comma separated.")
@click.option("--r0", type=float, default=None,
              help="Förster radius in Angstrom (default: the stored calibration's).")
@click.option("--setup", "setup_file", type=click.Path(exists=True), default=None,
              help="Detector setup JSON (default: the one the container stores).")
@click.option("--session", type=click.Path(), default=None,
              help="ChiSurf session to write (default: <container>_pda.cs.pto beside it).")
@click.option("--as-json", is_flag=True, help="Print the fits as JSON.")
def pda(run, s_range, window_ms, min_photons, max_photons, states, r0, setup_file, session, as_json) -> None:
    """Fit PDA to the selected burst population of a container RUN.

    The bursts inside the stoichiometry window are cut into windows of exactly
    T, the green and red photons of the donor-excitation gate counted in each,
    and Gaussian distance states fitted with the accurate-FRET corrections the
    run stores (``csc accurate-fret`` first) and the run's background rates.
    The data and every fit go into a ChiSurf session that the GUI reopens.
    """
    from chisurf.core.experiments.pda2c import burstwise as bw
    from chisurf.core.project.session import capture_session
    from chisurf.core.project.storage import save_file
    from chisurf.plugins.burst.alex_suite.gui.alternation_model import container_setup
    from chisurf.plugins.core.formats.address import split_address
    from chisurf.plugins.core.formats.fluorescence.run_background import read_run_background

    container, member = split_address(str(run))
    if container is None or not member:
        raise click.ClickException("RUN must be a container run, e.g. m.pto/<run>")
    setup = json.loads(pathlib.Path(setup_file).read_text()) if setup_file else container_setup(container)
    detectors = setup.get("detectors") or {}
    if "G|G" not in detectors or "R|G" not in detectors:
        raise click.ClickException("no G|G / R|G detectors: pass --setup (the container stores none)")
    calibration = bw.accurate_calibration(str(run))
    missing = [k for k in ("alpha", "beta", "gamma", "delta") if k not in calibration]
    if missing:
        raise click.ClickException(f"the run stores no accurate-FRET calibration ({missing}); run csc accurate-fret first")
    forster_radius = r0 if r0 is not None else calibration.get("r0")
    if not forster_radius:
        raise click.ClickException("no Förster radius stored; pass --r0")
    stored = read_run_background(container, member.split("/")[0])
    background = {name: entry["rate_khz"] for name, entry in stored.items()}

    data = bw.pda_curve(
        str(run),
        green=bw.Stream.from_detector(detectors["G|G"]),
        red=bw.Stream.from_detector(detectors["R|G"]),
        window_length=window_ms * 1e-3,
        min_photons=min_photons,
        max_photons=max_photons,
        s_range=tuple(s_range),
    )
    fits, summaries = [], []
    for n in (int(v) for v in str(states).split(",") if v.strip()):
        result = bw.fit_states(
            data,
            n_states=n,
            corrections=calibration,
            forster_radius=float(forster_radius),
            background_green_khz=background.get("G|G", 0.0),
            background_red_khz=background.get("R|G", 0.0),
        )
        fits.append(result.fit)
        summaries.append(result.summary())
    target = pathlib.Path(session) if session else container.with_name(container.stem + "_pda.cs.pto")
    save_file(capture_session([data], fits), target)
    payload = {"selection": data.meta_data["burst_selection"], "fits": summaries, "session": str(target)}
    if as_json:
        click.echo(json.dumps(payload, indent=2, default=float))
        return
    sel = payload["selection"]
    click.echo(f"bursts      {sel['bursts_selected']} of {sel['bursts_in_run']} ({sel['stoichiometry_source']})")
    click.echo(f"windows     {sel['windows']} of {window_ms:g} ms")
    for fit in summaries:
        states_text = ", ".join(f"R={s['R']:.1f} s={s['sigma']:.1f} x={s['x']:.2f}" for s in fit["states"])
        click.echo(f"{fit['n_states']} state(s) chi2r {fit['chi2r']:.2f}  xD0 {fit['x_donor_only']:.2f}  {states_text}")
    click.echo(f"session     {target}")


@cli.command("titration")
@click.argument("series", type=click.Path(exists=True))
@click.option(
    "--populations", type=int, default=2, help="Populations shared across the whole series."
)
@click.option("--model", type=click.Choice(["hill", "one_site"]), default="hill")
@click.option("--unit", default="nM", help="Concentration unit, for the report only.")
@click.option("--min-photons", type=float, default=50.0, help="Minimum photons per burst.")
@click.option("--bins", type=int, default=81, help="Bins of the efficiency histogram.")
@click.option("--as-json", is_flag=True, help="Print the result as JSON.")
def titration(series, populations, model, unit, min_photons, bins, as_json) -> None:
    """Fit a titration series.

    SERIES is a CSV of ``concentration,burst_file`` rows (no header needed;
    a header line whose first field does not parse as a number is skipped).
    Paths are resolved relative to the series file.
    """
    import csv

    from chisurf.plugins.burst.alex_suite.api.histograms import Thresholds
    from chisurf.plugins.burst.alex_suite.api.titration import (
        Condition,
        run_titration,
    )

    root = pathlib.Path(series).parent
    conditions = []
    with open(series, newline="", encoding="utf-8") as handle:
        for row in csv.reader(handle):
            if len(row) < 2:
                continue
            try:
                concentration = float(row[0])
            except ValueError:
                continue  # header line
            path = pathlib.Path(row[1].strip())
            conditions.append(
                Condition(
                    concentration=concentration,
                    source=str(path if path.is_absolute() else root / path),
                    label=f"{concentration:g} {unit}",
                )
            )
    if len(conditions) < 2:
        raise click.ClickException(
            f"{series} holds {len(conditions)} usable rows; a titration needs at least 2"
        )

    result = run_titration(
        conditions,
        n_components=populations,
        binding_model=model,
        thresholds=Thresholds(total_min=min_photons),
        bins=bins,
    )
    payload = {
        "concentrations": result.stack.concentrations.tolist(),
        "centres": result.fit.centres.tolist(),
        "widths": result.fit.widths.tolist(),
        "fractions": result.fit.fractions.tolist(),
        "component": result.component,
        "chi2r": result.fit.chi2r,
    }
    if result.binding is not None:
        payload["binding"] = {
            "model": result.binding.model,
            "kd": result.binding.kd,
            "unit": unit,
            "hill": result.binding.hill,
            "f_min": result.binding.f_min,
            "f_max": result.binding.f_max,
            "chi2r": result.binding.chi2r,
        }
    if as_json:
        click.echo(json.dumps(payload, indent=2))
        return
    click.echo(f"conditions  {len(result.stack)}")
    for k, (centre, width) in enumerate(zip(result.fit.centres, result.fit.widths)):
        mark = " <-" if k == result.component else ""
        click.echo(f"population  {k}  E={centre:.3f}  sigma={width:.3f}{mark}")
    if result.binding is not None:
        click.echo(
            f"Kd          {result.binding.kd:.4g} {unit} "
            f"(hill {result.binding.hill:.2f}, chi2r {result.binding.chi2r:.3g})"
        )
    else:
        click.echo("Kd          not fitted (needs at least three concentrations)")


if __name__ == "__main__":
    cli()
