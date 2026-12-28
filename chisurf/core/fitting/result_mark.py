"""Whether a stored result still describes the fit it is stored on.

An error bar, a support-plane scan, a sampled chain and the recorded chi2 are
kept after the run that made them. Each holds only for the *conditions* of that
run: the data, the fit range and mask, the noise model, the instrument response
and the other curves of the model, its settings and structure, and which
parameters were free, fixed, linked, bounded or given a prior. Change one of
them and the stored number describes a fit that is no longer on the screen.

:func:`conditions_digest` names the conditions of a fit. A :class:`ResultMark`
is handed to every result a run leaves; :meth:`chisurf.core.fitting.fit.Fit.check_results`
compares it with the conditions as they are now. A result whose mark does not
hold is not reported. It is kept, so going back to the old conditions (undo, the
old range typed again) shows it again.

Two marks exist per run, because two kinds of result exist:

* the **conditions** mark, for a scan or a chain: a statement about the whole
  posterior, true whatever value a parameter shows at the moment;
* the **solution** mark, for error bars and the recorded chi2: they belong to
  the fitted values as well, so typing another value ends them.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Iterable

import numpy as np

__all__ = ["ResultMark", "conditions_digest", "solution_digest"]


class ResultMark:
    """Shared by the results of one run; :attr:`current` says whether they still hold.

    Parameters
    ----------
    parts : iterable of ResultMark, optional
        The marks of the fits a joint result rests on (a group's members, a
        global fit's local fits). A joint result holds while all of them do.
    """

    __slots__ = ("valid", "parts", "__weakref__")

    def __init__(self, parts: Iterable[ResultMark] = ()) -> None:
        self.valid = True
        self.parts = tuple(parts)

    @property
    def current(self) -> bool:
        """Whether the conditions of the run are the conditions now."""
        return self.valid and all(part.current for part in self.parts)


def _feed(digest, value: Any) -> None:
    """Add *value* to *digest*: arrays by content, anything else by its text."""
    if value is None:
        digest.update(b"\0none")
        return
    if isinstance(value, np.ndarray) and value.dtype != object:
        digest.update(str(value.shape).encode())
        digest.update(np.ascontiguousarray(value).tobytes())
        return
    if isinstance(value, dict):
        for key in sorted(value, key=str):
            digest.update(str(key).encode())
            _feed(digest, value[key])
        return
    try:
        text = json.dumps(value, sort_keys=True, default=str)
    except (TypeError, ValueError):
        text = repr(value)
    digest.update(text.encode())


def _feed_curve(digest, curve: Any) -> None:
    """Add the arrays of a dataset or curve."""
    if curve is None:
        digest.update(b"\0none")
        return
    for name in ("x", "y", "ey"):
        try:
            values = np.asarray(getattr(curve, name, None), dtype=float)
        except (TypeError, ValueError):
            continue
        _feed(digest, values)


def _model_settings(model: Any) -> Any:
    """What a model is set to, without its parameters and stored numbers."""
    state = getattr(model, "get_state", None)
    try:
        settings = dict(state()) if callable(state) else {}
    except Exception:  # noqa: BLE001 - a model that cannot describe itself has no settings to compare
        settings = {}
    # Values, errors and identities are not settings; the parameters are read below.
    for key in (
        "parameters",
        "values",
        "native_graph_identity",
        "value_port_uids",
        "source_value_port_uids",
        "locked",
        "released",
    ):
        settings.pop(key, None)
    return settings


def _feed_parameters(digest, model: Any) -> None:
    """Add the role of every parameter, and the value of those held at one."""
    own = {id(p) for p in getattr(model, "parameters_all", None) or ()}
    for parameter in getattr(model, "parameters_all", None) or ():
        if getattr(parameter, "is_output", False):
            continue
        fixed = bool(getattr(parameter, "fixed", False))
        link = getattr(parameter, "link", None) if getattr(parameter, "is_linked", False) else None
        role: list[Any] = [str(getattr(parameter, "name", "")), fixed]
        if link is not None:
            # A master in another fit is a number given from outside.
            role += ["link", str(getattr(link, "unique_identifier", ""))]
            if id(link) not in own:
                role.append(repr(float(parameter.value)))
        elif fixed:
            role.append(repr(float(parameter.value)))
        if getattr(parameter, "bounds_on", False):
            role += [repr(float(parameter.lb)), repr(float(parameter.ub))]
        prior = getattr(parameter, "prior", None)
        if prior is not None:
            describe = getattr(prior, "get_state", None) or getattr(prior, "to_dict", None)
            role.append(describe() if callable(describe) else repr(prior))
        _feed(digest, role)


def _feed_sources(digest, model: Any, seen: frozenset[int] = frozenset()) -> None:
    """Add what *model* reads from other models: their settings and the values of their parameters."""
    seen = seen | {id(model)}
    for source in getattr(model, "source_models", None) or ():
        if isinstance(source, np.ndarray):
            _feed(digest, source)
        elif id(source) not in seen:
            _feed(digest, [type(source).__name__, str(getattr(source, "structure", "") or "")])
            _feed(digest, _model_settings(source))
            for parameter in getattr(source, "parameters_all", None) or ():
                if not getattr(parameter, "is_output", False):
                    _feed(digest, [str(parameter.name), f"{float(parameter.value):.12g}"])
            _feed_sources(digest, source, seen)


def conditions_digest(fit: Any) -> str:
    """Name the conditions a result of *fit* rests on.

    Two calls agree exactly when the data, the range, the mask, the noise model,
    the curves and settings of the model and the role of every parameter agree.
    The values of the free parameters are left out: they are the result. Those of the
    models this one computes from are given from outside and are in.
    """
    digest = hashlib.blake2b(digest_size=16)
    _feed_curve(digest, getattr(fit, "data", None))
    _feed(digest, [int(getattr(fit, "xmin", 0) or 0), int(getattr(fit, "xmax", 0) or 0)])
    mask = getattr(fit, "mask", None)
    _feed(digest, None if mask is None else np.asarray(mask, dtype=float))
    _feed(digest, str(getattr(fit, "noise_model", "")))
    model = getattr(fit, "model", None)
    if model is not None:
        _feed(digest, [type(model).__name__, str(getattr(model, "structure", "") or "")])
        func = getattr(model, "func", None)
        _feed(digest, func if isinstance(func, str) else None)
        _feed(digest, _model_settings(model))
        _feed_curve(digest, getattr(getattr(model, "convolve", None), "_irf", None))
        _feed_curve(digest, getattr(getattr(model, "generic", None), "background_curve", None))
        _feed_parameters(digest, model)
        _feed_sources(digest, model)
    return digest.hexdigest()


def solution_digest(model: Any) -> str:
    """Name the values the free parameters of *model* have now."""
    try:
        values = np.asarray(model.parameter_values, dtype=float)
    except Exception:  # noqa: BLE001 - a model without a parameter vector has no solution to compare
        return ""
    # Twelve digits: a value written back through a formula is still the same value.
    return hashlib.blake2b(
        " ".join(f"{v:.12g}" for v in values.ravel()).encode(), digest_size=16
    ).hexdigest()
