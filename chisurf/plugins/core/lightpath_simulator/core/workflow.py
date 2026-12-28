"""Shared light-path simulator workflows used by GUI, CLI, and RPC."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from chisurf.plugins.core.lightpath_simulator.backend.simulator import (
    OpticalPathSimulator,
)

if TYPE_CHECKING:
    from mmfdb.repository import MFDatabase

logger = logging.getLogger(__name__)


def _database_type():
    """Load MMFDB only when a database-backed workflow is requested."""
    try:
        from mmfdb.repository import MFDatabase
    except ModuleNotFoundError as exc:
        if exc.name != "mmfdb" and not (exc.name or "").startswith("mmfdb."):
            raise
        raise RuntimeError(
            "MMFDB is unavailable; database-backed lightpath workflows require MMFDB."
        ) from exc
    return MFDatabase


#: Spectrum types that describe how strongly a probe absorbs, most specific
#: first.  A large part of the catalogue stores a dye's absorption curve as an
#: *excitation* scan instead — 165 of 2165 probes, including every Alexa Fluor
#: and the whole Abberior family — which is the same spectrum measured the
#: other way round, so the simulator reads it as absorption.
ABSORPTION_SPECTRUM_TYPES = ("absorption", "excitation")


def has_absorption(spectrum_types) -> bool:
    """Return whether a probe's spectrum types include an absorption curve.

    Parameters
    ----------
    spectrum_types : collection of str
        Spectrum types stored for one probe.

    Returns
    -------
    bool
        ``True`` when any of :data:`ABSORPTION_SPECTRUM_TYPES` is present.
    """
    return any(name in spectrum_types for name in ABSORPTION_SPECTRUM_TYPES)


#: Spectrum types that say how well a detector counts photons, the quantum efficiency first.
DETECTION_SPECTRUM_TYPES = ("quantum_efficiency", "responsivity")

#: Photon energy times wavelength over the elementary charge, h·c/e (V·nm).
HC_OVER_E = 1239.84198


def _efficiency_from_responsivity(wavelengths, responsivity) -> np.ndarray:
    """Quantum efficiency of a responsivity curve (A/W): ``R·h·c/(e·λ)``.

    A detector with internal gain, or a curve in relative units, gives more than one electron per
    photon. The gain is not part of the record, so such a curve is scaled to a peak of one: it
    keeps its shape, and signals of this detector compare with each other but not with those of
    another detector.
    """
    wavelengths = np.asarray(wavelengths, dtype=np.float64)
    efficiency = np.asarray(responsivity, dtype=np.float64) * HC_OVER_E / wavelengths
    if efficiency.size and np.nanmax(efficiency) > 1.0:
        logger.warning(
            "A responsivity of up to %.3g A/W includes a gain; the curve is used relative to its peak.",
            float(np.nanmax(responsivity)),
        )
        return _peak_normalised(efficiency)
    return efficiency


def _peak_normalised(values: np.ndarray) -> np.ndarray:
    """Return *values* scaled to a peak of one, unchanged when that is undefined.

    Parameters
    ----------
    values : numpy.ndarray
        Spectrum intensities.

    Returns
    -------
    numpy.ndarray
        The intensities divided by their maximum, or the input when the
        maximum is not a positive finite number.
    """
    array = np.asarray(values, dtype=np.float64)
    if array.size == 0:
        return array
    peak = float(np.nanmax(array))
    if not np.isfinite(peak) or peak <= 0.0:
        return array
    return array / peak


class MFDatabaseAdapter:
    """Adapt MMFDB records to the simulator's small spectra/probe interface."""

    def __init__(self, db: MFDatabase) -> None:
        """Wrap an open MMFDB connection."""
        self.db = db

    def __enter__(self) -> MFDatabaseAdapter:
        """Return the adapter without closing the outer MMFDB connection."""
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Leave transaction ownership to the outer MMFDB context."""
        return None

    def get_probe_spectrum(
        self,
        probe_id: int,
        spectrum_type: str,
    ) -> tuple[np.ndarray, np.ndarray] | None:
        """Return one MMFDB probe spectrum as ``(wavelengths, values)`` arrays.

        A request for ``"absorption"`` falls back to the probe's excitation
        scan (see :data:`ABSORPTION_SPECTRUM_TYPES`). Either is scaled to a peak
        of one, because the simulator multiplies it by the extinction
        coefficient and not every stored curve has that peak. A request for
        ``"quantum_efficiency"`` falls back to the detector's responsivity
        (:func:`_efficiency_from_responsivity`).
        """
        absorption = spectrum_type == ABSORPTION_SPECTRUM_TYPES[0]
        rec = self.db.get_spectrum_record(probe_id, spectrum_type)
        if rec is None and absorption:
            for fallback in ABSORPTION_SPECTRUM_TYPES[1:]:
                rec = rec or self.db.get_spectrum_record(probe_id, fallback)
        if rec is not None:
            values = rec["intensity_values"]
            return (rec["wavelengths"], _peak_normalised(values) if absorption else values)
        if spectrum_type == DETECTION_SPECTRUM_TYPES[0]:
            rec = self.db.get_spectrum_record(probe_id, DETECTION_SPECTRUM_TYPES[1])
            if rec is not None:
                wavelengths = rec["wavelengths"]
                return wavelengths, _efficiency_from_responsivity(
                    wavelengths, rec["intensity_values"]
                )
        return None

    def get_standardized_optical_properties(self, probe_id: int) -> dict[str, Any]:
        """Return simulator-relevant optical properties under canonical keys."""
        rows = self.db.get_optical_properties(probe_id)
        props = {}
        for raw_row in rows:
            row = dict(raw_row)
            name = row.get("property_name")
            val = row.get("property_value")
            if name in ("ext_coeff", "extinction_coefficient"):
                props["ext_coeff"] = val
            elif name in ("qy", "quantum_yield"):
                props["qy"] = val
        return props

    def get_probe_by_id(self, probe_id: int) -> dict[str, Any] | None:
        """Return one probe row as a dictionary."""
        row = self.db.get_probe(probe_id)
        if row is None:
            return None
        return dict(row)


def serialize_numpy(obj: Any) -> Any:
    """Recursively serialize NumPy values into JSON-compatible objects."""
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, dict):
        return {k: serialize_numpy(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [serialize_numpy(v) for v in obj]
    return obj


def json_dumps(data: Any) -> str:
    """Serialize lightpath payloads consistently for embedded MMFDB JSON."""
    return json.dumps(serialize_numpy(data), sort_keys=True, separators=(",", ":"))


def resolve_db_path(db_path: str | None = None) -> str:
    """Resolve the MMFDB database used by light-path spectra workflows."""
    if db_path:
        return str(db_path)

    configured = _configured_spectra_db_path()
    if configured:
        return str(configured)

    _database_type()
    from mmfdb.store.database_resolver import resolve_database_path

    return str(resolve_database_path())


def _configured_spectra_db_path() -> Path | None:
    """Return an optional LPS spectra database path from settings."""
    try:
        from chisurf.core.settings import cs_settings
    except Exception:
        return None

    for section_name in ("lightpath_simulator", "mmfdb"):
        section = cs_settings.get(section_name) or {}
        configured = section.get("spectra_db_path") or section.get("spectra_database")
        if configured:
            path = Path(str(configured)).expanduser()
            if not path.is_absolute():
                path = Path.cwd() / path
            return path
    return None


def _utc_stamp() -> str:
    """Return a compact UTC timestamp for operation IDs."""
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def _simulate_with_db(graph: dict[str, Any], db: MFDatabase) -> dict[str, Any]:
    """Run the simulator against an open MMFDB connection."""
    adapter = MFDatabaseAdapter(db)
    sim = OpticalPathSimulator(adapter)
    sim.load_from_dict(graph)
    states = sim.propagate()
    setting = sim.to_instrument_setting()

    serialized_states = {}
    for node_id, ns in states.items():
        serialized_states[node_id] = {
            "id": ns.id,
            "node_type": ns.node_type,
            "config": serialize_numpy(ns.config),
            "input_spectra": serialize_numpy(ns.input_spectra),
            "output_spectra": serialize_numpy(ns.output_spectra),
            "node_char": serialize_numpy(ns.node_char),
        }
    return {
        "states": serialized_states,
        "detector_signals": serialize_numpy(sim.get_detector_signals()),
        "crosstalk_matrices": serialize_numpy(sim.get_crosstalk_matrices()),
        "instrument_setting": setting.to_dict() if setting else None,
        "warnings": list(sim.warnings),
    }


def simulate_lightpath(
    graph: dict[str, Any],
    db_path: str | None = None,
) -> dict[str, Any]:
    """Run a light-path simulation for a JSON graph."""
    with _database_type()(resolve_db_path(db_path)) as db:
        return _simulate_with_db(graph, db)


def save_lightpath(
    graph: dict[str, Any],
    name: str | None = None,
    db_path: str | None = None,
) -> dict[str, Any]:
    """Persist a graph and its simulated outputs as MMFDB artifacts."""
    with _database_type()(resolve_db_path(db_path)) as db:
        result = _simulate_with_db(graph, db)
        operation_id = f"lightpath_{_utc_stamp()}_{uuid.uuid4().hex[:8]}"
        base_metadata = {
            "analysis_type": "lightpath_simulation",
            "name": name or "Light path simulation",
            "source": "chisurf.plugins.core.lightpath_simulator",
        }
        graph_artifact_id = f"{operation_id}_graph"
        setting_artifact_id = f"{operation_id}_instrument_setting"
        signals_artifact_id = f"{operation_id}_detector_signals"
        matrices_artifact_id = f"{operation_id}_crosstalk_matrices"
        output_artifacts = [
            {
                "artifact_id": graph_artifact_id,
                "artifact_kind": "project_snapshot",
                "storage_mode": "embedded_json",
                "data_format": "json",
                "data_json": json_dumps(graph),
                "metadata": {**base_metadata, "payload": "graph"},
                "role": "graph",
                "ordinal": 0,
            },
            {
                "artifact_id": setting_artifact_id,
                "artifact_kind": "analysis_result",
                "storage_mode": "embedded_json",
                "data_format": "json",
                "data_json": json_dumps(result["instrument_setting"]),
                "metadata": {**base_metadata, "payload": "instrument_setting"},
                "role": "instrument_setting",
                "ordinal": 1,
            },
            {
                "artifact_id": signals_artifact_id,
                "artifact_kind": "analysis_result",
                "storage_mode": "embedded_json",
                "data_format": "json",
                "data_json": json_dumps(result["detector_signals"]),
                "metadata": {**base_metadata, "payload": "detector_signals"},
                "role": "detector_signals",
                "ordinal": 2,
            },
            {
                "artifact_id": matrices_artifact_id,
                "artifact_kind": "analysis_result",
                "storage_mode": "embedded_json",
                "data_format": "json",
                "data_json": json_dumps(result["crosstalk_matrices"]),
                "metadata": {**base_metadata, "payload": "crosstalk_matrices"},
                "role": "crosstalk_matrices",
                "ordinal": 3,
            },
        ]
        record = db.record_operation_with_artifacts(
            operation_id=operation_id,
            operation_type="analysis",
            status="succeeded",
            software_package="chisurf",
            software_module="lightpath_simulator",
            settings={"graph_artifact_id": graph_artifact_id},
            output_artifacts=output_artifacts,
            metadata={
                **base_metadata,
                "graph_artifact_id": graph_artifact_id,
                "instrument_setting_artifact_id": setting_artifact_id,
                "detector_signals_artifact_id": signals_artifact_id,
                "crosstalk_matrices_artifact_id": matrices_artifact_id,
            },
        )
        return {
            "operation_id": operation_id,
            "artifacts": {
                "graph": graph_artifact_id,
                "instrument_setting": setting_artifact_id,
                "detector_signals": signals_artifact_id,
                "crosstalk_matrices": matrices_artifact_id,
            },
            "record": record,
            **result,
        }


def list_lightpaths(db_path: str | None = None) -> dict[str, Any]:
    """List saved light-path simulations from MMFDB."""
    with _database_type()(resolve_db_path(db_path)) as db:
        rows = db.get_operations(operation_type="analysis", status="succeeded")
        simulations = []
        for row in rows:
            item = dict(row)
            metadata = json.loads(item.get("metadata_json") or "{}")
            if metadata.get("analysis_type") != "lightpath_simulation":
                continue
            simulations.append(
                {
                    "operation_id": item["operation_id"],
                    "name": metadata.get("name") or item["operation_id"],
                    "created_at": item.get("created_at"),
                    "graph_artifact_id": metadata.get("graph_artifact_id"),
                }
            )
        return {"simulations": simulations}


def get_lightpath(operation_id: str, db_path: str | None = None) -> dict[str, Any]:
    """Return the graph and saved outputs for one light-path simulation."""
    with _database_type()(resolve_db_path(db_path)) as db:
        operation = db.get_operation(operation_id)
        if operation is None:
            raise KeyError(f"Operation not found: {operation_id}")
        metadata = json.loads(operation.get("metadata_json") or "{}")
        if metadata.get("analysis_type") != "lightpath_simulation":
            raise ValueError(f"Not a lightpath simulation: {operation_id}")
        artifacts: dict[str, Any] = {}
        for role, metadata_key in (
            ("graph", "graph_artifact_id"),
            ("instrument_setting", "instrument_setting_artifact_id"),
            ("detector_signals", "detector_signals_artifact_id"),
            ("crosstalk_matrices", "crosstalk_matrices_artifact_id"),
        ):
            artifact_id = metadata.get(metadata_key)
            if not artifact_id:
                artifacts[role] = None
                continue
            artifact = db.get_artifact(artifact_id)
            artifacts[role] = json.loads((artifact or {}).get("data_json") or "null")
        return {
            "operation_id": operation_id,
            "name": metadata.get("name"),
            "graph": artifacts["graph"],
            "instrument_setting": artifacts["instrument_setting"],
            "detector_signals": artifacts["detector_signals"],
            "crosstalk_matrices": artifacts["crosstalk_matrices"],
            "artifacts": artifacts,
        }


def _spectra_types_by_probe_id(db: MFDatabase) -> dict[int, set[str]]:
    """Return available spectrum types keyed by MMFDB probe id.

    MMFDB databases in the wild use ``id`` as the spectra primary key, while
    older repository helpers still assume ``spectrum_id``.  The lightpath
    palette only needs probe ownership and spectrum type, so query those stable
    fields directly.
    """
    columns = {row["name"] for row in db.conn.execute("PRAGMA table_info(spectra)").fetchall()}
    if "probe_id" in columns:
        probe_column = "probe_id"
    elif "item_id" in columns:
        probe_column = "item_id"
    else:
        return {}

    where = [f"{probe_column} IS NOT NULL"]
    if "deleted_at" in columns:
        where.append("deleted_at IS NULL")
    rows = db.conn.execute(
        f"""SELECT {probe_column} AS probe_id, spectrum_type
            FROM spectra
            WHERE {" AND ".join(where)}"""
    ).fetchall()

    by_probe: dict[int, set[str]] = {}
    for row in rows:
        spectrum_type = row["spectrum_type"]
        if spectrum_type:
            by_probe.setdefault(int(row["probe_id"]), set()).add(str(spectrum_type))
    return by_probe


def get_probes_info(db_path: str | None = None) -> dict[str, Any]:
    """Return probe names, ids, spectra availability, QY, and extinction."""
    with _database_type()(resolve_db_path(db_path)) as db:
        probes = db.get_probes()
        spectra_by_probe = _spectra_types_by_probe_id(db)
        res = []
        for p in probes:
            probe = dict(p)
            probe_id = probe["probe_id"]
            types = spectra_by_probe.get(int(probe_id), set())

            qy = 1.0
            ec = 1.0
            for raw_row in db.get_optical_properties(probe_id):
                row = dict(raw_row)
                pname = row.get("property_name")
                val = row.get("property_value")
                if pname in ("qy", "quantum_yield") and val is not None:
                    try:
                        qy = float(val)
                    except ValueError:
                        pass
                elif pname in ("ext_coeff", "extinction_coefficient") and val is not None:
                    try:
                        ec = float(val)
                    except ValueError:
                        pass

            res.append(
                {
                    "probe_id": probe_id,
                    "name": probe.get("chromophore_name")
                    or probe.get("name")
                    or f"Probe {probe_id}",
                    "category": probe.get("category", "other"),
                    "has_abs": has_absorption(types),
                    "has_em": "emission" in types,
                    "has_trans": "transmission" in types,
                    "has_qe": any(name in types for name in DETECTION_SPECTRUM_TYPES),
                    "qy": qy,
                    "ec": ec,
                }
            )
        return {"probes": res}
