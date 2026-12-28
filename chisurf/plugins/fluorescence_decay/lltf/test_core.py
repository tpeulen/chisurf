from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from chisurf.plugins.fluorescence_decay.lltf.core.fitter import fit_lifetime
from chisurf.plugins.fluorescence_decay.lltf.core.settings import get_default_settings

HERE = Path(__file__).parent
EXAMPLE_DIR = HERE / "example"
DECAY_FILE = EXAMPLE_DIR / "5-44_D0.dat"
IRF_FILE = EXAMPLE_DIR / "IRF_D0.dat"
CONFIG_FILE = EXAMPLE_DIR / "config.yml"


if not (DECAY_FILE.exists() and IRF_FILE.exists() and CONFIG_FILE.exists()):
    pytest.skip("LLTF example data not available", allow_module_level=True)


def test_get_default_settings_loads_bundled_yaml() -> None:
    """Default LLTF settings load without a setuptools runtime dependency."""
    settings = get_default_settings()

    assert isinstance(settings, dict)
    assert settings


@pytest.mark.parametrize("n_lifetimes", [1, 2])
def test_fit_lifetime_example_data(tmp_path, n_lifetimes: int) -> None:
    """Basic smoke test for the fit_lifetime API using bundled example data."""
    output_file = tmp_path / f"lltf_n{n_lifetimes}.json"
    plot_file = tmp_path / f"lltf_n{n_lifetimes}.png"

    with CONFIG_FILE.open("r", encoding="utf-8") as fh:
        config = yaml.safe_load(fh)

    # the bundled config searches for the optimal component count, which ignores
    # n_lifetimes and starts from randomised values - switch it off so the
    # assertions below are about the number of lifetimes that was requested
    config["lifetime_fit_parameter"]["find_optimal"] = False

    result = fit_lifetime(
        decay_file=str(DECAY_FILE),
        irf_file=str(IRF_FILE),
        n_lifetimes=n_lifetimes,
        skiprows=0,
        delimiter=None,
        time_column=0,
        counts_column=1,
        output_file=str(output_file),
        plot_file=str(plot_file),
        verbose=False,
        config=config,
        save_intermediate_results=False,
        intermediate_results_base_filename=None,
    )

    # Basic invariants on the returned result
    assert result["n_lifetimes"] == n_lifetimes
    assert isinstance(result["lifetime_spectrum"], list)
    assert len(result["lifetime_spectrum"]) == 2 * n_lifetimes

    # Files should have been written and be parseable
    assert output_file.exists()
    assert plot_file.exists()

    with output_file.open("r", encoding="utf-8") as fh:
        json.load(fh)


def test_the_switch_for_the_output_is_not_undone_by_the_settings_file(tmp_path, capsys):
    """The shipped settings say verbose: false, so -v printed nothing."""
    from chisurf.plugins.fluorescence_decay.lltf.core.fitter import fit_lifetime

    missing = str(tmp_path / "missing.txt")
    for verbose, config, printed in (
        (True, {"verbose": False}, True),
        (False, {"verbose": True}, True),
        (False, {}, False),
    ):
        with pytest.raises(Exception):
            fit_lifetime(missing, missing, verbose=verbose, config=config)
        assert ("Loading decay data" in capsys.readouterr().out) is printed
