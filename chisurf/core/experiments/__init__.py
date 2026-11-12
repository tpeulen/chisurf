import chisurf.core.experiments.deer
import chisurf.core.experiments.fcs
import chisurf.core.experiments.globalfit
import chisurf.core.experiments.mfd
import chisurf.core.experiments.modelling
import chisurf.core.experiments.pda2c
import chisurf.core.experiments.tcspc
from chisurf.core.experiments.core import Experiment


def packaged_experiment_config() -> dict:
    """The experiments the data-type register declares, in the mapping layout the loaders read
    (:func:`chisurf.core.registry.data_types.experiments_config`)."""
    from chisurf.core.registry.data_types import experiments_config

    return experiments_config()


def load_experiment_types():
    """Load the experiment types the register declares.

    In addition to entries under the top-level ``experiment_types`` mapping,
    this function ensures that every top-level experiment section (except
    ``"experiment_types"`` and ``"global"``) receives an
    :class:`Experiment` instance. This makes the registry robust against
    partially updated user configuration files where a new experiment (e.g.
    ``pch``) has been added without a corresponding ``experiment_types``
    entry.
    """
    config = packaged_experiment_config()

    experiment_types: dict[str, Experiment] = {}

    # First, honor explicit experiment_types definitions when present.
    type_defs = config.get("experiment_types", {}) or {}
    if isinstance(type_defs, dict):
        for key, value in type_defs.items():
            if not isinstance(value, dict):
                value = {}
            name = value.get("name", key)
            hidden = bool(value.get("hidden", False))
            experiment_types[key] = Experiment(name, hidden)

    # Next, ensure that all top-level experiment sections have an Experiment
    # object, even if they are missing from experiment_types. This prevents
    # KeyError when new experiments are added only under their own section.
    for key in list(config.keys()):
        if key in ("experiment_types", "global"):
            continue
        if key not in experiment_types:
            experiment_types[key] = Experiment(name=key, hidden=False)

    return experiment_types


# Load experiment types at import time so chisurf.core.experiments.types is ready
types = load_experiment_types()
