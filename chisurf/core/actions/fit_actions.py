import chisurf as cs
from chisurf import typing
from chisurf.core.actions._decorator import action


@action("fit.add", schema={"dataset_indices": list})
def add_fit(
    dataset_indices: typing.List[int],
    model_name: typing.Optional[str] = None,
    model_kw: typing.Optional[typing.Dict[str, typing.Any]] = None,
):
    """Add a new fit group."""
    from chisurf.macros import core_fit

    kwargs: typing.Dict[str, typing.Any] = {"dataset_indices": list(dataset_indices or [])}
    if isinstance(model_kw, dict):
        kwargs["model_kw"] = model_kw
    if model_name is not None:
        kwargs["model_name"] = str(model_name)
    return core_fit.add_fit(**kwargs)


@action("fit.load")
def load_fit(filename: str):
    """Add the fits of a fit document (``.fit.cs.pto``) or project to the session."""
    from chisurf.macros import core_fit

    return core_fit.load_fit_project(filename)


@action("fit.save")
def save_fit(target_path: str):
    """Write the current fit's curves, fit document and report into *target_path*."""
    from chisurf.macros import core_fit

    return core_fit.save_fit(target_path=target_path)


@action("fit.save_all")
def save_all_fits(target_path: str, existing: str = "skip"):
    """Write every fit into a folder of its own under *target_path* (*existing*: skip or overwrite)."""
    from chisurf.macros import core_fit

    return core_fit.save_fits(target_path=target_path, existing=existing)


@action("fit.add.start")
def add_fit_start():
    """Signify start of adding a fit."""
    return {}


@action("fit.close_all")
def close_all_fits():
    """Close all fit windows."""
    from chisurf.macros import core_fit

    return core_fit.close_all_fits()


@action("fit.close", schema={"idx": int})
def close_fit(idx: int):
    """Close a specific fit window."""
    from chisurf.macros import core_fit

    return core_fit.close_fit(idx=int(idx))


@action("fit.data_set", debounce_ms=200)
def set_fit_data(fit_index: int, dataset_index: int):
    """Set data for a fit."""
    fit_idx = int(fit_index)
    ds_idx = int(dataset_index)
    if ds_idx < 0:
        ds_idx = len(cs.imported_datasets) - 1
    if ds_idx < 0:
        return None
    fit_obj = cs.fits[fit_idx]
    dataset_obj = cs.imported_datasets[ds_idx]
    fit_obj.data = dataset_obj
    return {"source_uid": str(getattr(fit_obj, "unique_identifier", ""))}


@action("fit.run.start")
def run_fit_start(fit_name: str):
    """Signify start of a fit run."""
    return {}


@action("fit.run.finish")
def run_fit_finish(fit_name: str):
    """Signify finish of a fit run."""
    return {}


@action("fit.run.abort")
def run_fit_abort(fit_name: str):
    """Signify abortion of a fit run."""
    return {}


@action("fit.run.execute", replayable=False, side_effect_class="execution")
def run_fit_execute(fit_controller: typing.Any):
    """Execute the fit controller implementation."""
    if hasattr(fit_controller, "_run_fit_impl"):
        fit_controller._run_fit_impl()
    return {}


@action("fit.group_link")
def link_fit_group(fit_indices: typing.List[int]):
    """Link a group of fits."""
    return {}


@action("fit.group_unlink")
def unlink_fit_group(fit_indices: typing.List[int]):
    """Unlink a group of fits."""
    return {}


@action("fit.group_auto_link")
def auto_link_fit_group(fit_group_name: str = ""):
    """Record the default linking of a new fit group's non-nuisance parameters.

    Adding a fit group links its shared parameters itself; this row is the
    audit entry for that step. Undo restores the unlinked state from the
    scientific snapshot taken with the row.
    """
    return {}


@action("fit.group_link_toggle", debounce_ms=200)
def toggle_fit_group_link(fit_indices: typing.List[int]):
    """Toggle linking of a group of fits."""
    return {}


@action("fit.update", debounce_ms=200, side_effect_class="derived")
def update_fit(fit_index: int = 0):
    """Recompute a fit from its current inputs.

    ``derived``: it follows an edit and is part of that edit's undo step, not a
    step of its own.
    """
    from chisurf.core.fitting.link_propagation import refresh_link_followers

    fit_obj = cs.fits[int(fit_index)]
    fit_obj.update()
    # Fits following this one through a parameter link are stale too.
    refresh_link_followers(cs.fits, fit_obj)
    return {"source_uid": str(getattr(fit_obj, "unique_identifier", ""))}


@action("fit.mask_set", debounce_ms=200)
def set_fit_mask(fit_index: int, mask: typing.Any):
    """Set the fitting mask.

    A mask is fit state: undo restores it from the scientific snapshot, so the
    action is replayable like every other ``state`` action.
    """
    fit_obj = cs.fits[int(fit_index)]
    fit_obj.mask = mask
    return {"source_uid": str(getattr(fit_obj, "unique_identifier", ""))}


@action("fit.range.set", schema={"fit_index": int, "xmin": int, "xmax": int}, debounce_ms=60)
def set_fit_range(fit_index: int, xmin: int, xmax: int):
    """Set the fit range for a fit group."""
    try:
        fit_obj = cs.fits[int(fit_index)]
    except (IndexError, AttributeError):
        return None
    fit_obj.fit_range = (int(xmin), int(xmax))
    fit_obj.update()

    return {"source_uid": str(getattr(fit_obj, "unique_identifier", ""))}


def change_fit_range(fit, xmin: int, xmax: int) -> None:
    """Set *fit*'s range: through ``fit.range.set`` when the fit is one of the session's
    (undoable, replayed, seen by every view), directly when it is not -- the action looks the
    fit up by its index in the session and cannot reach a fit outside it.
    """
    index = getattr(fit, "fit_idx", None)
    if index is None:
        fit.fit_range = (int(xmin), int(xmax))
        fit.update()
        return
    cs.core.actions.dispatch(
        name="fit.range.set",
        payload={"xmin": int(xmin), "xmax": int(xmax), "fit_index": int(index)},
    )


def change_fit_grid_range(fit, x0: int, x1: int, y0: int, y1: int) -> bool:
    """Fit only the columns *x0..x1* and rows *y0..y1* of a fit on gridded data, and update it.

    ``False`` when its data is not a grid. The box is the fit's mask; for a fit of the session it
    is noted in the history as one.
    """
    from chisurf.core.models.grid_images import set_grid_range

    if not set_grid_range(fit, x0, x1, y0, y1):
        return False
    fit.update()
    if getattr(fit, "fit_idx", None) is not None:
        cs.core.actions.record_action(
            action_type="fit.mask_set",
            summary=f"fit columns {x0}:{x1} and rows {y0}:{y1} of '{getattr(fit, 'name', '')}'",
            payload={"columns": [int(x0), int(x1)], "rows": [int(y0), int(y1)]},
            source_uid=str(getattr(fit, "unique_identifier", "")),
        )
    return True


@action("fit.set_dataset", schema={"fit_index": int, "dataset_index": int})
def set_fit_dataset(fit_index: int, dataset_index: int = -1):
    """Assign a dataset to a fit."""
    fit_idx = int(fit_index)
    ds_idx = int(dataset_index)
    if ds_idx < 0:
        ds_idx = len(cs.imported_datasets) - 1
    if ds_idx < 0:
        return None

    fit_obj = cs.fits[fit_idx]
    dataset_obj = cs.imported_datasets[ds_idx]
    fit_obj.data = dataset_obj
    return {"source_uid": str(getattr(fit_obj, "unique_identifier", ""))}


@action("fit.run", schema={"fit_index": int}, replayable=False, side_effect_class="execution")
def run_fit(fit_index: int):
    """Execute the fit optimization."""
    fit_idx = int(fit_index)
    fit_obj = cs.fits[fit_idx]
    fit_obj.run()
    return {"source_uid": str(getattr(fit_obj, "unique_identifier", ""))}
