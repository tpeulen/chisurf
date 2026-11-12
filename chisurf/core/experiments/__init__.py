import copy
import logging
import pathlib

import yaml

import chisurf.core.experiments.deer
import chisurf.core.experiments.fcs
import chisurf.core.experiments.globalfit
import chisurf.core.experiments.mfd
import chisurf.core.experiments.modelling
import chisurf.core.experiments.pda2c
import chisurf.core.experiments.tcspc
from chisurf.core.experiments.core import Experiment
from chisurf.core.settings import get_path

#: Experiment sections that no longer exist, with the section that replaced them.
#:
#: The per-user settings file is a full copy of the packaged one, and it is
#: merged *on top* of it — so a section only the old copy knows about survives
#: forever unless it is dropped. Two things then go wrong at once: the stale key
#: is registered as an experiment of its own (:func:`load_experiment_types`
#: gives every unknown top-level section an :class:`Experiment`, so the user
#: sees two PDA entries), and its reader and model *lists* shadow the packaged
#: ones, because merging replaces a list rather than extending it — the
#: experiment silently loses everything that was added since.
#:
#: A stale section is therefore discarded rather than merged: its content was
#: written against a layout that no longer exists, so the packaged section is
#: the only one that can be right. Customizations inside it (a detector's
#: channels, a time window) are lost once, at the version that renames it.
SUPERSEDED_SECTIONS: dict[str, str] = {
    # Three-colour PDA stopped being an experiment of its own: the colour count
    # is a setting of the one PDA reader, so both colour counts live in `pda`.
    "pda2c": "pda",
    "pda3c": "pda",
}


def migrate_experiment_config(config: dict) -> dict:
    """Drop superseded experiment sections from a loaded configuration mapping.

    Applied to every configuration file as it is read, so no consumer of
    ``experiment_configs.yaml`` has to know the history.

    Parameters
    ----------
    config : dict
        Parsed ``experiment_configs.yaml`` content.

    Returns
    -------
    dict
        The same mapping without the sections listed in
        :data:`SUPERSEDED_SECTIONS`, at the top level and under
        ``experiment_types``. Modified in place and returned for convenience.

    Examples
    --------
    >>> migrate_experiment_config({'pda2c': {'models': ['m']}, 'pda': {}})
    {'pda': {}}
    """
    if not isinstance(config, dict):
        return config
    types_section = config.get("experiment_types")
    for stale, successor in SUPERSEDED_SECTIONS.items():
        dropped = config.pop(stale, None)
        if isinstance(types_section, dict):
            dropped = types_section.pop(stale, None) or dropped
        if dropped is not None:
            logging.info(
                "experiment configuration: dropping the superseded '%s' section; '%s' replaces it",
                stale,
                successor,
            )
    return config


def _load_yaml_config(path: pathlib.Path) -> dict:
    """Load a YAML configuration file and return its contents as a dict.

    Superseded experiment sections are dropped on the way out (see
    :func:`migrate_experiment_config`).

    Parameters
    ----------
    path : pathlib.Path
        Path to the YAML file.

    Returns
    -------
    dict
        Parsed YAML content, or an empty dict on failure.
    """
    try:
        with open(str(path), encoding="utf-8") as fp:
            return migrate_experiment_config(yaml.safe_load(fp) or {})
    except Exception:
        return {}


def _deep_merge_dicts(base: dict, override: dict) -> dict:
    """Recursively merge override into base without mutating the inputs.

    Lists replace, except ``models``: the shipped models always stay, and a
    model the user file adds is appended. The user file starts as a copy of
    the packaged one, so replacing the list froze the model set at the day of
    that copy -- a model added since never appeared, and one renamed since
    silently vanished.

    Examples
    --------
    >>> _deep_merge_dicts({'t': {'models': ['a', 'b']}}, {'t': {'models': ['old', 'a']}})
    {'t': {'models': ['a', 'b', 'old']}}
    """
    result = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge_dicts(result[key], value)
        elif key == "models" and isinstance(value, list) and isinstance(result.get(key), list):
            result[key] = result[key] + [m for m in value if m not in result[key]]
        else:
            result[key] = copy.deepcopy(value)
    return result


def get_experiment_config_files() -> tuple[pathlib.Path, pathlib.Path]:
    """The register that declares the experiments, and the per-user override file.

    The experiments (readers and models of each) are declared in the data-type register
    (:func:`chisurf.core.registry.data_types.experiments_config`); a user file
    ``experiment_configs.yaml`` in the settings directory, when present, is merged over them
    (:func:`_deep_merge_dicts`). This is the one place the pair is resolved -- the GUI, the
    agent bootstrap and :func:`load_experiment_types` all go through it.

    Returns
    -------
    tuple of pathlib.Path
        ``(register, user)``.
    """
    from chisurf.core.registry import data_types

    return data_types._FILE, pathlib.Path(get_path("settings")) / "experiment_configs.yaml"


def packaged_experiment_config() -> dict:
    """The experiments the register declares (see :func:`get_experiment_config_files`)."""
    from chisurf.core.registry.data_types import experiments_config

    return experiments_config()


def load_experiment_types():
    """Load the experiment types the register declares (user overrides merged).

    In addition to entries under the top-level ``experiment_types`` mapping,
    this function ensures that every top-level experiment section (except
    ``"experiment_types"`` and ``"global"``) receives an
    :class:`Experiment` instance. This makes the registry robust against
    partially updated user configuration files where a new experiment (e.g.
    ``pch``) has been added without a corresponding ``experiment_types``
    entry.
    """
    _register, user_config_file = get_experiment_config_files()

    # The register's experiments, the user's overrides merged on top.
    config = packaged_experiment_config()
    if user_config_file.is_file():
        user_config = _load_yaml_config(user_config_file)
        config = _deep_merge_dicts(config, user_config)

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
