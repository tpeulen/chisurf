"""``chisurf-formats``: the formats plugin from the command line."""

from __future__ import annotations

import json

import click


@click.group("formats")
def cli() -> None:
    """Read other software's files into ChiSurf's formats."""


@cli.command("list")
def list_formats() -> None:
    """What can be read."""
    from chisurf.plugins.core.formats import api

    for group, items in api.formats().items():
        click.echo(group)
        for name, text in items.items():
            click.echo(f"  {name:16s} {text}")


@cli.command("slices")
@click.argument("files", nargs=-1, required=True, type=click.Path(exists=True))
@click.option("--layout", default="", help="A curve layout (see 'list'); sniffed when not given.")
def slices(files, layout) -> None:
    """The curves FILES hold, one per line: index, file, label, stated polarisation, points, sum."""
    from chisurf.plugins.core.formats import api

    i = 0
    for f in files:
        for s in api.cut(f, layout):
            click.echo(
                f"{i}\t{f}\t{s.label}\t{s.polarization or '-'}\t{s.counts.size}\t{s.counts.sum():.0f}"
            )
            i += 1


@cli.command("setup")
@click.argument("path", type=click.Path(exists=True))
def setup(path) -> None:
    """Print the ChiSurf detector setup a Paris/Margarita info file states (JSON)."""
    from chisurf.plugins.core.formats import api

    name, s = api.read_setup(path)
    click.echo(json.dumps({"name": name, **s}, indent=1))


@cli.command("curves")
@click.argument("files", nargs=-1, required=True, type=click.Path(exists=True))
@click.option(
    "--setup",
    "setup_path",
    required=True,
    type=click.Path(exists=True),
    help="Paris info file, or a JSON {name, detectors, windows, tttr_reading}.",
)
@click.option(
    "--map",
    "map_",
    multiple=True,
    required=True,
    help="One per slice, in 'slices' order: KIND:SAMPLE:ROLE[:DETECTOR/CHANNEL[,DETECTOR/CHANNEL]][:WINDOW], or '-' to leave it out.",
)
@click.option("--layout", default="")
@click.option(
    "--dx",
    type=float,
    default=None,
    help="Bin width (x unit of the kind) for files that state none.",
)
@click.option("-o", "--out", required=True, type=click.Path())
def curves(files, setup_path, map_, layout, dx, out) -> None:
    """Write the curve set OUT from FILES: what each slice is and the setup channels it was recorded on."""
    from chisurf.plugins.core.formats import api

    if setup_path.endswith(".json"):
        data = json.loads(open(setup_path, encoding="utf-8").read())
        setup = (data.pop("name", "setup"), data)
    else:
        setup = api.read_setup(setup_path)
    mapping: list[dict | None] = []
    for m in map_:
        if m == "-":
            mapping.append(None)
            continue
        parts = m.split(":")
        if not 3 <= len(parts) <= 5:
            raise click.BadParameter(f"{m!r}: KIND:SAMPLE:ROLE[:DETECTOR/CHANNEL[,...]][:WINDOW]")
        channels = [
            {"detector": d, "routing_channel": int(c)}
            for d, c in (
                x.rsplit("/", 1)
                for x in (parts[3].split(",") if len(parts) > 3 and parts[3] else [])
            )
        ]
        mapping.append(
            {
                "kind": parts[0],
                "sample": parts[1],
                "role": parts[2],
                "channels": channels,
                "window": parts[4] if len(parts) == 5 else "",
            }
        )
    click.echo(f"wrote {api.curves_to_pto(list(files), mapping, out, setup, layout=layout, dx=dx)}")


from chisurf.plugins.core.formats.burst_folders.cli.main import cli as _burst_folders  # noqa: E402

cli.add_command(_burst_folders, name="burst-folders")

main = cli


@cli.command("tables-to-pto")
@click.argument("spec", type=click.Path(exists=True))
@click.option("-o", "--out", required=True, type=click.Path())
def tables_to_pto_cmd(spec, out) -> None:
    """Write analysis tables (and their measurement) into the container OUT, as SPEC says.

    SPEC is a JSON file: {"raw": [instrument files], "raw_data": "sidecar"|"embed",
    "title": "...", "metadata": {category: {item: value}},
    "tables": [{"name", "path" (CSV), "artifact_kind", "operation_type", "row_grain",
    "algorithm", "parameters", "units", "items", "derived_from_previous"}]}. Relative paths
    are taken from the SPEC's folder.
    """
    from pathlib import Path

    from chisurf.plugins.core.formats import api

    base = Path(spec).parent
    s = json.loads(Path(spec).read_text(encoding="utf-8"))
    tables = [dict(t, path=str(base / t["path"])) if "path" in t else t for t in s["tables"]]
    raw = [str(base / r) for r in s.get("raw", [])]
    path = api.tables_to_pto(
        out,
        tables,
        raw=raw,
        raw_data=s.get("raw_data", "sidecar"),
        title=s.get("title", ""),
        metadata=s.get("metadata"),
    )
    click.echo(str(path))
