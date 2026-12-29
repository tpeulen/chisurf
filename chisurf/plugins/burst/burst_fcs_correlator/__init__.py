"""Burst-wise FCS Correlator plugin.

Computes a correlation function for each burst of a burst run. The computation is in
:mod:`.core`, its RPC services in :mod:`.backend`; the window is the emtk app in
:mod:`.gui.app`, declared by ``burst_fcs_emtk.view.json``.
"""

from __future__ import annotations

from pathlib import Path

from chisurf.core.plugin import load_manifest

_manifest = load_manifest(Path(__file__).with_name("manifest.json"))
if _manifest is not None:
    name = _manifest.display_name
else:
    name = "Spectroscopy:Fluorescence Correlation Spectroscopy:Burst-wise FCS"

__all__ = ["name"]
