from __future__ import annotations

import json
import os
import pathlib

import chisurf as cs
import chisurf.core.base
import chisurf.core.data
import chisurf.core.fitting
from chisurf import typing
from chisurf.core.actions import get_action_catalog, record_action
from chisurf.core.project import Project as CSProject
from chisurf.core.project import capture_session
from chisurf.core.project.archive import PROJECT_ARCHIVE_SUFFIX
from chisurf.core.project.project import project_file_name, project_input_path
from chisurf.core.project.storage import load_file, save_file
from chisurf.emtk.datasets import (
    _apply_anisotropy_calibration_to_fit,
    _attach_tttr_header,
    _auto_link_non_nuisance_group_parameters,
    _coerce_finite_float,
    _resolve_dataset_anisotropy_calibration,
)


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


def add_fit(
    dataset_indices: typing.List[int] | None = None,
    model_name: str | None = None,
    model_kw: typing.Dict | None = None,
    model_module: str | None = None,
    model_class_name: str | None = None,
    group_datasets: bool = False,
    data_group_name: str | None = None,
    _force_local: bool = False,
):
    """Add a fit of *model_name* for each dataset of *dataset_indices* to the session.

    Parameters
    ----------
    dataset_indices : list of int, optional
        Positions in ``chisurf.imported_datasets``; the first dataset when left out.
    model_name : str, optional
        The model's name; the first model that fits the data when left out.
    model_kw : dict, optional
        Arguments for the model.
    model_module, model_class_name : str, optional
        The exact Python type of the model (a project names it).
    group_datasets : bool, optional
        One fit group of all datasets instead of one fit for each.
    data_group_name : str, optional
        The name of that group.
    """
    # In server mode the server makes the fit; the proxy list shows it at its next refresh.
    _api_guard = getattr(cs, "api", None)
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

    if dataset_indices is None:
        dataset_indices = [0] if cs.imported_datasets else []
    if model_name is None:
        model_name = ""

    # Do nothing of no dataset is selected
    if len(dataset_indices) == 0:
        cs.logging.warning("add_fit: no dataset index selected; aborting")
        return {"ok": False, "error": "no dataset index selected"}

    # If multiple datasets were requested, build each fit independently
    # using the already-stable single-dataset code path.
    if len(dataset_indices) > 1 and not group_datasets:
        for idx in dataset_indices:
            try:
                add_fit(dataset_indices=[idx], model_name=model_name, model_kw=model_kw)
            except Exception as e:
                cs.logging.warning(f"add_fit: failed for dataset index {idx}: {e}")
        return

    # create a list of data sets to which a fit with
    # a particular model is added.
    try:
        data_sets = [cs.imported_datasets[i] for i in dataset_indices]
    except IndexError:
        cs.logging.error("add_fit: dataset indices out of bounds of cs.imported_datasets")
        return {"ok": False, "error": "dataset indices out of bounds"}

    # Dataset selection and fit grouping are different operations. Several
    # selected datasets mean one fit group per dataset;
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

    # The experiment of the dataset, else the first registered one.
    exp = getattr(data_sets[0], "experiment", None)
    if exp is None:
        try:
            exp = list(cs.core.experiments.types.values())[0] if cs.core.experiments.types else None
        except Exception:
            exp = None
    if exp is None:
        cs.logging.warning("add_fit: no experiment available on the dataset; aborting")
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
                from chisurf.core.models.structure import proteinmc_model  # noqa: F401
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
                # Ensure contained curves have the reader attached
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

            # Front ends open the fit's window on this event.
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


def _current_fit_group():
    """The session's current fit, else the last one; ``None`` without fits."""
    current = getattr(cs, "current_fit", None)
    if current is not None and any(fit is current for fit in cs.fits):
        return current
    return cs.fits[-1] if cs.fits else None


def save_fit(target_path: str | None = None, use_complex_name: bool = False):
    """*File ▸ Fits ▸ Current Fit*: the fit's curves, fit document and report in *target_path*.

    The report's pictures are drawn by emtk (:func:`chisurf.emtk.fit_report.render_fit_images`)
    and the files written by :func:`chisurf.core.fitting.fit_export.export_fit`.
    """
    from chisurf.core.fitting.fit_export import export_fit
    from chisurf.emtk.fit_report import render_fit_images

    fit = _current_fit_group()
    if fit is None:
        cs.logging.error("save_fit: there is no fit to save")
        return None
    target = target_path or cs.working_path
    return export_fit(fit, target, render_fit_images(fit), use_complex_name=use_complex_name)


def save_fits(target_path: str, existing: str = "skip"):
    """*File ▸ Fits ▸ All Fits*: a folder per fit under *target_path* and ``all_fits.docx``.

    *existing* (``"skip"`` or ``"overwrite"``) decides about a fit whose folder is already there; the
    window asks before it calls (:func:`chisurf.core.fitting.fit_export.existing_folders`).
    """
    from chisurf.core.fitting.fit_export import export_fits
    from chisurf.emtk.fit_report import render_fit_images

    if not os.path.isdir(target_path):
        cs.logging.error(f"save_fits: {target_path} is not a folder")
        return None
    result = export_fits(list(cs.fits), target_path, render_fit_images, existing=existing)
    if result.get("report"):
        cs.logging.info(f"Combined DOCX created: {result['report']}")
    return result


def _remove_fits(uids: list[str]) -> dict:
    """Take the fits *uids* out of the session, through its server when one runs."""
    api = getattr(cs, "api", None)
    if api is not None:
        return api.remove_fits(fit_uids=uids)
    from chisurf.server.services.fits import remove_fits
    from chisurf.server.startup import session_state_from_live_chisurf

    return remove_fits(session_state_from_live_chisurf(), fit_uids=uids)


def close_fit(idx: int | None = None):
    """Take a fit out of the session: the one at position *idx*, else the current one."""
    if idx is None:
        fit = _current_fit_group()
    else:
        fit = cs.fits[int(idx)] if 0 <= int(idx) < len(cs.fits) else None
    if fit is None:
        cs.logging.warning(f"close_fit: there is no fit to close (idx {idx})")
        return
    index = next(i for i, other in enumerate(cs.fits) if other is fit)
    name = str(getattr(fit, "name", ""))
    uid = str(getattr(fit, "unique_identifier", ""))
    result = _remove_fits([uid])
    if result.get("ok") is not True:
        cs.logging.warning(f"close_fit: {result.get('error')}")
        return
    _record_history(
        action_type="fit.close",
        summary=f"close fit '{name}'",
        payload={"fit_index": index, "fit_name": name},
        source_uid=uid,
    )


def close_all_fits():
    """Take every fit out of the session."""
    uids = [str(getattr(fit, "unique_identifier", "")) for fit in cs.fits]
    if uids:
        _remove_fits(uids)


def get_project_payload(
    project_name: str = "chisurf_project", *, skip_if_busy: bool = False
) -> CSProject:
    """The session as a detached project.

    ``skip_if_busy`` (autosave) raises ``ProjectCaptureBusy`` instead of capturing
    while a sampling job moves the owner's parameters.
    """
    ui_state = {"current_fit_index": getattr(cs, "current_fit_idx", -1) if cs.fits else None}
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

    Returns the path of the file.
    """
    log = cs.logging
    project_path, project_name = _project_archive_path(target_path, project_name)
    project = get_project_payload(project_name)
    project_path = save_file(project, project_path)

    log.info(f"Project saved to {project_path}")
    from chisurf.core.project import recent

    try:
        recent.store(recent.added(recent.load(), project_path))
    except OSError:
        log.debug("could not record %s in the recent projects", project_path, exc_info=True)

    return project_path


def load_project_payload(proj: CSProject, project_path: str | None = None):
    """Replace the session by *proj* through its owner; returns the restored fits' UIDs."""
    from chisurf.core.project.transition import replace_project

    return replace_project(proj, project_path=project_path)


def load_fit_project(project_path: str):
    """*Load Fit*: add a fit document's (or a project's) fits and data without replacing any live fit."""
    from chisurf.core.fitting.fit_export import import_fit

    datasets, fits = cs.local_session_lists()
    return import_fit(project_input_path(project_path), datasets, fits)


def load_project(project_path: str):
    """Replace the session by the ``.cs.pto`` project at *project_path*."""
    archive_path = project_input_path(project_path)
    return load_project_payload(load_file(archive_path), str(archive_path))
