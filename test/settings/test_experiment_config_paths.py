"""The packaged experiment configuration must actually be found (RF-022/RF-264).

``chisurf/gui/main_helper.py`` used to resolve the shipped defaults through
``get_path('cs')`` — not a valid ``path_type``, so the old catch-all branch
returned ``~/.chisurf`` and ``source_config_file`` pointed at a file that never
exists. Nothing raised: the startup "experiment configuration update available"
prompt simply never fired, the first-run copy was never seeded, and the merge
with the shipped defaults silently degenerated to the user's own (possibly
years-old) copy — offering experiments whose readers and models had since been
renamed or removed.

These tests pin both halves: the single resolver every consumer now uses, and
the fact that a mistyped ``path_type`` fails loudly instead of resolving to the
settings directory.
"""

from __future__ import annotations

import pathlib

import pytest

from chisurf.core.experiments import get_experiment_config_files
from chisurf.core.settings import path_utils


def test_the_register_declares_the_experiments() -> None:
    """The packaged half of the pair is the data-type register, and it declares experiments."""
    from chisurf.core.experiments import packaged_experiment_config
    from chisurf.core.registry import data_types

    register, _ = get_experiment_config_files()
    assert register == data_types._FILE and register.is_file()
    config = packaged_experiment_config()
    assert {"tcspc", "fcs", "pda"} <= set(config["experiment_types"])
    assert all(config[k]["readers"] for k in config["experiment_types"])


def test_user_experiment_config_follows_the_settings_directory(tmp_path, monkeypatch) -> None:
    """The user half lives in the settings directory, override included."""
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path))
    register, user = get_experiment_config_files()
    assert user == tmp_path / "experiment_configs.yaml"
    assert user != register


def test_no_experiment_yaml_is_shipped() -> None:
    """The experiments live in the register; the old packaged YAML is gone."""
    assert not (pathlib.Path(path_utils.__file__).parent / "experiment_configs.yaml").exists()


def test_unknown_path_type_raises() -> None:
    """A mistyped path type raises instead of silently yielding the settings dir."""
    with pytest.raises(ValueError):
        path_utils.get_path("cs")
