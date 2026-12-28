from __future__ import annotations

from typing import Any


def _recorded_float(fit: Any, name: str) -> float | None:
    """Return what a run recorded under *name*, without evaluating anything.

    Read straight from the instance dictionary: ``chi2`` and ``chi2r`` are
    properties that evaluate the model, and a listing must never do that.
    :meth:`chisurf.core.fitting.fit.Fit._record_achieved_chi2` is the one
    writer of these keys. A value of other data, another range or other
    parameter values than the present ones is not returned.
    """
    try:
        mark = fit.__dict__.get("_chi2_mark")
        if mark is not None and not mark.current:
            return None
        return float(fit.__dict__[name])
    except Exception:
        return None


def _refresh_results(fit: Any) -> None:
    """Let *fit* compare its stored results with its present conditions before they are listed."""
    check = getattr(fit, "check_results", None)
    if callable(check):
        check()


def _safe_chi2(fit: Any, *, compute: bool = False) -> float | None:
    """Return the chi-squared value of *fit*, or ``None``.

    Parameters
    ----------
    fit : object
        Fit instance.
    compute : bool, optional
        Evaluate the model when no run has recorded a value. Off by default,
        so that listing fits stays free of model evaluations.
    """
    recorded = _recorded_float(fit, "_last_chi2")
    if recorded is not None:
        return recorded
    if not compute:
        return None
    try:
        return float(fit.chi2)
    except Exception:
        return None


def _safe_chi2r(fit: Any, *, compute: bool = False) -> float | None:
    """Return the reduced chi-squared value of *fit*, or ``None``.

    Parameters
    ----------
    fit : object
        Fit instance.
    compute : bool, optional
        See :func:`_safe_chi2`.
    """
    recorded = _recorded_float(fit, "_last_chi2r")
    if recorded is not None:
        return recorded
    if not compute:
        return None
    try:
        return float(fit.chi2r)
    except Exception:
        return None


def _safe_chi2r_current(fit: Any) -> float | None:
    """Return the reduced chi-squared of *fit*'s current parameters, or ``None``.

    Unlike :func:`_safe_chi2r`, never the value recorded by the last run: after
    a parameter edit that value is stale.

    Parameters
    ----------
    fit : object
        Fit instance.

    """
    try:
        value = float(fit.chi2r)
    except Exception:
        return None
    return value if value == value else None


def _safe_fit_range(fit: Any) -> list[int] | None:
    """Return ``[xmin, xmax]``, the data-point index range a fit uses, or ``None``.

    Parameters
    ----------
    fit : object
        Fit instance.

    """
    try:
        xmin, xmax = getattr(fit, "fit_range")
        return [int(xmin), int(xmax)]
    except Exception:
        return None


def _fitted_model(fit: Any) -> Any:
    """The model a run of *fit* optimises: that of all members together for a group.

    What a run reached (χ², points, free parameters) belongs to it, not to the selected member.
    """
    joint = getattr(type(fit), "_error_model", None)
    return joint(fit) if callable(joint) else getattr(fit, "model", None)


def _safe_n_points(fit: Any) -> int | None:
    """Return the number of points a run of *fit* uses, or ``None`` on failure.

    Parameters
    ----------
    fit : object
        Fit instance.

    """
    try:
        model = _fitted_model(fit)
        if model is not None:
            return int(getattr(model, "n_points", 0))
    except Exception:
        pass
    return None


def _safe_n_free(fit: Any) -> int | None:
    """Return the number of free (non-fixed) parameters, or ``None``.

    Parameters
    ----------
    fit : object
        Fit instance.

    """
    try:
        model = _fitted_model(fit)
        if model is not None:
            return int(getattr(model, "n_free", 0))
    except Exception:
        pass
    return None


def _group_names(model: Any) -> dict[int, str]:
    """Map ``id(parameter)`` to the name of the sub-group that owns it.

    A model presents its parameters through nested
    :class:`~chisurf.core.fitting.parameter.FittingParameterGroup` instances
    (``convolve``, ``generic``, ``lifetimes``, …). The flat parameter list loses
    that structure, so it is carried alongside and the link menu rebuilds the
    per-group submenus from it.
    """
    names: dict[int, str] = {}
    for group in getattr(model, "aggregated_parameters", None) or []:
        group_name = str(getattr(group, "name", "") or "")
        for p in getattr(group, "parameters_all", None) or []:
            names.setdefault(id(p), group_name)
    return names


def _smooth_prior_state(p: Any) -> dict[str, Any] | None:
    """A parameter's smooth prior as a state dict; ``None`` for none or the plain bounds (box)."""
    try:
        prior = getattr(p, "prior", None)
        state = prior.get_state() if prior is not None else None
    except Exception:  # noqa: BLE001 - a prior that cannot describe itself is shown as none
        return None
    if not isinstance(state, dict) or state.get("kind") in (None, "uniform"):
        return None
    return {k: (float(v) if isinstance(v, (int, float)) else v) for k, v in state.items()}


def _param_entry(p: Any, fit_uid: str, group_name: str = "") -> dict[str, Any]:
    """Serialise one parameter for a fit DTO."""
    return {
        "name": str(getattr(p, "name", "")),
        "uid": str(getattr(p, "unique_identifier", "") or ""),
        "group": group_name,
        "fit_uid": fit_uid,
        "value": getattr(p, "value", None),
        "fixed": bool(getattr(p, "fixed", False)),
        # Outputs are recomputed by every model update; clients must not edit them.
        "is_output": getattr(p, "is_output", False) is True,
        "bounds": getattr(p, "bounds", None),
        "bounds_on": bool(getattr(p, "bounds_on", False)),
        "is_linked": bool(getattr(p, "is_linked", False)),
        "linked_to": str(getattr(getattr(p, "link", None), "name", "") or ""),
        "prior": _smooth_prior_state(p),
        "error_estimate": getattr(p, "error_estimate", None),
    }


def _collect_param_list(fit: Any, fit_uid: str = "") -> list[dict[str, Any]]:
    """Return parameters as an ordered list (for proxy ``parameters_all``).

    A failure is logged rather than swallowed: an empty list here reads as "this
    fit has no parameters" everywhere downstream — the link menu renders it as an
    empty submenu with nothing to click — and that is indistinguishable from a
    model that could not be read at all.
    """
    model = getattr(fit, "model", None)
    if model is None:
        return []
    try:
        plist = list(getattr(model, "parameters_all", None) or [])
        groups = _group_names(model)
        structure_ids = getattr(model, "structure_parameter_ids", None)
        active_ids = set(structure_ids()) if callable(structure_ids) else None
        entries = []
        for p in plist:
            entry = _param_entry(p, fit_uid, groups.get(id(p), ""))
            # Catalogue ports remain in the DTO for topology and identity. The
            # menu can distinguish them from the equation currently displayed.
            entry["active_in_structure"] = (
                active_ids is None or getattr(p, "canonical_id", None) in active_ids
            )
            entries.append(entry)
        return entries
    except Exception:
        import chisurf.logging

        chisurf.logging.exception("could not read the parameters of fit '%s'", fit_uid or "?")
        return []


def _collect_member_list(fit: Any) -> list[dict[str, Any]]:
    """Return the member fits of a fit group, each with its own parameters.

    A :class:`~chisurf.core.fitting.fit.FitGroup` answers ``model`` with the
    *selected* member's model, so a DTO built from that alone can only ever
    describe one curve of a global fit. The members are carried separately so a
    caller can address a specific one by ``local_idx``.
    """
    grouped = getattr(fit, "grouped_fits", None)
    if not grouped:
        return []
    members: list[dict[str, Any]] = []
    try:
        selected = int(getattr(fit, "selected_fit_index", 0) or 0)
    except Exception:  # noqa: BLE001
        selected = 0
    for idx, member in enumerate(grouped):
        member_uid = str(getattr(member, "unique_identifier", "") or "")
        members.append(
            {
                "local_idx": idx,
                "uid": member_uid,
                "name": str(getattr(member, "name", "") or f"fit {idx}"),
                "dataset_name": str(getattr(getattr(member, "data", None), "name", "") or ""),
                "selected": idx == selected,
                "parameters_all": _collect_param_list(member, fit_uid=member_uid),
            }
        )
    return members


def _collect_fit_params(fit: Any) -> dict[str, dict[str, Any]]:
    """Return a dict of parameter-name → parameter properties.

    Parameters
    ----------
    fit : object
        Fit instance.

    """
    params = {}
    try:
        pdict = getattr(fit.model, "parameters_all_dict", {}) if hasattr(fit, "model") else {}
        for name, p in pdict.items():
            params[name] = {
                "value": getattr(p, "value", None),
                "fixed": bool(getattr(p, "fixed", False)),
                "bounds": getattr(p, "bounds", None),
                "bounds_on": bool(getattr(p, "bounds_on", False)),
                "linked_to": str(getattr(getattr(p, "link", None), "name", "") or ""),
                "error_estimate": getattr(p, "error_estimate", None),
            }
    except Exception:
        import chisurf.logging

        chisurf.logging.exception("could not read the parameters of a fit")
    return params
