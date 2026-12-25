"""Reading PicoQuant SymPhoTime ``.pqres`` result files.

These tests used to *print* and ``return`` — pytest reported them as passing
while the FCS path raised a ``UnicodeDecodeError`` on the first byte, because
the reader's ``reader_name`` argument was dropped and the binary file went to
the text parser. They now assert what the file actually contains.
"""

from __future__ import annotations

import os

import numpy as np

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
        # Correlation times are lag times in seconds, strictly increasing.
        assert np.all(np.diff(curve.x) > 0)
        assert curve.x[0] > 0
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
        np.testing.assert_array_equal(curve["correlation_times"], np.asarray(raw[name]["X"]))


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
