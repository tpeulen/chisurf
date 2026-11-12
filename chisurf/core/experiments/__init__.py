import pathlib

import chisurf.core.experiments.deer
import chisurf.core.experiments.fcs
import chisurf.core.experiments.globalfit
import chisurf.core.experiments.mfd
import chisurf.core.experiments.modelling
import chisurf.core.experiments.pda2c
import chisurf.core.experiments.tcspc
from chisurf.core.experiments.core import Experiment
from chisurf.core.settings import get_path

def get_experiment_config_files() -> tuple[pathlib.Path, pathlib.Path]:
    """The register that declares the experiments, and the deprecated per-user override file.

    The experiments (readers and models of each) are declared in the data-type register
    (:func:`chisurf.core.registry.data_types.experiments_config`). A user file
    ``experiment_configs.yaml`` in the settings directory is no longer read
    (:func:`warn_deprecated_user_config`); its path is resolved here so it can be reported and
    removed.

    Returns
    -------
    tuple of pathlib.Path
        ``(register, user)``.
    """
    from chisurf.core.registry import data_types

    return data_types._FILE, pathlib.Path(get_path("settings")) / "experiment_configs.yaml"


_WARNED: set = set()


def warn_deprecated_user_config() -> bool:
    """Log once that a user ``experiment_configs.yaml`` is no longer read; whether one exists.

    The experiments come from the data-type register alone. What people customised in that file
    (a reader's settings) is remembered per file type by the settings window of a dropped file;
    onboarding's *Update experiments* removes the old file.
    """
    _register, user = get_experiment_config_files()
    if not user.is_file():
        return False
    if str(user) not in _WARNED:
        _WARNED.add(str(user))
        import logging

        logging.getLogger(__name__).warning(
            "%s is deprecated and ignored: experiments come from the data-type register "
            "(chisurf/core/registry/data_types.json). Remove the file (onboarding: Update experiments).",
            user,
        )
    return True


def packaged_experiment_config() -> dict:
    """The experiments the register declares (see :func:`get_experiment_config_files`)."""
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
    warn_deprecated_user_config()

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
