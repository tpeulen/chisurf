"""One row per fitting model, read from the experiment registry.

``Experiment.model_classes`` is filled when the experiments are registered, so
:func:`collect_model_rows` registers them first.

Rows are keyed by ``module.qualname``: a display name is not unique
(``ParseFCSModel`` and ``ParsePCFModel`` are both called ``Parse-Model``). The
*setting* is keyed by display name, which is what the model list matches, so a
shared name switches off every model that has it: :attr:`ModelRow.shares_name_with`
names them.
"""

from __future__ import annotations

import pathlib
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ModelRow:
    """Everything the manager shows about one fitting model."""

    key: str
    name: str
    experiment: str
    experiment_label: str
    module: str
    qualname: str
    doc: str
    #: Path declared by ``view_spec_file``, if the class declares one.
    view_spec: str = ""
    #: Whether that declared spec actually resolves on disk.
    view_spec_ok: bool = False
    disabled: bool = False
    #: Other models sharing this display name -- disabling hits all of them.
    shares_name_with: list[str] = field(default_factory=list)

    def as_record(self) -> dict[str, Any]:
        """The row as a flat table record."""
        return {
            "key": self.key,
            "name": self.name,
            "experiment": self.experiment_label,
            "status": "disabled" if self.disabled else "enabled",
            "spec": self.spec_text(),
            "module": self.module,
            "shared": ", ".join(self.shares_name_with),
        }

    def spec_text(self) -> str:
        """How this model's parameter UI is described."""
        if not self.view_spec:
            return "none"
        return "ok" if self.view_spec_ok else "missing file"


def _view_spec_of(model_class) -> tuple[str, bool]:
    """The declared ``view_spec_file`` and whether it resolves."""
    declaring = next(
        (
            c
            for c in getattr(model_class, "__mro__", ())
            if "view_spec_file" in c.__dict__ and c.__dict__["view_spec_file"]
        ),
        None,
    )
    if declaring is None:
        return "", False
    spec = str(declaring.__dict__["view_spec_file"])
    try:
        import importlib

        module = importlib.import_module(declaring.__module__)
        if module.__file__ is None:  # a namespace package has no folder to resolve against
            return spec, False
        base = pathlib.Path(module.__file__).parent
    except Exception:
        return spec, False
    return spec, (base / spec).is_file()


def collect_model_rows(
    experiments: dict[str, Any] | None = None,
    *,
    disabled: list[str] | None = None,
    ensure_registered: bool = True,
) -> list[ModelRow]:
    """Build one :class:`ModelRow` per registered model.

    Parameters
    ----------
    experiments : dict, optional
        ``{key: Experiment}``. Defaults to the live registry.
    disabled : list of str, optional
        Display names from ``plugins.disabled_models``.
    ensure_registered : bool, optional
        Run the headless registration first when the registry looks empty.
        A session without a window lists its models this way.

    """
    if experiments is None:
        import chisurf.core.experiments as experiments_module

        if ensure_registered:
            # Forced: a plugin that registers one model of its own (acquisition does) makes the registry
            # non-empty without it being complete, and the manager would then list only that one.
            # Registration is idempotent, so running it again only adds what is missing.
            try:
                from chisurf.core.experiments.bootstrap import (
                    ensure_experiments_registered,
                )

                ensure_experiments_registered(force=True)
            except Exception:  # pragma: no cover - registration is best-effort
                pass
        experiments = experiments_module.types

    off = {str(x) for x in (disabled or [])}
    rows: list[ModelRow] = []
    for exp_key, experiment in experiments.items():
        label = getattr(experiment, "name", "") or exp_key
        for model_class in getattr(experiment, "model_classes", []) or []:
            name = str(getattr(model_class, "name", "") or model_class.__name__)
            spec, spec_ok = _view_spec_of(model_class)
            rows.append(
                ModelRow(
                    key=f"{model_class.__module__}.{model_class.__qualname__}",
                    name=name,
                    experiment=exp_key,
                    experiment_label=str(label),
                    module=model_class.__module__,
                    qualname=model_class.__qualname__,
                    doc=(model_class.__doc__ or "").strip(),
                    view_spec=spec,
                    view_spec_ok=spec_ok,
                    disabled=name in off,
                )
            )

    by_name: dict[str, list[ModelRow]] = {}
    for row in rows:
        by_name.setdefault(row.name, []).append(row)
    for name, group in by_name.items():
        if len(group) > 1:
            for row in group:
                row.shares_name_with = sorted(
                    f"{other.experiment_label}" for other in group if other is not row
                )
    return rows
