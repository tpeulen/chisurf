"""Stoichiometry variance analysis (SVA) of a burst run: does a burst's S change inside the burst?

The computation is :mod:`chisurf.core.fluorescence.burst.sva` (Qt-free); this plugin is its
window (:mod:`.gui.app`, emtk) and its command (``csc burst-sva``). The theory page is
``docs/concepts/sva.md``.
"""

from __future__ import annotations

from pathlib import Path

from chisurf.core.plugin import load_manifest

icon = "📏"

_manifest = load_manifest(Path(__file__).with_name("manifest.json"))
name = _manifest.display_name if _manifest else "Spectroscopy:Single-Molecule:SVA"

__all__ = ["name"]
