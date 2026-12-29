from __future__ import annotations

import json
import os
import pathlib

import numpy as np

import chisurf as cs
import chisurf.core.base
import chisurf.core.data
import chisurf.core.fitting
from chisurf import typing
from chisurf.core.actions import get_action_catalog, record_action
from chisurf.core.experiments.core.serialize import decode_array, encode_array
from chisurf.core.project import Project as CSProject
from chisurf.core.project import capture_session
from chisurf.core.project.archive import PROJECT_ARCHIVE_SUFFIX
from chisurf.core.project.project import project_file_name, project_input_path
from chisurf.core.project.storage import load_file, save_file
from chisurf.emtk.datasets import (
    _BULK_PDA_KEYS as _BULK_PDA_KEYS,
)
from chisurf.emtk.datasets import (
    _apply_anisotropy_calibration_to_fit as _apply_anisotropy_calibration_to_fit,
)
from chisurf.emtk.datasets import (
    _apply_g_factor_to_fit as _apply_g_factor_to_fit,
)
from chisurf.emtk.datasets import (
    _attach_tttr_header as _attach_tttr_header,
)
from chisurf.emtk.datasets import (
    _auto_link_non_nuisance_group_parameters as _auto_link_non_nuisance_group_parameters,
)
from chisurf.emtk.datasets import (
    _coerce_finite_float as _coerce_finite_float,
)
from chisurf.emtk.datasets import (
    _collect_group_nuisance_parameter_names as _collect_group_nuisance_parameter_names,
)
from chisurf.emtk.datasets import (
    _flatten_metadata as _flatten_metadata,
)
from chisurf.emtk.datasets import (
    _iter_group_members as _iter_group_members,
)
from chisurf.emtk.datasets import (
    _resolve_dataset_anisotropy_calibration as _resolve_dataset_anisotropy_calibration,
)
from chisurf.emtk.datasets import (
    _resolve_dataset_g_factor as _resolve_dataset_g_factor,
)

HISTORY_FILENAME = "history.jsonl"


def _record_history(
    action_type: str,
    summary: str,
    payload: typing.Optional[typing.Dict[str, typing.Any]] = None,
    source_uid: str | None = "",
    target_uid: str = "",
) -> None:
    try:
        record_action(
            action_type=action_type,
            summary=summary,
            payload=payload,
            source_uid=source_uid or "",
            target_uid=target_uid or "",
        )
        return
    except Exception:
        pass


def _project_archive_path(target_path: str, project_name: str) -> tuple[pathlib.Path, str]:
    """Return the ``.cs.pto`` save path and canonical project name."""
    path = pathlib.Path(target_path)
    if str(path).lower().endswith(PROJECT_ARCHIVE_SUFFIX):
        return path, project_file_name(path) or project_name
    return path / f"{project_name}{PROJECT_ARCHIVE_SUFFIX}", project_name


def export_action_catalog(
    target_path: str = "",
    file_type: str = "yaml",
) -> pathlib.Path:
    catalog = get_action_catalog()

    def _normalize_format(path_obj: pathlib.Path, raw: str) -> str:
        value = str(raw or "").strip().lower()
        if value in {"yml", "yaml"}:
            return "yaml"
        if value == "json":
            return "json"
        suffix = path_obj.suffix.lower().lstrip(".")
        if suffix in {"yml", "yaml"}:
            return "yaml"
        if suffix == "json":
            return "json"
        return "yaml"

    out_path: pathlib.Path
    if target_path:
        out_path = pathlib.Path(str(target_path))
    else:
        working = getattr(cs, "working_path", None)
        base_dir = pathlib.Path(working) if working else pathlib.Path.cwd()
        out_path = base_dir / "action_catalog"

    fmt = _normalize_format(out_path, file_type)
    if out_path.suffix == "":
        out_path = out_path.with_suffix(".yaml" if fmt == "yaml" else ".json")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "json":
        out_path.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
    else:
        import yaml

        out_path.write_text(
            yaml.safe_dump(catalog, sort_keys=False, allow_unicode=False),
            encoding="utf-8",
        )

    _record_history(
        action_type="action.catalog.export",
        summary=f"export action catalog to '{out_path.as_posix()}'",
        payload={
            "target_path": out_path.as_posix(),
            "format": fmt,
            "action_count": int(len(catalog)),
        },
    )

    return out_path


def _encode_curve_array(arr: np.ndarray) -> dict[str, typing.Any]:
    """Encode a numeric project curve array as base64 JSON."""
    encoded = encode_array(np.asarray(arr, dtype=float))
    encoded["encoding"] = "base64"
    return encoded


def _decode_project_array(value: typing.Any) -> np.ndarray:
    """Decode a project curve array from base64 or legacy list form."""
    if isinstance(value, dict) and value.get("encoding") == "base64":
        return decode_array(value)
    if value is None:
        return np.asarray([], dtype=float)
    return np.asarray(value, dtype=float)


def _decode_curve_payload(
    payload: typing.Dict[str, typing.Any],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Decode x/y/ex/ey arrays from a project dataset payload."""
    x = _decode_project_array(payload.get("x", []))
    y = _decode_project_array(payload.get("y", []))
    if "ex" in payload:
        ex = _decode_project_array(payload.get("ex"))
    else:
        ex = np.zeros_like(x)
    if "ey" in payload:
        ey = _decode_project_array(payload.get("ey"))
    else:
        ey = np.ones_like(y)
    return x, y, ex, ey


def add_fit(
    dataset_indices: typing.List[int] | None = None,
    model_name: str | None = None,
    model_kw: typing.Dict | None = None,
    model_module: str | None = None,
    model_class_name: str | None = None,
    group_datasets: bool = False,
    data_group_name: str | None = None,
    _defer_cs_update: bool = False,
    _ui_updates_frozen: bool = False,
    _force_local: bool = False,
    _skip_gui_creation: bool = False,
):
    # Phase 8: in server mode, route through the API so the server
    # creates the fit object.  The proxy list will pick it up on the
    # next refresh.
    import chisurf as _cs_guard

    _api_guard = getattr(_cs_guard, "api", None)
    if (
        not _force_local
        and _api_guard is not None
        and getattr(_api_guard, "mode", None) == "server"
    ):
        return _api_guard.add_fit(
            dataset_indices=list(dataset_indices or [0]),
            model_name=model_name,
            model_kw=model_kw,
        )

    def _resolve_model_name_from_cs(main_window) -> str:
        try:
            v = str(getattr(main_window, "current_model_name", "") or "").strip()
            if v:
                return v
        except Exception:
            pass

        try:
            mc = getattr(main_window, "current_model_class", None)
            if mc is not None:
                v = str(getattr(mc, "name", "") or "").strip()
                if v:
                    return v
        except Exception:
            pass

        try:
            exp = getattr(main_window, "current_experiment", None)
            models = list(getattr(exp, "models", []) or [])
            if models:
                v = str(getattr(models[0], "name", "") or "").strip()
                if v:
                    return v
        except Exception:
            pass

        return ""

    gui = getattr(cs, "cs", None)  # noqa: F823 -- ruff false-positive: a sibling function's local `import chisurf.x` submodule import confuses its cross-scope binding tracking for the module-level `cs` alias
    # Process inputs of macro and replace None
    # with more sensible values that are read
    # from the GUI or fallback defaults
    if dataset_indices is None:
        if gui is not None:
            dataset_indices = [gui.dataset_selector.selected_curve_index]
        else:
            dataset_indices = [0] if cs.imported_datasets else []
    if model_name is None:
        if gui is not None:
            model_name = _resolve_model_name_from_cs(gui)
        else:
            model_name = ""

    # Do nothing of no dataset is selected
    if len(dataset_indices) == 0:
        cs.logging.warning("add_fit: no dataset index selected; aborting")
        return {"ok": False, "error": "no dataset index selected"}

    # If multiple datasets were requested, build each fit independently
    # using the already-stable single-dataset code path.
    if len(dataset_indices) > 1 and not group_datasets:
        batched_frozen = bool(_ui_updates_frozen)
        mdl_parent = None
        plo_parent = None

        if gui is not None:
            mdl_parent = getattr(gui.modelLayout, "parentWidget", lambda: None)()
            plo_parent = getattr(gui.plotOptionsLayout, "parentWidget", lambda: None)()
            try:
                if not batched_frozen:
                    if mdl_parent:
                        mdl_parent.setUpdatesEnabled(False)
                    if plo_parent:
                        plo_parent.setUpdatesEnabled(False)
                    gui.mdiarea.setUpdatesEnabled(False)
            except Exception:
                pass

        try:
            for idx in dataset_indices:
                try:
                    add_fit(
                        dataset_indices=[idx],
                        model_name=model_name,
                        model_kw=model_kw,
                        _defer_cs_update=True,
                        _ui_updates_frozen=True,
                    )
                except Exception as e:
                    cs.logging.warning(f"add_fit: failed for dataset index {idx}: {e}")
        finally:
            if gui is not None and not batched_frozen:
                try:
                    gui.mdiarea.setUpdatesEnabled(True)
                    if mdl_parent:
                        mdl_parent.setUpdatesEnabled(True)
                    if plo_parent:
                        plo_parent.setUpdatesEnabled(True)
                except Exception:
                    pass
        if gui is not None and not _defer_cs_update:
            try:
                gui.update()
            except Exception:
                pass
        return

    # create a list of data sets to which a fit with
    # a particular model is added. Avoid GUI access if missing.
    try:
        data_sets = [cs.imported_datasets[i] for i in dataset_indices]
    except IndexError:
        cs.logging.error("add_fit: dataset indices out of bounds of cs.imported_datasets")
        return {"ok": False, "error": "dataset indices out of bounds"}

    # Dataset selection and fit grouping are different operations. Interactive
    # multi-selection historically means one fit group per selected dataset;
    # project restoration explicitly asks for the saved group to be rebuilt as
    # one heterogeneous collection of member curves.
    if group_datasets and len(data_sets) > 1:
        members = []
        for selected in data_sets:
            if isinstance(selected, cs.core.data.DataGroup):
                members.extend(list(selected))
            else:
                members.append(selected)
        combined = cs.core.data.ExperimentDataCurveGroup(
            members,
            name=str(data_group_name or getattr(data_sets[0], "name", "")),
        )
        try:
            combined.experiment = getattr(data_sets[0], "experiment", None)
        except Exception:
            pass
        try:
            combined.data_reader = getattr(data_sets[0], "data_reader", None)
        except Exception:
            pass
        data_sets = [combined]

    # Prefer the experiment attached to the dataset; fall back to the
    # globally selected experiment if necessary (e.g. after project load).
    exp = getattr(data_sets[0], "experiment", None)
    if exp is None and gui is not None:
        exp = getattr(gui, "current_experiment", None)
    if exp is None:
        # Headless fallback: trying to use first registered experiment
        try:
            exp = list(cs.core.experiments.types.values())[0] if cs.core.experiments.types else None
        except Exception:
            exp = None
    if exp is None:
        cs.logging.warning(
            "add_fit: no experiment available on dataset or gui.current_experiment; aborting"
        )
        return {"ok": False, "error": "no experiment available"}

    model_names = exp.model_names
    model_class = None

    # A project records the exact Python type that produced the fit.  Resolve
    # it before consulting experiment display names: registration is optional
    # in headless sessions and user-facing labels are not stable identity.
    if model_module and model_class_name:
        try:
            import importlib

            from chisurf.core.models.model import Model

            candidate = getattr(importlib.import_module(str(model_module)), str(model_class_name))
            if isinstance(candidate, type) and issubclass(candidate, Model):
                model_class = candidate
        except Exception as exc:
            cs.logging.warning(
                "add_fit: could not import saved model %s.%s: %s",
                model_module,
                model_class_name,
                exc,
            )

    # Try to find the model by name in the experiment type. Compared stripped:
    # a model whose ``name`` carries stray whitespace ("Lifetime ") would
    # otherwise never match the string a caller reasonably passes, fall through
    # to the global subclass scan below, and resolve by luck rather than by
    # registration.
    wanted = str(model_name or "").strip()
    for model_idx, mn in enumerate(model_names):
        if str(mn or "").strip() == wanted:
            model_class = exp.model_classes[model_idx]
            break

    # If not found and we have a specific name, search globally in all Model subclasses.
    # This ensures headless project loading works for any registered model class in the environment.
    if model_class is None and model_name != "None":
        if model_name == "ProteinMC":
            try:
                import chisurf.core.models.structure.proteinmc_model  # noqa: F401
            except Exception:
                pass
        from chisurf.core.models.model import Model

        def get_all_subclasses(cls):
            all_subclasses = []
            for subclass in cls.__subclasses__():
                all_subclasses.append(subclass)
                all_subclasses.extend(get_all_subclasses(subclass))
            return all_subclasses

        for cls in get_all_subclasses(Model):
            if getattr(cls, "name", None) == model_name:
                model_class = cls
                break

    # Fallback to the experiment's default model if still not found and no
    # specific name requested. Filtered by the dataset: one experiment can hold
    # data of more than one shape (PDA reads two-colour histograms and
    # three-colour burst tables), and the first model overall may be one that
    # cannot fit this dataset at all. A name that was asked for and matched
    # nothing is an error, not a request for the default: a renamed model
    # used to come back as whatever model happened to be first.
    if model_class is None and wanted and wanted != "None":
        cs.logging.warning(f"add_fit: no model named '{model_name}'; aborting")
        return {"ok": False, "error": f"no model named '{model_name}'"}
    if model_class is None:
        applicable = exp.get_model_classes(data_sets[0]) or exp.model_classes
        if applicable:
            model_class = applicable[0]

    if model_class is None:
        cs.logging.warning(f"add_fit: could not resolve model '{model_name}'; aborting")
        return {"ok": False, "error": f"could not resolve model '{model_name}'"}

    base_model_kw = dict(model_kw or {})

    for data_set in data_sets:
        if data_set.experiment is data_sets[0].experiment:
            # Make sure the data set is a DataGroup
            data_group: cs.core.data.DataGroup
            if not isinstance(data_set, cs.core.data.DataGroup):
                data_group = cs.core.data.ExperimentDataCurveGroup([data_set])
            else:
                data_group = data_set

            # Propagate data_reader/experiment to the group for restored projects
            try:
                if getattr(data_group, "data_reader", None) is None:
                    data_group.data_reader = getattr(data_set, "data_reader", None)
            except Exception:
                pass
            try:
                if getattr(data_group, "experiment", None) is None:
                    data_group.experiment = getattr(data_set, "experiment", None)
            except Exception:
                pass
            try:
                # Ensure contained curves have the reader attached (legacy projects)
                reader_obj = getattr(data_set, "data_reader", None)
                if reader_obj is not None:
                    for dc in data_group:
                        if getattr(dc, "data_reader", None) is None:
                            dc.data_reader = reader_obj
            except Exception:
                pass

            _record_history(
                action_type="fit.add.start",
                summary=(
                    f"start add fit for dataset '{getattr(data_set, 'name', '')}' "
                    f"with model '{model_name}'"
                ),
                payload={
                    "dataset_name": str(getattr(data_set, "name", "")),
                    "model_name": str(model_name),
                    "dataset_indices": [int(i) for i in dataset_indices],
                },
            )

            dataset_model_kw = dict(base_model_kw)
            dataset_calibration = _resolve_dataset_anisotropy_calibration(data_group)
            for key in ("g_factor", "l1", "l2"):
                value = _coerce_finite_float(dataset_calibration.get(key))
                if value is not None and key not in dataset_model_kw:
                    dataset_model_kw[key] = value

            # Create the fit
            fit_group = cs.core.fitting.fit.FitGroup(
                data=data_group, model_class=model_class, model_kw=dataset_model_kw
            )
            _apply_anisotropy_calibration_to_fit(fit_group, dataset_calibration)
            # Extract TTTR header metadata from the data's meta_data (populated
            # during the initial file read — no second file access).
            try:
                _attach_tttr_header(fit_group, data_group)
            except Exception:
                pass
            linked_masters, linked_followers = _auto_link_non_nuisance_group_parameters(fit_group)
            cs.fits.append(fit_group)
            _record_history(
                action_type="fit.add",
                summary=(
                    f"add fit group '{getattr(fit_group, 'name', '')}' for dataset "
                    f"'{getattr(data_set, 'name', '')}' with model '{model_name}'"
                ),
                payload={
                    "fit_group_name": str(getattr(fit_group, "name", "")),
                    "dataset_name": str(getattr(data_set, "name", "")),
                    "model_name": str(model_name),
                    "dataset_indices": [int(i) for i in dataset_indices],
                },
                source_uid=str(getattr(fit_group, "unique_identifier", "")) or None,
            )
            if linked_followers > 0:
                _record_history(
                    action_type="fit.group_auto_link",
                    summary=(
                        f"auto-link non-nuisance parameters for fit group '{getattr(fit_group, 'name', '')}' "
                        f"({linked_masters} master parameter(s), {linked_followers} follower link(s))"
                    ),
                    payload={
                        "fit_group_name": str(getattr(fit_group, "name", "")),
                        "linked_master_parameters": int(linked_masters),
                        "linked_followers": int(linked_followers),
                        "policy": "non_nuisance_default_link",
                    },
                    source_uid=str(getattr(fit_group, "unique_identifier", "")) or "",
                )

            # During project load we skip GUI creation entirely —
            # restore_gui_from_fits (called via QTimer) opens the windows.
            if not _skip_gui_creation:
                # Publish event so the GUI can create the MDI subwindow reactively
                try:
                    from chisurf.server.startup import get_shared_event_bus

                    _bus = get_shared_event_bus()
                    if _bus is not None:
                        _bus.publish(
                            "fit.added",
                            {
                                "fit_uid": str(getattr(fit_group, "unique_identifier", "")),
                                "fit_index": len(cs.fits) - 1,
                                "fit_name": str(getattr(fit_group, "name", "")),
                            },
                        )
                except Exception:
                    cs.logging.exception("add_fit: failed to publish fit.added event")

            # Batch UI updates to avoid repeated repaints while constructing widgets
            if gui is not None and not _skip_gui_creation:
                mdl_parent = getattr(gui.modelLayout, "parentWidget", lambda: None)()
                plo_parent = getattr(gui.plotOptionsLayout, "parentWidget", lambda: None)()
                try:
                    if not _ui_updates_frozen:
                        if mdl_parent:
                            mdl_parent.setUpdatesEnabled(False)
                        if plo_parent:
                            plo_parent.setUpdatesEnabled(False)
                        gui.mdiarea.setUpdatesEnabled(False)

                    # The main window owns opening a fit window: the
                    # ``fit.added`` event published above goes to the same
                    # opener, which de-duplicates per fit. A second, inline
                    # copy here opened a duplicate window whenever an event
                    # loop spun mid-build and delivered that event first.
                    gui._open_fit_subwindow(fit_group)
                finally:
                    if not _ui_updates_frozen:
                        gui.mdiarea.setUpdatesEnabled(True)
                        if mdl_parent:
                            mdl_parent.setUpdatesEnabled(True)
                        if plo_parent:
                            plo_parent.setUpdatesEnabled(True)

    if gui is not None and not _defer_cs_update:
        try:
            gui.update()
        except Exception:
            pass


def _current_fit_group(fit_window=None):
    """The fit of *fit_window*, else of the main window's current fit window, else the last fit."""
    if fit_window is not None:
        return getattr(fit_window, "fit", None)
    gui = getattr(cs, "cs", None)
    current = getattr(getattr(gui, "mdiarea", None), "currentSubWindow", lambda: None)()
    if current is not None and getattr(current, "fit", None) is not None:
        return current.fit
    return cs.fits[-1] if cs.fits else None


def save_fit(target_path: str | None = None, use_complex_name: bool = False, fit_window=None):
    """*File ▸ Fits ▸ Current Fit*: the fit's curves, fit document and report in *target_path*.

    Qt-free: the report's pictures are drawn by emtk (:func:`chisurf.emtk.fit_report.render_fit_images`)
    and the files written by :func:`chisurf.core.fitting.fit_export.export_fit`.
    """
    from chisurf.core.fitting.fit_export import export_fit
    from chisurf.emtk.fit_report import render_fit_images

    fit = _current_fit_group(fit_window)
    if fit is None:
        cs.logging.error("save_fit: there is no fit to save")
        return None
    target = target_path or cs.working_path
    return export_fit(fit, target, render_fit_images(fit), use_complex_name=use_complex_name)


def save_fits(target_path: str, use_complex_name: bool = False, existing: str = "skip"):
    """*File ▸ Fits ▸ All Fits*: a folder per fit under *target_path* and ``all_fits.docx``.

    *existing* (``"skip"`` or ``"overwrite"``) decides about a fit whose folder is already there; the
    window asks before it calls (:func:`chisurf.core.fitting.fit_export.existing_folders`).
    """
    del use_complex_name  # the per-fit folders are named after the data, as before
    from chisurf.core.fitting.fit_export import export_fits
    from chisurf.emtk.fit_report import render_fit_images

    if not os.path.isdir(target_path):
        cs.logging.error(f"save_fits: {target_path} is not a folder")
        return None
    result = export_fits(list(cs.fits), target_path, render_fit_images, existing=existing)
    if result.get("report"):
        cs.logging.info(f"Combined DOCX created: {result['report']}")
    return result


def close_fit(idx: int | None = None):
    gui = getattr(cs, "cs", None)
    if gui is None:
        cs.logging.error("close_fit: no active main window (cs.cs is missing)")
        return

    # Resolve index from current subwindow if not explicitly provided.
    if idx is None:
        sub_window = None
        try:
            mdi = getattr(gui, "mdiarea", None)
            if mdi is not None:
                sub_window = mdi.currentSubWindow()
        except Exception:
            sub_window = None

        if sub_window is not None:
            for i, w in enumerate(cs.gui.fit_windows):
                if w is sub_window:
                    idx = i
                    break

        # Fallback: try to resolve via gui.current_fit if available.
        if idx is None:
            current_fit = getattr(gui, "current_fit", None)
            if current_fit is not None:
                try:
                    idx = cs.fits.index(current_fit)
                except ValueError:
                    idx = None

    # If we still do not have a valid index, log and bail out gracefully.
    try:
        idx_int = int(idx) if idx is not None else None
    except Exception:
        idx_int = None

    if idx_int is None:
        cs.logging.warning("close_fit: no active fit to close (idx is None); ignoring request")
        return

    if idx_int < 0 or idx_int >= len(cs.fits) or idx_int >= len(cs.gui.fit_windows):
        cs.logging.warning(f"close_fit: index {idx_int} out of range; ignoring request")
        return

    fit_name = ""
    fit_uid = None
    try:
        fit_obj = cs.fits[idx_int]
        fit_name = str(getattr(fit_obj, "name", ""))
        uid = str(getattr(fit_obj, "unique_identifier", ""))
        fit_uid = uid or None
    except Exception:
        pass

    _record_history(
        action_type="fit.close",
        summary=f"close fit '{fit_name}'",
        payload={
            "fit_index": int(idx_int),
            "fit_name": str(fit_name),
        },
        source_uid=fit_uid or "",
    )

    # Remove the fit object and its corresponding window.
    try:
        cs.fits.pop(idx_int)
    except Exception as e:
        cs.logging.warning(f"close_fit: failed to remove fit at index {idx_int}: {e}")

    try:
        sub_window = cs.gui.fit_windows.pop(idx_int)
    except Exception as e:
        cs.logging.warning(f"close_fit: failed to pop fit window at index {idx_int}: {e}")
        sub_window = None

    if sub_window is not None:
        try:
            sub_window.close()
        except Exception:
            pass

    try:
        gui.update()
    except Exception:
        pass


def close_all_fits():
    """Close all currently active fits."""
    gui = getattr(cs, "cs", None)
    if gui is None:
        cs.logging.error("close_all_fits: no active main window (cs.cs is missing)")
        return
    for fit_window in list(cs.gui.fit_windows):
        try:
            fit_window.close_confirm = False
            fit_window.close()
        except Exception:
            pass
    cs.fits.clear()
    cs.gui.fit_windows.clear()
    gui.update()


def link_fit_group(fitting_parameter_name: str, csi: int = 0) -> None:
    """
    This macro links the parameters with a name
    specified by fitting_parameter_name within
    a FitGroup.

    :param fitting_parameter_name:
    :param csi:
    :return:
    """
    gui = getattr(cs, "cs", None)
    if gui is None:
        cs.logging.error("add_fit: no active main window (cs.cs is missing)")
        return
    linked_count = 0
    unlinked_count = 0
    master_uid = None

    # Only the currently displayed fit in a group has its model parameters
    # discovered; the other members keep a stale (possibly empty)
    # ``parameters_all_dict`` until they are rendered. Refresh every member so
    # the master lookup and the per-fit linking below see all parameters (e.g.
    # linking lifetimes across a VV/VH group where the master VV fit was never
    # the displayed one).
    current_fit = gui.current_fit
    for f in current_fit:
        try:
            f.model.find_parameters()
        except Exception:
            continue

    if csi == 2:
        # Establish a fit-group link. Prefer the first local fit in the group
        # as the master, but tolerate a heterogeneous group (e.g. VV/VH
        # anisotropy fits where the first member may transiently lack the
        # parameter): fall back to the first member that actually exposes it.
        grouped_fits = list(getattr(current_fit, "grouped_fits", []))
        if not grouped_fits:
            grouped_fits = [current_fit]

        parameter = None
        for f in grouped_fits:
            try:
                parameter = f.model.parameters_all_dict[fitting_parameter_name]
            except Exception:
                continue
            else:
                break

        if parameter is None:
            # No member of the group carries this parameter; report which
            # parameters the members do have so the cause is visible.
            try:
                avail = {
                    getattr(f, "name", "?"): sorted(f.model.parameters_all_dict.keys())
                    for f in grouped_fits
                }
            except Exception:
                avail = {}
            cs.logging.warning(
                f"link_fit_group: no fit in the group has parameter "
                f"'{fitting_parameter_name}', cannot link group; available={avail}"
            )
            return
        try:
            uid = str(getattr(parameter, "unique_identifier", ""))
            master_uid = uid or None
        except Exception:
            master_uid = None

        # Reset all master flags first to avoid stale GUI state.
        for f in current_fit:
            try:
                p_reset = f.model.parameters_all_dict[fitting_parameter_name]
                p_reset.is_link_master = False
            except Exception:
                continue

        # Mark master for GUI purposes only; numerical behaviour is governed
        # by the underlying parameter links.
        try:
            parameter.is_link_master = True
        except Exception:
            pass

        for f in current_fit:
            try:
                p = f.model.parameters_all_dict[fitting_parameter_name]
            except KeyError:
                cs.logging.warning(f"The fit {f.name} has no parameter {fitting_parameter_name}")
                continue
            if p is parameter:
                # Master remains unlinked but flagged as such for the GUI.
                continue
            try:
                p.is_link_master = False
            except Exception:
                pass
            p.link = parameter
            linked_count += 1

    if csi == 0:
        # Unlink the entire fit group for this parameter name and clear any
        # master flags so the GUI shows the unchecked state everywhere.
        for f in gui.current_fit:
            try:
                p = f.model.parameters_all_dict[fitting_parameter_name]
            except KeyError:
                continue
            try:
                p.is_link_master = False
            except Exception:
                pass
            p.link = None
            unlinked_count += 1

    if csi == 2:
        _record_history(
            action_type="fit.group_link",
            summary=(
                f"link fit group parameter '{fitting_parameter_name}' across "
                f"{linked_count} follower(s)"
            ),
            payload={
                "parameter_name": str(fitting_parameter_name),
                "linked_followers": int(linked_count),
                "mode": int(csi),
            },
            source_uid=master_uid,
        )
    elif csi == 0:
        _record_history(
            action_type="fit.group_unlink",
            summary=(
                f"unlink fit group parameter '{fitting_parameter_name}' across "
                f"{unlinked_count} local fit(s)"
            ),
            payload={
                "parameter_name": str(fitting_parameter_name),
                "unlinked": int(unlinked_count),
                "mode": int(csi),
            },
        )


def change_selected_fit_of_group(selected_fit: int) -> None:
    """
    Changes the currently selected fit.

    :param selected_fit:
    :return:
    """
    gui = getattr(cs, "cs", None)
    if gui is None:
        cs.logging.error("change_selected_fit_of_group: no active main window (cs.cs is missing)")
        return

    # Switching local fits changes the underlying model/parameter objects;
    # recompute the derived output parameters.
    gui.current_fit.selected_fit = selected_fit
    gui.current_fit.update()
    try:
        gui.current_fit.model.finalize()
    except Exception:
        pass

    # Refresh parameter controllers for the associated (selected) fit/model only
    # (includes output/result parameters).
    try:
        model = getattr(gui.current_fit, "model", None)
        params = getattr(model, "parameters_all", None)
        if isinstance(params, (list, tuple)):
            for p in params:
                try:
                    ctrl = getattr(p, "controller", None)
                    if ctrl is not None and hasattr(ctrl, "finalize"):
                        ctrl.finalize()
                except (AttributeError, RuntimeError, TypeError):
                    continue
    except Exception:
        pass


def get_project_payload(
    project_name: str = "chisurf_project", *, skip_if_busy: bool = False
) -> CSProject:
    """Capture owned science and client presentation through the shared codec.

    ``skip_if_busy`` (autosave) raises ``ProjectCaptureBusy`` instead of capturing
    while a sampling job moves the owner's parameters.
    """
    from chisurf.core.project.ui_state import get_ui_state

    gui = getattr(cs, "cs", None)
    ui_state = get_ui_state(gui)
    selected = getattr(gui, "fit_idx", getattr(cs, "current_fit_idx", -1))
    ui_state["current_fit_index"] = selected if cs.fits else None
    client = getattr(cs, "__client__", None)
    if client is not None:
        from chisurf.core.api._proxies import ProxyDatasetList, ProxyFitList

        if isinstance(cs.imported_datasets, ProxyDatasetList) and isinstance(cs.fits, ProxyFitList):
            result = client.call(
                "project.capture", {"ui_state": ui_state, "skip_if_busy": skip_if_busy}
            )
            from chisurf.core.project.capture import project_from_capture_reply

            return project_from_capture_reply(result, name=project_name)
    project = capture_session(
        cs.imported_datasets,
        cs.fits,
        experiments={},
        ui_state=ui_state,
        name=project_name,
        resources=getattr(cs, "project_resources", None),
    )
    from chisurf.core.project.history import capture_history

    project.extra.update(capture_history(getattr(cs, "history", None)))
    return project


def save_project(target_path: str, project_name: str = "chisurf_project"):
    """Save the current state of the application as a ``.cs.pto`` project.

    Works in headless mode (without GUI).
    """
    log = cs.logging
    gui = getattr(cs, "cs", None)
    project_path, project_name = _project_archive_path(target_path, project_name)
    project = get_project_payload(project_name)
    project_path = save_file(project, project_path)

    log.info(f"Project saved to {project_path}")
    if gui is not None:
        gui._current_project_path = project_path
    from chisurf.core.project import recent

    try:
        recent.store(recent.added(recent.load(), project_path))
    except OSError:
        log.debug("could not record %s in the recent projects", project_path, exc_info=True)

    return project_path


def _project_path(project_root: pathlib.Path, value: typing.Any) -> pathlib.Path | None:
    """Return an absolute path for a project-local path value."""
    if not isinstance(value, str) or not value:
        return None
    path = pathlib.Path(value)
    if not path.is_absolute():
        path = project_root / path
    return path


def save_fit_project(target_path: str, fit_window=None, fit_name: str = "chisurf_project"):
    """Export one fit with the canonical detached codec and portable transport."""
    gui = getattr(cs, "cs", None)
    if fit_window is None and gui is not None:
        fit_window = getattr(gui.mdiarea, "currentSubWindow", lambda: None)()
    fit_group = (
        getattr(fit_window, "fit", None)
        if fit_window is not None
        else (cs.fits[-1] if cs.fits else None)
    )
    if fit_group is None:
        raise ValueError("No fit is available to save")
    members = list(getattr(fit_group, "grouped_fits", None) or [fit_group])
    data = cs.core.data.DataCurveGroup([member.data for member in members], name=fit_name)
    project = capture_session([data], [fit_group], name=fit_name)
    project.metadata["document_kind"] = "fit"
    project_path, _name = _project_archive_path(target_path, fit_name)
    return save_file(project, project_path)


def load_project_payload(
    proj: CSProject,
    project_path: typing.Optional[str] | None = None,
    _skip_gui_creation: bool = False,
    _history_transaction: bool = True,
):
    """Replace science through its authoritative owner, returning normalized UIDs."""
    del _skip_gui_creation, _history_transaction
    from chisurf.core.project.transition import replace_project

    gui = getattr(cs, "cs", None)
    document = getattr(gui, "_get_project_document", lambda: None)()
    staged = (
        document.stage_file_save(proj, project_path)
        if document is not None and project_path is not None
        else None
    )
    return replace_project(
        proj,
        gui=gui,
        document=document,
        target_identity=staged,
        project_path=project_path,
        present=restore_gui_from_fits if gui is not None else None,
    )


def load_fit_project(project_path: str):
    """*Load Fit*: add a fit document's (or a project's) fits and data without replacing any live fit."""
    from chisurf.core.fitting.fit_export import import_fit

    datasets, fits = cs.local_session_lists()
    return import_fit(project_input_path(project_path), datasets, fits)


def _load_project_archive(project_path: str) -> CSProject:
    """Load a full project from a ``.cs.pto`` container."""
    return load_file(project_input_path(project_path))


def load_project_data(project_path: str) -> list:
    """Restore datasets and fits into cs.fits/cs.imported_datasets.

    No Qt operations — safe to call from any thread or context.

    Parameters
    ----------
    project_path : str
        Path to the ``.cs.pto`` project.

    Returns
    -------
    list of str
        UIDs of the fits that were restored.
    """
    proj = _load_project_archive(project_path)
    result = load_project_payload(proj, project_path, _skip_gui_creation=True)
    return result.get("fit_uids", [])


def restore_gui_from_fits(
    fit_uids: list,
    ui_state: dict | None = None,
    *,
    main_window=None,
    fits=None,
):
    """Stage replacement MDI windows and return reversible synchronous publication.

    Parameters
    ----------
    fit_uids : list of str
        Installed authoritative fit identities, in canonical order.
    ui_state : dict, optional
        Canonical presentation and selection state.

    Returns
    -------
    PreparedPresentation or None
        Reversible window publication for the owner transaction; None headlessly.
        Original windows remain alive until the caller accepts the transaction.
    """
    import sys

    from chisurf.core.project.transition import PreparedPresentation, ProjectTransitionError

    main_window = main_window if main_window is not None else getattr(cs, "cs", None)
    if main_window is None:
        return None
    area = getattr(main_window, "mdiarea", None)
    old_windows = list(area.subWindowList()) if area is not None else []
    old_visibility = [(window, window.isVisible()) for window in old_windows]
    gui_module = sys.modules.get("chisurf.gui")
    registry = getattr(gui_module, "fit_windows", None)
    old_registry = list(registry) if registry is not None else []
    layouts = [
        getattr(main_window, name, None)
        for name in (
            "modelLayout",
            "analysisHeaderLayout",
            "plotOptionsLayout",
        )
    ]
    # A widget that says it outlives fit windows (the Plot settings surface,
    # which shows whichever window is current) belongs to the main window: the
    # transaction neither snapshots, discards nor retires it.
    old_controls = [
        (layout, index, widget, widget.isVisible())
        for layout in layouts
        if layout is not None
        for index in range(layout.count())
        if (widget := layout.itemAt(index).widget()) is not None
        and not getattr(widget, "outlives_fit_windows", False)
    ]
    old_widgets = {widget for _layout, _index, widget, _visible in old_controls}
    previous_fit = getattr(main_window, "current_fit", None)
    previous_index = getattr(main_window, "_fit_idx", -1)
    from chisurf.core.project.ui_state import get_ui_state, set_ui_state

    previous_ui = get_ui_state(main_window)
    previous_active = area.activeSubWindow() if area is not None else None
    window_geometry = [(window, window.geometry()) for window in old_windows]
    previous_title = getattr(main_window, "windowTitle", lambda: None)()
    previous_runtime = {
        name: (name in vars(main_window), getattr(main_window, name, None))
        for name in ("_current_dataset", "_current_model_class", "current_fit_widget")
    }
    model_combo = getattr(main_window, "comboBox_Model", None)
    model_items = (
        [(model_combo.itemText(i), model_combo.itemData(i)) for i in range(model_combo.count())]
        if model_combo is not None
        else []
    )
    model_index = model_combo.currentIndex() if model_combo is not None else -1
    selector_states = []
    for name in ("dataset_selector", "fit_selector"):
        selector = getattr(main_window, name, None)
        if selector is None or not callable(getattr(selector, "topLevelItemCount", None)):
            continue
        roots = [selector.topLevelItem(i) for i in range(selector.topLevelItemCount())]
        expanded = []
        pending = list(roots)
        while pending:
            item = pending.pop()
            expanded.append((item, item.isExpanded()))
            pending.extend(item.child(i) for i in range(item.childCount()))
        selector_states.append(
            (
                selector,
                roots,
                selector.currentItem(),
                selector.selectedItems(),
                expanded,
                selector.horizontalScrollBar().value(),
                selector.verticalScrollBar().value(),
            )
        )

    def rollback_windows():
        """Discard staged views and reinstate original live windows and controls."""
        main_window.current_fit = previous_fit
        main_window._fit_idx = previous_index
        if area is not None:
            blocked = area.blockSignals(True)
            try:
                for window in list(area.subWindowList()):
                    if window not in old_windows:
                        area.removeSubWindow(window)
                        window.close_confirm = False
                        window.close()
                for window, visible in old_visibility:
                    if window not in area.subWindowList():
                        area.addSubWindow(window)
                    window.setVisible(visible)
            finally:
                area.blockSignals(blocked)
        if registry is not None:
            registry[:] = old_registry
        for layout in layouts:
            if layout is None:
                continue
            for index in reversed(range(layout.count())):
                widget = layout.itemAt(index).widget()
                if (
                    widget is not None
                    and widget not in old_widgets
                    and not getattr(widget, "outlives_fit_windows", False)
                ):
                    layout.removeWidget(widget)
                    widget.hide()
                    widget.deleteLater()
        for layout, index, widget, visible in old_controls:
            if layout.indexOf(widget) < 0:
                layout.insertWidget(index, widget)
            widget.setVisible(visible)
        main_window.current_fit = previous_fit
        main_window._fit_idx = previous_index
        set_ui_state(main_window, previous_ui)
        for window, geometry in window_geometry:
            window.setGeometry(geometry)
        if area is not None and previous_active is not None:
            blocked = area.blockSignals(True)
            try:
                area.setActiveSubWindow(previous_active)
            finally:
                area.blockSignals(blocked)
        for selector, roots, current, selected, expanded, horizontal, vertical in selector_states:
            blocked = selector.blockSignals(True)
            selection = selector.selectionModel()
            selection_blocked = selection.blockSignals(True)
            try:
                # Keep the exact old items (including tooltip callbacks), even
                # when failure occurred before all old rows were detached.
                for index in reversed(range(selector.topLevelItemCount())):
                    if selector.topLevelItem(index) not in roots:
                        selector.takeTopLevelItem(index)
                for index, item in enumerate(roots):
                    position = selector.indexOfTopLevelItem(item)
                    if position != index:
                        if position >= 0:
                            selector.takeTopLevelItem(position)
                        selector.insertTopLevelItem(index, item)
                selector.setCurrentItem(current)
                selector.clearSelection()
                for item in selected:
                    item.setSelected(True)
                for item, was_expanded in expanded:
                    item.setExpanded(was_expanded)
                selector.horizontalScrollBar().setValue(horizontal)
                selector.verticalScrollBar().setValue(vertical)
            finally:
                selection.blockSignals(selection_blocked)
                selector.blockSignals(blocked)
        if model_combo is not None:
            blocked = model_combo.blockSignals(True)
            try:
                model_combo.clear()
                for text, data in model_items:
                    model_combo.addItem(text, data)
                model_combo.setCurrentIndex(model_index)
            finally:
                model_combo.blockSignals(blocked)
        for name, (existed, value) in previous_runtime.items():
            if existed:
                setattr(main_window, name, value)
            elif name in vars(main_window):
                delattr(main_window, name)
        if previous_title is not None:
            main_window.setWindowTitle(previous_title)

    try:
        # Selector.update clears and destroys its items. Detach originals before
        # any window construction or publication callback can refresh them.
        for selector, roots, *_rest in selector_states:
            blocked = selector.blockSignals(True)
            selection = selector.selectionModel()
            selection_blocked = selection.blockSignals(True)
            try:
                for _item in roots:
                    selector.takeTopLevelItem(0)
            finally:
                selection.blockSignals(selection_blocked)
                selector.blockSignals(blocked)
        if area is not None:
            for window in old_windows:
                area.removeSubWindow(window)
                window.hide()
        installed = {
            str(getattr(fit, "unique_identifier", getattr(fit, "uid", ""))): fit
            for fit in (cs.fits if fits is None else fits)
        }
        for uid in fit_uids:
            fit_obj = installed.get(str(uid))
            if fit_obj is None:
                raise ProjectTransitionError(
                    f"Restored fit {uid!r} is not available for presentation"
                )
            main_window._open_fit_subwindow(fit_obj, restored=True)
            if area is not None and not any(
                getattr(window, "fit", None) is fit_obj
                or str(
                    getattr(
                        getattr(window, "fit", None),
                        "unique_identifier",
                        getattr(getattr(window, "fit", None), "uid", ""),
                    )
                )
                == str(uid)
                for window in area.subWindowList()
            ):
                raise ProjectTransitionError(f"Window construction failed for fit {uid!r}")
    except Exception:
        rollback_windows()
        raise

    def publish_windows():
        """Apply selection and refresh views before the owner accepts science."""
        if registry is not None:
            registry[:] = [window for window in registry if window not in old_windows]
        for window in old_windows:
            window.setParent(None)
        for layout, _index, widget, _visible in old_controls:
            layout.removeWidget(widget)
            widget.hide()
            widget.setParent(None)
        state = ui_state or {}
        selected = state.get("current_fit_index")
        selected_uid = state.get("current_fit_uid")
        if selected_uid is not None:
            selected = next(
                (i for i, uid in enumerate(fit_uids) if str(uid) == str(selected_uid)), -1
            )
        selected = -1 if selected is None else selected
        main_window.current_fit = (
            installed.get(str(fit_uids[selected])) if 0 <= selected < len(fit_uids) else None
        )
        main_window._fit_idx = selected
        if state:
            set_ui_state(main_window, state)
        for selector_name in ("dataset_selector", "fit_selector"):
            selector = getattr(main_window, selector_name, None)
            if selector is not None:
                selector.update()
        changed = getattr(main_window, "onCurrentDatasetChanged", None)
        if callable(changed):
            changed()
        if not fit_uids and hasattr(main_window, "current_fit_widget"):
            main_window.current_fit_widget = None

    def finalize_windows():
        """Retire detached view resources only after the scientific owner accepts."""

        def _is_deleted(w):
            try:
                w.objectName()
                return False
            except RuntimeError:
                return True

        retired = set()
        for widget in [*old_windows, *old_widgets]:
            if id(widget) in retired or _is_deleted(widget):
                continue
            retired.add(id(widget))
            # Deferred deletion also releases externally hosted plot controls
            # through their existing destroyed callbacks. Do not call close():
            # those handlers can dispatch removal into the newly installed fit.
            widget.hide()
            widget.deleteLater()

    return PreparedPresentation(
        commit=publish_windows,
        rollback=rollback_windows,
        finalize=finalize_windows,
    )


def load_project(project_path: str):
    """Replace science and its synchronous presentation through one owner transaction."""
    from chisurf.server.services.projects import _public_transition

    archive_path = project_input_path(project_path)
    from chisurf.core.api._proxies import ProxyDatasetList, ProxyFitList
    from chisurf.core.project import storage

    client = None
    if isinstance(cs.imported_datasets, ProxyDatasetList) and isinstance(cs.fits, ProxyFitList):
        client = getattr(cs, "__client__", None)
        if client is None:
            raise RuntimeError("Installed proxies have no authoritative client")
    return _public_transition(
        cs,
        lambda: (storage.load_file(archive_path), str(archive_path)),
        client=client,
    )
