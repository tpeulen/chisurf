"""A user ``experiment_configs.yaml`` is deprecated: the experiments come from the register alone.

A stale user copy used to be merged over the shipped experiments, so sections it lacked
(``ics``, ``pda``) went missing and sections it invented appeared. It is now ignored and
reported once.
"""

from __future__ import annotations

import logging

import yaml


def test_a_user_experiment_file_is_ignored_and_reported(tmp_path, monkeypatch, caplog) -> None:
    import chisurf.core.experiments as experiments
    from chisurf.core.experiments.bootstrap import _experiment_config

    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path))
    monkeypatch.setattr(experiments, "_WARNED", set())
    (tmp_path / "experiment_configs.yaml").write_text(
        yaml.safe_dump({"rics": {"name": "RICS", "readers": [], "models": []}}), encoding="utf-8"
    )
    with caplog.at_level(logging.WARNING):
        seen = set(_experiment_config())
        _experiment_config()
    assert {"ics", "pda", "tcspc"} <= seen and "rics" not in seen
    assert sum("deprecated and ignored" in r.getMessage() for r in caplog.records) == 1


def test_without_a_user_file_nothing_is_reported(tmp_path, monkeypatch, caplog) -> None:
    import chisurf.core.experiments as experiments

    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path))
    monkeypatch.setattr(experiments, "_WARNED", set())
    with caplog.at_level(logging.WARNING):
        assert experiments.warn_deprecated_user_config() is False
    assert not caplog.records
