"""Reading PicoQuant SymPhoTime ``.pqres`` result files.

These tests used to *print* and ``return`` — pytest reported them as passing
while the FCS path raised a ``UnicodeDecodeError`` on the first byte, because
the reader's ``reader_name`` argument was dropped and the binary file went to
the text parser. They now assert what the file actually contains.
"""

from __future__ import annotations

import os

import numpy as np
import pytest

import chisurf.core.experiments.fcs
import chisurf.core.experiments.tcspc

FCS_FILE = os.path.join("test", "data", "fcs", "Al488_10uM-KI_150b_2_OFCS.pqres")
TCSPC_FILE = os.path.join("test", "data", "tcspc", "Al488_10uM-KI_150b_2_OTCSPC.pqres")

#: The two autocorrelations and the cross-correlation the file holds. The same
#: file also stores their standard deviations, their weights and a 25 025-point
#: TCSPC decay, all as ``<base>X``/``<base>Y`` array pairs — none of which is a
#: correlation curve.
EXPECTED_CURVES = {"VarAutoFCSA", "VarAutoFCSB", "VarFCCSCurve"}


def test_read_fcs_pqres():
    """The FCS reader loads the correlation curves, and only those."""
    reader = chisurf.core.experiments.fcs.FCS()
    group = reader.read(filename=FCS_FILE, reader_name="pqres")

    assert {c.name for c in group} == EXPECTED_CURVES

    for curve in group:
        assert len(curve.x) == 54
        # The lag times are in ms, the unit of every FCS model: 0.3 us to 92 ms.
        assert np.all(np.diff(curve.x) > 0)
        assert curve.x[0] == pytest.approx(3e-4, rel=1e-3)
        assert curve.x[-1] == pytest.approx(91.75, rel=1e-3)
        assert np.all(np.isfinite(curve.y))
        # The per-point errors come from the file's StdDev companion arrays and
        # must be usable as fit weights: finite and non-zero everywhere.
        assert np.all(np.isfinite(curve.ey))
        assert np.all(curve.ey > 0)


def test_pqres_drop_recognizes_fcs_and_tcspc_from_content():
    from chisurf.plugins.core.formats.classify import curve_reader

    assert curve_reader(FCS_FILE) == ("FCS", "PicoQuant PQRES", {})
    assert curve_reader(TCSPC_FILE) == ("TCSPC", "TXT/CSV", {})


def test_pqres_fcs_keeps_the_measured_amplitudes():
    """The correlation amplitudes are read, not recomputed or rescaled."""
    from chisurf.plugins.core.formats.fluorescence.pqres import PQResReader, read_pqres_fcs

    raw = PQResReader(FCS_FILE).get_curves()
    curves = {c["measurement_id"]: c for c in read_pqres_fcs(FCS_FILE)}

    assert set(curves) == EXPECTED_CURVES
    for name, curve in curves.items():
        np.testing.assert_array_equal(curve["correlation_amplitudes"], np.asarray(raw[name]["Y"]))
        np.testing.assert_array_equal(curve["correlation_times"], np.asarray(raw[name]["X"]) * 1e3)


def test_pqres_fcs_has_the_count_rates_of_its_detectors():
    """The rates SymPhoTime shows in the comment (535.81 and 516.07 kcps)."""
    from chisurf.core.fluorescence.fcs.normalization import resolve_total_mean_count_rate

    group = chisurf.core.experiments.fcs.FCS().read(filename=FCS_FILE, reader_name="pqres")
    totals = {c.name: resolve_total_mean_count_rate(c.meta_data) for c in group}
    assert totals == {
        "VarAutoFCSA": pytest.approx(535.81),
        "VarAutoFCSB": pytest.approx(516.07),
        "VarFCCSCurve": pytest.approx(1051.88),
    }


def test_pqres_fcs_without_standard_deviations_gets_photon_noise_weights(monkeypatch):
    """Not one weight for all points: the errors follow those SymPhoTime computed itself."""
    from chisurf.plugins.core.formats.fluorescence import pqres

    def autocorrelations():
        group = chisurf.core.experiments.fcs.FCS().read(filename=FCS_FILE, reader_name="pqres")
        # Above 10 ms ``noise`` scales the variance down by 10 ms/lag, which the file does not.
        return {
            c.name: np.asarray(c.ey)[np.asarray(c.x) < 10.0]
            for c in group
            if c.name != "VarFCCSCurve"
        }

    measured = autocorrelations()
    monkeypatch.setattr(pqres, "_companion", lambda *args: None)
    for name, noise in autocorrelations().items():
        # The file does not say how long the measurement was, so the scale is open, not the shape.
        ratio = noise / measured[name]
        assert ratio.max() / ratio.min() < 2.0


@pytest.mark.parametrize("name", ["PyCorrFit_CC_A488.csv", "PyCorrFit_CC_A488_withTrace.csv"])
def test_a_dropped_pycorrfit_export_is_read_in_milliseconds(name):
    from chisurf.plugins.core.formats.classify import curve_reader

    path = os.path.join("test", "data", "fcs", "pycorrfit", name)
    assert curve_reader(path) == ("FCS", "PyCorrFit", {})
    curve = chisurf.core.experiments.fcs.FCS().read(filename=path, reader_name="pycorrfit")[0]
    assert curve.x[0] == pytest.approx(2e-4)  # 0.2 us in the file
    assert curve.meta_data["mean_count_rate"] == pytest.approx(32.528, abs=1e-3)


def test_a_pycorrfit_autocorrelation_with_its_trace_opens(tmp_path):
    source = os.path.join("test", "data", "fcs", "pycorrfit", "PyCorrFit_CC_A488_withTrace.csv")
    with open(source, encoding="utf-8") as fh:
        text = fh.read()
    text = text.replace("Cross-correlation", "Autocorrelation").split("# BEGIN SECOND TRACE")[0]
    path = tmp_path / "ac.csv"
    path.write_text(text, encoding="utf-8")
    curve = chisurf.core.experiments.fcs.FCS().read(filename=str(path), reader_name="pycorrfit")[0]
    assert curve.meta_data["intensity_trace_ch1"][0] == pytest.approx(33.2)


def test_read_tcspc_pqres():
    """The TCSPC reader loads the decay with a nanosecond time axis."""
    reader = chisurf.core.experiments.tcspc.TCSPCReader()
    group = reader.read(filename=TCSPC_FILE)

    assert len(group) > 0
    for curve in group:
        assert len(curve.x) > 1
        assert np.all(np.diff(curve.x) > 0)
        assert np.all(curve.y >= 0)


def test_each_pqres_curve_can_be_opened_in_the_table_viewer(monkeypatch):
    import chisurf.core.api
    from chisurf.core.plugin.workspace_input import resolve_dataset
    from chisurf.plugins.core.table_viewer.gui.app import columns_for_dataset

    group = chisurf.core.experiments.tcspc.TCSPCReader().read(filename=TCSPC_FILE)
    monkeypatch.setattr(chisurf.core.api, "dataset_objects", lambda: [group])
    for curve in group:
        uid = str(curve.unique_identifier)
        assert resolve_dataset("@" + uid) is curve
        columns = columns_for_dataset("@" + uid, uid)
        np.testing.assert_array_equal(columns["x"], curve.x)
        np.testing.assert_array_equal(columns["y"], curve.y)
