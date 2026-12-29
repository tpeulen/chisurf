"""Headless optical path simulator — no Qt dependency."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from chisurf.core.graph_definition import GraphDef

from .crosstalk import WAVELENGTHS, propagate_node, split_emission_key

logger = logging.getLogger(__name__)


@dataclass
class NodeState:
    id: str
    node_type: str
    config: dict[str, Any] = field(default_factory=dict)
    input_spectra: dict = field(default_factory=dict)
    output_spectra: dict = field(default_factory=dict)
    node_char: Any | None = None


class OpticalPathSimulator:
    """
    Runs signal propagation on a plain graph dict (no GUI toolkit).

    Usage (headless):
        sim = OpticalPathSimulator(db)
        sim.load_from_dict(graph_dict)   # graph-schema v1, as GraphDocument.to_dict()
        results = sim.propagate()
        setting = sim.to_instrument_setting()
    """

    def __init__(self, db):
        self.db = db
        self._states: dict[str, NodeState] = {}
        self._graph: GraphDef | None = None
        #: What the last :meth:`propagate` could not take into account, one sentence each.
        self.warnings: list[str] = []

    def load_from_dict(self, scene_dict: dict) -> None:
        """Load from a plain graph dict (graph-schema v1, as the editor saves it)."""
        self._graph = GraphDef.from_dict(scene_dict)
        self._states = {
            n.id: NodeState(id=n.id, node_type=n.node_type, config=n.config.copy())
            for n in self._graph.nodes
        }

    def propagate(self) -> dict[str, NodeState]:
        """Follow the light from the sources through the graph. Returns NodeState by node id.

        A node is computed once, after everything upstream of it, so light that reaches it on
        paths of different lengths is counted once. A path that returns to a node it has passed
        has no such order and raises ``ValueError``.
        """
        self.warnings = []
        if not self._graph:
            return {}

        # Build adjacency for propagation
        nodes_dict = {n.id: n for n in self._graph.nodes}
        out_adj: dict[str, dict[str, Any]] = {n_id: {} for n_id in nodes_dict}

        for edge in self._graph.edges:
            src, tgt = edge.source, edge.target
            if src not in nodes_dict or tgt not in nodes_dict:
                continue

            # Graph-schema v1 port indices are per-direction: a source_port
            # counts through the source's outputs, a target_port through the
            # target's inputs. (The scene editor this replaced indexed one
            # flat per-node list, inputs first — its files carry those
            # indices, and their output-side edges are lost on such a load.)
            src_node = nodes_dict[src]
            tgt_node = nodes_dict[tgt]
            if edge.source_port >= len(src_node.outputs):
                continue
            if edge.target_port >= len(tgt_node.inputs):
                continue

            s_p = src_node.outputs[edge.source_port]
            s_p_name = s_p.name if hasattr(s_p, "name") else str(s_p)

            t_p = tgt_node.inputs[edge.target_port]
            t_p_name = t_p.name if hasattr(t_p, "name") else str(t_p)

            out_adj[src].setdefault(s_p_name, []).append((tgt, t_p_name))

        # 1. Clear spectral states
        for ns in self._states.values():
            ns.input_spectra = {}
            ns.output_spectra = {}
            ns.node_char = None
            ns.config["_last_signals"] = {}

        # 2. Propagation
        starts = [n_id for n_id, ns in self._states.items() if ns.node_type == "light_source"]
        for n_id in self._light_order(starts or list(self._states), out_adj):
            ns = self._states[n_id]
            out_specs, node_char = propagate_node(
                ns.node_type, ns.config, ns.input_spectra, self.db
            )
            ns.node_char = node_char
            ns.output_spectra = out_specs
            if ns.node_type == "detector":
                self._check_detector(ns)

            for p_name, port_dict in out_specs.items():
                for tgt_id, tgt_p_name in out_adj[n_id].get(p_name, []):
                    tgt_in = self._states[tgt_id].input_spectra.setdefault(tgt_p_name, {})

                    for src_id, spec in port_dict.items():
                        if isinstance(spec, np.ndarray):
                            if src_id not in tgt_in or not isinstance(tgt_in[src_id], np.ndarray):
                                tgt_in[src_id] = np.zeros_like(WAVELENGTHS)
                            tgt_in[src_id] += spec
                        else:
                            if isinstance(spec, dict) and isinstance(tgt_in.get(src_id), dict):
                                tgt_in[src_id].update(spec)
                            else:
                                tgt_in[src_id] = spec

        return self._states

    def _light_order(self, starts: list[str], out_adj: dict[str, dict[str, Any]]) -> list[str]:
        """The nodes the light of *starts* reaches, each after all that send light to it."""
        targets = {
            n_id: [t for ends in ports.values() for t, _ in ends] for n_id, ports in out_adj.items()
        }
        reached: set[str] = set()
        pending = list(starts)
        while pending:
            n_id = pending.pop()
            if n_id not in reached:
                reached.add(n_id)
                pending.extend(targets[n_id])
        waiting = {n_id: 0 for n_id in self._states if n_id in reached}
        for n_id in waiting:
            for target in targets[n_id]:
                waiting[target] += 1
        order = [n_id for n_id, count in waiting.items() if count == 0]
        for n_id in order:  # grows while it is walked
            for target in targets[n_id]:
                waiting[target] -= 1
                if waiting[target] == 0:
                    order.append(target)
        if len(order) < len(waiting):
            nodes = self._graph.nodes if self._graph else []
            titles = {n.id: n.title or n.id for n in nodes}
            circle = ", ".join(titles[n_id] for n_id in waiting if n_id not in set(order))
            raise ValueError(
                f"The light path runs in a circle ({circle}). Use a node of its own for every "
                "pass, for example a second splitter for the light that returns through a dichroic."
            )
        return order

    def _check_detector(self, ns: NodeState) -> None:
        """Say why a detector reports no signal when its efficiency curve is the reason."""
        name = ns.config.get("detector_name", f"Detector {ns.id}")
        if ns.node_char is None:
            message = f"{name}: no detector curve is chosen, so it reports no signal."
        elif not np.any(ns.node_char > 0):
            message = (
                f"{name}: the chosen detector has no quantum efficiency between "
                f"{WAVELENGTHS[0]:.0f} and {WAVELENGTHS[-1]:.0f} nm, so it reports no signal."
            )
        else:
            return
        self.warnings.append(message)
        logger.warning(message)

    def get_detector_signals(self) -> list[dict]:
        """Return [{laser, detector, dye, intensity}] rows."""
        row_data = []
        for n_id, ns in self._states.items():
            if ns.node_type == "detector":
                det_name = ns.config.get("detector_name", f"Detector {n_id}")
                signals = ns.config.get("_last_signals", {})
                for src_key, val in signals.items():
                    if val <= 1e-12:
                        continue

                    dye, laser = split_emission_key(src_key)
                    if laser is None:
                        dye, laser = "None", src_key

                    if " (QY:" in dye:
                        dye = dye.split(" (QY:")[0]

                    row_data.append(
                        {"laser": laser, "detector": det_name, "dye": dye, "intensity": val}
                    )
        row_data.sort(key=lambda x: (x["laser"], x["detector"], x["dye"]))
        return row_data

    @staticmethod
    def _matrix_from_records(
        records: list[dict],
        row_key: str,
        column_key: str,
        value_key: str,
        value_label: str,
    ) -> dict[str, Any]:
        """Build a JSON-safe matrix payload from row records."""
        row_labels = sorted({str(record[row_key]) for record in records})
        column_labels = sorted({str(record[column_key]) for record in records})
        values_by_key = {
            (str(record[row_key]), str(record[column_key])): float(record[value_key])
            for record in records
        }
        values = [
            [values_by_key.get((row_label, column_label), 0.0) for column_label in column_labels]
            for row_label in row_labels
        ]
        return {
            "rows": row_labels,
            "columns": column_labels,
            "values": values,
            "records": records,
            "value": value_label,
        }

    def get_excitation_rows(self) -> list[dict]:
        """Return excitation probabilities by laser and dye."""
        by_key: dict[tuple[str, str], float] = {}
        for ns in self._states.values():
            if ns.node_type != "sample":
                continue
            for row in ns.config.get("_last_excitation", []):
                laser = str(row.get("laser", ""))
                dye = str(row.get("dye", ""))
                if not laser or not dye:
                    continue
                by_key[(laser, dye)] = by_key.get((laser, dye), 0.0) + float(
                    row.get("excitation", 0.0)
                )
        return [
            {"laser": laser, "dye": dye, "excitation": value}
            for (laser, dye), value in sorted(by_key.items())
        ]

    def get_quantum_yields(self) -> dict[str, float]:
        """The quantum yield each dye was simulated with, by dye."""
        yields: dict[str, float] = {}
        for ns in self._states.values():
            if ns.node_type == "sample":
                dyes = (ns.output_spectra.get("Dye Data") or {}).get("Dyes") or {}
                for dye, properties in dyes.items():
                    yields.setdefault(str(dye), float(properties["qy"]))
        return dict(sorted(yields.items()))

    def get_crosstalk_matrices(self) -> dict[str, Any]:
        """Return excitation, emission, and detected-intensity matrices."""
        excitation_records = self.get_excitation_rows()
        detector_records = self.get_detector_signals()
        excitation_by_key = {
            (row["laser"], row["dye"]): row["excitation"] for row in excitation_records
        }

        emission_accumulator: dict[tuple[str, str], list[float]] = {}
        detected_records = []
        for row in detector_records:
            laser = str(row["laser"])
            dye = str(row["dye"])
            detector = str(row["detector"])
            intensity = float(row["intensity"])
            detected_records.append(
                {
                    "source": f"{laser} | {dye}",
                    "detector": detector,
                    "intensity": intensity,
                }
            )
            excitation = excitation_by_key.get((laser, dye), 0.0)
            if excitation > 0.0:
                emission_accumulator.setdefault((dye, detector), []).append(intensity / excitation)

        emission_records = [
            {
                "dye": dye,
                "detector": detector,
                "probability": float(np.mean(values)) if values else 0.0,
            }
            for (dye, detector), values in sorted(emission_accumulator.items())
        ]

        emission = self._matrix_from_records(
            emission_records,
            "dye",
            "detector",
            "probability",
            "relative_detection_per_excitation",
        )
        # The matrix has them in it: who multiplies by a quantum yield has to know.
        emission["quantum_yields"] = self.get_quantum_yields()
        return {
            "excitation": self._matrix_from_records(
                excitation_records,
                "laser",
                "dye",
                "excitation",
                "relative_excitation",
            ),
            "emission": emission,
            "detected": self._matrix_from_records(
                detected_records,
                "source",
                "detector",
                "intensity",
                "detected_intensity",
            ),
        }

    def to_instrument_setting(self) -> Any:
        """Build mmCIF-ready InstrumentSetting from current propagated state."""
        from .mmcif_export import build_instrument_setting

        return build_instrument_setting(self._states, self.db)
