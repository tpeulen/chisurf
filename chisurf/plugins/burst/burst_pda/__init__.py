"""Burst cleanup and burst-wise PDA of a selected burst population.

Two steps of the burst pipelines (Burst Analysis and the ALEX Suite): the **Burst cleanup**
(:mod:`chisurf.core.fluorescence.burst.cleanup`, Tukey fences on photophysics and
multi-molecule quantities plus the SVA flag, stored beside the bursts) and the **burst-wise PDA**
that fits the cleaned population (:mod:`.core`, over
:mod:`chisurf.core.experiments.pda2c.burstwise`). Windows in :mod:`.gui`, commands
``csc burst-pda cleanup|fit``. Theory: ``docs/concepts/burst_cleanup.md``, ``docs/concepts/pda2c.md``.
"""

from __future__ import annotations

from pathlib import Path

from chisurf.core.plugin import load_manifest

icon = "🧹"

_manifest = load_manifest(Path(__file__).with_name("manifest.json"))
name = _manifest.display_name if _manifest else "Spectroscopy:Single-Molecule:Burst PDA"

__all__ = ["name"]
