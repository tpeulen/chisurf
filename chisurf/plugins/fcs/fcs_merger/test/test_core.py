"""Migration tests for the FCS-Merger plugin (core / RPC / manifest / CLI)."""

import pathlib

import numpy as np


def _corr(seed: int) -> dict:
    rng = np.random.default_rng(seed)
    n = 32
    x = np.logspace(-3, 2, n)
    y = 0.5 / (1.0 + x) + 1.0 + rng.normal(0, 0.01, n)
    return {
        "x": x.tolist(),
        "y": y.tolist(),
        "duration": 10.0,
        "count_rate": 50.0,
        "channel_a": {"counts": 5e5},
        "channel_b": {"counts": 5e5},
    }


def test_core_average_and_merge_folder(tmp_path):
    from chisurf.plugins.fcs.fcs_merger.core import (
        compute_average_correlations,
        merge_folder,
        save_mean_correlation,
    )

    m = compute_average_correlations([_corr(1), _corr(2)])
    assert m["duration"] == 20.0
    assert np.any(np.asarray(m["ey"]) != 0)  # std error for >1 curve

    save_mean_correlation(m, tmp_path / "a.cor")
    res = merge_folder(tmp_path, tmp_path / "out.cor")
    assert res["n_curves"] == 1
    assert (tmp_path / "out.cor").exists()


def test_a_merged_error_column_never_holds_a_zero(tmp_path):
    """Repeats that agree give a standard error of exactly zero (RF-731).

    The reader inverts the fourth column into fit weights, so a zero there
    becomes an infinite weight; the merger must not write one.
    """
    from chisurf.plugins.core.formats.fluorescence.fcs.kristine import read_kristine
    from chisurf.plugins.fcs.fcs_merger.core import (
        compute_average_correlations,
        save_mean_correlation,
    )

    a, b = _corr(1), _corr(2)
    y_a, y_b = np.asarray(a["y"]), np.asarray(b["y"])
    # long lags, where the repeats converge on the same quantised value
    y_b[-4:] = y_a[-4:]
    b["y"] = y_b.tolist()

    m = compute_average_correlations([a, b])
    assert np.any(np.asarray(m["ey"]) == 0.0)  # the merge itself has zeros

    filename = tmp_path / "merged.cor"
    save_mean_correlation(m, filename)
    written = np.loadtxt(str(filename), delimiter="\t")
    assert written.shape[1] == 4
    assert np.all(written[:, 3] > 0.0)

    weights = np.asarray(read_kristine(str(filename))[0]["correlation_amplitude_weights"])
    assert np.all(np.isfinite(weights))


def test_the_merged_error_is_the_scatter_of_the_mean():
    """The mean of n noisy repeats scatters by sigma / sqrt(n); ``ey`` estimates that.

    For three curves the old error (divided by n, not n - 1) was 18 % too small.
    """
    from chisurf.plugins.fcs.fcs_merger.core import compute_average_correlations

    n_curves, sigma = 3, 0.01
    rng = np.random.default_rng(7)
    curves = [
        {**_corr(1), "x": np.arange(1.0, 20001.0), "y": 1.0 + rng.normal(0.0, sigma, 20000)}
        for _ in range(n_curves)
    ]
    merged = compute_average_correlations(curves)
    estimate = np.sqrt(np.mean(np.asarray(merged["ey"]) ** 2))
    scatter = np.std(np.asarray(merged["y"]) - 1.0)
    np.testing.assert_allclose(estimate, scatter, rtol=0.03)


def test_count_rate_survives_the_cor_round_trip(tmp_path):
    """The kHz count rate written to a ``.cor`` chunk must come back unchanged (RF-621)."""
    from chisurf.core.fluorescence.fcs.merge import _correlation_from_cor_array
    from chisurf.plugins.fcs.fcs_merger.core import (
        compute_average_correlations,
        merge_folder,
        parse_correlation_folder,
        save_mean_correlation,
    )

    m = compute_average_correlations([_corr(1), _corr(2)])
    assert m["count_rate"] == 50.0  # (5e5 + 5e5) / 2 / 10 s / 1000

    save_mean_correlation(m, tmp_path / "a.cor")
    parsed = parse_correlation_folder(tmp_path)
    assert len(parsed) == 1
    # counts are per channel: count_rate [kHz] * 1e3 * duration [s]
    assert parsed[0]["channel_a"]["counts"] == 50.0 * 1e3 * 20.0
    assert merge_folder(tmp_path)["count_rate"] == 50.0

    # the counts <-> rate conversion is the exact inverse of the consumer's
    arr = np.array([[1e-3, 1.5, 4.0], [1e-2, 1.4, 25.0], [1e-1, 1.2, 0.0]])
    c = _correlation_from_cor_array(arr)
    assert compute_average_correlations([c])["count_rate"] == 25.0


def test_inprocess_rpc_client(tmp_path):
    from chisurf.plugins.fcs.fcs_merger.gui.client import FcsMergerClient

    client = FcsMergerClient()
    r = client.average([_corr(1), _corr(2)])
    assert r["ok"] is True
    assert r["result"]["duration"] == 20.0


def test_manifest_and_entrypoints():
    from chisurf.core.plugin import load_manifest

    here = pathlib.Path(__file__).resolve().parent.parent
    m = load_manifest(here / "manifest.json")
    assert m is not None and m.id == "fcs_merger"
    assert m.menu_hidden is True
    assert m.entrypoints.cli and m.entrypoints.services
    names = {rpc.name for rpc in m.rpc_methods}
    assert "fcs_merger.merge_folder" in names


def test_cli(tmp_path, capsys):
    from chisurf.plugins.fcs.fcs_merger.cli.main import main
    from chisurf.plugins.fcs.fcs_merger.core import (
        compute_average_correlations,
        save_mean_correlation,
    )

    save_mean_correlation(compute_average_correlations([_corr(1), _corr(2)]), tmp_path / "c.cor")
    assert main([str(tmp_path), "--summary"]) == 0
    assert "merged" in capsys.readouterr().out


def test_a_folder_with_a_space_separated_curve_is_read(tmp_path):
    """Our own Kristine writer separates by spaces; the merger found "no correlation files"."""
    from chisurf.plugins.core.formats.fluorescence.fcs.kristine import write_kristine
    from chisurf.plugins.fcs.fcs_merger.core import merge_folder

    curve = _corr(1)
    x, y = np.asarray(curve["x"]), np.asarray(curve["y"])
    write_kristine(
        str(tmp_path / "a.cor"),
        correlation_time=x,
        correlation_amplitude=y,
        correlation_amplitude_uncertainty=np.full(x.size, 0.02),
        acquisition_time=10.0,
        mean_countrate=50.0,
    )
    merged = merge_folder(tmp_path)
    np.testing.assert_allclose(merged["y"], y)
    # the only curve keeps the errors it came with
    np.testing.assert_allclose(merged["ey"], 0.02)


def test_species_curves_without_photon_counts_are_averaged():
    """KeyError 'counts' when the correlator handed lifetime-filtered species over."""
    from chisurf.plugins.fcs.fcs_merger.core import compute_average_correlations

    curves = [
        {**_corr(i), "duration": 0.0, "channel_a": {"species": 0}, "channel_b": {"species": 1}}
        for i in (1, 2)
    ]
    merged = compute_average_correlations(curves)
    assert merged["count_rate"] == 0.0
    np.testing.assert_allclose(merged["y"], np.mean([c["y"] for c in curves], axis=0))
