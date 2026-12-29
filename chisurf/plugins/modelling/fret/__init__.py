"""
FRET Docking & Screening Plugin
================================

What FPS (FRET Positioning System) and Olga do: rigid-body docking,
screening and the choice of label pairs. IMP.bff computes the accessible
volumes, IMP reads and writes structures and RMF files.

Reference
---------
- Kalinin, S., Peulen, T., et al. (2012). *Nature Methods* 9(12), 1218-1225.
- Dimura, M., Peulen, T., et al. (2016). *Nature Communications* 7, 10947.
"""

from __future__ import annotations

name = "Structure:FRET:Docking & Screening"
description = (
    "Rigid-body FRET-restrained docking, structure-library screening, "
    "and Metropolis Monte Carlo sampling using accessible-volume (AV) "
    "calculations."
)
cli_entrypoint = "fret=chisurf.plugins.modelling.fret.cli.main:main"

# Expose core modules and actions.
from .core import (
    av,
    distance,
    engine,
    evaluate,
    imp_engine,
    io,
    olga_greedy,
    pair_selection,
    results,
    screening,
    trajectory,
)
from .core.av import compute_av, compute_avs_for_structure, load_structure_with_vdw
from .core.distance import (
    average_distance,
    chi2_score,
    distance_between_mean_positions,
    mean_fret_distance,
    model_distance,
)
from .core.engine import DistanceRestraint, RigidBody, SpringParameters
from .core.imp_engine import DockingParameters, DockingResult, dock, refine, score, screen
from .core.io import load_structure, write_pdb
from .core.screening import score_single_structure, screen_structure_library
