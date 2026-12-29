"""``csc export-burst-folder``: a container written as a burst folder, without the window."""

from __future__ import annotations

import click


@click.command("export-burst-folder")
@click.argument("container", type=click.Path(exists=True))
@click.argument("out_dir", type=click.Path(), required=False)
@click.option("--plan", is_flag=True, help="List what each analysis becomes and write nothing.")
def cli(container: str, out_dir: str | None, plan: bool) -> None:
    """Write the burst runs of CONTAINER (.pto) as burst folders below OUT_DIR.

    A folder holds bi4_bur/<name>.bur, one table per further analysis (bv4, 2c4, bg4, ...)
    with one row per burst, and Info/ with the photon file and how it was read. OUT_DIR
    defaults to the folder of CONTAINER.
    """
    from chisurf.plugins.core.formats.fluorescence.burst_folder_export import (
        export_burst_folder,
        plan_burst_folder,
    )

    if plan:
        rows = plan_burst_folder(container)
        for row in rows:
            click.echo(f"{row['run']:40s} {row['operation']:28s} -> {row['ending'] or '(skipped)'}")
        if not rows:
            click.echo("no analysis runs")
        return
    try:
        written = export_burst_folder(container, out_dir)
    except (OSError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
    for path in written:
        click.echo(f"wrote       {path}")
