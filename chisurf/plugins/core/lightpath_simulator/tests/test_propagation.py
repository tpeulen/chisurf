"""Light that meets again on paths of different lengths, and what a detector sees of it."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from chisurf.plugins.core.lightpath_simulator.backend.crosstalk import WAVELENGTHS
from chisurf.plugins.core.lightpath_simulator.backend.simulator import OpticalPathSimulator
from chisurf.plugins.core.lightpath_simulator.core.workflow import MFDatabaseAdapter


class _Records:
    """A catalogue of ``(probe, type) -> values`` curves on the simulator's wavelengths."""

    def __init__(self, **curves):
        self.curves = curves

    def get_spectrum_record(self, probe_id, spectrum_type):
        values = self.curves.get(f"{probe_id}_{spectrum_type}")
        return (
            None
            if values is None
            else {"wavelengths": WAVELENGTHS, "intensity_values": np.asarray(values, dtype=float)}
        )

    def get_probe(self, probe_id):
        return {"chromophore_name": probe_id}

    def get_optical_properties(self, probe_id):
        return []


def _node(name, kind, inputs=("In",), outputs=("Out",), **config):
    return {
        "id": name,
        "type": kind,
        "title": name,
        "inputs": [{"name": n, "is_output": False} for n in inputs],
        "outputs": [{"name": n, "is_output": True} for n in outputs],
        "config": config,
    }


def _laser(line="488:1.0"):
    return _node("L", "light_source", (), ("Light",), source_mode="manual", manual_lines=line)


def _graph(nodes, wires):
    return {
        "nodes": nodes,
        "edges": [{"source": a, "source_port": 0, "target": b, "target_port": 0} for a, b in wires],
    }


def _run(nodes, wires, records=None):
    simulator = OpticalPathSimulator(MFDatabaseAdapter(records or _Records()))
    simulator.load_from_dict(_graph(nodes, wires))
    return simulator, simulator.propagate()


def _arriving(state) -> float:
    return float(sum(np.sum(spectrum) for spectrum in state.input_spectra["In"].values()))


@pytest.mark.parametrize("merges", [1, 2, 3, 5])
def test_light_that_meets_again_is_counted_once(merges):
    """Every stage sends the light through two filters and past them, and adds both: ×2."""
    nodes, wires, before = [_laser()], [], "L"
    for k in range(merges):
        nodes += [_node(f"F{k}", "filter"), _node(f"G{k}", "filter"), _node(f"C{k}", "combiner")]
        wires += [(before, f"F{k}"), (f"F{k}", f"G{k}"), (f"G{k}", f"C{k}"), (before, f"C{k}")]
        before = f"C{k}"
    nodes.append(_node("end", "filter"))
    _, states = _run(nodes, [*wires, (before, "end")])
    assert _arriving(states["end"]) == pytest.approx(2.0**merges)


def test_a_path_in_a_circle_is_an_error():
    nodes = [_laser(), _node("A", "combiner"), _node("B", "filter")]
    with pytest.raises(ValueError, match=r"circle \(A, B\)"):
        _run(nodes, [("L", "A"), ("A", "B"), ("B", "A")])


def _signal(records, line="600:1.0"):
    detector = _node("D", "detector", outputs=(), detector_name="APD", probe_id="apd")
    simulator, _ = _run([_laser(line), detector], [("L", "D")], records)
    rows = simulator.get_detector_signals()
    return (rows[0]["intensity"] if rows else 0.0), simulator.warnings


def test_a_detector_with_a_responsivity_curve_counts():
    """0.25 A/W at 600 nm are 0.25 · 1239.84/600 = 0.5166 electrons per photon."""
    signal, warnings = _signal(_Records(apd_responsivity=0.25 * WAVELENGTHS / 600.0))
    assert signal == pytest.approx(0.5166, abs=1e-4) and not warnings


def test_a_responsivity_with_gain_is_used_relative_to_its_peak():
    records = _Records(apd_responsivity=25.0 * WAVELENGTHS / 900.0)  # a flat efficiency, times 50
    assert _signal(records)[0] == pytest.approx(1.0)


def test_a_detector_without_a_curve_says_why_it_is_dark():
    signal, warnings = _signal(_Records())
    assert signal == 0.0
    assert len(warnings) == 1 and "APD" in warnings[0] and "quantum efficiency" in warnings[0]


def test_a_stored_absorption_curve_has_a_peak_of_one():
    """It is multiplied by the extinction coefficient, which is the value at the peak."""
    curve = 1.3584 * np.exp(-0.5 * ((WAVELENGTHS - 436) / 10) ** 2)
    adapter = MFDatabaseAdapter(_Records(dye_absorption=curve))
    assert np.max(adapter.get_probe_spectrum("dye", "absorption")[1]) == pytest.approx(1.0)


def test_the_window_shows_what_the_simulation_left_out():
    from chisurf.plugins.core.lightpath_simulator.gui.controller import (
        NO_LIGHT,
        LightPathController,
    )

    controller = SimpleNamespace(
        document=SimpleNamespace(nodes=[]), on_result=None, no_signal=lambda: NO_LIGHT
    )
    LightPathController.adopt_result(
        controller, {"detector_signals": [], "warnings": ["APD: no detector curve is chosen."]}
    )
    assert controller.status == "APD: no detector curve is chosen."
