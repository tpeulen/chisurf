from __future__ import annotations

import pathlib

import chisurf as cs
import chisurf.core.base
import chisurf.core.data
import chisurf.core.experiments
import chisurf.core.experiments.modelling
import chisurf.core.fitting
from chisurf import logging, typing
from chisurf.core.actions import record_action
from chisurf.core.data import DataGroup, ExperimentDataCurveGroup, ExperimentDataGroup
from chisurf.plugins.core.formats.staging import StagingCancelled


def _is_global_fit_dataset(dataset: typing.Any) -> bool:
    try:
        if isinstance(dataset, dict):
            name = str(dataset.get("name", "") or "").strip().lower()
        else:
            name = str(getattr(dataset, "name", "") or "").strip().lower()
    except Exception:
        name = ""
    return name in {"global-fit", "global dataset", "global-fit dataset"}


def restore_global_fit_dataset(
    _from_controller: bool = False,
    update_ui: bool = True,
    experiment_reader: cs.core.experiments.core.reader.ExperimentReader | None = None,
    name: str = "Global-fit",
) -> typing.Dict[str, typing.Any]:
    if not _from_controller:
        return cs.core.actions.dispatch(name="dataset.restore_global_fit", payload={})

    import chisurf as _cs

    _api = getattr(_cs, "api", None)
    if _api is not None and getattr(_api, "mode", None) == "server":
        try:
            for i, dto in enumerate(list(_api.list_datasets() or [])):
                if isinstance(dto, dict) and _is_global_fit_dataset(dto):
                    return {"ok": True, "restored": False, "index": int(i)}
        except Exception:
            pass
        try:
            if experiment_reader is None:
                from chisurf.core.experiments.globalfit.reader import GlobalFitSetup

                experiment_reader = GlobalFitSetup(name="Global-Fit")
            result = _api.load_dataset(
                experiment_reader=experiment_reader,
                name=name,
            )
            if result.get("ok"):
                return {"ok": True, "restored": True, "name": name}
        except Exception:
            pass

    existing = list(getattr(cs, "imported_datasets", []) or [])
    seen_global = False
    normalized = []
    removed = 0
    for dataset in existing:
        if _is_global_fit_dataset(dataset):
            if seen_global:
                removed += 1
                continue
            seen_global = True
        normalized.append(dataset)
    if removed:
        cs.imported_datasets[:] = normalized

    for i, d in enumerate(list(getattr(cs, "imported_datasets", []) or [])):
        if _is_global_fit_dataset(d):
            return {
                "ok": True,
                "restored": False,
                "index": int(i),
                "removed_duplicates": int(removed),
            }

    try:
        from chisurf.core.experiments.globalfit.reader import GlobalFitSetup

        setup = (
            experiment_reader
            if experiment_reader is not None
            else GlobalFitSetup(name="Global-Fit")
        )
        dataset = setup.read(name=name)
        try:
            exp = getattr(setup, "experiment", None)
            if exp is not None:
                dataset.experiment = exp
        except Exception:
            pass
        cs.imported_datasets.append(dataset)
        _record_history(
            action_type="dataset.restore_global_fit",
            summary="restore global-fit dataset",
            payload={"dataset_name": str(getattr(dataset, "name", name))},
        )
        return {
            "ok": True,
            "restored": True,
            "index": int(len(cs.imported_datasets) - 1),
            "name": str(getattr(dataset, "name", name)),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _record_history(
    action_type: str,
    summary: str,
    payload: typing.Optional[typing.Dict[str, typing.Any]] = None,
) -> None:
    try:
        record_action(action_type=action_type, summary=summary, payload=payload)
    except Exception:
        pass


def _flatten_dataset(dataset: cs.core.base.Data) -> typing.List[cs.core.base.Data]:
    result: typing.List[cs.core.base.Data] = []
    seen: typing.Set[int] = set()
    stack = [dataset]
    while stack:
        current = stack.pop()
        if current is None:
            continue
        uid = id(current)
        if uid in seen:
            continue
        seen.add(uid)
        result.append(current)
        if isinstance(current, (DataGroup, ExperimentDataGroup, ExperimentDataCurveGroup)):
            stack.extend(current)
    return result


def _fit_uses_dataset(
    fit: cs.core.fitting.fit.Fit, datasets: typing.List[cs.core.base.Data]
) -> bool:
    dataset_ids = {id(d) for d in datasets}
    for data_obj in _iter_fit_data(fit):
        if data_obj is None:
            continue
        if id(data_obj) in dataset_ids:
            return True
    return False


def _iter_fit_data(fit: cs.core.fitting.fit.Fit) -> typing.Iterator[cs.core.base.Data | None]:
    grouped = getattr(fit, "grouped_fits", None)
    if isinstance(grouped, (list, tuple)):
        for member in grouped:
            yield getattr(member, "data", None)
    yield getattr(fit, "data", None)


def group_datasets(
    dataset_indices: typing.List[int],
    _from_controller: bool = False,
) -> None:
    import chisurf as _cs

    _api = getattr(_cs, "api", None)
    if _api is not None and getattr(_api, "mode", None) == "server":
        _api.group_datasets(dataset_indices=list(dataset_indices or []))
        return
    if not _from_controller:
        cs.core.actions.dispatch(
            name="dataset.group",
            payload={"dataset_indices": [int(i) for i in dataset_indices]},
        )
        return

    selected_data = [cs.imported_datasets[i] for i in dataset_indices]
    dg: cs.core.data.ExperimentDataGroup
    if isinstance(selected_data[0], (cs.core.data.DataCurve, cs.core.data.DataCurveGroup)):
        # TODO: check for double names!!!
        dg = cs.core.data.ExperimentDataCurveGroup(selected_data, name="Data-Group")
    else:
        dg = cs.core.data.ExperimentDataGroup(selected_data, name="Data-Group")
    dn = list()
    for d in cs.imported_datasets:
        if d not in dg:
            dn.append(d)
    dn.append(dg)
    cs.imported_datasets[:] = dn  # in place: the session holds this list
    _record_history(
        action_type="dataset.group",
        summary=f"group datasets into '{getattr(dg, 'name', 'Data-Group')}'",
        payload={
            "dataset_indices": [int(i) for i in dataset_indices],
            "group_size": int(len(dg)),
            "group_name": str(getattr(dg, "name", "Data-Group")),
            "group_uid": str(getattr(dg, "unique_identifier", "")),
            "member_uids": [str(getattr(d, "unique_identifier", "")) for d in list(selected_data)],
        },
    )


def ungroup_datasets(
    dataset_indices: typing.List[int],
    _from_controller: bool = False,
) -> None:
    import chisurf as _cs

    _api = getattr(_cs, "api", None)
    if _api is not None and getattr(_api, "mode", None) == "server":
        _api.ungroup_datasets(dataset_indices=list(dataset_indices or []))
        return
    if not _from_controller:
        cs.core.actions.dispatch(
            name="dataset.ungroup",
            payload={"dataset_indices": [int(i) for i in list(dataset_indices or [])]},
        )
        return

    if not isinstance(dataset_indices, list):
        dataset_indices = [dataset_indices]
    idx_set = {int(i) for i in dataset_indices if isinstance(i, (int, float))}
    if not idx_set:
        return

    new_imported: typing.List[cs.core.base.Data] = []
    group_names: typing.List[str] = []
    group_uids: typing.List[str] = []
    expanded_members = 0
    expanded_names: typing.List[str] = []
    expanded_uids: typing.List[str] = []

    for i, d in enumerate(cs.imported_datasets):
        if i in idx_set and isinstance(d, cs.core.data.ExperimentDataGroup):
            try:
                group_names.append(str(getattr(d, "name", f"group_{i}")))
            except Exception:
                group_names.append(f"group_{i}")
            try:
                group_uids.append(str(getattr(d, "unique_identifier", "")))
            except Exception:
                group_uids.append("")
            members = list(d)
            expanded_members += len(members)
            for member in members:
                try:
                    member_name = str(getattr(member, "name", ""))
                except Exception:
                    member_name = ""
                if member_name:
                    expanded_names.append(member_name)
                try:
                    expanded_uids.append(str(getattr(member, "unique_identifier", "")))
                except Exception:
                    expanded_uids.append("")
            new_imported.extend(members)
        else:
            new_imported.append(d)

    if not group_names:
        return

    cs.imported_datasets[:] = new_imported  # in place: the session holds this list
    _record_history(
        action_type="dataset.ungroup",
        summary=f"ungroup {len(group_names)} dataset group(s)",
        payload={
            "dataset_indices": sorted(idx_set),
            "group_names": group_names,
            "group_uids": group_uids,
            "group_count": int(len(group_names)),
            "expanded_member_count": int(expanded_members),
            "expanded_names": expanded_names,
            "expanded_uids": expanded_uids,
        },
    )


def remove_datasets(
    dataset_indices: typing.List[int],
    _from_controller: bool = False,
) -> None:
    import chisurf as _cs

    _api = getattr(_cs, "api", None)
    if _api is not None and getattr(_api, "mode", None) == "server":
        _api.remove_datasets(dataset_indices=list(dataset_indices or []))
        return
    if not _from_controller:
        cs.core.actions.dispatch(
            name="dataset.remove",
            payload={"dataset_indices": [int(i) for i in list(dataset_indices or [])]},
        )
        return

    if not isinstance(dataset_indices, list):
        dataset_indices = [dataset_indices]

    dataset_indices = sorted(set(dataset_indices))
    actual_indices: typing.List[int] = []
    removed_names: typing.List[str] = []
    removed_uids: typing.List[str] = []
    to_remove: typing.List[cs.core.base.Data] = []
    for i in dataset_indices:
        if i < 0 or i >= len(cs.imported_datasets):
            continue
        d = cs.imported_datasets[i]
        if _is_global_fit_dataset(d):
            continue
        actual_indices.append(i)
        to_remove.append(d)
        try:
            removed_names.append(str(getattr(d, "name", f"dataset_{i}")))
        except Exception:
            removed_names.append(f"dataset_{i}")
        try:
            removed_uids.append(str(getattr(d, "unique_identifier", "")))
        except Exception:
            removed_uids.append("")

    if not actual_indices:
        return

    datasets_to_remove: typing.List[cs.core.base.Data] = []
    seen_ids: typing.Set[int] = set()
    for dataset in to_remove:
        for entry in _flatten_dataset(dataset):
            uid = id(entry)
            if uid in seen_ids:
                continue
            seen_ids.add(uid)
            datasets_to_remove.append(entry)

    dependent_fit_indices = [
        idx for idx, fit in enumerate(list(cs.fits)) if _fit_uses_dataset(fit, datasets_to_remove)
    ]

    logging.info(
        "Removing %d dataset(s) and the %d fit(s) that use them",
        len(actual_indices),
        len(dependent_fit_indices),
    )
    for idx in sorted(dependent_fit_indices, reverse=True):
        cs.core.actions.dispatch(name="fit.close", payload={"idx": int(idx)})

    actual_idx_set = set(actual_indices)
    new_imported = []
    for i, d in enumerate(cs.imported_datasets):
        if i not in actual_idx_set:
            new_imported.append(d)
    cs.imported_datasets[:] = new_imported  # in place: the session holds this list
    _record_history(
        action_type="dataset.remove",
        summary=f"remove {len(removed_names)} dataset(s)",
        payload={
            "dataset_indices": [int(i) for i in actual_indices],
            "removed_names": removed_names,
            "removed_uids": removed_uids,
            "removed_count": int(len(removed_names)),
        },
    )


def add_dataset(
    experiment_reader: cs.core.experiments.core.reader.ExperimentReader | None = None,
    # One dataset, a group of them, or a plain sequence (see the normalisation
    # below).
    dataset: cs.core.base.Data | cs.core.data.DataGroup | list | tuple | None = None,
    _from_controller: bool = False,
    **kwargs,
) -> None:
    # In server mode the server owns the dataset; a reader that cannot be sent to it
    # reads the file here instead.
    import chisurf as _cs

    _api = getattr(_cs, "api", None)
    if _api is not None and getattr(_api, "mode", None) == "server":
        try:
            result = _api.load_dataset(
                experiment_reader=experiment_reader,
                dataset=dataset,
                **kwargs,
            )
            if result.get("ok"):
                return
        except Exception:
            pass
        # Local fallback: create dataset locally and append to proxy.
        # The proxy's append is a no-op (cache invalidate) – the
        # dataset will only exist in this process.
        _cs.logging.warning(
            "add_dataset in server mode: falling back to local creation. "
            "The dataset will NOT appear on the server."
        )
    if not _from_controller:
        payload = dict(kwargs)
        payload["experiment_reader"] = experiment_reader
        payload["dataset"] = dataset
        cs.core.actions.dispatch(
            name="dataset.add",
            payload=payload,
        )
        return

    try:
        filename = kwargs.get("filename", None)
        primary_filename = None
        if isinstance(filename, (list, tuple)):
            if filename:
                primary_filename = filename[0]
        elif isinstance(filename, str):
            parts = filename.split("|")
            if len(parts) == 1:
                primary_filename = parts[0]
                filename = parts[0]
            else:
                filename = parts
                primary_filename = parts[0]
        elif filename is not None:
            primary_filename = str(filename)
        kwargs["filename"] = filename

        if experiment_reader is None:
            if primary_filename:
                experiment_reader = _auto_reader_from_filename(primary_filename)

        # Obtain dataset if not provided
        if dataset is None and experiment_reader is not None:
            try:
                dataset = experiment_reader.get_data(**kwargs)
            except StagingCancelled:
                # User cancelled the staging copy; abort the import silently.
                return
            finally:
                if hasattr(experiment_reader, "set_stage_callbacks"):
                    try:
                        experiment_reader.set_stage_callbacks(None, None)
                    except Exception:
                        pass
        # If nothing was read, inform the user and exit safely
        if dataset is None:
            details = (
                "Reader returned no dataset."
                if experiment_reader is not None
                else "No experiment reader available for the provided file."
            )
            cs.logging.error("add_dataset: no dataset read from %s. %s", filename, details)
            return

        # Normalize to a group without modifying global state yet.
        #
        # Goal: imported_datasets should contain either plain
        # ExperimentalData instances or ExperimentDataGroup instances, as
        # cs.core.data.get_data(curve_type='experiment', ...) expects. Some readers (e.g.
        # TCSPCReader) return DataCurveGroup/DataGroup objects; those need
        # to be converted so that the *elements* become group members,
        # instead of wrapping the group itself as a single element.
        is_experiment_group = isinstance(dataset, cs.core.data.ExperimentDataGroup)
        dataset_group: cs.core.data.DataGroup
        if isinstance(dataset, cs.core.data.ExperimentDataGroup):
            # Already in the expected grouped form
            dataset_group = dataset
        elif isinstance(dataset, (cs.core.data.DataGroup, list, tuple)):
            # Flatten DataGroup/DataCurveGroup or simple sequences into an
            # ExperimentDataCurveGroup of their elements.
            dataset_group = cs.core.data.ExperimentDataCurveGroup(list(dataset))
        else:
            # Single ExperimentalData object
            dataset_group = cs.core.data.ExperimentDataCurveGroup([dataset])

        # An empty group has no first dataset to show.
        if len(dataset_group) == 0:
            details = (
                f"Reader: {getattr(experiment_reader, 'name', type(experiment_reader).__name__)}"
                f"\nFilename: {filename}"
            )
            cs.logging.error("add_dataset: the reader returned an empty group. %s", details)
            return

        from chisurf.core.data import ensure_unique_dataset_uids

        ensure_unique_dataset_uids(dataset_group, getattr(cs, "imported_datasets", None))
        if is_experiment_group:
            cs.imported_datasets.append(dataset_group)
        elif len(dataset_group) == 1:
            cs.imported_datasets.append(dataset_group[0])
        else:
            cs.imported_datasets.append(dataset_group)

        # Front ends show the new dataset on this event.
        try:
            from chisurf.server.startup import get_shared_event_bus

            _bus = get_shared_event_bus()
            if _bus is not None:
                _bus.publish(
                    "dataset.added",
                    {
                        "dataset_index": len(cs.imported_datasets) - 1,
                        "dataset_name": str(getattr(dataset, "name", "")),
                    },
                )
        except Exception:
            cs.logging.exception("add_dataset: failed to publish dataset.added event")

        loaded_names: typing.List[str] = []
        loaded_uids: typing.List[str] = []
        try:
            if is_experiment_group:
                loaded_names.append(str(getattr(dataset_group, "name", "ExperimentDataGroup")))
                loaded_uids.append(str(getattr(dataset_group, "unique_identifier", "")))
            elif len(dataset_group) == 1:
                loaded_names.append(str(getattr(dataset_group[0], "name", "dataset")))
                loaded_uids.append(str(getattr(dataset_group[0], "unique_identifier", "")))
            else:
                for d in dataset_group:
                    loaded_names.append(str(getattr(d, "name", "dataset")))
                    loaded_uids.append(str(getattr(d, "unique_identifier", "")))
        except Exception:
            loaded_names = []
            loaded_uids = []

        _record_history(
            action_type="dataset.add",
            summary=f"add dataset(s): {', '.join(loaded_names) if loaded_names else 'unknown'}",
            payload={
                "filename": primary_filename,
                "reader": getattr(experiment_reader, "name", type(experiment_reader).__name__)
                if experiment_reader is not None
                else None,
                "loaded_names": loaded_names,
                "loaded_uids": loaded_uids,
                "loaded_count": int(len(loaded_names)),
                "is_experiment_group": bool(is_experiment_group),
            },
        )

    except Exception as e:
        cs.logging.error("add_dataset: could not read %s: %s", primary_filename, e)
        # The caller is the one that must hear about it: a logged line alone would
        # let a failed read look like a successful one to a script, the CLI, the
        # server or the assistant.
        raise


def _auto_reader_from_filename(filename: str):
    """Return a best-effort experiment reader based on the filename."""
    if not filename:
        return None

    suffix = pathlib.Path(filename).suffix.lower()
    if suffix == ".cor":
        reader = _find_experiment_reader(
            experiment_names=("FCS", "fcs"),
            reader_names=("Seidel Kristine",),
            low_level_readers=("kristine",),
        )
        if reader is not None:
            return reader
        experiment = cs.experiment.get("FCS")
        if experiment is None:
            experiment = cs.core.experiments.types.get("fcs")
            if experiment is not None:
                cs.experiment[experiment.name] = experiment
        if experiment is not None:
            return cs.core.experiments.fcs.FCS(
                name="Seidel Kristine",
                experiment_reader="kristine",
                experiment=experiment,
            )

    structure_ext = {".pdb", ".cif", ".mmcif", ".gro", ".xyz"}
    if suffix in structure_ext:
        experiment = cs.experiment.get("Modelling")
        if experiment is None:
            experiment = cs.experiment.get("structure")
        if experiment is None:
            experiment = cs.core.experiments.types.get("structure")
            if experiment is not None:
                cs.experiment[experiment.name] = experiment
        reader = cs.core.experiments.modelling.StructureReader(
            name="Structure", experiment=experiment
        )
        return reader
    return None


def _find_experiment_reader(
    experiment_names: typing.Iterable[str],
    reader_names: typing.Iterable[str] = (),
    low_level_readers: typing.Iterable[str] = (),
):
    """Find a configured reader/controller by experiment and reader metadata."""
    reader_name_set = {name.lower() for name in reader_names}
    low_level_reader_set = {name.lower() for name in low_level_readers}

    for experiment_name in experiment_names:
        experiment = cs.experiment.get(experiment_name)
        if experiment is None:
            continue
        for candidate in getattr(experiment, "readers", []) or []:
            controller_reader = getattr(candidate, "experiment_reader", None)
            reader = candidate
            if controller_reader is not None and not isinstance(controller_reader, str):
                reader = controller_reader
            names = {
                str(getattr(candidate, "name", "")).lower(),
                str(getattr(reader, "name", "")).lower(),
            }
            low_level = str(getattr(reader, "experiment_reader", "")).lower()
            if names & reader_name_set or low_level in low_level_reader_set:
                return reader
    return None
