"""The composed analysis: bursts -> selection -> sub-ensemble decay -> distance.

This is the workflow the `fret-from-bursts` skill describes, run end to end on
a real Becker & Hickl single-molecule DNA measurement. The skill is prose and
cannot be tested; what can be tested is that every primitive it tells the
assistant to use behaves as it claims — because a skill built on a wrong
assumption produces confident nonsense rather than an error.

The scientific payoff is the last test: the FRET efficiency from the donor
lifetime must agree with the proximity ratio of the selected bursts. Those are
independent observables, so agreement is evidence that the whole chain — burst
indices, channel roles, decay construction, IRF, fitting — is right.
"""

from __future__ import annotations

import pathlib
import re

import numpy as np
import pytest

DATA = (
    pathlib.Path(__file__).resolve().parents[2]
    / "chisurf"
    / "plugins"
    / "burst"
    / "burst_selection"
    / "tests"
    / "data"
    / "bh_spc132_sm_dna"
)
SKILLS = pathlib.Path(__file__).resolve().parents[2] / "chisurf/core/agent/skills_builtin"
BUR_DIR = DATA / "burstwise_All 0.1000#15" / "bi4_bur"
FILE_TYPE = "SPC-130"
GREEN, RED = [0, 8], [1, 9]
#: The whole measurement. A subset is not a cheaper version of this test: with
#: three of the ten files the FRET population keeps only ~2600 donor photons,
#: the two-component fit stops being determined (reduced chi-square 0.43) and
#: the efficiency comes out at 0.14 instead of 0.53. Too few photons is a real
#: failure mode of this analysis, not a testing inconvenience.
FILES = tuple(f"m{index:03d}.spc" for index in range(10))
N_BINS = 4096


@pytest.fixture(scope="module")
def bursts():
    """Return the burst table of the sample measurement, with proximity ratios."""
    pd = pytest.importorskip("pandas")
    if not BUR_DIR.is_dir():
        pytest.skip(f"no burst analysis at {BUR_DIR}")

    frames = []
    for path in sorted(BUR_DIR.glob("*.bur")):
        if path.stem + ".spc" not in FILES:
            continue
        table = pd.read_csv(path, sep="\t")
        table = table[table["Number of Photons"] > 0].copy()
        table["file"] = path.stem + ".spc"
        frames.append(table)
    if not frames:
        pytest.skip("no .bur tables for the selected files")

    table = pd.concat(frames, ignore_index=True)
    green = table["Number of Photons (green)"].to_numpy(float)
    red = table["Number of Photons (red)"].to_numpy(float)
    table["PR"] = red / (green + red)
    return table


def _stream(name):
    """Return (routing channels, micro times) of one photon file."""
    tttrlib = pytest.importorskip("tttrlib")
    data = tttrlib.TTTR(str(DATA / name), FILE_TYPE)
    return np.asarray(data.routing_channels), np.asarray(data.micro_times)


def _cross_check_of_the_skill() -> str:
    """The Python block of the burst-search skill that compares the counts."""
    skill = (SKILLS / "burst-search" / "SKILL.md").read_text(encoding="utf-8")
    return next(
        block for block in re.findall(r"```python\n(.*?)```", skill, re.S) if "END" in block
    )


@pytest.mark.parametrize("written", ["now", "by an older program"])
def test_the_cross_check_of_the_skill_passes_on_a_right_table(written, bursts):
    """It sliced ``photons[first:last]``: right for the old folder, one photon short in every
    burst of a table the program writes now, so the assistant stopped at a correct analysis."""
    pd = pytest.importorskip("pandas")
    if written == "now":
        from chisurf.plugins.burst.burst_selection.api.selection import analyze_file

        detectors = {"green": {"chs": GREEN}, "red": {"chs": RED}}
        result = analyze_file(DATA / FILES[0], filetype=FILE_TYPE, detectors=detectors)
        table = pd.DataFrame(next(iter(result.dataframes.values())))
        table = table[pd.to_numeric(table["Number of Photons"], errors="coerce") > 0].copy()
        table["file"] = FILES[0]
    else:
        table = bursts.copy()
    code = _cross_check_of_the_skill().replace("(G|G)", "(green)").replace("(R|G)", "(red)")
    names = {"bursts": table, "WORKDIR": str(DATA), "Path": pathlib.Path}
    exec(compile(code, "SKILL.md", "exec"), names)  # noqa: S102 - our own documentation
    assert names["END"] == (written == "now")


def test_the_photon_indices_of_the_old_folder_have_an_exclusive_end(bursts):
    """The sample folder is one of those; the tests below slice it accordingly."""
    counted = {"green": 0, "red": 0}
    for name in FILES:
        routing, _ = _stream(name)
        part = bursts[bursts["file"] == name]
        for first, last in zip(part["First Photon"].astype(int), part["Last Photon"].astype(int)):
            window = routing[first:last]
            counted["green"] += int(np.isin(window, GREEN).sum())
            counted["red"] += int(np.isin(window, RED).sum())

    assert counted["green"] == int(bursts["Number of Photons (green)"].sum())
    assert counted["red"] == int(bursts["Number of Photons (red)"].sum())


def test_the_measurement_has_a_donor_only_and_a_fret_population(bursts):
    """The reference the workflow depends on has to actually be there."""
    donor_only = bursts[bursts.PR < 0.2]
    fret = bursts[(bursts.PR >= 0.5) & (bursts.PR <= 0.7)]

    assert len(donor_only) > 50, "no donor-only population to use as a reference"
    assert len(fret) > 50, "no bursts in the requested FRET window"


@pytest.fixture(scope="module")
def analysis(bursts, tmp_path_factory, clean_module_session):
    """Run the whole chain once: decays, IRF, fits, efficiency."""
    from chisurf.core.fluorescence.burst.irf_bg import extract_irf_background

    tttrlib = pytest.importorskip("tttrlib")
    workspace = tmp_path_factory.mktemp("setcspc")

    populations = {
        "donor_only": bursts.PR < 0.2,
        "fret": (bursts.PR >= 0.5) & (bursts.PR <= 0.7),
    }
    decays = {name: np.zeros(N_BINS, np.int64) for name in populations}
    irf = np.zeros(N_BINS, float)
    axis = None

    for name in FILES:
        data = tttrlib.TTTR(str(DATA / name), FILE_TYPE)
        routing = np.asarray(data.routing_channels)
        micro = np.asarray(data.micro_times)
        for label, mask in populations.items():
            part = bursts[mask & (bursts["file"] == name)]
            for first, last in zip(
                part["First Photon"].astype(int), part["Last Photon"].astype(int)
            ):
                photons = micro[first:last][np.isin(routing[first:last], GREEN)]
                decays[label] += np.bincount(photons, minlength=N_BINS)[:N_BINS]
        estimate = extract_irf_background(data, {"green": {"chs": GREEN, "micro_time_ranges": []}})[
            "green"
        ]
        irf += estimate.irf
        axis = estimate.time_ns

    for label, counts in decays.items():
        np.savetxt(workspace / f"{label}.dat", np.column_stack([axis, counts]), fmt="%.6f\t%d")
    np.savetxt(
        workspace / "irf.dat",
        np.column_stack([axis, np.round(irf / irf.sum() * 1e6)]),
        fmt="%.6f\t%d",
    )

    from chisurf.core.agent import AgentContext
    from chisurf.core.agent.tools import data as data_tools
    from chisurf.core.agent.tools import decay as decay_tools
    from chisurf.core.agent.tools import fitting as fit_tools

    context = AgentContext(working_directory=str(workspace))
    data_tools.load_data(context, directory=".", pattern="*.dat", experiment="TCSPC")
    names = [str(getattr(d, "name", "")) for d in context.datasets]
    irf_index = next(i for i, n in enumerate(names) if "irf" in n.lower())
    samples = [i for i, n in enumerate(names) if i != irf_index]
    fit_tools.create_fit(context, datasets=samples, model_name="Lifetime")

    results = {}
    for position, dataset in enumerate(samples):
        label = "donor_only" if "donor_only" in names[dataset] else "fret"
        decay_tools.set_irf(context, fit=position, irf=irf_index)
        decay_tools.set_components(context, fit=position, n=2)
        outcome = fit_tools.run_fit(context, fit=position)["results"][0]
        values = {
            p["name"]: p["value"] for p in fit_tools.get_fit(context, fit=position)["parameters"]
        }
        x1, x2 = values.get("a0", 0.0), values.get("a1", 0.0)
        t1, t2 = values.get("t0", 0.0), values.get("t1", 0.0)
        results[label] = {
            "chi2r": outcome["chi2r"],
            "tau_x": (x1 * t1 + x2 * t2) / ((x1 + x2) or 1.0),
            "photons": int(decays[label].sum()),
        }
    return results


@pytest.mark.slow
def test_every_population_yields_a_decay_worth_fitting(analysis):
    assert analysis["donor_only"]["photons"] > 5000
    assert analysis["fret"]["photons"] > 1000


@pytest.mark.slow
def test_both_sub_ensemble_fits_describe_their_decay(analysis):
    for label, outcome in analysis.items():
        assert 0.5 < outcome["chi2r"] < 2.0, f"{label}: chi2r {outcome['chi2r']}"


@pytest.mark.slow
def test_fret_shortens_the_donor_lifetime(analysis):
    """The direction is the whole physics: an acceptor quenches the donor."""
    assert analysis["fret"]["tau_x"] < analysis["donor_only"]["tau_x"]


@pytest.mark.slow
def test_the_lifetime_efficiency_agrees_with_the_proximity_ratio(analysis):
    """Independent observables, so this is evidence rather than a tautology.

    The selection window is PR 0.5-0.7. An efficiency from the donor decay that
    lands in the same region means the burst indices, the channel roles, the
    decay construction and the shared IRF are all right; a mistake in any of
    them moves it out.
    """
    efficiency = 1.0 - analysis["fret"]["tau_x"] / analysis["donor_only"]["tau_x"]
    assert 0.35 < efficiency < 0.8, (
        f"lifetime efficiency {efficiency:.3f} is far from the PR window"
    )

    r0 = 52.0
    distance = r0 * (1.0 / efficiency - 1.0) ** (1.0 / 6.0)
    assert 35.0 < distance < 70.0, f"implausible distance {distance:.1f} A"


def test_the_workflow_prompt_loads_the_skill():
    """Deterministic routing: the request must reach this procedure."""
    from chisurf.core.agent.skills import SkillLibrary

    library = SkillLibrary.discover()
    matched = [
        skill.name
        for skill in library.match(
            "process the smfret burst data, select bursts with proximity ratio "
            "0.5-0.7 and determine the distance by tcspc"
        )
    ]
    assert "fret-from-bursts" in matched


def test_alex_burst_analysis_skill_routing():
    """Requesting to process ALEX data and open in ndx routes to alex-burst-analysis."""
    from chisurf.core.agent.skills import SkillLibrary

    library = SkillLibrary.discover()
    prompt = (
        "process ALEX data in /data/measurements/alex/resting "
        "and open in ndx. do a accurate fret calibration and display FRET eff vs Stoich 2d plot."
    )
    matched = [skill.name for skill in library.match(prompt)]
    assert "alex-burst-analysis" in matched


def test_open_in_ndxplorer_tool():
    """The open_in_ndxplorer tool loads burst directories or files into ndX."""
    from chisurf.core.agent.context import AgentContext
    from chisurf.core.agent.tools.burst import open_in_ndxplorer

    ctx = AgentContext()
    res = open_in_ndxplorer(ctx, str(BUR_DIR.parent))
    assert res["ok"] is True
    assert res["tool"] == "ndxplorer"
    assert res["n_bursts"] > 0
    assert "First Photon" in res["columns"]


def test_load_data_refuses_burst_folder():
    """load_data prevents loading burst directories as decay curves."""
    from chisurf.core.agent.context import AgentContext
    from chisurf.core.agent.spec import ToolError
    from chisurf.core.agent.tools.data import load_data

    ctx = AgentContext()
    with pytest.raises(ToolError, match="burst analysis folder"):
        load_data(ctx, directory=str(BUR_DIR.parent))


def test_process_alex_data_tool(tmp_path):
    """process_alex_data loads photon streams (.sm) and links burst files with provenance."""
    from chisurf.core.agent.context import AgentContext
    from chisurf.core.agent.tools.burst import process_alex_data

    # Create dummy .sm file and matching _apbs_alex.csv file
    sm_file = tmp_path / "001_sample.sm"
    sm_file.write_bytes(b"dummy photon content")

    csv_file = tmp_path / "001_sample_apbs_alex.csv"
    csv_file.write_text("Epr,Sraw\n0.5,0.6\n")

    ctx = AgentContext(working_directory=str(tmp_path))
    res = process_alex_data(ctx, str(tmp_path), open_ndx=False)
    assert res["ok"] is True
    assert res["n_photon_streams"] == 1
    assert res["n_burst_runs"] == 1
    # Check parent-child provenance
    photon_uid = res["photons"][0]["uid"]
    burst_result_of = res["bursts"][0]["result_of"]
    assert burst_result_of == photon_uid

    # Verify inspect_bursts works immediately on the cached data
    from chisurf.core.agent.tools.burst import inspect_bursts

    inspected = inspect_bursts(ctx)
    assert inspected["ok"] is True
    assert inspected["n_bursts"] >= 1


def test_calibrate_accurate_fret_tool():
    """calibrate_accurate_fret calibrates a real ALEX measurement and reports factors."""
    import os
    from pathlib import Path

    data_dir = Path(os.environ.get("CHISURF_TEST_ALEX_DATA") or "no-such-folder")
    if not data_dir.is_dir():
        pytest.skip("set CHISURF_TEST_ALEX_DATA to a folder of ALEX measurements")

    from chisurf.core.agent.context import AgentContext
    from chisurf.core.agent.tools.burst import calibrate_accurate_fret, process_alex_data

    ctx = AgentContext(working_directory=str(data_dir))
    proc = process_alex_data(ctx, str(data_dir), open_ndx=False)
    assert proc["ok"] is True

    calib = calibrate_accurate_fret(ctx, path=str(data_dir), open_ndx=False)
    assert calib["ok"] is True
    factors = calib["factors"]
    assert "gamma" in factors
    assert "alpha" in factors
    assert "delta" in factors
    assert "beta" in factors
    assert factors["gamma"] > 0
    assert calib["n_bursts"] > 0

    # Also test process_alex_data with calibrate=True
    proc_calib = process_alex_data(ctx, str(data_dir), open_ndx=False, calibrate=True)
    assert proc_calib["ok"] is True
    assert "calibration" in proc_calib
    assert proc_calib["calibration"]["ok"] is True
    assert "gamma" in proc_calib["calibration"]["factors"]

    # Test calibrate_accurate_fret with open ndx window and no path argument
    from chisurf.plugins.ndxplorer.gui.app import make_app

    app = make_app(session_autosave=False)
    app.open_path(str(data_dir))
    calib_ndx = calibrate_accurate_fret(ctx)
    assert calib_ndx["ok"] is True
    assert calib_ndx["axes_updated"] is True
    assert calib_ndx["x_axis"] == "FRET efficiency"
    assert calib_ndx["y_axis"] == "Stoichiometry"
    app.close()
