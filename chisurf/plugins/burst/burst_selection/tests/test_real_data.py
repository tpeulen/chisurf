"""Real-data tests for the Burst Selection API and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from click.testing import CliRunner

from chisurf.core.datastore import column_names, row_count, store_from_rows
from chisurf.plugins.burst.burst_selection.api.io import load_tttr
from chisurf.plugins.burst.burst_selection.api.models import (
    AnalysisSettings,
    BurstDetectionSettings,
    DeltaMacroTimeFilterSettings,
    GMMSettings,
    PhotonFilterSettings,
)
from chisurf.plugins.burst.burst_selection.api.selection import (
    analyze_file,
    apply_photon_filters,
    drop_short_bursts,
    find_bursts,
)
from chisurf.plugins.burst.burst_selection.cli import cli
from chisurf.plugins.core.formats.fluorescence.burst import generate_burst_dataframe

DATA_DIR = Path(__file__).resolve().parent / "data" / "bh_spc132_sm_dna"
BH_SPC_FILE = DATA_DIR / "m000.spc"
STREAM_CHANNELS = [0, 1, 8, 9]


def real_data_settings() -> AnalysisSettings:
    """Return deterministic settings for the bundled BH SPC example."""
    settings = AnalysisSettings()
    # Asks for "bur" explicitly: the default is ["pto"], the measurement's own
    # container, and these tests read the *legacy* companion.
    settings.output_formats = ["pto", "bur"]
    settings.photon_filter = PhotonFilterSettings(
        channels=STREAM_CHANNELS,
        filter_active=False,
        delta_macro_time_filter=DeltaMacroTimeFilterSettings(dT_min=0.0),
        max_gap=4,
    )
    settings.burst_detection = BurstDetectionSettings(
        min_photons=20,
        photon_window=10,
        time_window=1e-3,
    )
    settings.gmm = GMMSettings(
        covariance_type="spherical",
        random_state=42,
        max_iter=50,
        n_init=1,
    )
    return settings


@pytest.fixture()
def bur_file(tmp_path: Path) -> Path:
    """Analyze the real BH SPC file and return the generated .bur path."""
    result = analyze_file(BH_SPC_FILE, settings=real_data_settings(), output_dir=tmp_path)
    return Path(result.output_paths["bur"])


def assert_tables_equal(left, right):
    """Compare two column-addressable tables, column for column.

    The replacement for ``assert_frame_equal`` now that the burst layer produces
    stores. It checks the same things that mattered here -- the column names in
    order, the row count, and every value -- and nothing that did not (an index a
    store does not have).
    """
    assert column_names(left) == column_names(right)
    assert row_count(left) == row_count(right)
    for name in column_names(left):
        a, b = np.asarray(left[name]), np.asarray(right[name])
        if a.dtype.kind in "fiu" and b.dtype.kind in "fiu":
            np.testing.assert_allclose(
                a.astype(float), b.astype(float), equal_nan=True, err_msg=name
            )
        else:
            assert list(a) == list(b), name


def test_real_bh_spc_channel_mask_uses_stream_channels() -> None:
    """The bundled BH SPC example uses stream channels 0/8 green and 1/9 red."""
    tttr = load_tttr(BH_SPC_FILE)
    selected = apply_photon_filters(tttr, real_data_settings().photon_filter)
    selected_mask = selected.astype(bool)
    assert set(np.unique(tttr.routing_channel[selected_mask]).tolist()) == set(STREAM_CHANNELS)
    assert int(selected_mask.sum()) == 126887


def test_real_bh_spc_analyze_file_matches_core_burst_dataframe(tmp_path: Path) -> None:
    """Real BH SPC API analysis should match the existing core burst helper."""
    tttr = load_tttr(BH_SPC_FILE)
    settings = real_data_settings()
    selected = apply_photon_filters(tttr, settings.photon_filter)
    # The same two bounds `analyze_file` applies: the gap the settings ask for
    # (not this function's default), and the photon minimum, which every search
    # honours now rather than the sliding-window one alone.
    start_stop = find_bursts(
        selected,
        max_gap=settings.photon_filter.max_gap if settings.photon_filter.use_gap_fill else 0,
    )
    start_stop = drop_short_bursts(start_stop, max(2, settings.burst_detection.min_photons))
    api_result = analyze_file(BH_SPC_FILE, settings=settings, output_dir=tmp_path)
    core_df = generate_burst_dataframe(
        start_stop=start_stop,
        filename=BH_SPC_FILE,
        tttr=tttr,
        windows={},
        detectors={},
        include_interleaved_zeros=True,
    )
    api_df = store_from_rows(api_result.dataframes[str(BH_SPC_FILE)])

    assert_tables_equal(api_df, core_df)
    assert api_result.metadata == {
        "n_photons": 174438,
        "n_selected": 126887,
        "n_bursts": int(len(start_stop)),
        "macro_time_resolution": float(tttr.header.macro_time_resolution),
        # an SPC file records no ALEX phase: nothing is guessed
        "alex_phase": {},
    }
    assert api_result.metadata["n_bursts"] == 1928
    assert Path(api_result.output_paths["bur"]).exists()


def test_real_bh_spc_cli_inspect_uses_generated_bur(bur_file: Path) -> None:
    """The CLI inspect command should summarize a real generated .bur file."""
    result = CliRunner().invoke(cli, ["inspect", str(bur_file)])
    payload = json.loads(result.output)
    assert result.exit_code == 0
    assert payload["n_rows"] == 3857
    assert "nphotons" in payload["feature_columns"]


def test_real_bh_spc_cli_fit_gmm_uses_generated_bur(bur_file: Path) -> None:
    """The CLI fit-gmm command should fit features from a real generated .bur file."""
    result = CliRunner().invoke(
        cli,
        ["fit-gmm", str(bur_file), "--settings", '{"covariance_type":"spherical","n_init":1}'],
    )
    payload = json.loads(result.output)
    assert result.exit_code == 0
    assert payload["n_components"] == 1
    # one label per burst; the .bur has 3857 rows because it is zero-interleaved
    assert len(payload["labels"]) == 1928
