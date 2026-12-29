"""Burst background plugin: the native emtk app is :mod:`.gui.app`."""

# The command that the conda package installs (rattler-recipe/collect_entry_points.py reads this line).
cli_entrypoint = "burst-background=chisurf.plugins.burst.burst_background.cli:cli"

__all__ = ["BackgroundViewModel"]


def __getattr__(name):
    if name == "BackgroundViewModel":
        from .view_model import BackgroundViewModel

        return BackgroundViewModel
    raise AttributeError(name)
