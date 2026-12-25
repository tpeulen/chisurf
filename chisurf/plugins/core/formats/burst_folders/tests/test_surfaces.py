"""All three surfaces of the formats plugin's burst-folder import work: API, CLI, GUI.

The API is the single implementation; the CLI and the RPC services are thin
layers over it and the GUI wraps the same core module. What these tests pin
is the wiring — that each entrypoint loads, dispatches, and returns — plus
one end-to-end CLI conversion against a committed synthetic legacy sample.
"""

from __future__ import annotations

import pathlib
from types import SimpleNamespace

import pytest

from chisurf.core.plugin import load_manifest

PLUGIN_DIR = pathlib.Path(__file__).resolve().parents[1]
MANIFEST = PLUGIN_DIR.parent / "manifest.json"
#: Synthetic stand-in for a legacy burstwise analysis tree (3 stems, the real
#: layout and file contract); regenerate with ``data/make_burstwise_sample.py``.
SAMPLE = pathlib.Path(__file__).resolve().parent / "data" / "burstwise" / "burstwise_All 0.1066#60"
N_STEMS = 3


# -- manifest carries all three entrypoints --------------------------------------


def test_manifest_declares_cli_services_and_emtk():
    m = load_manifest(MANIFEST)
    assert m.id == "formats"
    entry = m.entrypoints
    assert entry.cli == "chisurf-formats=chisurf.plugins.core.formats.cli:cli"
    assert (
        entry.services
        == "chisurf.plugins.core.formats.burst_folders.backend.services:register_services"
    )
    assert entry.emtk == "chisurf.plugins.core.formats.gui.app:make_app"
    from chisurf.plugins.core.formats.cli import cli

    assert "burst-folders" in cli.commands


# -- API --------------------------------------------------------------------------


def test_api_settings_from_dict_roundtrip():
    from chisurf.plugins.core.formats.burst_folders.api import settings_from_dict

    s = settings_from_dict(
        {"source_mode": "mti_prefix", "dry_run": True, "mti_prefix_map": {"N:\\": "/data/"}}
    )
    assert s.source_mode == "mti_prefix"
    assert s.dry_run is True
    assert s.mti_prefix_map == {"N:\\": "/data/"}


def test_api_resolver_beside_mode(tmp_path: pathlib.Path):
    from chisurf.plugins.core.formats.burst_folders.api import ImportSettings, make_resolver

    # primary layout: <stem>.ht3 in the PARENT of the burstwise folder
    (tmp_path / "stemA.ht3").write_bytes(b"x")
    folder = tmp_path / "burstwise_x"
    folder.mkdir()
    r = make_resolver(folder, ImportSettings(source_mode="beside"))
    assert r("stemA", {}) == tmp_path / "stemA.ht3"
    assert r("missing", {}) is None

    # fallback: instrument file inside the folder itself
    (folder / "stemB.spc").write_bytes(b"x")
    assert r("stemB", {}) == folder / "stemB.spc"


def test_api_resolver_mti_prefix_mode(tmp_path: pathlib.Path):
    from chisurf.plugins.core.formats.burst_folders.api import ImportSettings, make_resolver

    real = tmp_path / "day" / "stemA.ht3"
    real.parent.mkdir()
    real.write_bytes(b"x")
    settings = ImportSettings(
        source_mode="mti_prefix", mti_prefix_map={"N:\\Singlem\\": str(tmp_path) + "/"}
    )
    mti = {"N:\\Singlem\\day\\stemA.ht3": 42.0}
    r = make_resolver(tmp_path, settings, mti)
    assert r("stemA", mti) == real


def test_api_import_folder_reports_stems():
    from chisurf.plugins.core.formats.burst_folders.api import import_folder

    report = import_folder(SAMPLE, {"source_mode": "none"})
    assert len(report.stems) == N_STEMS
    assert not report.containers  # nothing resolved -> nothing written


# -- CLI --------------------------------------------------------------------------


def test_cli_group_loads_and_has_commands():
    from chisurf.plugins.core.formats.burst_folders.cli import cli

    names = {c.name for c in cli.commands.values()}
    assert {"convert", "scan"} <= names


def test_cli_scan_runs_on_sample(capsys):
    pytest.importorskip("click")
    from click.testing import CliRunner

    from chisurf.plugins.core.formats.burst_folders.cli import cli

    runner = CliRunner()
    res = runner.invoke(cli, ["scan", str(SAMPLE)])
    assert res.exit_code == 0, res.output
    assert f"stems: {N_STEMS}" in res.output


def test_cli_convert_end_to_end(tmp_path: pathlib.Path):
    """One-stem mini-copy of the sample, a stand-in TTTR beside it, convert."""
    import shutil

    pytest.importorskip("click")
    from click.testing import CliRunner

    from chisurf.plugins.core.formats.burst_folders.cli import cli

    stem = "Split_44_132_75murea_sm-0000"
    day = tmp_path / "exp"
    work = day / "mini"
    for sub, ext in (("bi4_bur", ".bur"), ("bg4", ".bg4"), ("br4", ".br4"), ("BIDs", ".ht3.bst")):
        (work / sub).mkdir(parents=True)
        shutil.copy(SAMPLE / sub / f"{stem}_0{ext}", work / sub / f"{stem}_0{ext}")
    shutil.copytree(SAMPLE / "Info", work / "Info")
    # stand-in instrument file in the measurement folder -> 'beside' resolves
    tttr = pathlib.Path(__file__).resolve().parents[6] / "test" / "data" / "clsm" / "Leica_SP5.ptu"
    shutil.copy(tttr, day / f"{stem}.ht3")

    out_dir = tmp_path / "pto"
    runner = CliRunner()
    res = runner.invoke(cli, ["convert", str(work), "--source-mode", "beside", "-o", str(out_dir)])
    assert res.exit_code == 0, res.output
    # one container per MEASUREMENT folder ("exp" here), named after it
    container = out_dir / "exp.mmfdb.pto"
    assert container.is_file(), res.output

    # the burst table and both MLE companions landed, de-interleaved: the stem
    # holds 6 bursts, each preceded by a zero filler row in the legacy files
    from chisurf.plugins.core.formats.pto import Measurement

    with Measurement.open(container) as m:
        tables = {
            o.name.rsplit("/", 1)[-1]: o.uid for o in m.artifacts(artifact_kind="burst_table")
        }
        assert {"bursts", "mle_green", "mle_red"} <= set(tables), tables
        for name in ("bursts", "mle_green", "mle_red"):
            assert m.get_store(tables[name]).n_rows() == 6, name


# -- RPC services -----------------------------------------------------------------


def test_services_register_and_dispatch():
    from chisurf.plugins.core.formats.burst_folders.backend.services import register_services

    registered = {}

    class Dispatcher(SimpleNamespace):
        def register(self, name, handler):
            registered[name] = handler

    register_services(Dispatcher())
    assert "formats.burst_folders.import_folder" in registered
    assert "formats.burst_folders.describe" in registered

    contract = registered["formats.burst_folders.describe"]({})
    assert contract["status"] == "ok"
    assert contract["result"]["plugin"] == "formats"

    missing = registered["formats.burst_folders.import_folder"]({})
    assert missing["status"] == "error"


# -- GUI ---------------------------------------------------------------------------


def test_gui_create_app_returns_imtk_app():
    emtk_app = pytest.importorskip("emtk.app").ImApp
    from chisurf.plugins.core.formats.burst_folders.gui.app import create_app

    app = create_app()
    assert isinstance(app, emtk_app)
