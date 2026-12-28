"""*Load example* of the two inputs: the maps of :mod:`.demo` as datasets of the workspace."""

from __future__ import annotations

from pathlib import Path


def _add(path: Path, note: str) -> dict:
    from chisurf.core.plugin.workspace_input import register_result

    dataset = register_result(str(path), kind="setup", name=path.stem)
    return {"datasets": [dataset.unique_identifier], "note": note}


def intensity() -> dict:
    """Add the brightness map to the workspace."""
    from .demo import example_files

    return _add(example_files()[0], "Example: a disc with a spot twice as bright, 32 x 32 pixels.")


def lifetimes() -> dict:
    """Add the lifetime map to the workspace."""
    from .demo import DEMO, example_files

    note = f"Example: {DEMO['outer_ns']:g} ns, and {DEMO['inner_ns']:g} ns in the spot."
    return _add(example_files()[1], note)
