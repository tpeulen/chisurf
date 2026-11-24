"""Burst cleanup of a selected burst population.

A step of the burst pipelines (Burst Analysis and the ALEX Suite): Tukey fences on photophysics and
multi-molecule quantities plus the SVA flag (:mod:`chisurf.core.fluorescence.burst.cleanup`), the keep
mask stored beside the bursts. Window in :mod:`.gui`, command ``csc burst-cleanup``.
Theory: ``docs/concepts/burst_cleanup.md``.
"""

from __future__ import annotations

from pathlib import Path

from chisurf.core.plugin import load_manifest

icon = "🧹"

_manifest = load_manifest(Path(__file__).with_name("manifest.json"))
name = _manifest.display_name if _manifest else "Spectroscopy:Single-Molecule:Burst cleanup"
