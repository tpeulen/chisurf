"""The same photons through every burst entry point, against what was simulated and against each
other: command line, services, Python, FRET check, ALEX Suite; one file or three; every format."""

from __future__ import annotations

import json

import numpy as np
import pytest
from click.testing import CliRunner

from .conftest import search, split
from .runs import bursts, results
from .truth import Truth, simulate

FACTORS = ("alpha", "beta", "gamma", "delta")
#: How far a factor of this short measurement may be from the simulated one (30 s, about 450
#: bursts, at a concentration where some bursts hold two molecules).
NEAR = {"alpha": 0.02, "beta": 0.12, "gamma": 0.08, "delta": 0.02}


def command(module: str, *args: str, code: int = 0):
    """Run a burst command, which ends with *code*; its result (stdout and stderr apart)."""
    from importlib import import_module

    done = CliRunner().invoke(import_module(f"chisurf.plugins.burst.{module}.cli.main").cli, args)
    assert done.exit_code == code, f"{done.output}\n{done.exception!r}"
    return done


def calibrated(run, *args) -> dict:
    """``accurate-fret`` of a run, as JSON."""
    done = command("accurate_fret", str(run), "--as-json", "--bootstrap", "5", "--no-store", *args)
    return json.loads(done.stdout)


def assert_near(factors, truth, near=NEAR):
    for name, tolerance in near.items():
        assert factors[name] == pytest.approx(getattr(truth, name), abs=tolerance), name


def efficiencies(result) -> list[float]:
    return sorted(float(p["E"]) for p in result["populations"])


# -- a container run somewhere else, without the original file ---------------------------------- #
@pytest.mark.parametrize(
    "module, args, table",
    [
        ("burst_bva", ["compute"], "bva"),
        ("burst_2cde", ["compute"], "2cde fret"),
        ("burst_2cde", ["compute", "--variant", "alex"], "2cde alex"),
        ("burst_variance", ["run"], "sva"),
    ],
    ids=["bva", "2cde", "alex-2cde", "variance"],
)
def test_a_command_reads_a_container_run_and_stores_beside_it(run, module, args, table):
    before = results(run)
    done = command(module, args[0], run, *args[1:])
    assert table in results(run) - before, results(run)
    if "TTTR file(s)" in done.stdout:
        assert f"{bursts(run)} bursts across 1 TTTR file(s)" in done.stdout


def test_cleanup_of_a_container_run(run):
    summary = json.loads(command("burst_cleanup", "cleanup", run, "--as-json").stdout)
    assert summary["bursts"] == bursts(run)
    assert 0.5 * summary["selected"] < summary["kept"] < summary["selected"]


def test_the_kinetics_commands_find_the_simulated_states(run, pie):
    """Both read the run's own gates: without them the directly excited acceptor photons count as
    FRET, and the two states come out near 0.63 and 0.87."""
    low, high = (pie.truth.raw_ratio(e) for e in pie.truth.efficiencies)
    donor_only = pie.truth.raw_ratio(0.0) - pie.truth.delta  # about the leakage alone
    fit = json.loads(command("burst_gs", run, "--as-json", "--states", "3").stdout)["fit"]
    assert sorted(fit["efficiencies"]) == pytest.approx([donor_only, low, high], abs=0.06)

    text = command("burst_h2mm", "compute", run, "--min-states", "3", "--restarts", "2").stdout
    found = json.loads(text.split("FRET per state:")[1].split("\n")[0])
    assert sorted(found) == pytest.approx([donor_only, low, high], abs=0.06)


def test_a_fused_run_is_a_run_like_any_other(run):
    """Fusion records the detectors, so what follows it reads them from the fused run."""
    from chisurf.plugins.burst.workspace_io import run_setup

    curve = json.loads(command("burst_fusion", "curve", run, "--json").stdout)
    text = command("burst_fusion", "fuse", run).stdout
    fused = text.split("Written to ")[1].split("\n")[0]
    assert bursts(fused) == curve["n_bursts_after"] < bursts(run)
    assert run_setup(fused)["detectors"].keys() == run_setup(run)["detectors"].keys()
    command("burst_variance", "run", fused)
    command("burst_bva", "compute", fused)
    assert {"bva", "sva"} <= results(fused)


def test_a_run_without_bursts_is_said_in_one_line(pie, workspace):
    quiet = simulate(Truth(excitation="pie", seconds=1.0, molecules=1e-4, seed=3))
    (empty,) = search([quiet.write(workspace / "data" / "quiet.ptu")], pie.truth.setup("probe"))
    for module, *args in (
        ("burst_bva", "compute"),
        ("burst_2cde", "compute"),
        ("burst_variance", "run"),
        ("burst_cleanup", "cleanup"),
        ("burst_h2mm", "compute"),
        ("burst_fusion", "fuse"),
        ("burst_gs",),
        ("accurate_fret",),
    ):
        result = command(module, *args, empty, code=1)
        assert isinstance(result.exception, SystemExit), (module, result.exception)
        assert "found no bursts in quiet.pto" in result.output, (module, result.output)


def test_windows_without_their_channel_width_are_refused_in_words(pie, workspace):
    from chisurf.plugins.burst.burst_selection.cli.main import cli

    file = pie.write(workspace / "data" / "m.ptu", hi=2000)
    windows = workspace / "windows.json"
    windows.write_text('{"prompt": [0, 2048]}')
    done = CliRunner().invoke(cli, ["analyze", str(file), "--windows-json", str(windows)])
    assert done.exit_code == 2, done.output
    assert "need the channel width they are in" in done.output


def test_a_run_without_an_acceptor_detector_has_no_acceptor(pie, workspace):
    """One colour (G|G alone): no tool takes channels 1 and 9, or the donor again, for the acceptor."""
    from chisurf.plugins.burst.burst_2cde.backend import services as two_cde
    from chisurf.plugins.burst.burst_bva.backend import services as bva
    from chisurf.plugins.burst.burst_gs.core import load_photons
    from chisurf.plugins.burst.burst_h2mm.backend import services as h2mm

    setup = pie.truth.setup("one colour")
    setup["detectors"] = {"G|G": setup["detectors"]["G|G"]}
    (one,) = search([pie.write(workspace / "data" / "one.ptu")], setup)
    before = results(one)
    said = "the detector setup has no acceptor (R|G) detector"
    for compute in (two_cde.compute_2cde_handler, bva.compute_bva_handler, h2mm.compute_handler):
        answer = compute(analysis_folder=one)
        assert not answer["ok"] and said in str(answer), (compute, answer)
    with pytest.raises(ValueError, match="no acceptor"):
        load_photons([one], workspace)
    for module, *args in (
        ("burst_2cde", "compute"),
        ("burst_bva", "compute"),
        ("burst_h2mm", "compute"),
        ("burst_gs",),
    ):
        result = command(module, *args, one, code=1)
        assert said in result.output and "Traceback" not in result.output, (module, result.output)
    assert results(one) == before
    # channels given by hand are the person's own word
    command("burst_2cde", "compute", one, "--acceptor-channels", "1")
    assert "2cde fret" in results(one)


@pytest.mark.parametrize(
    "names, pair",
    [
        (["G|G", "R|R"], ("G|G", "acceptor")),
        (["G|G", "B|B", "G|B"], ("G|G", "acceptor")),
        (["donor p", "donor s"], ("donor p", "acceptor")),
        (["B|B", "G|B"], ("B|B", "G|B")),
        (["G|G", "Y|G"], ("G|G", "Y|G")),
        (["left", "right"], ("left", "right")),
        (["R|G"], ("donor", "R|G")),
    ],
)
def test_a_detector_that_cannot_be_the_acceptor_is_not_taken_for_it(names, pair):
    from chisurf.core.fluorescence.burst.streams import fret_pair_from_workflow

    detectors = {name: {"chs": [i]} for i, name in enumerate(names)}
    found = fret_pair_from_workflow({"channel_settings": {"detectors": detectors}})
    assert found["names"] == pair
    for part, name in zip(("donor", "acceptor"), pair):
        assert found["settings"][f"{part}_channels"] == (
            [names.index(name)] if name in names else []
        )


def test_a_service_given_only_the_run_reads_its_channels(run):
    """The donor and acceptor of the run, not the defaults (0,8 and 1,9, ungated)."""
    from chisurf.plugins.burst.burst_bva.backend import services as bva
    from chisurf.plugins.burst.burst_h2mm.backend import services as h2mm
    from chisurf.plugins.burst.workspace_io import run_fret_streams

    streams = run_fret_streams(run)
    assert streams["donor_channels"] == [0] and streams["acceptor_channels"] == [1]
    settings = bva._settings_from_workflow(None, bva._with_setup(None, run))
    assert settings.donor_channels == [0]
    assert settings.donor_micro_time_ranges == streams["donor_micro_time_ranges"] != [(0, 32768)]
    fit = h2mm._settings_from_workflow(None, None, run)
    assert fit.streams[1].micro_time_ranges == streams["acceptor_micro_time_ranges"]


# -- the factors -------------------------------------------------------------------------------- #
def test_the_factors_need_the_background_and_say_so(run, pie):
    assert not {n for n in results(run) if "background" in n}
    plain = command("accurate_fret", run, "--as-json", "--bootstrap", "0", "--no-store")
    assert "no background is stored" in plain.stderr
    without = json.loads(plain.stdout)["factors"]

    result = calibrated(run, "--estimate-background")
    assert_near(result["factors"], pie.truth)
    assert efficiencies(result) == pytest.approx(pie.truth.efficiencies, abs=0.03)
    for name in ("alpha", "delta"):  # background raises both
        truth = getattr(pie.truth, name)
        assert abs(result["factors"][name] - truth) < abs(without[name] - truth)
    assert "background" in results(run)
    assert calibrated(run)["factors"] == result["factors"]  # from now on it is the run's own


def test_the_window_calibrates_like_the_command(hub, pie, workspace):
    """Accurate FRET in the Burst Analysis window: its background is there, nothing is typed."""
    window = hub(pie.truth, advanced=True)
    (run,) = window.search(split(pie, workspace / "data", 1))
    step = window.open("accurate_fret")
    step.controller.run()
    window.settle()
    assert step.model.result is not None, step.controller.status
    found = step.model.result.calibration.calibration
    factors = {n: float(getattr(found, n)) for n in FACTORS}
    assert_near(factors, pie.truth)
    command_line = calibrated(run)["factors"]
    assert [factors[n] for n in FACTORS] == pytest.approx(
        [command_line[n] for n in FACTORS], abs=0.01
    )


def test_an_undetermined_factor_is_said_beside_the_result(hub, workspace):
    """Without donor-only molecules alpha stays at 0 and moves every efficiency: the status line and
    the command say so, not only the report."""
    photons = simulate(Truth(excitation="pie", seconds=30.0, donor_only=0.0, seed=3))
    window = hub(photons.truth, advanced=True)
    (run,) = window.search([photons.write(workspace / "data" / "m.ptu")])
    step = window.open("accurate_fret")
    step.controller.run()
    window.settle()
    assert "alpha was neither identified" in step.controller.status
    done = command("accurate_fret", run, "--as-json", "--bootstrap", "0", "--no-store")
    assert "alpha was neither identified" in done.stderr and json.loads(done.stdout)


@pytest.fixture(scope="module")
def crowded():
    """Forty molecules in the box: some are always in the focus and no stretch shows the background.
    The tail over all photons is 5 to 11 times too high there, so it does not take its place."""
    return simulate(Truth(excitation="pie", seconds=4.0, molecules=40.0, seed=1))


def test_a_background_that_is_not_determined_is_said_and_not_subtracted(crowded, workspace):
    from chisurf.core.fluorescence.burst.variance import analyse_run
    from chisurf.plugins.burst.workspace_io import estimate_run_background

    (run,) = search([crowded.write(workspace / "crowded.ptu")], crowded.truth.setup("probe"))
    said = "Background not determined: only"
    rates = estimate_run_background(run)
    assert rates == {} and "background level" in rates.reason
    done = command(
        "accurate_fret", run, "--as-json", "--bootstrap", "2", "--no-store", "--estimate-background"
    )
    assert said in done.stderr and "Nothing is subtracted" in done.stderr
    json.loads(done.stdout)
    _results, notes = analyse_run(run, analyses={"sva": None}, store_results=False)
    assert any(said in n and "bounds are shot noise only" in n for n in notes), notes


def test_the_window_says_which_background_it_has(hub, crowded, workspace):
    """The background step says that the photons around the bursts gave none. Burst MLE, which runs
    ahead, models it from its decays; Accurate FRET takes that and names it."""
    window = hub(crowded.truth, advanced=True)
    window.search([crowded.write(workspace / "crowded.ptu")])
    estimate = window.open("background").model
    window.settle()
    assert "Background not determined: only" in estimate.status, estimate.status
    assert "not subtracted from the bursts" in estimate.status
    accurate = window.open("accurate_fret")
    accurate.controller.run()
    window.settle()
    shown, model = accurate.controller.status, accurate.model
    assert "model of Burst MLE" in shown and "model of Burst MLE" in model.results_text, shown
    assert ". Background from the" in shown, shown  # a sentence of its own after the notes
    used = [model.background_dd, model.background_da, model.background_aa]
    assert used == pytest.approx([0.85] * 3, rel=0.7)  # simulated: 0.85 kHz per detector and gate


def test_the_fret_check_agrees_with_the_search(run, pie, workspace):
    from chisurf.plugins.burst.fret_check.entry import analyse

    file = pie.write(workspace / "data" / "m.ptu")
    check = analyse(path=str(file), correct=True, auto_calibrate=True)
    assert check["experiment"]["excitation"] == "alternating" and not check["factors_kept"]
    assert_near(check["factors"], pie.truth)
    other = calibrated(run, "--estimate-background")["factors"]
    for name, tolerance in NEAR.items():
        assert check["factors"][name] == pytest.approx(other[name], abs=tolerance), name


@pytest.mark.parametrize("ending", [".spc", ".ht3", ".h5"])
def test_every_format_gives_the_same_bursts(run, pie, workspace, ending):
    from chisurf.plugins.core.formats.fluorescence.burst import read_burst_analysis

    # a Becker & Hickl file does not name its own type
    filetype = "SPC-130" if ending == ".spc" else None
    file = pie.write(workspace / "data" / f"m{ending}")
    (other,) = search([file], pie.truth.setup("probe"), filetype)
    a, b = (read_burst_analysis(r, "auto")[0] for r in (run, other))
    for column in ("First Photon", "Last Photon", "Number of Photons (R|G)"):
        np.testing.assert_array_equal(np.asarray(a[column]), np.asarray(b[column]))


def test_files_with_different_clocks_keep_their_own_times(pie, workspace):
    """The same photons counted with a clock twice as fast, in one search with the original."""
    import tttrlib

    from chisurf.core.datastore import numeric_column
    from chisurf.plugins.core.formats.fluorescence.burst import read_burst_analysis

    first = pie.write(workspace / "data" / "a.ptu")
    slow = pie.tttr()
    fast = tttrlib.TTTR()
    n = len(slow)
    fast.append_events(
        np.asarray(slow.macro_times) * np.uint64(2),
        np.asarray(slow.micro_times),
        np.asarray(slow.routing_channels),
        np.zeros(n, np.int8),
    )
    fast.header.set_macro_time_resolution(slow.header.macro_time_resolution / 2)
    fast.header.set_micro_time_resolution(slow.header.micro_time_resolution)
    fast.header.set_number_of_micro_time_channels(4096)
    second = workspace / "data" / "b.ptu"
    assert fast.write(str(second), "PTU", fast.header)
    tables = [
        read_burst_analysis(r, "auto")[0] for r in search([first, second], pie.truth.setup("probe"))
    ]
    for column in ("First Photon", "Duration (ms)", "Mean Macro Time (ms)", "Count Rate (KHz)"):
        a, b = (numeric_column(t, column) for t in tables)
        np.testing.assert_allclose(b, a, rtol=1e-6, err_msg=column)

    # a kinetic fit pools the photons in ticks: two clocks are refused, not mixed
    from chisurf.core.fluorescence.burst.photons import common_macro_time_resolution

    with pytest.raises(ValueError, match="25 ns, 50 ns"):
        common_macro_time_resolution({"a": slow, "b": fast})
    assert common_macro_time_resolution({"a": slow}) == pytest.approx(50e-9)


def test_three_files_hold_the_bursts_of_the_whole_measurement(run, pie, workspace):
    runs = search(split(pie, workspace / "data", 3), pie.truth.setup("probe"))
    assert len(runs) == 3
    # a burst that is cut can be lost or found twice, at two cuts
    assert sum(bursts(r) for r in runs) == pytest.approx(bursts(run), abs=4)


def test_us_alex_from_the_raw_file_to_the_factors(alex, workspace):
    """ALEX Suite's automatic run, the command on its container, and the FRET check."""
    from chisurf.core.fluorescence.excitation import windows_preflight
    from chisurf.plugins.burst.alex_suite.api.auto import run_auto
    from chisurf.plugins.burst.fret_check.entry import analyse

    near = {**NEAR, "gamma": 0.1, "beta": 0.15}
    file = alex.write(workspace / "data" / "m.ptu")
    suite = run_auto([file], out_dir=workspace / "converted")
    assert_near(suite.numbers["factors"], alex.truth, near)
    command_line = calibrated(suite.run)["factors"]
    assert [command_line[n] for n in FACTORS] == pytest.approx(
        [suite.numbers["factors"][n] for n in FACTORS], abs=0.01
    )
    check = windows_preflight(str(suite.container), setup=suite.setup)
    assert check is None or not check.issues, check  # the gates are laser phases, not pulses

    fret_check = analyse(path=str(file), correct=True, auto_calibrate=True)
    assert fret_check["experiment"]["alex_period"] == alex.truth.alex_period
    assert_near(fret_check["factors"], alex.truth, near)


# -- the FRET check's guess of the experiment ---------------------------------------------------- #
@pytest.mark.parametrize("excitation", ["pie", "alex"])
def test_a_dilute_sample_is_recognised(excitation, workspace):
    """Most photons of a dilute sample are background and hide that the donor detector is dark
    after the acceptor laser: read as one laser, with donor and acceptor exchanged."""
    from chisurf.plugins.burst.fret_check.detect import open_measurement

    truth = Truth(excitation=excitation, seconds=60.0, molecules=0.2)
    _, found = open_measurement(simulate(truth).write(workspace / "data" / "m.ptu"))
    assert found.excitation == "alternating"
    assert found.donor_channels == [0] and found.acceptor_channels == [1]


def test_a_cable_delay_is_not_a_second_laser(workspace):
    from chisurf.plugins.burst.fret_check.detect import open_measurement

    photons = simulate(Truth(excitation="cw", seconds=30.0, molecules=1.0))
    acceptor = photons.channel == 1
    delay = int(3.0 / photons.truth.dt_ns)
    photons.micro[acceptor] = (photons.micro[acceptor] + delay) % 4096
    _, found = open_measurement(photons.write(workspace / "data" / "m.ptu"))
    assert found.excitation == "cw"


def test_one_laser_calibrates_the_leakage_alone(workspace):
    """gamma, beta and delta are not in the data: they stay neutral instead of failing."""
    from chisurf.plugins.burst.fret_check.entry import analyse

    photons = simulate(Truth(excitation="cw", seconds=30.0, delta=0.0, acceptor_only=0.0))
    file = photons.write(workspace / "data" / "m.ptu")
    result = analyse(path=str(file), correct=True, auto_calibrate=True)
    factors = result["factors"]
    assert result["factors_kept"] == ["gamma", "delta", "beta"]
    assert factors["alpha"] == pytest.approx(0.08, abs=0.03)
    assert (factors["gamma"], factors["beta"], factors["delta"]) == (1.0, 1.0, 0.0)


def test_a_factor_the_data_do_not_hold_keeps_its_value(workspace):
    """No donor-only and no acceptor-only molecules: alpha and delta are not measured to be 0."""
    from chisurf.plugins.burst.fret_check.entry import analyse

    photons = simulate(Truth(excitation="pie", seconds=30.0, donor_only=0.0, acceptor_only=0.0))
    file = photons.write(workspace / "data" / "m.ptu")
    known = {"alpha": 0.08, "delta": 0.06}
    result = analyse(path=str(file), correct=True, auto_calibrate=True, factors=known)
    assert result["factors_kept"] == ["alpha", "delta"]
    assert_near(result["factors"], photons.truth)


def test_the_fret_pair_is_found_by_name(pie):
    """A setup may list the acceptor first."""
    from chisurf.core.fluorescence.burst.streams import fret_pair_from_workflow

    setup = pie.truth.setup()
    setup["detectors"] = dict(reversed(setup["detectors"].items()))
    pair = fret_pair_from_workflow({"channel_settings": setup})["settings"]
    assert pair["donor_channels"] == [0] and pair["acceptor_channels"] == [1]
    prompt = pie.truth.windows["prompt"]
    assert pair["acceptor_micro_time_ranges"] == [(prompt[0], prompt[1] - 1)]
