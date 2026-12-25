"""What the remaining fits keep when a fit is removed.

A parameter of one fit may follow a parameter of another, and a model may compute from the models
of other fits. Taking only the fit out of the list left those pointing at an object no session
holds: from then on the project could not be recorded, saved or autosaved ("dangling parameter
link").
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def _members(fit: Any) -> list[Any]:
    return list(getattr(fit, "grouped_fits", None) or [fit])


def _models(fits: Iterable[Any]) -> list[Any]:
    """Every model of *fits*: one per member, and a group's own global model."""
    found: list[Any] = []
    for fit in fits:
        owners = _members(fit)
        models = [getattr(member, "model", None) for member in owners]
        if owners != [fit]:
            models.append(getattr(fit, "_model", None))
        for model in models:
            if model is not None and not any(model is known for known in found):
                found.append(model)
    return found


def _parameters(model: Any) -> list[Any]:
    return list(getattr(model, "parameters_all", None) or []) + list(
        getattr(model, "global_parameters_all", None) or []
    )


def users_of(removed: Iterable[Any], kept: Iterable[Any]) -> list[str]:
    """Names of the *kept* fits whose model computes from a model of *removed* and cannot do
    without it (a mixture of fits; a global fit only loses the member)."""
    gone = {id(model) for model in _models(removed)}
    names = []
    for fit in kept:
        for model in _models([fit]):
            references = getattr(model, "get_model_references", None)
            if not callable(references) or hasattr(model, "remove_local_fit"):
                continue
            if any(id(source) in gone for inputs in references().values() for source in inputs):
                names.append(str(getattr(fit, "name", "")))
                break
    return names


def detach(removed: Iterable[Any], kept: Iterable[Any]) -> int:
    """Take *removed* out of the global fits of *kept*, and end the links into it.

    A freed parameter keeps the value it had. One that followed a removed parameter which itself
    followed another follows that one from now on.

    Returns
    -------
    int
        Number of parameters whose link was changed.
    """
    removed, kept = list(removed), list(kept)
    gone_members = {id(member) for fit in removed for member in _members(fit)}
    gone_members |= {id(fit) for fit in removed}
    gone = {id(p) for model in _models(removed) for p in _parameters(model)}
    changed = 0
    for model in _models(kept):
        if hasattr(model, "remove_local_fit"):
            for index in reversed(range(len(model.fits))):
                if id(model.fits[index]) in gone_members:
                    model.remove_local_fit(index)
        for parameter in _parameters(model):
            target = getattr(parameter, "link", None)
            if target is None or id(target) not in gone:
                continue
            value = parameter.value
            while target is not None and id(target) in gone:
                target = getattr(target, "link", None)
            parameter.link = None
            if target is None:
                parameter.value = value
            else:
                parameter.link = target
            changed += 1
    return changed
