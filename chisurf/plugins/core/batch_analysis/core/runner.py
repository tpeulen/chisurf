"""Headless batch-fit runner for the Batch-Analysis plugin.

Runs one *template* fit over a list of already-loaded datasets and/or files,
snapshotting the template's parameters and restoring them before every run so
each item starts from the same initial guess, then collecting the per-parameter
results; the template gets its own data, range and parameters back at the end. This module is deliberately GUI-free: the GUI wizard and the CLI both
drive :func:`run_batch`, and the pure helpers (queue building, parameter
snapshot/restore, CSV/DOCX/ZIP export) are unit-tested without a running Qt
application.

The template fit is chosen (and pre-optimised) by the user in ChiSurf; the
runner only reads its parameter values/fixed flags and re-runs it against each
item. Fit execution is delegated through two injectable seams so tests can pass
fakes:

* ``fit_client`` — an object exposing ``get_fit_objects()``,
  ``set_parameter_value(...)`` and ``set_parameter_fixed(...)`` (in production,
  :func:`chisurf.core.api.fitting_client.get_fitting_client`).
* ``dispatch`` — the action dispatcher used to load data / assign datasets /
  run fits (in production, ``chisurf.core.actions.dispatch``).
"""

from __future__ import annotations

import csv
import dataclasses
import logging
import os
import pathlib
import shutil
import typing

logger = logging.getLogger(__name__)

#: Column order of the consolidated results CSV / DOCX table.
FIELDNAMES: tuple[str, ...] = ("Run", "Filename", "Parameter", "Fixed", "Value", "Chi2r")


@dataclasses.dataclass
class BatchItem:
    """One unit of work in the batch queue.

    Parameters
    ----------
    kind : str
        Either ``"dataset"`` (an already-loaded ChiSurf dataset) or ``"file"``
        (a path to load before fitting).
    value : object
        The dataset object (``kind == "dataset"``) or the file path string
        (``kind == "file"``).
    name : str
        Human-readable label used in the results table and output filenames.
    """

    kind: str
    value: typing.Any
    name: str


@dataclasses.dataclass
class BatchResults:
    """Collected results of a batch run.

    Attributes
    ----------
    rows : list of dict
        One row per (item, parameter) with the :data:`FIELDNAMES` columns plus a
        hidden ``GroupKey`` used to group rows/screenshots by item.
    file_order : list of str
        The item display names in processing order (used to order the report).
    screenshot_map : dict
        Maps an item's group key to a screenshot path captured by the GUI.
    failed : dict
        The items without a result: display name to reason.
    """

    rows: list[dict] = dataclasses.field(default_factory=list)
    file_order: list[str] = dataclasses.field(default_factory=list)
    screenshot_map: dict[str, str] = dataclasses.field(default_factory=dict)
    failed: dict[str, str] = dataclasses.field(default_factory=dict)

    def write_csv(self, path: str) -> None:
        """Write the consolidated results to *path* as CSV."""
        write_csv(self.rows, path)


# ── pure helpers ────────────────────────────────────────────────────────────
def sanitize_filename(name: str) -> str:
    """Return a filename-safe stem of *name* (no directory, no extension).

    Parameters
    ----------
    name : str
        Original filename or label.

    Returns
    -------
    str
        Sanitized base name, or ``"file"`` when *name* reduces to nothing.
    """
    base = pathlib.Path(name).stem
    safe = "".join(c if c.isalnum() or c in ("-", "_", ".") else "_" for c in base)
    return safe or "file"


def norm_key(file_path: str) -> str:
    """Return a stable, absolute key for grouping results/screenshots."""
    try:
        return str(pathlib.Path(file_path).resolve())
    except Exception:
        return os.path.abspath(file_path)


def build_queue(
    datasets: typing.Sequence[typing.Any],
    files: typing.Sequence[str],
) -> list[BatchItem]:
    """Build the processing queue: loaded datasets first, then files.

    Parameters
    ----------
    datasets : sequence
        Already-loaded dataset objects (each read for a ``name``/``filename``).
    files : sequence of str
        File paths to load and fit.

    Returns
    -------
    list of BatchItem
        The ordered queue.
    """
    items: list[BatchItem] = []
    for ds in datasets:
        name = (
            getattr(ds, "name", None)
            or getattr(ds, "filename", None)
            or f"Dataset {len(items) + 1}"
        )
        items.append(BatchItem(kind="dataset", value=ds, name=str(name)))
    for fpath in files:
        items.append(BatchItem(kind="file", value=str(fpath), name=str(fpath)))
    return items


def snapshot_parameters(fit: typing.Any) -> dict[str, tuple[float, bool]]:
    """Return ``{name: (value, fixed)}`` for every parameter of *fit*'s model."""
    return {p.name: (p.value, p.fixed) for p in fit.model.parameters_all}


def restore_parameters(
    fit_client: typing.Any,
    fit_index: int,
    fit: typing.Any,
    snapshot: typing.Mapping[str, tuple[float, bool]],
) -> None:
    """Restore the template *snapshot* onto *fit* through *fit_client*.

    Parameters
    ----------
    fit_client : object
        Provides ``set_parameter_value`` / ``set_parameter_fixed``.
    fit_index : int
        Index of the fit in the fitting client.
    fit : object
        The fit whose model parameters are being reset.
    snapshot : mapping
        The ``{name: (value, fixed)}`` mapping from :func:`snapshot_parameters`.

    Raises
    ------
    RuntimeError
        If the client reports that a value could not be set. Carrying on would
        start the item from the previous item's optimum instead of the
        template, which makes the batch results silently incomparable.
    """
    failed = []
    for param in fit.model.parameters_all:
        if param.name not in snapshot:
            continue
        value, fixed = snapshot[param.name]
        results = (
            fit_client.set_parameter_value(
                parameter_name=str(param.name), value=value, fit_index=fit_index
            ),
            fit_client.set_parameter_fixed(
                parameter_name=str(param.name), fixed=fixed, fit_index=fit_index
            ),
        )
        if any(isinstance(r, dict) and not r.get("ok", True) for r in results):
            failed.append(str(param.name))
    if failed:
        raise RuntimeError("Could not restore the template parameters " + ", ".join(failed))


def collect_rows(
    fit: typing.Any,
    run_index: int,
    name: str,
    group_key: str,
) -> list[dict]:
    """Return the result rows for one completed run of *fit*: the parameters its model uses."""
    from chisurf.core.fitting.fit import parameters_in_use

    rows = []
    for label, param in parameters_in_use(fit.model):
        rows.append(
            {
                "Run": str(run_index),
                "Filename": name,
                "GroupKey": group_key,
                "Parameter": label,
                "Fixed": "Yes" if param.fixed else "No",
                "Value": param.value,
                "Chi2r": fit.chi2r,
            }
        )
    return rows


def write_csv(rows: typing.Sequence[dict], path: str) -> None:
    """Write *rows* to *path* as CSV using :data:`FIELDNAMES` (extra keys dropped)."""
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(FIELDNAMES), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_docx(
    rows: typing.Sequence[dict],
    path: str,
    file_order: typing.Sequence[str],
    screenshot_map: typing.Mapping[str, str] | None = None,
    *,
    csv_name: str = "",
) -> tuple[bool, str]:
    """Write a DOCX report with per-item screenshots and a results table.

    Parameters
    ----------
    rows : sequence of dict
        Result rows (as produced by :func:`collect_rows`).
    path : str
        Destination ``.docx`` path.
    file_order : sequence of str
        Item display names, in report order.
    screenshot_map : mapping, optional
        Maps an item's group key to a screenshot image path.
    csv_name : str, optional
        Basename of the companion CSV, referenced in the report header.

    Returns
    -------
    (bool, str)
        ``(True, path)`` on success, otherwise ``(False, reason)``.
    """
    try:
        from docx import Document
        from docx.shared import Inches
    except Exception as exc:  # pragma: no cover - optional dependency
        return False, f"python-docx not available: {exc}"

    screenshot_map = screenshot_map or {}
    grouped: dict[str, list] = {}
    for row in rows:
        key = row.get("GroupKey", norm_key(row.get("Filename", "")))
        grouped.setdefault(key, []).append(row)

    doc = Document()
    doc.add_heading("Batch Fit Results", level=0)
    if csv_name:
        doc.add_paragraph(f"CSV: {csv_name}")

    for idx, name in enumerate(file_order, start=1):
        key = norm_key(name)
        doc.add_heading(f"{idx}. {os.path.basename(name)}", level=1)
        img = screenshot_map.get(key, "")
        if img and os.path.exists(img):
            try:
                doc.add_picture(img, width=Inches(6))
            except Exception as exc:
                doc.add_paragraph(f"[Could not add image: {exc}]")

    consolidated = [r for name in file_order for r in grouped.get(norm_key(name), [])]
    if consolidated:
        table = doc.add_table(rows=1, cols=6)
        for cell, text in zip(
            table.rows[0].cells, ("Filename", "Parameter", "Fixed", "Value", "Chi2r", "Run")
        ):
            cell.text = text
        for r in consolidated:
            cells = table.add_row().cells
            cells[0].text = str(r.get("Filename", ""))
            cells[1].text = str(r.get("Parameter", ""))
            cells[2].text = str(r.get("Fixed", ""))
            cells[3].text = str(r.get("Value", ""))
            cells[4].text = str(r.get("Chi2r", ""))
            cells[5].text = str(r.get("Run", ""))
    else:
        doc.add_paragraph("No parameters found.")

    try:
        doc.save(path)
        return True, path
    except Exception as exc:
        return False, f"Could not save DOCX: {exc}"


def zip_directory(source_dir: str, zip_base: str) -> str | None:
    """Zip *source_dir* into ``<zip_base>.zip`` and return the archive path (or None)."""
    try:
        return shutil.make_archive(zip_base, "zip", root_dir=source_dir)
    except Exception:
        return None


def file_reader(path: str, fit: typing.Any) -> typing.Any:
    """The reader for the file *path*: the one the template's data was read with, or the file's own.

    The template's reader (with its settings) reads files of the type the template came from. Any
    other file gets the reader its contents name, set up as the file shows it; ``None`` when they
    name none.
    """
    data = getattr(fit, "data", None)
    reader = getattr(data, "data_reader", None)
    source = pathlib.Path(str(getattr(data, "filename", "") or ""))
    suffix = pathlib.Path(path).suffix.lower()
    if reader is not None and source.suffix.lower() == suffix and source.is_file():
        return reader

    import copy

    from chisurf.core.api import experiment_readers
    from chisurf.plugins.core.formats.classify import curve_reader

    found = curve_reader(path)
    if found is None:
        return None
    experiment, name, settings = found
    for candidate in experiment_readers(experiment):
        if candidate.name == name:
            reader = copy.copy(candidate)  # the settings are the file's, not the panel's
            for key, value in settings.items():
                if hasattr(reader, key):
                    setattr(reader, key, value)
            return reader
    return None


def _index_of(dataset: typing.Any, datasets: typing.Sequence[typing.Any]) -> int:
    """The place of *dataset* in the session's list, by identity (curves compare by value)."""
    for index, candidate in enumerate(datasets):
        if candidate is dataset:
            return index
    raise ValueError("the dataset is no longer loaded")


def _one_curve(dataset: typing.Any) -> None:
    """Refuse a group of several curves: the template fits one."""
    from chisurf.core.data import DataGroup

    if isinstance(dataset, DataGroup) and len(dataset) != 1:
        raise ValueError(f"it holds {len(dataset)} curves, the template fits one")


def _of_the_templates_kind(dataset: typing.Any, template: typing.Any) -> None:
    """Refuse data of another experiment than the template's: its model describes something else."""
    kinds = [
        getattr(getattr(data, "experiment", None), "name", None) for data in (dataset, template)
    ]
    if all(kinds) and kinds[0] != kinds[1]:
        raise ValueError(f"it is {kinds[0]} data, the template fits {kinds[1]} data")


# ── orchestration ───────────────────────────────────────────────────────────
def run_batch(
    fit_index: int,
    items: typing.Sequence[BatchItem],
    *,
    fit_client: typing.Any = None,
    dispatch: typing.Callable[..., typing.Any] | None = None,
    imported_datasets: typing.Sequence[typing.Any]
    | typing.Callable[[], typing.Sequence[typing.Any]]
    | None = None,
    on_progress: typing.Callable[[int, int, str], None] | None = None,
    on_run_complete: typing.Callable[[BatchItem, int, str], str | None] | None = None,
    fit_export_dir: str | None = None,
) -> BatchResults:
    """Run the template fit (``fit_index``) over every item and collect results.

    Before each run the template parameters are restored, so every item starts
    from the same initial guess. After each run the parameters and reduced χ²
    are read back into :class:`BatchResults`. An item that cannot be read or
    fitted is named in ``results.failed`` and the others go on. At the end the
    template has its own data, fit range and parameters again.

    Parameters
    ----------
    fit_index : int
        Index of the template fit in *fit_client*.
    items : sequence of BatchItem
        The processing queue (see :func:`build_queue`).
    fit_client : object, optional
        Fitting client; defaults to
        :func:`chisurf.core.api.fitting_client.get_fitting_client`.
    dispatch : callable, optional
        Action dispatcher; defaults to ``chisurf.core.actions.dispatch``.
    imported_datasets : sequence or callable, optional
        The session's datasets (or a function that returns them), to find the
        index for ``fit.set_dataset`` and a file that was just loaded; defaults
        to ``chisurf.imported_datasets``.
    on_progress : callable, optional
        Called ``(index, total, name)`` (1-based) after each item finishes.
    on_run_complete : callable, optional
        Called ``(item, run_index, group_key)`` after each fit; may return a
        screenshot path, which is stored in ``results.screenshot_map``.
    fit_export_dir : str, optional
        Directory to write per-run numeric fit exports (``fit.save``). When
        ``None`` no per-run export is written.

    Returns
    -------
    BatchResults
        The collected rows, processing order and screenshot map.
    """
    from chisurf.core.api import set_fit_range

    if fit_client is None:
        from chisurf.core.api.fitting_client import get_fitting_client

        fit_client = get_fitting_client()
    if dispatch is None:
        # ``chisurf.core`` does not import its ``actions`` submodule, so the
        # attribute path only worked when a GUI had imported it first.
        import chisurf.core.actions

        dispatch = chisurf.core.actions.dispatch

    def loaded() -> typing.Sequence[typing.Any]:
        """The session's datasets now."""
        if imported_datasets is None:
            from chisurf.core.api import dataset_objects

            return dataset_objects()
        return imported_datasets() if callable(imported_datasets) else imported_datasets

    fit_objects = fit_client.get_fit_objects()
    fit = fit_objects[fit_index] if 0 <= fit_index < len(fit_objects) else None
    if fit is None:
        raise IndexError(f"fit_index {fit_index} out of range ({len(fit_objects)} fits)")

    snapshot = snapshot_parameters(fit)
    template_data = getattr(fit, "data", None)
    template_range = getattr(fit, "fit_range", None)
    results = BatchResults()
    total = len(items)

    def dataset_of(item: BatchItem) -> tuple[int, typing.Any]:
        """The index and the dataset of *item*; a file is loaded for it."""
        if item.kind == "dataset":
            return _index_of(item.value, loaded()), item.value
        before = len(loaded())
        path = pathlib.Path(item.value).as_posix()
        dispatch(
            name="dataset.add",
            payload={"filename": path, "experiment_reader": file_reader(path, fit)},
        )
        now = loaded()
        # A reader that fails logs why and adds nothing; the last dataset is then another one.
        if len(now) <= before:
            raise ValueError("the file could not be read (the log says why)")
        return len(now) - 1, now[-1]

    try:
        for i, item in enumerate(items, start=1):
            key = norm_key(item.name)
            try:
                # before the next file is read: its reader is the one of the template's data
                _give_back(fit, template_data, template_range)
                restore_parameters(fit_client, fit_index, fit, snapshot)
                index, dataset = dataset_of(item)
                _one_curve(dataset)
                _of_the_templates_kind(dataset, template_data)
                dispatch(
                    name="fit.set_dataset",
                    payload={"fit_index": int(fit_index), "dataset_index": int(index)},
                )
                if template_range is not None:
                    set_fit_range(fit, *template_range)  # clipped to the points of this curve
                dispatch(name="fit.run", payload={"fit_index": int(fit_index)})
                rows = collect_rows(fit, i, item.name, key)
            except Exception as exc:
                logger.warning("batch: %s was not fitted: %s", item.name, exc)
                results.failed[item.name] = str(exc)
                if on_progress is not None:
                    on_progress(i, total, item.name)
                continue

            if fit_export_dir:
                try:
                    base = os.path.join(fit_export_dir, f"{i:03d}_{sanitize_filename(item.name)}")
                    fit.save(base, "csv", save_curves=True)
                except Exception:
                    logger.warning("batch: no curve export of %s", item.name, exc_info=True)

            if on_run_complete is not None:
                try:
                    img = on_run_complete(item, i, key)
                    if img:
                        results.screenshot_map[key] = img
                except Exception:
                    logger.warning("batch: no picture of %s", item.name, exc_info=True)

            results.rows.extend(rows)
            results.file_order.append(item.name)
            if on_progress is not None:
                on_progress(i, total, item.name)
    finally:
        _give_back(fit, template_data, template_range)
        restore_parameters(fit_client, fit_index, fit, snapshot)
        update = getattr(fit, "update", None)
        if callable(update):
            update()

    if results.failed and not results.rows:
        name, reason = next(iter(results.failed.items()))
        raise RuntimeError(f"no item was fitted. {os.path.basename(name)}: {reason}")
    return results


def _give_back(fit: typing.Any, data: typing.Any, fit_range: typing.Any) -> None:
    """Put the template's own *data* and *fit_range* back on *fit*."""
    from chisurf.core.api import set_fit_data, set_fit_range

    if data is not None:
        set_fit_data(fit, data)
    if fit_range is not None:
        set_fit_range(fit, *fit_range)
