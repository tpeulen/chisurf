"""Command Line Interface for Burst Selection."""

from __future__ import annotations

import json
from typing import Any

import click

from chisurf.core.datastore import column_names, read_csv_table
from chisurf.core.fluorescence.burst import tttrlib_search
from chisurf.core.fluorescence.burst.table import read_burst_table

from ..api.contract import (
    analysis_request_from_payload,
    analysis_result_to_payload,
    contract_descriptor,
)
from ..api.features import extract_features, fit_gmm
from ..api.models import AnalysisSettings, BurstFilterMode, TttrlibSearchSettings
from ..api.selection import analyze_request
from ..api.serialization import settings_from_dict


def load_json_file(path: str | None) -> dict[str, Any]:
    """Load a JSON file if a path is provided."""
    if not path:
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


#: Searches of ChiSurf itself, beside the ones tttrlib registers.
_OWN_SEARCHES = (BurstFilterMode.COUNT_RATE.value, BurstFilterMode.LEE.value)


def _search_name(settings: AnalysisSettings) -> str:
    """The search of *settings* as ``--search`` names it."""
    used = BurstFilterMode(settings.photon_filter.used_filter)
    if used == BurstFilterMode.TTTRLIB:
        return settings.photon_filter.tttrlib_search.algorithm
    return used.value


def create_settings(
    settings_file: str | None = None,
    min_photons: int | None = None,
    photon_window: int | None = None,
    time_window: float | None = None,
    n_ph_max: int | None = None,
    count_rate_window: float | None = None,
    output_formats: list[str] | None = None,
    search: str | None = None,
) -> AnalysisSettings:
    """Analysis settings: the defaults, then *settings_file*, then the options given (not ``None``)."""
    settings = settings_from_dict(load_json_file(settings_file) or {})
    photon_filter = settings.photon_filter
    count_rate = {"n_ph_max": n_ph_max, "time_window": count_rate_window}
    count_rate = {k: v for k, v in count_rate.items() if v is not None}
    if search is None and count_rate:
        search = BurstFilterMode.COUNT_RATE.value
    if search is not None and search != _search_name(settings):
        registered = tttrlib_search.algorithms()
        if search in registered:
            photon_filter.used_filter = BurstFilterMode.TTTRLIB
            photon_filter.tttrlib_search = TttrlibSearchSettings(algorithm=search)
        elif search in _OWN_SEARCHES:
            photon_filter.used_filter = BurstFilterMode(search)
        else:
            known = ", ".join([*registered, *_OWN_SEARCHES])
            raise click.UsageError(f"Unknown search {search!r}. Known: {known}.")
    if count_rate and photon_filter.used_filter != BurstFilterMode.COUNT_RATE:
        raise click.UsageError("--n-ph-max and --count-rate-window need --search count_rate.")
    for name, value in count_rate.items():
        setattr(photon_filter.count_rate_filter, name, value)

    if min_photons is not None:
        settings.burst_detection.min_photons = min_photons
    window = {"m": photon_window, "T": time_window}
    window = {k: v for k, v in window.items() if v is not None}
    if window and photon_filter.used_filter == BurstFilterMode.TTTRLIB:
        algorithm = photon_filter.tttrlib_search.algorithm
        defaults = tttrlib_search.defaults(algorithm)
        if any(name not in defaults for name in window):
            raise click.UsageError(
                f"The search {algorithm} has no photon window or time window; set its parameters "
                "in --settings-file."
            )
        photon_filter.tttrlib_search.parameters.update(window)
    if photon_window is not None:
        settings.burst_detection.photon_window = photon_window
    if time_window is not None:
        settings.burst_detection.time_window = time_window
    if output_formats:
        settings.output_formats = output_formats
    return settings


@click.group(context_settings={"help_option_names": ["-h", "--help"]}, invoke_without_command=True)
@click.option("--version", is_flag=True, help="Show the version and exit.")
@click.pass_context
def cli(ctx: click.Context, version: bool) -> None:
    """Burst Selection CLI.

    Analyze TTTR files, inspect ``.bur`` files, fit GMMs, or serve the API over ZMQ.
    """
    if version:
        click.echo("Burst Selection CLI v1.0.0")
        return
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@cli.command()
@click.argument("files", nargs=-1, type=click.Path(exists=True, dir_okay=False))
@click.option("--filetype", default=None, help="Explicit TTTR file type for tttrlib.")
@click.option(
    "--settings-file",
    type=click.Path(exists=True),
    help="JSON file with analysis settings; an option given on the command line wins over it.",
)
@click.option(
    "--output-dir", type=click.Path(file_okay=False), help="Directory for generated .bur files."
)
@click.option(
    "--format",
    "output_formats",
    multiple=True,
    help="Default pto. 'pto' writes the bursts into the measurement's own "
    "container beside the photons; 'bur' also writes the legacy "
    "companion folder, for tools that read it.",
)
@click.option(
    "--search",
    default=None,
    help="Burst search: a name of tttrlib's registry (sliding_window, maxtree, cusum_sprt, ...), "
    "count_rate or lee. Default sliding_window, as in the Burst Selection window.",
)
@click.option(
    "--min-photons", default=None, type=int, help="Minimum photons per burst. Default 60."
)
@click.option(
    "--photon-window",
    default=None,
    type=int,
    help="Photons per window of the sliding-window search. Default 10.",
)
@click.option(
    "--time-window",
    default=None,
    type=float,
    help="Window duration of the sliding-window search, in seconds. Default 0.0005.",
)
@click.option(
    "--n-ph-max",
    default=None,
    type=int,
    help="Count-rate filter: photons per window; selects --search count_rate. Default 60.",
)
@click.option(
    "--count-rate-window",
    default=None,
    type=float,
    help="Count-rate filter: window in seconds; selects --search count_rate. Default 0.001.",
)
@click.option("--windows-json", type=click.Path(exists=True), help="PIE windows JSON file.")
@click.option(
    "--detectors-json", type=click.Path(exists=True), help="Detector definitions JSON file."
)
@click.option(
    "--mmfdb/--no-mmfdb",
    "use_mmfdb",
    default=False,
    show_default=True,
    help="Register the run in MMFDB (raw inputs linked to a sample, burst tables, and the "
    "co-located output folder) so downstream tools such as ndX can open it.",
)
@click.option(
    "--db",
    "db_path",
    type=click.Path(dir_okay=False),
    default=None,
    help="MMFDB SQLite path for --mmfdb. Defaults to the configured database.",
)
@click.option(
    "--token",
    envvar="MMFDB_TOKEN",
    default=None,
    help="Authenticated MMFDB session token (or set MMFDB_TOKEN).",
)
@click.option("--sample-id", default=None, help="Existing MMFDB sample ID to link the run to.")
@click.option(
    "--sample-name",
    default=None,
    help="Existing sample name to resolve when --sample-id is not given.",
)
@click.option(
    "--selected-setup", default=None, help="Detector setup label stored in MMFDB metadata."
)
@click.option(
    "--legacy-output/--no-legacy-output",
    "legacy_output",
    default=None,
    help="Write the legacy burstwise output folder next to the TTTR files "
    "(default: on when --mmfdb so ndX has a folder to open).",
)
def analyze(
    files: list[str],
    filetype: str | None,
    settings_file: str | None,
    output_dir: str | None,
    output_formats: list[str],
    search: str | None,
    min_photons: int | None,
    photon_window: int | None,
    time_window: float | None,
    n_ph_max: int | None,
    count_rate_window: float | None,
    windows_json: str | None,
    detectors_json: str | None,
    use_mmfdb: bool,
    db_path: str | None,
    token: str | None,
    sample_id: str | None,
    sample_name: str | None,
    selected_setup: str | None,
    legacy_output: bool | None,
) -> None:
    """Analyze TTTR FILES with the shared Burst Selection API.

    With ``--mmfdb`` the run is archived to MMFDB: raw inputs are registered and
    linked to a sample (``raw+sample``), burst tables are stored, and the
    co-located burst output folder is registered as a single group whose
    artifact ID is reported in the output (consumed by ndX).
    """
    if not files:
        click.echo("No files specified. Use --help for usage information.", err=True)
        return

    settings = create_settings(
        settings_file=settings_file,
        min_photons=min_photons,
        photon_window=photon_window,
        time_window=time_window,
        n_ph_max=n_ph_max,
        count_rate_window=count_rate_window,
        output_formats=list(output_formats),
        search=search,
    )

    detector_values = load_json_file(detectors_json)
    window_values = load_json_file(windows_json)
    if not window_values:
        from chisurf.core.fluorescence.burst.streams import gates_record

        window_values = gates_record(detector_values, None)

    if use_mmfdb:
        _analyze_with_mmfdb(
            files=list(files),
            filetype=filetype,
            windows=window_values,
            detectors=detector_values,
            settings=settings,
            db_path=db_path,
            token=token,
            sample_id=sample_id,
            sample_name=sample_name,
            selected_setup=selected_setup,
            legacy_output=legacy_output,
        )
        return

    # A `.bur` companion needs somewhere to be written: either an explicit
    # --output-dir or the legacy burstwise folder. Without one of the two the
    # request is honoured for `pto` only and the companion is dropped -- so
    # resolve it here rather than let the run report success having written
    # nothing the caller asked for.
    wants_folder = "bur" in settings.output_formats
    legacy = legacy_output if legacy_output is not None else (wants_folder and not output_dir)
    if wants_folder and not legacy and not output_dir:
        raise click.UsageError(
            "--format bur needs somewhere to write: pass --output-dir, or "
            "--legacy-output for the burstwise companion folder."
        )

    request = analysis_request_from_payload(
        {
            "files": list(files),
            "filetype": filetype,
            "windows": window_values,
            "detectors": detector_values,
            "settings": settings,
            "output_dir": output_dir,
            "legacy_output": legacy,
        }
    )
    result = analyze_request(request)
    click.echo(json.dumps(analysis_result_to_payload(result), indent=2, default=str))


def _analyze_with_mmfdb(
    *,
    files: list[str],
    filetype: str | None,
    windows: dict[str, Any],
    detectors: dict[str, Any],
    settings: AnalysisSettings,
    db_path: str | None,
    token: str | None,
    sample_id: str | None,
    sample_name: str | None,
    selected_setup: str | None,
    legacy_output: bool | None,
) -> None:
    """Run analysis with MMFDB registration (``raw+sample -> BS``).

    Reuses the backend ``analyze_files_handler`` (the same path the GUI and RPC
    use) so input registration, burst tables, and the output-folder group are
    registered identically. Prints the service response, including
    ``mmfdb_artifacts`` with the artifact IDs ndX can open.
    """
    from dataclasses import asdict

    from mmfdb.repository import MFDatabase
    from mmfdb.samples.sample_manager import find_sample_by_name
    from mmfdb.store.database_resolver import resolve_database_path

    from chisurf.core.transform.mmfdb import session_from_auth

    from ..backend.services import analyze_files_handler

    db = MFDatabase(db_path or resolve_database_path())
    try:
        if not token:
            raise click.UsageError("--mmfdb requires --token or MMFDB_TOKEN.")
        session = session_from_auth(db, {"token": token})
        resolved_sample_id = sample_id
        if not resolved_sample_id:
            if not sample_name:
                raise click.UsageError("--mmfdb requires --sample-id or --sample-name.")
            # Analysis must not silently create an unowned sample as a side
            # effect. Sample creation belongs to an authenticated sample
            # management workflow; this command only links an existing sample.
            resolved_sample_id = find_sample_by_name(db, sample_name)
            if not resolved_sample_id:
                raise click.UsageError(
                    f"No existing MMFDB sample named {sample_name!r}; "
                    "create it in sample management or pass --sample-id."
                )

        legacy = True if legacy_output is None else legacy_output
        response = analyze_files_handler(
            files=files,
            filetype=filetype,
            windows=windows or {},
            detectors=detectors or {},
            settings=asdict(settings),
            legacy_output=legacy,
            selected_setup=selected_setup,
            mmfdb={
                "enabled": True,
                "sample_id": resolved_sample_id,
                "register_missing_inputs": True,
            },
            mmfdb_db=db,
            mmfdb_session=session,
        )
        click.echo(json.dumps(response, indent=2, default=str))
    finally:
        db.close()


@cli.command("contract")
def contract_cmd() -> None:
    """Print the JSON workflow contract for node/RPC integrations."""
    click.echo(json.dumps(contract_descriptor(), indent=2, default=str))


@cli.command("inspect")
@click.argument("bur_file", type=click.Path(exists=True, dir_okay=False))
def inspect_cmd(bur_file: str) -> None:
    """Inspect a saved ``.bur`` file."""
    # All the columns, text ones included; the features come from the numeric
    # ones. len() on a column mapping is the column count, not the row count --
    # which is exactly the mistake this shape invites.
    store = read_csv_table(bur_file)
    if store is None:
        raise click.ClickException(f"{bur_file} is not a delimited burst table")
    df = read_burst_table(bur_file)
    features = extract_features([df])
    summary = {
        "path": bur_file,
        "n_rows": int(store.n_rows()),
        "columns": [str(store[i].name()) for i in range(store.n_columns())],
        "feature_columns": column_names(features),
        "n_bursts": int(store.n_rows()),
    }
    click.echo(json.dumps(summary, indent=2))


@cli.command("fit-gmm")
@click.argument("bur_file", type=click.Path(exists=True, dir_okay=False))
@click.option("--settings-file", type=click.Path(exists=True), help="JSON file with GMM settings.")
@click.option("--settings", "settings_json", default=None, help="Inline JSON GMM settings.")
def fit_gmm_cmd(bur_file: str, settings_file: str | None, settings_json: str | None) -> None:
    """Fit a Gaussian mixture model to burst features from BUR_FILE."""
    df = read_burst_table(bur_file)
    settings = settings_from_dict(
        {"gmm": (load_json_file(settings_file) or json.loads(settings_json or "{}"))}
    )
    features = extract_features([df])
    result = fit_gmm(features, settings.gmm)
    click.echo(json.dumps(result, indent=2, default=str))


@cli.command("serve")
@click.option("--host", default="127.0.0.1", show_default=True, help="Host to bind.")
@click.option("--cmd-port", default=8765, show_default=True, type=int, help="ZMQ command port.")
@click.option("--pub-port", default=8766, show_default=True, type=int, help="ZMQ PUB port.")
def serve(host: str, cmd_port: int, pub_port: int) -> None:
    """Serve Burst Selection methods over ZMQ."""
    from ..server.methods import serve

    serve(host=host, cmd_port=cmd_port, pub_port=pub_port)


if __name__ == "__main__":
    cli()
