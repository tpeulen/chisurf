"""Tests for the Burst Selection Click CLI."""

from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner

from chisurf.core import cli as core_cli
from chisurf.core.cli import _discover_plugin_metadata, _parse_cli_entrypoint
from chisurf.plugins.burst.burst_selection.api.models import (
    AnalysisSettings,
    BurstDetectionSettings,
    DeltaMacroTimeFilterSettings,
    PhotonFilterSettings,
)
from chisurf.plugins.burst.burst_selection.api.selection import analyze_file
from chisurf.plugins.burst.burst_selection.cli.main import cli as cli_module
from chisurf.plugins.burst.burst_selection.tests.bur_file import write_bur_of

DATA_FILE = Path(__file__).resolve().parent / "data" / "bh_spc132_sm_dna" / "m000.spc"
STREAM_CHANNELS = [0, 1, 8, 9]


def real_data_settings() -> AnalysisSettings:
    """Return deterministic settings for the bundled BH SPC example."""
    settings = AnalysisSettings()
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
    return settings


def test_inspect_command(tmp_path: Path) -> None:
    """The inspect command should summarize a real generated .bur file."""
    bur_path = write_bur_of(DATA_FILE, real_data_settings(), tmp_path)
    result = CliRunner().invoke(cli_module, ["inspect", str(bur_path)])
    payload = json.loads(result.output)
    assert result.exit_code == 0
    assert payload["n_rows"] == 3857


def test_fit_gmm_command(tmp_path: Path) -> None:
    """The fit-gmm command should fit features from a real generated .bur file."""
    bur_path = write_bur_of(DATA_FILE, real_data_settings(), tmp_path)
    result = CliRunner().invoke(
        cli_module,
        ["fit-gmm", str(bur_path), "--settings", '{"covariance_type":"spherical","n_init":1}'],
    )
    payload = json.loads(result.output)
    assert result.exit_code == 0
    assert payload["n_components"] == 1
    # one label per burst; the .bur has 3857 rows because it is zero-interleaved
    assert len(payload["labels"]) == 1928


def test_entrypoint_is_discoverable() -> None:
    """Plugin CLI metadata should be discoverable by the core CLI scanner."""
    metadata = list(_discover_plugin_metadata())
    burst_selection = [
        item for item in metadata if str(item["module_path"]).endswith("burst_selection")
    ][0]
    alias, module_path, attr = _parse_cli_entrypoint(str(burst_selection["cli_entrypoint"]))
    assert (alias, module_path, attr) == (
        "burst-selection",
        "chisurf.plugins.burst.burst_selection.cli",
        "cli",
    )


def test_core_cli_forwards_to_burst_selection_analyze(tmp_path: Path) -> None:
    """The core CLI should forward subcommands to the Burst Selection CLI."""
    result = CliRunner().invoke(
        core_cli.cli,
        [
            "burst-selection",
            "analyze",
            str(DATA_FILE),
            "--output-dir",
            str(tmp_path),
            "--min-photons",
            "20",
        ],
    )
    payload = json.loads(result.output)
    assert result.exit_code == 0
    assert payload["metadata"]["n_photons"] == 174438


def test_analyze_command_uses_shared_api(tmp_path: Path) -> None:
    """The analyze command should run the shared API request object on real data."""
    result = CliRunner().invoke(
        cli_module,
        [
            "analyze",
            str(DATA_FILE),
            "--output-dir",
            str(tmp_path),
            "--min-photons",
            "20",
        ],
    )
    payload = json.loads(result.output)
    assert result.exit_code == 0
    assert payload["metadata"]["n_photons"] == 174438


def test_analyze_mmfdb_registers_raw_sample_and_group(tmp_path: Path) -> None:
    """``analyze --mmfdb`` registers raw+sample, burst tables, and a single
    output-folder group whose artifact resolves to the on-disk burst folder —
    the handoff Burst Selection -> ndX relies on.
    """
    import shutil

    from mmfdb.provenance.result_registry import set_global_db
    from mmfdb.repository import MFDatabase

    # Copy the fixture so the co-located burst output folder lands in tmp.
    spc = tmp_path / "m000.spc"
    shutil.copy(DATA_FILE, spc)
    det_json = tmp_path / "det.json"
    det_json.write_text(
        json.dumps(
            {
                "G|G": {
                    "chs": [0, 8],
                    "micro_time_ranges": [[0, 4095]],
                    "g_factor": 1,
                    "l1": 0,
                    "l2": 0,
                },
                "R|G": {
                    "chs": [1, 9],
                    "micro_time_ranges": [[0, 4095]],
                    "g_factor": 1,
                    "l1": 0,
                    "l2": 0,
                },
            }
        )
    )
    db_path = tmp_path / "mmfdb.sqlite"
    auth_db = MFDatabase(db_path)
    try:
        from mmfdb.models import SampleDefinition
        from mmfdb.samples.sample_manager import create_sample
        from mmfdb.security.auth import create_session

        auth_db.ensure_user("cli-user")
        token = create_session(auth_db.conn, "cli-user")["token"]
        sample_id = create_sample(auth_db, SampleDefinition(name="DNA burst sample"))
        auth_db.conn.commit()
    finally:
        auth_db.close()

    try:
        result = CliRunner().invoke(
            cli_module,
            [
                "analyze",
                str(spc),
                "--filetype",
                "SPC-130",
                "--detectors-json",
                str(det_json),
                "--min-photons",
                "20",
                "--mmfdb",
                "--db",
                str(db_path),
                "--token",
                token,
                "--sample-id",
                sample_id,
                "--selected-setup",
                "BS",
            ],
        )
        assert result.exit_code == 0, result.output
        payload = json.loads(result.output)
        assert payload["ok"] is True
        artifacts = payload["result"]["mmfdb_artifacts"]
        assert artifacts["input_artifacts"], "raw input not registered"
        assert artifacts["burst_table_artifacts"], "burst table not registered"
        (stored,) = artifacts["container_artifacts"].values()

        # The database hands out the container (mmfdb.datasets.open): what ndX opens.
        from chisurf.plugins.core.formats.analysis_path import list_runs

        db = MFDatabase(db_path)
        try:
            opened = Path(db.open_dataset(stored))
        finally:
            db.close()
        assert len(list_runs(opened)) == 1
        opened.unlink()
    finally:
        set_global_db(None)


def test_contract_command_outputs_workflow_contract() -> None:
    """The CLI should expose the machine-readable workflow contract."""
    result = CliRunner().invoke(cli_module, ["contract"])
    payload = json.loads(result.output)
    assert result.exit_code == 0
    assert payload["plugin_id"] == "burst_selection"
    assert "AnalyzeFiles" in payload["inputs"]
    assert "AnalysisResult" in payload["outputs"]
    assert "burst_selection.jobs.analyze_files" in payload["rpc_methods"]


def _n_bursts(*options: str, path: Path) -> int:
    result = CliRunner().invoke(cli_module, ["analyze", str(path), *options])
    assert result.exit_code == 0, result.output
    rows = [r for t in json.loads(result.output)["dataframes"].values() for r in t]
    return sum(1 for r in rows if (r.get("Number of Photons") or 0) > 0)


def test_the_command_line_searches_as_the_window_does(tmp_path: Path) -> None:
    """``analyze`` without options gives the window's bursts, not the count-rate filter's."""
    import shutil

    from chisurf.plugins.burst.burst_selection.gui.model import BurstSelectionModel

    window = BurstSelectionModel().analysis_settings()
    rows = analyze_file(DATA_FILE, settings=window).dataframes
    wanted = sum(1 for t in rows.values() for r in t if (r.get("Number of Photons") or 0) > 0)
    assert wanted == 71

    copies = [Path(shutil.copy(DATA_FILE, tmp_path / f"{i}.spc")) for i in range(3)]
    assert _n_bursts(path=copies[0]) == wanted
    assert _n_bursts("--search", "count_rate", path=copies[1]) != wanted
    assert _n_bursts("--n-ph-max", "60", path=copies[2]) != wanted  # names the same filter


def test_options_not_given_leave_the_settings_file_alone(tmp_path: Path) -> None:
    """The option defaults used to overwrite the file's values."""
    from chisurf.plugins.burst.burst_selection.api.models import BurstFilterMode
    from chisurf.plugins.burst.burst_selection.cli.main import create_settings

    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps(
            {
                "burst_detection": {"min_photons": 35, "photon_window": 7, "time_window": 0.002},
                "photon_filter": {
                    "used_filter": "count_rate",
                    "count_rate_filter": {"n_ph_max": 25, "time_window": 0.003},
                },
            }
        )
    )
    s = create_settings(str(path))
    assert (s.burst_detection.min_photons, s.burst_detection.photon_window) == (35, 7)
    assert s.burst_detection.time_window == 0.002
    assert s.photon_filter.count_rate_filter.n_ph_max == 25
    assert s.photon_filter.used_filter == BurstFilterMode.COUNT_RATE
    # An option given wins.
    s = create_settings(str(path), min_photons=80, search="sliding_window", time_window=0.001)
    assert s.burst_detection.min_photons == 80
    assert s.photon_filter.used_filter == BurstFilterMode.TTTRLIB
    assert s.photon_filter.tttrlib_search.parameters == {"T": 0.001}


def test_an_unknown_search_is_named(tmp_path: Path) -> None:
    result = CliRunner().invoke(cli_module, ["analyze", str(DATA_FILE), "--search", "nonsense"])
    assert result.exit_code == 2 and "Unknown search 'nonsense'" in result.output
