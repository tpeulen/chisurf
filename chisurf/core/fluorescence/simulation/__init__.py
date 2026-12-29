"""The one place ChiSurf drives the photon simulator.

The simulator itself is not here and is not ChiSurf's. Diffusion through a focus,
kinetic exchange during a transit, micro-time patterns, anisotropy, ALEX, flow and
scanning all live in the TTTR library's ``SimEngine`` — C++ written for that
purpose, with its own tests and its own documentation
(``doc/simulator-guide.rst`` there is the reference for what a config means).

What lives here is the glue every ChiSurf caller needs: the engine's configuration
dictionary, whether the simulator is available, the seed, and writing a simulation as
a burst-analysis folder.

The rule that keeps it small: **anything that is physics goes to the simulator,
anything that is a ChiSurf file format stays here.** So the burst-folder writer is
here, because the ``.bur`` layout is a ChiSurf concern the TTTR library has no
opinion about; but there is deliberately no code here that samples a decay, walks
a kinetic scheme or places a molecule, because all three would be a second
implementation of something that already exists.

See :doc:`the species encoding reference </okf/references/simengine-species-encoding>`
for how to express a measurement in the engine's terms — the recurring mistake is
to look for a parameter named after the phenomenon rather than to encode it.
"""

from chisurf.core.fluorescence.simulation.alex_sm import simulate_alex_sm
from chisurf.core.fluorescence.simulation.engine import (
    build_engine,
    decay_spec,
    default_config,
    gaussian_focus,
    have_simulator,
    settings,
)
from chisurf.core.fluorescence.simulation.folders import write_burst_folder
from chisurf.core.fluorescence.simulation.rng import seeds

__all__ = [
    "build_engine",
    "decay_spec",
    "default_config",
    "gaussian_focus",
    "have_simulator",
    "simulate_alex_sm",
    "seeds",
    "settings",
    "write_burst_folder",
]
