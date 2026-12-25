"""Pair selection through IMP.bff's design_probe_network: the window's run,
the CLI and the REST endpoint reach the same selectors (olga, sites, network)."""

from __future__ import annotations

import json
import pathlib

import numpy as np
import pytest

bff = pytest.importorskip("IMP.bff")
if not hasattr(bff, "design_probe_network"):
    pytest.skip("IMP.bff without design_probe_network", allow_module_level=True)

DOOR = pathlib.Path.home() / "dev" / "imp.bff" / "test" / "input" / "av_structure_door"
PDB, FPS = DOOR / "t4l_3gun.pdb", DOOR / "t4l_network.fps.json"
if not PDB.exists():
    pytest.skip("imp.bff's T4L test input is not checked out", allow_module_level=True)


def _ensemble(directory: pathlib.Path, n: int = 4) -> pathlib.Path:
    atoms = [ln for ln in PDB.read_text().splitlines() if ln.startswith(("ATOM", "HETATM"))]
    out = []
    for m in range(n):
        shift = np.array([1.5, -1.0, 2.0]) * m
        out.append(f"MODEL     {m + 1:4d}")
        for ln in atoms:
            xyz = np.array([float(ln[30 + 8 * k : 38 + 8 * k]) for k in range(3)])
            if ln.startswith("ATOM") and int(ln[22:26]) > 75:
                xyz = xyz + shift
            out.append(f"{ln[:30]}{xyz[0]:8.3f}{xyz[1]:8.3f}{xyz[2]:8.3f}{ln[54:]}")
        out.append("ENDMDL")
    path = directory / "t4l_ens.pdb"
    path.write_text("\n".join(out) + "\nEND\n")
    return path


@pytest.mark.parametrize("method", ["olga", "sites", "network"])
def test_the_window_run_reaches_bff(tmp_path, method):
    from ..core.pair_run import PairParams, run_pair_selection

    params = PairParams(
        trajectory=str(_ensemble(tmp_path)),
        fps_json=str(FPS),
        use_av=True,
        av_samples=3000,
        err=0.03,
        max_pairs=3,
        method=method,
    )
    result = run_pair_selection(params)
    assert result.design is not None
    assert len(result.rows()) >= 1
    assert all(np.isfinite(r[2]) for r in result.rows())
    if method == "olga":
        assert len(result.rows()) == 3


def test_olga_through_bff_is_the_selector(tmp_path):
    from ..core.pair_run import PairParams, run_pair_selection

    params = PairParams(
        trajectory=str(_ensemble(tmp_path)),
        fps_json=str(FPS),
        use_av=True,
        av_samples=3000,
        err=0.03,
        max_pairs=4,
        method="olga",
    )
    d = run_pair_selection(params).design
    p = np.asarray(d.get_predictions())
    keep = [c for c in range(p.shape[1]) if c not in set(d.get_dropped())]
    pairs, _ = bff.select_probe_pairs(
        np.ascontiguousarray(p[:, keep]), np.asarray(d.get_rmsd()), 0.03, 4, True, 0.99
    )
    assert list(d.get_selected()) == [keep[k] for k in pairs]


def test_network_is_the_default_and_falls_back_to_olga_without_positions(tmp_path):
    from ..core.pair_run import PairParams, run_pair_selection

    assert PairParams().method == "network"
    # residues, no FPS JSON: Olga on attachment atoms, said in a note (no message box)
    params = PairParams(trajectory=str(_ensemble(tmp_path)), residues="40-45,100-105", max_pairs=2)
    result = run_pair_selection(params)
    assert result.design is None and len(result.rows()) == 2
    assert any("Olga" in n for n in result.notes) and not result.warnings
    with pytest.raises(ValueError):
        run_pair_selection(PairParams(trajectory=params.trajectory, measure="Rmp"))


def test_cli_and_rest(tmp_path):
    from click.testing import CliRunner

    from ..cli.main import main

    pdbs = tmp_path / "pdbs"
    pdbs.mkdir()
    _ensemble(pdbs)
    report, plan = tmp_path / "decay.txt", tmp_path / "plan.fps.json"
    res = CliRunner().invoke(
        main,
        [
            "select-pairs",
            "--fps",
            str(FPS),
            "--pdb-dir",
            str(pdbs),
            "--output",
            str(report),
            "--max-pairs",
            "3",
            "--err",
            "0.03",
            "--method",
            "network",
            "--plan",
            str(plan),
            "--options",
            json.dumps({"n_samples": 3000}),
        ],
    )
    assert res.exit_code == 0, res.output
    assert len(report.read_text().strip().splitlines()) == 1 + 1 + 3
    assert len(json.loads(plan.read_text())["Distances"]) == 3

    fastapi = pytest.importorskip("fastapi.testclient")
    from ..api.router import app

    out = fastapi.TestClient(app).post(
        "/fret/select-pairs",
        json={
            "fps_path": str(FPS),
            "pdb_dir": str(pdbs),
            "output_report": str(tmp_path / "r.txt"),
            "max_pairs": 3,
            "err": 0.03,
            "method": "olga",
            "options": {"n_samples": 3000},
        },
    )
    assert out.status_code == 200, out.text
    body = out.json()
    assert body["method"] == "olga" and len(body["selected_pairs"]) == 3
