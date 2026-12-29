"""A micro-time histogram of the bursts of a real burst run in a µs-ALEX ``.pto`` container.

What the ALEX Suite writes and ndX opens: several measurement files folded and packed into one
container, a burst search over **all** its photons (indices count through the streams one after
the other), the table spelt the way the search writes it (``First Photon``). The earlier fixtures
spelt it ``first photon``, embedded one stream and used the header's micro-time width, so the
tool passed its tests and found no bursts, wrong photons or a one-second bin on real data.
"""

from __future__ import annotations

import time

import numpy as np
import pytest

tttrlib = pytest.importorskip("tttrlib")

PERIOD = 80  # alternation period, macro ticks
N = 400  # photons per measurement file
MACRO_S = 12.5e-9
#: Bursts in the container's photon indices; the second spans the two streams.
BURSTS = [(10, 19), (390, 409), (500, 509)]


def _phase(index: int) -> int:
    """The folded micro time of container photon *index* (each file folds its own macro time)."""
    j = index if index < N else index - N
    return (7 * j + 3) % PERIOD


def _write_container(folder, parameters):
    """A folded two-file ALEX container in *folder* with the burst run ``search``."""
    import pandas as pd

    from chisurf.plugins.burst.burst_selection.api.io import write_container
    from chisurf.plugins.tttr.ptu_alex_creator.api.container import convert_to_container

    sources = []
    for k in range(2):
        macro = np.arange(N, dtype=np.uint64) * 7 + 3
        stream = tttrlib.TTTR(
            macro,
            np.zeros(N, dtype=np.uint16),
            (np.arange(N) % 2).astype(np.int8),
            np.zeros(N, dtype=np.int8),
        )
        stream.header.set_macro_time_resolution(MACRO_S)
        path = folder / f"m{k:03d}.ptu"
        assert stream.write(str(path), "PTU")
        sources.append(path)
    pto = convert_to_container(sources, alex_period=PERIOD, period_shift=0, out_dir=folder / "out")
    first, last = zip(*BURSTS)
    write_container(
        pto,
        pd.DataFrame({"First Photon": list(first), "Last Photon": list(last)}),
        parameters=parameters,
        run="search",
    )
    return pto


@pytest.fixture(scope="module")
def container(tmp_path_factory):
    return _write_container(tmp_path_factory.mktemp("alex"), {"fixture": 1})


def _expected(bursts=BURSTS) -> np.ndarray:
    phases = [_phase(i) for a, b in bursts for i in range(a, b + 1)]
    return np.bincount(phases, minlength=PERIOD)


def _period(counts) -> np.ndarray:
    """*counts* on the period's axis (the tool trims empty trailing channels)."""
    out = np.zeros(PERIOD, dtype=np.int64)
    counts = np.asarray(counts)[:PERIOD]
    out[: counts.size] = counts
    return out


def _model(**kw):
    from chisurf.plugins.tttr.microtime_histogram.gui.model import HistogramModel

    model = HistogramModel()
    model.auto_save = False
    model.polarized = False
    model.parallel, model.perpendicular = [0, 1], []
    for key, value in kw.items():
        setattr(model, key, value)
    return model


def test_the_folded_header_says_a_channel_is_a_macro_tick(container):
    from chisurf.plugins.core.formats.staging import open_tttr

    stream = open_tttr(container, None)
    assert stream.header.micro_time_resolution == pytest.approx(MACRO_S)
    assert stream.header.number_of_micro_time_channels == PERIOD


def test_a_burst_run_written_by_the_search_is_read(container):
    from chisurf.plugins.tttr.microtime_histogram.gui.model import read_burst_ranges

    assert read_burst_ranges(container) == BURSTS


def test_the_bursts_photons_are_histogrammed_from_the_whole_container(container):
    model = _model()
    model.add_paths([container], bursts=True)
    model.find_corresponding_files()
    assert model.files == [str(container)]  # one stream: what the burst indices count
    model.compute()
    np.testing.assert_array_equal(_period(model.cumulative_parallel), _expected())
    assert model.dt_ns == pytest.approx(MACRO_S * 1e9)


def test_queued_streams_of_the_container_get_its_bursts_shifted(container):
    from chisurf.plugins.tttr.microtime_histogram.gui.model import _photon_streams

    model = _model()
    model.add_paths([container], bursts=True)
    model.add_paths(_photon_streams(container))
    assert len(model.files) == 2
    model.compute()
    total = sum(_period(h["parallel"]) for h in model.original_histograms.values())
    np.testing.assert_array_equal(total, _expected())


def test_a_handed_selection_replaces_the_runs_bursts(container):
    model = _model()
    model.add_paths([container], bursts=True)
    model.burst_ranges = {str(container): [(390, 409)]}
    model.find_corresponding_files()
    model.compute()
    np.testing.assert_array_equal(_period(model.cumulative_parallel), _expected([(390, 409)]))


def test_a_folded_header_written_before_the_fix_still_gives_the_macro_tick():
    """Containers already on disk carry the reader default: 1 s, one channel."""
    from types import SimpleNamespace

    from chisurf.plugins.core.formats.micro_time import micro_time_resolution

    folded = SimpleNamespace(
        header=SimpleNamespace(micro_time_resolution=1.0, macro_time_resolution=MACRO_S)
    )
    tcspc = SimpleNamespace(
        header=SimpleNamespace(micro_time_resolution=16e-12, macro_time_resolution=MACRO_S)
    )
    assert micro_time_resolution(folded) == pytest.approx(MACRO_S)
    assert micro_time_resolution(tcspc) == pytest.approx(16e-12)


def test_the_tcspc_service_axis_is_in_nanoseconds(container):
    from chisurf.server.services.bursts import from_bursts_decay

    reply = from_bursts_decay(None, burst_slices={str(container): BURSTS}, channels=[[0, 1]])
    assert reply["ok"], reply
    assert reply["result"]["micro_time_resolution_ns"] == pytest.approx(12.5)
    counts = np.asarray(reply["result"]["decays"][0]["counts"])
    np.testing.assert_array_equal(_period(counts), _expected())


def test_a_selection_handed_to_the_tool_waits_for_the_users_setup(container, monkeypatch):
    """ndX's *Send selection to* lands here: queued, computed only when the user computes it."""
    from emtk.testing import PixelPainter

    from chisurf.plugins.tttr.microtime_histogram.gui.app import create_app, receive_bursts

    app = create_app()
    monkeypatch.setattr(
        "chisurf.plugins.burst.workspace_io.recorded_setup_for_runs",
        lambda _: {"detectors": {"G|G": {"chs": [0, 1]}}, "windows": {}, "tttr_reading": {}},
    )
    receive_bursts(
        app,
        {
            "bursts": [f"{container}/search"],
            "ranges": {str(container): [[390, 409]]},
            "selection": "S 0.3..0.75",
        },
    )
    app.draw(PixelPainter(1100, 720), 0.0, 0.0, 1100.0, 720.0)
    assert app.model.cumulative_parallel is None and not app.job.running  # nothing ran yet

    def compute(snapshot):  # the user's Compute
        if not snapshot.files:
            snapshot.find_corresponding_files()
        snapshot.compute(reader=app.reader, cancel_cb=app.job.cancelled.is_set, save=False)

    app.run(compute)
    deadline = time.time() + 60
    while time.time() < deadline:
        app.draw(PixelPainter(1100, 720), 0.0, 0.0, 1100.0, 720.0)
        if not app.job.running and app.model.cumulative_parallel is not None:
            break
        time.sleep(0.02)
    model = app.model  # the explicitly supplied detector: VV channel 0, VH channel 1
    both = _period(model.cumulative_parallel) + _period(model.cumulative_perpendicular)
    np.testing.assert_array_equal(both, _expected([(390, 409)]))
    assert "S 0.3..0.75" in model.message
    assert not list(container.parent.glob("*.dat"))


def test_selection_without_recorded_setup_waits_for_explicit_channels(container):
    from chisurf.plugins.tttr.microtime_histogram.gui.app import create_app, receive_bursts

    app = create_app()
    try:
        app.set_setup({"detectors": {"old": {"chs": [2, 3]}}, "windows": {}, "tttr_reading": {}})
        receive_bursts(
            app, {"bursts": [f"{container}/search"], "ranges": {str(container): [[390, 409]]}}
        )
        assert "No detector setup was recorded" in app.model.message
        assert app.model.burst_ranges[str(container)] == [(390, 409)]
    finally:
        app.close()


#: The setup an ALEX Suite run records: one routing channel per detector, no word on polarization.
ALEX_SETUP = {
    "detectors": {
        "G|G": {"chs": [0], "micro_time_ranges": [[0, 39]]},
        "R|R": {"chs": [1], "micro_time_ranges": [[40, 79]]},
    },
    "windows": {"prompt": [0, 39], "delayed": [40, 79]},
    "tttr_reading": {},
}


@pytest.fixture
def alex_run(tmp_path):
    """A container whose burst run recorded the detector setup, as the ALEX Suite's do."""
    return _write_container(tmp_path, {"channel_settings": ALEX_SETUP})


def _drawn(app):
    from chisurf.plugins.emtk_test_input import Driver

    driver = Driver(app, (1100, 720))
    deadline = time.time() + 60
    driver.draw(2)
    while app.job.running and time.time() < deadline:
        time.sleep(0.02)
        driver.draw(1)
    return driver.draw(2).strings


def test_photons_of_an_alex_suite_run_bring_their_detector_setup(alex_run):
    """The stream alone was read with routing channel 0 as VV and 1 as VH: donor and acceptor."""
    from chisurf.plugins.tttr.microtime_histogram.gui.app import create_app, receive_photons
    from chisurf.plugins.tttr.microtime_histogram.gui.model import _photon_streams

    app = create_app()
    try:
        receive_photons(app, {"files": [_photon_streams(alex_run)[0]]})
        assert list(app.model.setup["detectors"]) == ["G|G", "R|R"]
        assert (app.model.parallel, app.model.perpendicular) == ([0], [])
        assert not app.model.polarized
        assert alex_run.name in app.model.message
        app.model.auto_save = False
        app.compute()
        strings = _drawn(app)
        # one decay: no VV, VH or sum in the legend, the check boxes and the width's line
        assert "Decay" in strings and "VV + 2G VH" not in strings
        assert [label for _, label, _ in app.curves()] == ["Decay"]
        assert any(s.startswith("FWHM: ") for s in strings)
    finally:
        app.close()


def test_a_detector_without_vh_photons_draws_only_what_it_counted(container):
    from chisurf.plugins.tttr.microtime_histogram.gui.app import create_app

    app = create_app()
    try:
        app.set_setup({"detectors": {"G|G": {"chs": [0]}}, "polarization_resolved": True})
        app.add_files([str(container)])
        assert app.fwhm_text().endswith("–")  # nothing computed: no width of 0 ns
        app.model.auto_save = False
        app.compute()
        strings = _drawn(app)
        assert [label for _, label, _ in app.curves()] == ["VV"]
        assert "VV + 2G VH" not in strings
        app.set_setup({"detectors": {"G|G": {"chs": [0, 1]}}, "polarization_resolved": True})
        app.model.auto_save = False
        app.compute()
        _drawn(app)
        assert [label for _, label, _ in app.curves()] == ["VV", "VH", "VV + 2G VH"]
    finally:
        app.close()


def test_the_message_says_whether_the_bursts_bring_a_setup(alex_run, container):
    from chisurf.plugins.tttr.microtime_histogram.gui.app import create_app, receive_bursts

    for path, run, expected in (
        (alex_run, "search", "Their detector setup is loaded."),
        (container, "search", "They record no detector setup"),
    ):
        app = create_app()
        try:
            receive_bursts(app, {"bursts": [f"{path}/{run}"]})
            _drawn(app)
            assert expected in app.model.message
        finally:
            app.close()
