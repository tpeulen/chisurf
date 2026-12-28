"""``csc burst-variance``: the declared burst variance analyses of a burst run (``variance_analyses.yaml``)."""

from __future__ import annotations

import json
import pathlib

import click

from chisurf.core.cli.support import BurstTableParam
from chisurf.plugins.burst.workspace_io import plain_errors


@click.group(name="variance")
def cli():
    """Burst variance analysis: the analyses declared in variance_analyses.yaml (BVA, SVA, AVA, ...)."""


def _value(text: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


@cli.command("list")
def list_command() -> None:
    """The declared analyses and what each needs."""
    from chisurf.core.fluorescence.burst import variance

    for name, spec in variance.ANALYSES.items():
        click.echo(f"{name:6s} {spec.get('label', name)}: needs {spec.get('needs', '?')}")


@cli.command("run")
@click.argument("run", type=BurstTableParam(exists=True))
@click.option(
    "--analysis",
    "names",
    multiple=True,
    help="An analysis to run (repeat; default: every declared one).",
)
@click.option(
    "--set",
    "settings",
    multiple=True,
    metavar="NAME.KEY=VALUE",
    help="Override a setting, e.g. bva.photons_per_slice=10, sva.window_ms=0.5, "
    'ava.detectors=["G|G"] (repeat).',
)
@click.option(
    "--no-background",
    is_flag=True,
    help="Shot-noise bounds only (do not mix the run's stored background in).",
)
@click.option(
    "--setup",
    "setup_file",
    type=click.Path(exists=True),
    default=None,
    help="Detector setup JSON (default: the one the container stores).",
)
@click.option("--no-store", is_flag=True, help="Do not store the columns beside the bursts.")
@click.option("--as-json", is_flag=True, help="Print the summary as JSON.")
@plain_errors()
def run_command(run, names, settings, no_background, setup_file, no_store, as_json) -> None:
    """The declared analyses of every burst of RUN (``m.pto/<run>``).

    Each stores its SD and class columns (1 static, 0 dynamic above the burst's own static bound,
    -1 untested) beside the bursts.
    """
    from chisurf.core.fluorescence.burst import variance

    setup = json.loads(pathlib.Path(setup_file).read_text(encoding="utf-8")) if setup_file else None
    wanted: dict[str, dict] = {n: {} for n in (names or variance.ANALYSES)}
    for item in settings:
        key, _, value = item.partition("=")
        name, _, field = key.partition(".")
        if name not in variance.ANALYSES or not field:
            raise click.ClickException(
                f"--set {item}: expected NAME.KEY=VALUE with NAME in {sorted(variance.ANALYSES)}"
            )
        wanted.setdefault(name, {})[field] = _value(value)
    try:
        results, notes = variance.analyse_run(
            str(run), setup, wanted, store_results=not no_store, use_background=not no_background
        )
    except (ValueError, KeyError) as exc:
        raise click.ClickException(str(exc)) from exc
    summary = {
        f"{n} {d}".strip(): r.summary() for n, per in results.items() for d, r in per.items()
    }
    if as_json:
        click.echo(
            json.dumps({**summary, "notes": notes, "stored": not no_store}, indent=2, default=float)
        )
        return
    for key, s in summary.items():
        click.echo(
            f"{key:10s} tested {s['tested']} of {s['bursts']}, dynamic {s['dynamic']} "
            f"({100 * (s['dynamic_fraction'] if s['tested'] else 0.0):.1f} %)"
        )
    for note in notes:
        click.echo(note)
