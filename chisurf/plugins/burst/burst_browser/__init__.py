"""Burst browser: the native emtk app is :mod:`.gui.app`."""

__all__ = ["BurstBrowserViewModel"]


def __getattr__(name):
    if name == "BurstBrowserViewModel":
        from .view_model import BurstBrowserViewModel

        return BurstBrowserViewModel
    raise AttributeError(name)
