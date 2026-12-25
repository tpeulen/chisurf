"""The Excitation Windows tool's example: the core simulated PIE measurement, cached in the settings."""

from __future__ import annotations

from pathlib import Path

from chisurf.core.fluorescence.simulation import pie_demo

#: The example's parameters: a two-colour PIE measurement whose pulses are known.
DEMO = {"seed": pie_demo.SEED, "n_photons": 300_000, **pie_demo.TRUTH}


def demo_folder() -> Path:
    """The settings-owned folder of the demo."""
    from chisurf.core.settings import get_path

    return get_path("settings") / "demos" / "excitation_windows"


def make_demo(folder: Path | None = None, *, overwrite: bool = False) -> Path:
    """The demo measurement in *folder* (default :func:`demo_folder`); written again with *overwrite*."""
    folder = demo_folder() if folder is None else Path(folder)
    if overwrite:
        (folder / pie_demo.STEM).unlink(missing_ok=True)
    return pie_demo.make_demo(folder, n_photons=DEMO["n_photons"])
