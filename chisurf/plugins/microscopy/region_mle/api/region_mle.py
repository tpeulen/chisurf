"""Computation layer for molecule-wise MLE analysis.

Runs the Qt-free core (:func:`..core.region_mle.fit_regions_from_files`)
in-process for each CLSM TTTR file, writes a per-file molecule-data TSV next to
each file, and merges them into a joint TSV.  No subprocess, no Qt — safe to
call from the CLI, the RPC backend, or headless tests.
"""

from __future__ import annotations

import dataclasses
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from chisurf.core.datastore import concat_stores, row_count, write_csv_table

from ..core.region_mle import fit_regions_from_files, with_source_column

if TYPE_CHECKING:
    from .models import RegionMleRequest, RegionMleResult

logger = logging.getLogger(__name__)


def analyze_request(request: RegionMleRequest) -> RegionMleResult:
    """Run molecule-wise MLE analysis for every file in *request*.

    Parameters
    ----------
    request : RegionMleRequest
        Files, IRF, output directory and analysis settings.

    Returns
    -------
    RegionMleResult
        Per-file TSV paths, the merged joint TSV, molecule count and warnings.
    """
    from .models import RegionMleResult

    output_paths: list[str] = []
    processed: list[str] = []
    warnings: list[str] = []
    tables: list = []

    for file_str in request.files:
        ptu_path = Path(file_str)
        try:
            # Each file gets a fresh settings copy so the IRF (built from the
            # first run) is not carried across files with different windows.
            settings = dataclasses.replace(request.settings)
            result = fit_regions_from_files(
                str(ptu_path),
                request.irf_file,
                settings,
                shift_sp=request.shift_sp,
                shift_ss=request.shift_ss,
                irf_threshold_fraction=request.irf_threshold_fraction,
            )
        except Exception as exc:  # noqa: BLE001 - reported per file, never fatal
            logger.debug("molecule MLE failed for %s", ptu_path, exc_info=True)
            warnings.append(f"{ptu_path.name}: {exc}")
            continue

        df = result.dataframe
        if row_count(df) == 0:
            warnings.append(f"{ptu_path.name}: no molecules segmented")
            continue

        df = with_source_column(df, ptu_path)
        out_dir = ptu_path.parent / f"{ptu_path.stem}_analysis"
        out_dir.mkdir(parents=True, exist_ok=True)
        tsv = out_dir / "molecule_data.tsv"
        write_csv_table(tsv, df)
        output_paths.append(str(tsv))
        # And into the measurement's own file. A molecule is not a pixel, so
        # this table could never be a column in `<source>.imaging.h5` and became
        # a `_analysis/` directory of its own; here it is a table at `molecule`
        # grain in the same container as everything else measured on this file.
        try:
            from chisurf.plugins.core.formats.fluorescence.imaging_container import (
                write_imaging_table,
            )

            write_imaging_table(
                ptu_path,
                df,
                name="molecules",
                artifact_kind="localization_table",
                operation_type="molecule_localization",
                row_grain="molecule",
                parameters=dataclasses.asdict(request.settings),
            )
        except Exception as exc:
            warnings.append(f"{ptu_path.name}: container not written ({exc})")
        processed.append(file_str)
        tables.append(df)

    joint_tsv = ""
    n_total = 0
    if tables:
        combined = concat_stores(tables)
        n_total = row_count(combined)
        out_dir = Path(request.output_dir) if request.output_dir else Path(request.files[0]).parent
        out_dir.mkdir(parents=True, exist_ok=True)
        joint_path = out_dir / "joint_output.tsv"
        write_csv_table(joint_path, combined)
        joint_tsv = str(joint_path)

    return RegionMleResult(
        processed_files=processed,
        output_paths=output_paths,
        joint_tsv=joint_tsv,
        n_molecules=n_total,
        warnings=warnings,
    )
