"""The analysis report of a burst session's calibration: everything the UI does not show.

Data Selection shows the key numbers (G, V_eff, τ_D, w0, s, brightness, B, IRF width); the full
record -- which files (with their hashes), which dye and where its D comes from, the correlation
fit with its uncertainties and χ²r, G with its spread, the buffer rates, the IRF, and what was
estimated from the measurement for want of a file -- is :func:`build_report`. It is the workflow
context's ``calibration_report`` and is written into each measurement's analysis container as a
``calibration`` JSON object (:func:`write_report`, read back with :func:`read_report`), derived
from the measurement's photon streams, so it is found with the bursts it belongs to.
New detector calibrations also carry a dictionary-validated CIF companion using
``_mmfdb_setup`` and ``_mmfdb_setup_calibration``. The JSON report retains other
quantities whose full dictionary projection is not yet implemented.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

import numpy as np

__all__ = ["REPORT_NAME", "SCHEMA", "build_report", "read_report", "write_report"]

#: The name of the report object in a measurement's container.
REPORT_NAME = "burst_calibration"
#: The report's format, for a reader to check.
SCHEMA = "chisurf.burst_calibration/1"

#: What a volume fit records (and its uncertainties, ``<key>_err``).
_FIT_KEYS = (
    "detector",
    "D_um2_s",
    "N",
    "tau_d_ms",
    "s",
    "offset",
    "w0_um",
    "z0_um",
    "veff_fl",
    "concentration_nM",
    "count_rate_khz",
    "brightness_khz",
    "chi2r",
    "fit_range_ms",
)


def _json_safe(value):
    """Preserve the report while representing unavailable non-finite numbers as null."""
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, np.ndarray):
        return _json_safe(value.tolist())
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def file_entry(path: str | Path, read: bool = True) -> dict[str, Any]:
    """``{"path", "name", "size", "sha256"}`` of a file (no hash when it cannot be read).

    The digest is the project's (:func:`chisurf.core.project.links.file_digest`, remembered per
    path, size and modification time): the measurement's container hashed the same file when the
    data arrived, so the report does not read 300 MB again (0.6 s on the UI thread). Without
    *read*, a digest nobody made yet is left out instead of reading the file."""
    from chisurf.core.project.links import digest_known, file_digest

    p = Path(path)
    try:
        stat = p.stat()
        return {
            "path": str(p),
            "name": p.name,
            "size": int(stat.st_size),
            "sha256": file_digest(p)[1] if read or digest_known(p) else None,
        }
    except OSError:
        return {"path": str(p), "name": p.name, "size": None, "sha256": None}


def build_report(
    calibration: Mapping | None,
    rows: Mapping[str, str],
    setup: Mapping | None,
    *,
    estimated: Mapping[str, str] | None = None,
    applied_g: Mapping[str, Any] | None = None,
    irf_shift: Mapping[str, Mapping] | None = None,
    read_files: bool = True,
) -> dict[str, Any]:
    """The complete calibration record of a session.

    Parameters
    ----------
    calibration : mapping
        :func:`..samples.calibrate`'s result.
    rows : mapping
        ``{path: row}`` of every file of the session.
    setup : mapping
        The detector setup.
    estimated : mapping, optional
        What was estimated rather than measured (``BurstWorkflowContext.estimated``).
    applied_g : mapping, optional
        ``{detector: G written to the setup}``, or ``"edited by hand"`` where the user's own value
        was kept.
    irf_shift : mapping, optional
        ``{detector: Burst MLE's IRF time-shift calibration}`` (``MleSession.shift_calibration``):
        the VV and VH shifts in bins, the dye and files they were calibrated against, whether at
        single-molecule conditions (preferred: SPAD timing moves with the count rate), the count
        rates of the reference and of the bursts, a warning for a bulk reference at a much higher
        rate, the lifetime and its source; and the reference fit -- the dye's decay fitted with
        the IRF and the burst model at those shifts: ``fit_chi2r`` (with the setup's G),
        ``fit_g_fitted`` / ``fit_chi2r_g_free`` (G free), ``fit_window`` and the weighted
        residuals ``fit_residuals`` (null outside the window, VV then VH).
    read_files : bool
        Read a file whose checksum is not known yet; else its ``sha256`` is null for now.
    """
    from chisurf.core.fluorescence.dyes import get_dye

    from .samples import dye_citation

    calibration = dict(calibration or {})
    report: dict[str, Any] = {
        "schema": SCHEMA,
        "setup_name": str((setup or {}).get("setup_name") or ""),
        "files": [
            {**file_entry(path, read_files), "role": row}
            for path, row in sorted(rows.items(), key=lambda kv: kv[1])
        ],
        "buffer": dict(calibration.get("buffer") or {}),
        "irf": dict(calibration.get("irf") or {}),
        "colours": {},
        "estimated": dict(estimated or {}),
        "errors": list(calibration.get("errors") or []),
        **{
            key: calibration[key]
            for key in ("mmfdb_setup", "mmfdb_setup_calibration")
            if key in calibration
        },
    }
    for colour, entry in (calibration.get("colours") or {}).items():
        dye = dict(entry.get("dye") or {})
        dye.pop("_for", None)
        db = get_dye(dye.get("dye", "")) if dye.get("dye") else None
        volume = dict(entry.get("volume") or {})
        volume_fit = {k: volume[k] for k in _FIT_KEYS if k in volume}
        volume_fit.update(
            {f"{k}_err": volume[f"{k}_err"] for k in _FIT_KEYS if f"{k}_err" in volume}
        )
        g = {
            det: {
                k: v
                for k, v in value.items()
                if k
                in ("g", "std", "sem", "region", "background_region", "from", "counts", "r_peak")
            }
            for det, value in (entry.get("g_factor") or {}).items()
        }
        report["colours"][colour] = {
            "files": list(entry.get("files") or []),
            "dye": dye,
            "D_um2_s": entry.get("D_um2_s"),
            "D_source": entry.get("D_source", ""),
            "D_citation": dye_citation(db),
            "D25_um2_s": (db or {}).get("d25_um2_s"),
            "g_factor": g,
            "g_applied": {d: (applied_g or {}).get(d) for d in g},
            "volume_fit": volume_fit,
        }
    keep = (
        "shift_vv",
        "shift_vh",
        "dye",
        "files",
        "single_molecule",
        "tau_ns",
        "tau_known",
        "rho_ns",
        "source",
        "text",
        "reference_rate_khz",
        "burst_rate_khz",
        "warning",
        # the reference dye fitted with the IRF and the burst model (lifetime fixed): its
        # chi2_r with the setup's G, and the G it asks for
        "fit_chi2r",
        "fit_g",
        "fit_g_fitted",
        "fit_chi2r_g_free",
        "fit_window",
        "fit_text",
        # calibrated against used (a shift set by hand stays over the calibration), and the
        # reference fit at the shifts used
        "calibrated_vv",
        "calibrated_vh",
        "calibrated_shift",
        "shift",
        "edited",
        "edit_source",
        "used_fit_chi2r",
        # the detection pair: R|G calibrated in R|R's window, its IRF moved by the PIE offset
        "calibrated_on",
        "offset_bins",
        # the dye as fitted: the database's lifetime against its tail's (inconsistent: the
        # tail's is used), its initial anisotropy and the anisotropy after the pulse (below
        # -0.05: the VV and VH channels are swapped in the setup)
        "tau_listed_ns",
        "tau_tail_ns",
        "tau_consistent",
        "r0",
        "anisotropy_peak",
    )
    report["irf_shift"] = {
        det: {
            **{k: entry[k] for k in keep if k in entry},
            "tau_citation": ((entry.get("tau_source") or {}).get("sources") or [{}])[0].get(
                "citation", ""
            ),
            **(
                {
                    "fit_residuals": [
                        None if not np.isfinite(v) else round(float(v), 3)
                        for v in np.asarray(entry["fit_residuals"], dtype=float)
                    ]
                }
                if entry.get("fit_residuals") is not None
                else {}
            ),
        }
        for det, entry in (irf_shift or {}).items()
    }
    return json.loads(json.dumps(_json_safe(report), allow_nan=False))


def write_report(
    source: str | Path, report: Mapping, out_dir: str | Path | None = None, run: str = ""
) -> str:
    """Write *report* into the container of the measurement *source*, replacing the one written
    before; returns the container's path.

    With *run* (the burst search it calibrated, ``m.pto/<run>``'s) it is a member of that run,
    ``<run>/burst_calibration``, derived from the run's burst table: everything one pipeline
    made of a measurement belongs together, and a new search gets a report of its own while the
    old run keeps its. Without one (no bursts yet) it is the container's, from the photons."""
    from chisurf.plugins.core.formats.analysis_path import artifact_name
    from chisurf.plugins.core.formats.fluorescence.burst_container import (
        burst_table_name,
        open_measurement,
    )

    name = artifact_name(run, REPORT_NAME)
    from .calibration_cif import calibration_cif

    categories = {
        key: report[key] for key in ("mmfdb_setup", "mmfdb_setup_calibration") if key in report
    }
    cif = calibration_cif(categories)
    cif_name = artifact_name(run, REPORT_NAME + ".cif")
    payload = json.dumps(_json_safe(report), indent=1, sort_keys=True, allow_nan=False).encode(
        "utf-8"
    )
    with open_measurement(source, out_dir, raw_data="sidecar") as m:
        # one report per run; a container-level one is superseded by the run's
        for obj in list(m._f.objects()):
            if getattr(obj, "name", "") in (name, REPORT_NAME, cif_name, REPORT_NAME + ".cif"):
                m._f.remove(obj.uid)
        table = burst_table_name(m, run) if run else ""
        parent = m._f.find(table) if table else 0
        m.put_blob(
            name,
            payload,
            artifact_kind="calibration_data",
            data_format="json",
            operation_type="calibration",
            parameters={"schema": SCHEMA, **({"burst run": run} if run else {})},
            derived_from=parent or m.instrument_uids or m.instrument_uid,
            mime_type="application/json",
        )
        if cif:
            m.put_blob(
                cif_name,
                cif.encode("utf-8"),
                artifact_kind="calibration_data",
                data_format="cif",
                operation_type="calibration",
                parameters={"categories": list(categories)},
                derived_from=parent or m.instrument_uids or m.instrument_uid,
                mime_type="chemical/x-cif",
            )
        return str(m.path)


def read_report(container: str | Path, run: str | None = None) -> dict[str, Any]:
    """The calibration report of a measurement's container (``{}``: none written): *run*'s, else
    the newest written (a run's or the container's)."""
    from chisurf.plugins.core.formats.analysis_path import artifact_name
    from chisurf.plugins.core.formats.pto import Measurement

    wanted = artifact_name(run, REPORT_NAME) if run else None
    found = None
    with Measurement.open(container) as m:
        for obj in m._f.objects():
            name = str(getattr(obj, "name", ""))
            if (
                (name == wanted)
                if wanted
                else (name == REPORT_NAME or name.endswith("/" + REPORT_NAME))
            ):
                found = obj.uid
        return json.loads(m.get_blob(found).decode("utf-8")) if found else {}
