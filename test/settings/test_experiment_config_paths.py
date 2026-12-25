"""The experiments (readers and models of each) come from the data-type register alone."""

from __future__ import annotations

import pathlib

import pytest

from chisurf.core.settings import path_utils


def test_the_register_declares_the_experiments() -> None:
    from chisurf.core.experiments import load_experiment_types, packaged_experiment_config

    config = packaged_experiment_config()
    assert {"tcspc", "fcs", "pda"} <= set(config["experiment_types"])
    assert all(config[k]["readers"] for k in config["experiment_types"])
    assert set(load_experiment_types()) == set(config["experiment_types"])


def test_a_file_in_the_settings_folder_changes_nothing(tmp_path, monkeypatch) -> None:
    from chisurf.core.experiments.bootstrap import _experiment_config

    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path))
    before = _experiment_config()
    (tmp_path / "experiment_configs.yaml").write_text(
        "rics: {name: RICS, readers: [], models: []}\n"
    )
    assert _experiment_config() == before


def test_a_left_over_file_is_reported_not_passed_over(tmp_path, monkeypatch, caplog) -> None:
    from chisurf.core.experiments.bootstrap import ensure_experiments_registered

    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path))
    ensure_experiments_registered(force=True)
    assert "experiment_configs.yaml" not in caplog.text
    (tmp_path / "experiment_configs.yaml").write_text("rics: {name: RICS}\n")
    ensure_experiments_registered(force=True)
    assert f"{tmp_path / 'experiment_configs.yaml'} is ignored" in caplog.text


def test_no_experiment_yaml_is_shipped() -> None:
    assert not (pathlib.Path(path_utils.__file__).parent / "experiment_configs.yaml").exists()


def test_unknown_path_type_raises() -> None:
    """A mistyped path type raises instead of silently yielding the settings dir."""
    with pytest.raises(ValueError):
        path_utils.get_path("cs")
