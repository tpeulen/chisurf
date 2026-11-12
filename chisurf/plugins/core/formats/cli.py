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
@click.option("--layout", default="", help="A decay layout (see 'list'); sniffed when not given.")
def slices(files, layout) -> None:
    """The decays FILES hold, one per line: index, file, label, stated polarisation, bins, counts."""
    from chisurf.plugins.core.formats import api

    i = 0
    for f in files:
        for s in api.cut(f, layout):
            click.echo(f"{i}\t{f}\t{s.label}\t{s.polarization or '-'}\t{s.counts.size}\t{s.counts.sum():.0f}")
            i += 1


@cli.command("setup")
@click.argument("path", type=click.Path(exists=True))
def setup(path) -> None:
    """Print the ChiSurf detector setup a Paris/Margarita info file states (JSON)."""
    from chisurf.plugins.core.formats import api

    name, s = api.read_setup(path)
    click.echo(json.dumps({"name": name, **s}, indent=1))


@cli.command("decays")
@click.argument("files", nargs=-1, required=True, type=click.Path(exists=True))
@click.option("--setup", "setup_path", required=True, type=click.Path(exists=True),
              help="Paris info file, or a JSON {name, detectors, windows, tttr_reading}.")
@click.option("--map", "map_", multiple=True, required=True,
              help="One per slice, in 'slices' order: SAMPLE:ROLE:DETECTOR:CHANNEL[:WINDOW], or '-' to leave it out.")
@click.option("--layout", default="")
@click.option("--dt", "dt_ns", type=float, default=None, help="Bin width [ns] for files that state none.")
@click.option("-o", "--out", required=True, type=click.Path())
def decays(files, setup_path, map_, layout, dt_ns, out) -> None:
    """Write the decay set OUT from FILES, every slice mapped onto a setup channel."""
    from chisurf.plugins.core.formats import api

    if setup_path.endswith(".json"):
        data = json.loads(open(setup_path, encoding="utf-8").read())
        setup = (data.pop("name", "setup"), data)
    else:
        setup = api.read_setup(setup_path)
    mapping = []
    for m in map_:
        if m == "-":
            mapping.append(None)
            continue
        parts = m.split(":")
        if len(parts) not in (4, 5):
            raise click.BadParameter(f"{m!r}: SAMPLE:ROLE:DETECTOR:CHANNEL[:WINDOW]")
        mapping.append({"sample": parts[0], "role": parts[1], "detector": parts[2],
                        "routing_channel": int(parts[3]), "window": parts[4] if len(parts) == 5 else ""})
    click.echo(f"wrote {api.decays_to_pto(list(files), mapping, out, setup, layout=layout, dt_ns=dt_ns)}")


main = cli
