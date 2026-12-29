"""Dictionary-backed detector calibration snapshots for a burst report."""

from __future__ import annotations

import io
import math


def detector_calibration_categories(calibration, setup):
    """Describe the calibration of *setup*; one without a date or a setup name gives nothing."""
    timestamp = calibration.get("calibrated_at")
    name = str((setup or {}).get("setup_name") or "").strip()
    if not timestamp or not name:
        return {}
    from chisurf.plugins.core.formats.setup_store import setup_id_for_name

    setup_id = setup_id_for_name(name, "", "tttr_detector_setup")
    rows = []
    for entry in (calibration.get("colours") or {}).values():
        for detector, result in (entry.get("g_factor") or {}).items():
            g = result.get("g")
            if g is None or not math.isfinite(float(g)) or float(g) <= 0:
                continue
            corrections = ((setup or {}).get("detectors") or {}).get(detector, {})
            row = {
                "id": len(rows) + 1,
                "setup_id": setup_id,
                "channel_name": detector,
                "calibrated_at": timestamp,
                "g_factor": float(g),
                "method": "reference dye polarization calibration",
            }
            for field in ("l1", "l2"):
                value = corrections.get(field)
                if value is not None and math.isfinite(float(value)):
                    row[field] = float(value)
            rows.append(row)
    if not rows:
        return {}
    return {"mmfdb_setup": [{"setup_id": setup_id, "name": name}], "mmfdb_setup_calibration": rows}


def calibration_cif(categories):
    """Render existing dictionary categories and require full dictionary validation."""
    if not categories:
        return ""
    from mmfdb.cif_writer import CifWriter
    from mmfdb.schema.cif_validate import validate_cif

    output = io.StringIO()
    writer = CifWriter(output)
    writer.start_block("detector_calibration")
    for category, rows in categories.items():
        columns = list(dict.fromkeys(key for row in rows for key in row))
        with writer.loop("_" + category, columns) as loop:
            for row in rows:
                loop.write(**row)
    text = output.getvalue()
    problems = validate_cif(text)
    if problems:
        raise ValueError("Invalid detector calibration CIF: " + "; ".join(map(str, problems)))
    return text
