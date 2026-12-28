"""MFD Prepare runs the shared excitation-window pre-flight on the detector gates it applies.

The simulated PIE demo of Excitation Windows (32 ps, 3125 channels, pulses at 2 and 52 ns; routing
0 donor, 1 acceptor) prepared with the gates of another instrument carries the warning in its
result, its report and the window's status line; with gates that hold the pulses it carries none;
a donor-only measurement gives the note. The gates are reported only -- the bursts were selected
with them -- so the window offers no replacement.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

tttrlib = pytest.importorskip("tttrlib")

from chisurf.core.fluorescence.burst.photons import StreamDef  # noqa: E402
from chisurf.core.fluorescence.simulation.pie_demo import make_demo  # noqa: E402
from chisurf.plugins.burst.mfd_prepare.api.prepare import window_warnings  # noqa: E402

PROMPT_DELAYED = {"prompt": [50, 1613], "delayed": [1613, 3125]}
WRONG = {"prompt": [0, 2048], "delayed": [2048, 4095]}


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    return make_demo(tmp_path_factory.mktemp("demo"))


@pytest.fixture(scope="module")
def donor_only(tmp_path_factory):
    """The demo without its acceptor pulse: routing-1 photons after 51 ns dropped."""
    from chisurf.core.fluorescence.simulation import pie_demo as d

    path = tmp_path_factory.mktemp("donly") / "donor_only.ptu"
    d.make_demo(path.parent, donor_only=True, name=path.name, n_photons=100_000)
    return path


def _prep(path, streams, folder):
    """A preparation as prepare_burst_folder leaves it, reduced to what the pre-flight reads."""
    return SimpleNamespace(
        streams=tuple(streams),
        summary={"_tttrs": {"demo": tttrlib.TTTR(str(path))}},
        folder=Path(folder),
        file_key=np.array(["demo"], dtype=object),
    )


def _manifest(folder: Path, windows: dict) -> None:
    from chisurf.plugins.core.formats.fluorescence.burst_manifest import write_analysis_manifest

    write_analysis_manifest(folder, [{"path": "demo", "settings": {"windows": windows}}])


def test_gates_of_another_instrument_are_reported(demo, tmp_path):
    _manifest(tmp_path, WRONG)
    streams = [StreamDef("G|G", [0], [(2048, 4094)]), StreamDef("R|G", [1], [(0, 2047)])]
    warnings = window_warnings(_prep(demo, streams, tmp_path))
    assert len(warnings) == 1 and "do not match the data" in warnings[0], warnings
    assert "1613" in warnings[0]  # the detected windows are named


def test_ten_files_with_the_same_wrong_gate_give_one_line(demo, tmp_path):
    """The four-line warning came once per file."""
    streams = [StreamDef("G|G", [0], [(2048, 4094)]), StreamDef("R|G", [1], [(0, 2047)])]
    prep = _prep(demo, streams, tmp_path)
    one = window_warnings(prep)
    data = prep.summary["_tttrs"]["demo"]
    prep.summary["_tttrs"] = {f"m{i:03d}.ptu": data for i in range(10)}
    prep.file_key = np.array(list(prep.summary["_tttrs"]), dtype=object)
    lines = window_warnings(prep)
    assert len(one) == len(lines) == 1
    assert lines[0].startswith(one[0]) and "10 of 10 files" in lines[0] and "m000.ptu" in lines[0]


def test_lines_differ_when_the_problems_do():
    from chisurf.core.fluorescence.burst.streams import one_line_per_problem

    messages = {
        "a.ptu": "Gate at 12.5 is empty.",
        "b.ptu": "Gate at 13 is empty.",
        "c.ptu": "Other.",
    }
    assert one_line_per_problem(messages, 4) == [
        "Gate at 12.5 is empty. (2 of 4 files; the numbers are those of a.ptu.)",
        "c.ptu: Other.",
    ]
    assert one_line_per_problem({"a.ptu": "Other."}, 1) == ["Other."]


def test_gates_that_hold_the_pulses_say_nothing(demo, tmp_path):
    _manifest(tmp_path, PROMPT_DELAYED)
    streams = [StreamDef("G|G", [0], [(0, 1612)]), StreamDef("R|G", [1], [])]
    assert window_warnings(_prep(demo, streams, tmp_path)) == []


def test_the_canonical_pie_split_of_the_acceptor_says_nothing(demo, tmp_path):
    _manifest(tmp_path, PROMPT_DELAYED)
    streams = [
        StreamDef("G|G", [0], [(0, 1612)]),
        StreamDef("R|G", [1], [(0, 1612)]),
        StreamDef("R|R", [1], [(1613, 3124)]),
    ]
    assert window_warnings(_prep(demo, streams, tmp_path)) == []


def test_ungated_detectors_are_not_checked(demo, tmp_path):
    streams = [StreamDef("G|G", [0], []), StreamDef("R|G", [1], [])]
    assert window_warnings(_prep(demo, streams, tmp_path)) == []


def test_a_donor_only_measurement_gives_the_note(donor_only, tmp_path):
    _manifest(tmp_path, WRONG)
    streams = [StreamDef("G|G", [0], [(0, 1612)]), StreamDef("R|G", [1], [])]
    warnings = window_warnings(_prep(donor_only, streams, tmp_path))
    assert len(warnings) == 1 and "One excitation pulse" in warnings[0], warnings


def test_the_window_shows_the_warning_and_offers_no_replacement(demo, tmp_path):
    from chisurf.plugins.burst.mfd_prepare.gui.client import MfdPrepareClient
    from chisurf.plugins.burst.mfd_prepare.gui.model import MfdPrepareModel

    _manifest(tmp_path, WRONG)
    streams = [StreamDef("G|G", [0], [(2048, 4094)]), StreamDef("R|G", [1], [(0, 2047)])]
    warning = window_warnings(_prep(demo, streams, tmp_path))[0]

    class Rpc:
        def call(self, method, params):
            return {
                "ok": True,
                "result": {
                    "report": "prepared",
                    "n_bursts": 3,
                    "channels": ["G|G"],
                    "verified_channels": ["G|G"],
                    "summary": {},
                    "warnings": [warning],
                },
            }

    model = MfdPrepareModel(client=MfdPrepareClient(rpc_client=Rpc()))
    model.folder = str(tmp_path)
    model.prepare()
    assert model.windows_check_text() == warning and not model.windows_check_quiet
    assert warning.split(":")[0] + " (see below)" in model.status_text
    assert not hasattr(model, "use_detected_windows")


def test_manifest_streams_convert_for_each_measurement_binning():
    from types import SimpleNamespace

    import numpy as np
    import pandas as pd

    from chisurf.core.fluorescence.burst.photons import StreamDef
    from chisurf.core.fluorescence.mfd.prepare import (
        PhotonIndexConvention,
        _mean_micro_time_from_photons,
    )

    def source(width, micro):
        return SimpleNamespace(
            header=SimpleNamespace(micro_time_resolution=width),
            routing_channels=np.array([0, 0]),
            micro_times=np.array(micro),
        )

    tttrs = {"fine": source(8e-12, [10, 30]), "coarse": source(16e-12, [5, 15])}
    frame = pd.DataFrame(
        [("fine", 0, 1), ("coarse", 0, 1)], columns=["First File", "First Photon", "Last Photon"]
    )
    records = {key: {"micro_time_resolution_ps": 8.0} for key in tttrs}
    means, counts = _mean_micro_time_from_photons(
        frame,
        [StreamDef("G|G", [0], [(8, 19)])],
        tttrs,
        PhotonIndexConvention(inclusive=True, agreement=1.0),
        records,
    )
    assert counts[:, 0].tolist() == [1, 1]
    assert means[:, 0].tolist() == pytest.approx([0.08, 0.08])
