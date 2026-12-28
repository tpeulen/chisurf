"""Utilities for serializing and restoring fit/model parameter state.

These helpers are intentionally GUI‑independent and operate purely on the
core fitting objects (:class:`cs.core.fitting.fit.Fit` and its models).
They are meant to be used by higher‑level project save/load code.
"""

from __future__ import annotations

import copy
import json
import uuid
from typing import TYPE_CHECKING, Any

import chisurf as cs

if TYPE_CHECKING:
    # Imported only for static type checking to avoid circular imports at
    # runtime (cs.core.fitting.fit -> cs.core.project.fit_state -> Fit).
    from chisurf.core.fitting.fit import Fit


def _local_fits() -> list:
    """List every fit that can own a link target, groups expanded.

    A :class:`cs.core.fitting.fit.FitGroup` exposes only the *currently
    selected* member through its ``model`` property, so walking ``cs.fits``
    alone hides the models of all other members — and a global fit links its
    followers to a parameter of the group's first member. Expanding the
    groups makes every candidate model visible regardless of the selection.

    Returns
    -------
    list
        The plain fits of ``cs.fits`` plus the members of every fit group,
        in registration order.
    """
    fits: list = []
    for fit in getattr(cs, "fits", []) or []:
        grouped = getattr(fit, "grouped_fits", None)
        if isinstance(grouped, (list, tuple)) and grouped:
            fits.extend(grouped)
        else:
            fits.append(fit)
    return fits


def _model_to_state(model: Any) -> dict[str, Any]:
    """Extract a JSON‑serializable snapshot of a model's state.

    Version 4: parameters are keyed by UID, and links are resolved by UID.
    This is the core implementation used by :func:`fit_to_state` as well as
    :meth:`cs.core.models.model.Model.get_state`. It operates directly on a
    model instance without requiring a full :class:`Fit` wrapper.
    """
    try:
        find_params = getattr(model, "find_parameters", None)
        if callable(find_params):
            find_params()
    except Exception:
        pass

    params = getattr(model, "parameters_all_dict", {}) or {}

    # First pass: basic scalar attributes, keyed by UID
    param_states: dict[str, dict[str, Any]] = {}
    uid_to_obj: dict[str, Any] = {}
    for name, p in params.items():
        # Bounds may be numpy arrays; normalize to a simple [lb, ub] list
        try:
            bounds = p.bounds
            lb = float(bounds[0])
            ub = float(bounds[1])
        except Exception:
            lb, ub = float("-inf"), float("inf")

        try:
            value = float(p.value)
        except Exception:
            # Fall back to 0.0 if the parameter cannot be coerced cleanly
            value = 0.0

        uid = str(getattr(p, "unique_identifier", "")) or str(uuid.uuid4())
        uid_to_obj[uid] = p

        # The fitted uncertainty is part of the result, not a derived display
        # value: without it a reloaded project shows parameters with no error
        # bars and the user has to re-run the fit to get them back.
        try:
            error_estimate = float(getattr(p, "error_estimate", 0.0) or 0.0)
        except (TypeError, ValueError):
            error_estimate = 0.0

        param_state = {
            "uid": uid,
            "name": name,
            "value": value,
            "error_estimate": error_estimate,
            "fixed": bool(getattr(p, "fixed", False)),
            "bounds": [lb, ub],
            "bounds_on": bool(getattr(p, "bounds_on", False)),
            # link_target will be filled in a second pass
            "link_target": None,
            "link_target_fit_uid": None,
        }
        param_states[uid] = param_state

    # Second pass: resolve links by UID
    for uid, p_state in param_states.items():
        p = uid_to_obj.get(uid)
        if p is None:
            continue
        link = getattr(p, "link", None)
        if link is None:
            continue

        target_uid = str(getattr(link, "unique_identifier", ""))
        # The name is recorded beside the uid because a uid identifies *this*
        # object, not the parameter's role. Restoring into freshly constructed
        # models -- which is what loading a project does -- gives every
        # parameter a new uid, so a link stored by uid alone can never be
        # resolved and every link is silently dropped on reload.
        p_state["link_target_name"] = str(getattr(link, "name", "") or "")

        # Intra-fit link discovery
        if target_uid in uid_to_obj:
            p_state["link_target"] = target_uid
        else:
            # Inter-fit link discovery (cross-fit). The target of a global
            # fit's link lives in another *member* of the same group, so the
            # group members are searched individually and the member's uid is
            # recorded — the group's own uid would only resolve back to
            # whichever member happens to be selected on restore.
            for other_fit in _local_fits():
                for op in getattr(other_fit.model, "parameters_all", []):
                    if str(getattr(op, "unique_identifier", "")) == target_uid:
                        p_state["link_target"] = target_uid
                        p_state["link_target_fit_uid"] = str(
                            getattr(other_fit, "unique_identifier", "")
                        )
                        break
                else:
                    continue
                break

    # Optional model-specific extras. These are deliberately small and
    # JSON-friendly. Structural information such as component counts is
    # provided by model-specific get_state/set_state overrides; the generic
    # helper here only wires through sub-group state for TCSPC models.
    extra: dict[str, Any] = {}

    # TCSPC-specific extras (e.g. IRF, background, linearization state).
    # We delegate to small get_state helpers on the corresponding sub-groups
    # if available, and also capture UIDs for external curve dependencies.
    tcspc_state: dict[str, Any] = {}
    for key in ("generic", "corrections", "convolve"):
        comp = getattr(model, key, None)
        get_state = getattr(comp, "get_state", None) if comp is not None else None
        if callable(get_state):
            try:
                sub_state = get_state()
            except Exception:
                sub_state = None
            if isinstance(sub_state, dict) and sub_state:
                tcspc_state[key] = sub_state

    # Explicitly capture UIDs for background and IRF if present.
    # These are used for reattachment during project loading.
    try:
        generic = getattr(model, "generic", None)
        bg_curve = getattr(generic, "background_curve", None)
        if bg_curve is not None:
            bg_uid = getattr(bg_curve, "unique_identifier", None)
            if bg_uid:
                if "generic" not in tcspc_state:
                    tcspc_state["generic"] = {}
                tcspc_state["generic"]["background_curve_uid"] = str(bg_uid)
    except Exception:
        pass

    try:
        convolve = getattr(model, "convolve", None)
        # Prefer the original IRF (_irf) over the processed one (irf)
        # to ensure we capture the correct UID.
        irf_curve = getattr(convolve, "_irf", None)
        if irf_curve is None:
            irf_curve = getattr(convolve, "irf", None)
        # Fallback for name mangling if internal attribute is used
        if irf_curve is None:
            irf_curve = getattr(convolve, "_Convolve__irf", None)

        if irf_curve is not None:
            irf_uid = getattr(irf_curve, "unique_identifier", None)
            if irf_uid:
                if "convolve" not in tcspc_state:
                    tcspc_state["convolve"] = {}
                tcspc_state["convolve"]["irf_uid"] = str(irf_uid)
    except Exception:
        pass

    if tcspc_state:
        extra["tcspc"] = tcspc_state

    state: dict[str, Any] = {
        "model_module": type(model).__module__,
        "model_class": type(model).__name__,
        "parameters": param_states,
    }
    if extra:
        state["extra"] = extra
    return state


def fit_to_state(fit: Fit) -> dict[str, Any]:
    """Extract a JSON‑serializable snapshot of a single fit's model state.

    This thin wrapper forwards to :func:`_model_to_state` using
    ``fit.model``. It is kept for backwards-compatibility with existing
    callers that work at the :class:`Fit` level.
    """
    return _model_to_state(fit.model)


def _apply_state_to_model(model: Any, state: dict[str, Any]) -> None:
    """Apply a previously captured state dictionary to a model instance.

    Version 4: parameters are restored by UID. The stored ``parameters``
    dict is keyed by UID, and ``link_target`` values are UIDs (not names).

    This is the core implementation used by :func:`apply_state_to_fit` as
    well as :meth:`cs.core.models.model.Model.set_state`. It assumes that
    ``model`` is already an instance of the desired class and only updates
    parameters, links and small structural extras (e.g. component counts).
    """
    stored_params: dict[str, dict[str, Any]] = state.get("parameters", {}) or {}

    # Optional structural extras (e.g. component counts for dynamic groups)
    # are interpreted by model-specific get_state/set_state overrides.
    extra: dict[str, Any] = state.get("extra", {}) or {}

    # Refresh parameter layout if the model supports it so that
    # parameters_all_dict is up to date before applying scalar state.
    try:
        find_params = getattr(model, "find_parameters", None)
        if callable(find_params):
            find_params()
    except Exception:
        pass

    # Build lookup dicts by UID (primary) and by name (fallback)
    all_params = getattr(model, "parameters_all", []) or []
    uid_to_param: dict[str, Any] = {str(getattr(p, "unique_identifier", "")): p for p in all_params}
    name_to_param: dict[str, Any] = getattr(model, "parameters_all_dict", {}) or {}

    # First pass: scalar attributes, in the same order as
    # :meth:`chisurf.core.parameter.Parameter.set_state` — bounds, bounds_on,
    # fixed, then value. The order matters: ``Parameter.value`` clamps against
    # the currently enforced bounds and writes the clamped number back, so a
    # value assigned before its bounds are restored is truncated against the
    # freshly constructed model's *defaults* and cannot be recovered.
    for uid, p_state in stored_params.items():
        p = uid_to_param.get(uid)
        if p is None:
            p = name_to_param.get(p_state.get("name", ""))
        if p is None:
            # Parameter not present in this model; skip gracefully
            continue

        if "bounds" in p_state:
            b = p_state["bounds"]
            if isinstance(b, (list, tuple)) and len(b) == 2:
                try:
                    p.bounds = (float(b[0]), float(b[1]))
                except Exception:
                    pass

        if "bounds_on" in p_state:
            try:
                p.bounds_on = bool(p_state["bounds_on"])
            except Exception:
                pass

        if "fixed" in p_state:
            try:
                p.fixed = bool(p_state["fixed"])
            except Exception:
                pass

        if "value" in p_state:
            try:
                p.value = float(p_state["value"])
            except Exception:
                # Ignore value assignment errors; model may compute value itself
                pass

        # Projects saved before error estimates were serialized simply have no
        # key here, and keep whatever the freshly built model starts with.
        if "error_estimate" in p_state:
            try:
                p.error_estimate = float(p_state["error_estimate"])
            except Exception:
                pass

    # Second pass: restore links by UID
    for uid, p_state in stored_params.items():
        p = uid_to_param.get(uid) or name_to_param.get(p_state.get("name", ""))
        if p is None:
            continue
        target_uid = p_state.get("link_target")
        target_fit_uid = p_state.get("link_target_fit_uid")
        target_name = p_state.get("link_target_name") or ""

        if not target_uid:
            # Explicitly clear existing links if any
            try:
                p.link = None
            except Exception:
                pass
            continue

        if not target_fit_uid:
            # Intra-fit link restoration: by uid when the same objects are still
            # around, by name when they are not (a reloaded project).
            target = uid_to_param.get(target_uid) or name_to_param.get(target_name)
            if target is not None:
                try:
                    p.link = target
                except Exception:
                    pass
        else:
            # Inter-fit link restoration by UID. Parameter uids are globally
            # unique, so the recorded fit uid is only a hint: it is tried
            # first and every other fit (group members included) afterwards.
            # That also reads projects written before the group members were
            # saved individually, which recorded the group's uid.
            candidates = _local_fits()
            preferred = [
                f for f in candidates if str(getattr(f, "unique_identifier", "")) == target_fit_uid
            ]
            target = None
            for target_fit in preferred + candidates:
                target_params = getattr(target_fit.model, "parameters_all", []) or []
                target = next(
                    (
                        op
                        for op in target_params
                        if str(getattr(op, "unique_identifier", "")) == target_uid
                    ),
                    None,
                )
                if target is None and target_name:
                    target = next(
                        (op for op in target_params if str(getattr(op, "name", "")) == target_name),
                        None,
                    )
                if target is not None:
                    break
            if target is not None:
                try:
                    p.link = target
                except Exception:
                    pass

    # TCSPC-specific extras (e.g. IRF and linearization state) restored via
    # dedicated set_state helpers, if present on the model's sub-groups.
    tcspc_state = extra.get("tcspc")
    if isinstance(tcspc_state, dict):
        for key, sub in tcspc_state.items():
            comp = getattr(model, key, None)
            if comp is None or not isinstance(sub, dict):
                continue
            set_state = getattr(comp, "set_state", None)
            if callable(set_state):
                try:
                    set_state(sub)
                except Exception:
                    # Never let TCSPC extras break overall fit restoration
                    pass

        # UID Reattachment Pass for TCSPC components
        datasets = getattr(cs, "imported_datasets", [])

        # 1. Background curve reattachment
        bg_uid = tcspc_state.get("generic", {}).get("background_curve_uid")
        if bg_uid:
            target_bg = next(
                (d for d in datasets if getattr(d, "unique_identifier", None) == bg_uid), None
            )
            if target_bg:
                generic = getattr(model, "generic", None)
                if generic is not None:
                    try:
                        generic.background_curve = target_bg
                    except Exception:
                        pass

        # 2. IRF reattachment
        irf_uid = tcspc_state.get("convolve", {}).get("irf_uid")
        if irf_uid:
            target_irf = next(
                (d for d in datasets if getattr(d, "unique_identifier", None) == irf_uid), None
            )
            if target_irf:
                convolve = getattr(model, "convolve", None)
                if convolve is not None:
                    try:
                        convolve._irf = target_irf
                    except Exception:
                        pass


def apply_state_to_fit(
    fit: Fit,
    state: dict[str, Any],
    dependency_edges: list[dict[str, Any]] | None = None,
    fit_record_id: str = "",
) -> None:
    """Apply a previously captured state dictionary to a :class:`Fit`.

    This wrapper simply forwards to :func:`_apply_state_to_model` using
    ``fit.model`` and is kept for backwards-compatibility with existing
    callers that work at the :class:`Fit` level.

    Parameters
    ----------
    fit : Fit
        The fit to apply the state to.
    state : Dict[str, Any]
        The state dictionary from :func:`fit_to_state` or similar.
    dependency_edges : list[dict], optional
        MMFDB-sourced dependency edges for parameter links. These are used
        to re-establish parameter links in the correct order, handling
        the case where the linked-to fit must exist before the linking fit.
    fit_record_id : str, optional
        The fit record ID from the archiver. Used to match against operation_id.
    """
    _apply_state_to_model(fit.model, state)

    if dependency_edges:
        _restore_parameter_links_from_edges(fit.model, dependency_edges, fit_record_id)


def _restore_parameter_links_from_edges(
    model: Any,
    dependency_edges: list[dict[str, Any]],
    fit_record_id: str = "",
) -> None:
    """Restore parameter links from MMFDB dependency edges.

    This function filters dependency_edges to those belonging to the current
    fit's operation and uses them to establish parameter links in the correct
    order. This ensures that linked-to fits exist before the linking fit is
    processed.

    Parameters
    ----------
    model : Any
        The model instance whose parameters should have links restored.
    dependency_edges : list[dict]
        List of dependency edges from MMFDB. Each edge should have:
        - source_node_id: UID of the parameter being linked TO
        - target_node_id: UID of the parameter that has the link
        - operation_id: The operation ID for this fit
    fit_record_id : str, optional
        The fit record ID from the archiver. Used to match against operation_id.
    """
    # Filter edges to those belonging to this fit
    # Operation IDs are in the format: fit_{version_id}:{fit_record_id}:{lf_id}
    # The fit_record_id in the operation_id matches the archiver's fit record ID
    edges_for_fit = []
    for edge in dependency_edges:
        op_id = edge.get("operation_id", "")
        # Check if operation_id belongs to this version and fit
        # The operation_id format is: fit_{version_id}:{fit_record_id}:{lf_id}
        parts = op_id.split(":")
        if len(parts) >= 3 and parts[0].startswith("fit_") and parts[1] == fit_record_id:
            edges_for_fit.append(edge)

    if not edges_for_fit:
        return

    # Build lookup dict by parameter UID
    all_params = getattr(model, "parameters_all", []) or []
    uid_to_param: dict[str, Any] = {str(getattr(p, "unique_identifier", "")): p for p in all_params}

    # Restore links from dependency edges
    # Edge structure: source_node_id (target_uid) -> target_node_id (uid)
    # This means uid links TO target_uid
    for edge in edges_for_fit:
        source_uid = edge.get("source_node_id")
        target_uid = edge.get("target_node_id")

        if not source_uid or not target_uid:
            continue

        source_param = uid_to_param.get(source_uid)
        target_param = uid_to_param.get(target_uid)

        if source_param and target_param:
            try:
                target_param.link = source_param
            except Exception:
                pass


def make_fit_record(
    fit_id: str,
    fit: Fit,
    dataset_id: str | None = None,
    experiment_id: str | None = None,
) -> dict[str, Any]:
    """Create a serializable record for a single fit.

    The resulting dictionary is suitable for storage in ``Project.fits``
    under the given ``fit_id``. It contains lightweight references to the
    dataset / experiment and the full parameter snapshot from
    :func:`fit_to_state`.
    """
    return {
        "fit_id": str(fit_id),
        "dataset_id": dataset_id,
        "experiment_id": experiment_id,
        "fit_state": fit_to_state(fit),
    }


def apply_fit_record(fit: Fit, record: dict[str, Any]) -> None:
    """Apply a previously stored fit record to a :class:`Fit` instance.

    This is a thin wrapper around :func:`apply_state_to_fit` that expects
    the structure produced by :func:`make_fit_record`.
    """
    state = record.get("fit_state") or {}
    if not isinstance(state, dict):
        return
    apply_state_to_fit(fit, state)


# -- sampling chains ------------------------------------------------------------
#
# A sampling run leaves its draws on the fit (``fit.sampling_chain``) and its
# convergence report beside them (``fit.sampling_diagnostics``). Both are
# scientific results, so a project keeps them: as named entries of the
# ``.cs.pto`` -- a tab-separated chain table in the ``.er4`` layout ``sample_fit``
# writes to disk (``chain``/``draw`` columns beside the parameters) and the report
# as JSON -- and a small stub in the member's record that names them. Text
# tables are what keep ndX able to open the chain without importing ChiSurf.

#: Prefix of every project entry holding a sampling run; the fingerprint and the
#: capture's resource merge recognise these entries by it.
SAMPLING_ENTRY_PREFIX = "sampling/"

#: Serialised entries of the chains captured last, keyed by the identity of the
#: chain dict and its arrays. An autosave tick or a history snapshot captures the
#: whole project; without this every capture would re-format a chain that has not
#: changed. The objects themselves are held so their ids cannot be reused.
_SAMPLING_CACHE: dict[tuple, tuple] = {}
_SAMPLING_CACHE_SIZE = 8


def _sampling_columns(parameter_names: list[str], n_parameters: int) -> list[str]:
    """Return unique table column labels for the sampled parameters.

    Parameters
    ----------
    parameter_names : list of str
        Names as the sampler reported them; may repeat (the members of a group
        share parameter names) or be shorter than the chain.
    n_parameters : int
        Number of parameter columns in the chain.

    Returns
    -------
    list of str
        ``n_parameters`` distinct labels, none of them ``chain`` or ``draw``.
    """
    labels: list[str] = []
    seen: set[str] = {"chain", "draw"}
    for k in range(n_parameters):
        base = str(parameter_names[k]) if k < len(parameter_names) else f"p{k}"
        base = base.replace("\t", " ").replace("\n", " ") or f"p{k}"
        label, n = base, 2
        while label in seen:
            label, n = f"{base}#{n}", n + 1
        seen.add(label)
        labels.append(label)
    return labels


def _json_safe(value: Any) -> Any:
    """Return *value* as strict JSON data: numpy scalars unwrapped, non-finite -> None."""
    import math

    import numpy as np

    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, np.ndarray):
        return [_json_safe(v) for v in value.tolist()]
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if math.isfinite(float(value)) else None
    return value


def sampling_entries(
    member_uid: str, chain: Any, diagnostics: Any
) -> tuple[dict[str, Any] | None, dict[str, bytes]]:
    """Serialise a fit's sampling run as project entries and a record stub.

    Parameters
    ----------
    member_uid : str
        UID of the fit (member) that owns the run; names the entries.
    chain : dict or None
        ``fit.sampling_chain``: ``chains`` of shape ``(n_chains, n_draws,
        n_parameters)`` (after burn-in), ``parameter_names`` and ``burn_in``.
    diagnostics : dict or None
        ``fit.sampling_diagnostics``, the convergence report.

    Returns
    -------
    stub : dict or None
        ``{"chain", "diagnostics", "burn_in", "parameter_names"}`` -- the entry
        names (``None`` for a part that is absent) and what the table does not
        say (``temp`` only where it is not 1, ``member`` for one of several data sets); ``None`` when there is neither a chain nor a report.
    entries : dict of str to bytes
        The chain as a tab-separated ``.er4`` table (one row per draw, with
        ``chain`` and ``draw`` index columns) and the report as strict JSON.
    """
    import numpy as np

    has_chain = isinstance(chain, dict) and chain.get("chains") is not None
    has_report = isinstance(diagnostics, dict)
    if not has_chain and not has_report:
        return None, {}
    uid = str(member_uid)
    key = (uid, id(chain), id(chain.get("chains")) if has_chain else None, id(diagnostics))
    cached = _SAMPLING_CACHE.get(key)
    if cached is not None:
        return copy.deepcopy(cached[0]), dict(cached[1])

    base = f"{SAMPLING_ENTRY_PREFIX}{uid}"
    stub: dict[str, Any] = {"chain": None, "diagnostics": None, "burn_in": 0, "parameter_names": []}
    entries: dict[str, bytes] = {}
    if has_chain:
        from chisurf.core.datastore import store_from_arrays, write_csv_table

        chains = np.asarray(chain["chains"], dtype=np.float64)
        if chains.ndim != 3:
            raise ValueError(f"sampling chain of {uid!r} must be 3-D, got {chains.shape}")
        n_chains, n_draws, n_parameters = chains.shape
        names = [str(n) for n in (chain.get("parameter_names") or [])]
        labels = _sampling_columns(names, n_parameters)
        columns: dict[str, Any] = {
            label: chains[:, :, k].reshape(-1) for k, label in enumerate(labels)
        }
        columns["chain"] = np.repeat(np.arange(n_chains, dtype=np.int64), n_draws)
        columns["draw"] = np.tile(np.arange(n_draws, dtype=np.int64), n_chains)
        text = write_csv_table(None, store_from_arrays(columns))
        stub["chain"] = f"{base}/chain.er4"
        stub["burn_in"] = int(chain.get("burn_in", 0) or 0)
        stub["parameter_names"] = names
        if float(chain.get("temp", 1.0)) != 1.0:
            stub["temp"] = float(chain["temp"])
        if chain.get("member") is not None:
            stub["member"] = int(chain["member"])
        entries[stub["chain"]] = text.encode("utf-8")
    if has_report:
        stub["diagnostics"] = f"{base}/diagnostics.json"
        entries[stub["diagnostics"]] = json.dumps(
            _json_safe(diagnostics), allow_nan=False, sort_keys=True
        ).encode("utf-8")

    if len(_SAMPLING_CACHE) >= _SAMPLING_CACHE_SIZE:
        _SAMPLING_CACHE.pop(next(iter(_SAMPLING_CACHE)))
    _SAMPLING_CACHE[key] = (copy.deepcopy(stub), dict(entries), chain, diagnostics)
    return stub, entries


def sampling_from_entries(
    stub: dict[str, Any], entries: Any
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Rebuild ``(sampling_chain, sampling_diagnostics)`` from project entries.

    The inverse of :func:`sampling_entries`.

    Parameters
    ----------
    stub : dict
        The member record's ``"sampling"`` stub.
    entries : mapping of str to bytes
        The project's resource entries.

    Returns
    -------
    chain : dict or None
        ``{"chains", "parameter_values", "parameter_names", "burn_in", "temp"}`` with
        ``chains`` of shape ``(n_chains, n_draws, n_parameters)``.
    diagnostics : dict or None
        The convergence report.

    Raises
    ------
    KeyError
        When the stub names an entry the project does not hold.
    ValueError
        When the chain table is not the layout :func:`sampling_entries` writes.
    """
    import os
    import tempfile

    import numpy as np

    chain = diagnostics = None
    if not isinstance(stub, dict):
        return None, None
    if stub.get("diagnostics"):
        diagnostics = json.loads(bytes(entries[stub["diagnostics"]]).decode("utf-8"))
    if stub.get("chain"):
        from chisurf.core.datastore import read_csv_table

        raw = bytes(entries[stub["chain"]])
        handle, path = tempfile.mkstemp(suffix=".er4")
        try:
            with os.fdopen(handle, "wb") as out:
                out.write(raw)
            store = read_csv_table(path)
        finally:
            os.unlink(path)
        if store is None:
            raise ValueError(f"sampling chain {stub['chain']!r} is not a readable table")
        names = [str(n) for n in (stub.get("parameter_names") or [])]
        columns = [store.column(i).name() for i in range(store.n_columns())]
        labels = [c for c in columns if c not in ("chain", "draw")]
        if names and labels != _sampling_columns(names, len(labels)):
            raise ValueError(f"sampling chain {stub['chain']!r} columns do not match its record")
        chain_index = np.asarray(store["chain"], dtype=np.int64)
        draw_index = np.asarray(store["draw"], dtype=np.int64)
        n_chains = int(chain_index.max()) + 1 if chain_index.size else 0
        n_draws = int(draw_index.max()) + 1 if draw_index.size else 0
        if chain_index.size != n_chains * n_draws:
            raise ValueError(f"sampling chain {stub['chain']!r} is not rectangular")
        chains = np.empty((n_chains, n_draws, len(labels)), dtype=np.float64)
        for k, label in enumerate(labels):
            chains[chain_index, draw_index, k] = np.asarray(store[label], dtype=np.float64)
        chain = {
            "parameter_names": names or labels,
            "parameter_values": chains.reshape(-1, chains.shape[2]),
            "chains": chains,
            "burn_in": int(stub.get("burn_in", 0) or 0),
            "temp": float(stub.get("temp", 1.0)),
        }
        if stub.get("member") is not None:
            chain["member"] = int(stub["member"])
    return chain, diagnostics
