"""Burst background plugin: the native emtk app is :mod:`.gui.app`."""

__all__ = ["BackgroundViewModel"]


def __getattr__(name):
    if name == "BackgroundViewModel":
        from .view_model import BackgroundViewModel

        return BackgroundViewModel
    raise AttributeError(name)
