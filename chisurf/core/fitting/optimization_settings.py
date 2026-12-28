"""The sampling and optimiser settings a fit run is configured by, as an editable form model.

Shared by every fit and written to the *user* settings: which sampler and its
own knobs, how the chains are stored, the run lengths and the optimiser
tolerances. Nothing here is a list of fields written down by hand -- the
samplers advertise their settings (:func:`chisurf.core.fitting.sample.sampler_settings`)
and the optimiser its own. The form is an AutoForm view spec; the Qt shell
shows it as a dialog behind the fit controller's ⚙, the emtk shell draws the
same spec natively (:mod:`chisurf.emtk.fit_controls`).
"""

from __future__ import annotations

import typing

#: Help for the run settings that are not any one sampler's to describe.
_RUN_SETTING_HELP = {
    "steps": "Steps per walker or chain. The diagnostics report whether it was enough.",
    "n_runs": (
        "Independent runs. Their disagreement is the R-hat that says whether the "
        "chain converged, so more than one is the point."
    ),
    "substeps": "Steps between progress reports, cancellation checks and partial saves.",
}

#: Chain storage formats offered in the sampling panel. Kept in step with
#: :data:`chisurf.core.fitting.fit.CHAIN_FORMATS`; the labels say what the
#: choice costs, since that is the whole reason it exists.
CHAIN_FORMAT_LABELS = {
    "er4": "Text (.er4)",
    "hdf5": "HDF5 (.h5)",
}


class OptimizationSettingsModel:
    """AutoForm view-model for the sampling and optimiser settings.

    Nothing here is a list of fields written down by hand. The samplers
    advertise what they take (:func:`chisurf.core.fitting.sample.sampler_settings`,
    derived from their signatures and docstrings), the chain formats come from
    :data:`chisurf.core.fitting.fit.CHAIN_FORMATS`, and the optimiser section is
    built from the settings that exist. A sampler that grows a knob grows it
    here; one that renames a parameter cannot leave a dead control behind.

    The values are written to the *user* settings on accept: these are what a
    run is configured by, and a dialog that changed them for the session only
    would misreport what the next run does.
    """

    def __init__(self, settings: dict | None = None):
        import chisurf as cs

        source = settings if settings is not None else cs.core.settings.cs_settings
        self._sampling = dict(source.get("optimization", {}).get("sampling", {}))
        self._leastsq = dict(source.get("optimization", {}).get("leastsq", {}))
        self._rebuild: typing.Callable[[], None] | None = None

        # Each sampler's own knobs are kept under its name, so switching from
        # one to another and back does not lose what was set, and no sampler is
        # ever handed a setting that belongs to a different one.
        self._per_sampler = dict(self._sampling.pop("samplers", {}) or {})
        self.method = cs.core.fitting.sample.resolve_sampler(
            self._sampling.get("method", "blocked")
        )
        self.chain_format = str(self._sampling.get("chain_format", "er4"))
        self._apply_sampler_defaults()
        for key, value in self._sampling.items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                setattr(self, f"sampling_{key}", value)
        for section in cs.core.fitting.sample.optimizer_settings():
            key = section["attr"]
            value = self._leastsq.get(key)
            if value is None:
                value = (
                    False
                    if section["type"] == "toggle"
                    else (0.0 if section.get("kind") == "float" else 0)
                )
            setattr(self, f"leastsq_{key}", value)

    # -- what the samplers advertise --------------------------------------

    def _sampler_sections(self) -> list:
        """Return the view sections of the currently selected sampler."""
        import chisurf as cs

        return cs.core.fitting.sample.sampler_settings(self.method)

    def _apply_sampler_defaults(self) -> None:
        """Give every advertised setting a value: configured, or its default.

        0 stands for a setting the sampler chooses itself
        (:func:`chisurf.core.fitting.sample.given_settings`).
        """
        configured = dict(self._per_sampler.get(self.method, {}))
        self._shown_sampler = self.method
        for section in self._sampler_sections():
            attr = section["attr"]
            if attr in configured:
                setattr(self, attr, configured[attr])
            elif attr in self._sampling:
                setattr(self, attr, self._sampling[attr])
            else:
                setattr(self, attr, section.get("default", 0))

    def _remember_sampler_settings(self) -> None:
        """Keep what is on screen under the sampler it belongs to.

        That is the sampler the values were shown for: after a change of the selector
        :attr:`method` names the new one already.
        """
        import chisurf as cs

        sample = cs.core.fitting.sample
        name = self._shown_sampler
        values = {}
        for section in sample.sampler_settings(name):
            attr = section["attr"]
            if hasattr(self, attr):
                values[attr] = getattr(self, attr)
        self._per_sampler[name] = sample.given_settings(name, values)

    def sampler_options(self):
        """Return the advertised samplers as ``(name, label)`` pairs."""
        import chisurf as cs

        return cs.core.fitting.sample.sampler_choices()

    def chain_format_options(self):
        """Return the chain formats as ``(name, label)`` pairs."""
        import chisurf as cs

        return [
            (name, CHAIN_FORMAT_LABELS.get(name, f"{name} ({suffix})"))
            for name, suffix in cs.core.fitting.fit.CHAIN_FORMATS.items()
        ]

    def sampler_changed(self) -> None:
        """Rebuild the form so the new sampler's settings are the ones shown."""
        self._remember_sampler_settings()
        self._apply_sampler_defaults()
        if self._rebuild is not None:
            self._rebuild()

    def set_rebuild_callback(self, callback) -> None:
        """Let the host rebuild the form when the sampler changes.

        Parameters
        ----------
        callback : callable
            Called with no arguments.
        """
        self._rebuild = callback

    # -- AutoForm plumbing -------------------------------------------------

    def view_spec(self):
        """Build the settings view from what the samplers and settings offer.

        Returns
        -------
        chisurf.core.dataspec.ViewSpec
            A spec with one panel for the sampler and its own settings, and one
            for the optimiser settings that exist.
        """
        from chisurf.core.dataspec import load_view_spec

        return load_view_spec(self.view_dict())

    def view_dict(self) -> dict:
        """The settings view as a plain ``view.json`` dict (what :meth:`view_spec` parses).

        Returns
        -------
        dict
            ``{"sections": [sampler, run, optimiser]}``.
        """
        import chisurf as cs

        sampler = {
            "type": "panel",
            "title": "Sampler",
            "collapsible": False,
            "n_col": 2,
            "sections": [
                {
                    "type": "choice",
                    "attr": "method",
                    "label": "Sampler",
                    "options_source": "sampler_options",
                    "call": "sampler_changed",
                    "description": cs.core.fitting.sample.SAMPLERS[self.method]["description"],
                },
                {
                    "type": "choice",
                    "attr": "chain_format",
                    "label": "Chains",
                    "options_source": "chain_format_options",
                    "description": "How the chains are stored. Text reads anywhere; "
                    "HDF5 is a compressed table about four times "
                    "smaller. Both open in nDXplorer.",
                },
            ]
            + self._sampler_sections(),
        }
        advertised = {section["attr"] for section in self._sampler_sections()}
        run = {
            "type": "panel",
            "title": "Run",
            "collapsible": False,
            "n_col": 2,
            "sections": [
                {
                    "type": "value",
                    "attr": f"sampling_{key}",
                    "kind": "int"
                    if isinstance(value, int) and not isinstance(value, bool)
                    else "float",
                    "label": cs.core.fitting.sample.setting_label(key),
                    "decimals": 4,
                    "description": _RUN_SETTING_HELP.get(key, f"Sampling setting '{key}'."),
                }
                for key, value in sorted(self._sampling.items())
                if key not in advertised
                and key not in ("method", "chain_format")
                and isinstance(value, (int, float))
                and not isinstance(value, bool)
            ],
        }
        # The optimiser advertises its settings the way the samplers do, so a
        # tolerance that ships as 0 is still a float field, and a boolean is a
        # toggle instead of being carried through invisibly (RF-783).
        optimiser_sections = []
        for section in cs.core.fitting.sample.optimizer_settings():
            section = dict(section)
            section["attr"] = f"leastsq_{section['attr']}"
            optimiser_sections.append(section)
        optimiser = {
            "type": "panel",
            "title": "Optimiser",
            "collapsible": False,
            "n_col": 2,
            "sections": optimiser_sections,
        }
        return {"sections": [sampler, run, optimiser]}

    # -- what comes back out ----------------------------------------------

    def sampling_settings(self) -> dict:
        """Return the sampling settings as they now stand."""
        self._remember_sampler_settings()
        values: dict[str, typing.Any] = {
            "method": str(self.method),
            "chain_format": str(self.chain_format),
        }
        for key in self._sampling:
            if hasattr(self, f"sampling_{key}"):
                values[key] = getattr(self, f"sampling_{key}")
        values["samplers"] = {name: dict(settings) for name, settings in self._per_sampler.items()}
        return values

    def leastsq_settings(self) -> dict:
        """Return the optimiser settings as they now stand."""
        import chisurf as cs

        keys = {section["attr"] for section in cs.core.fitting.sample.optimizer_settings()}
        keys |= set(self._leastsq)
        return {
            key: getattr(self, f"leastsq_{key}")
            for key in sorted(keys)
            if hasattr(self, f"leastsq_{key}")
        }

    def apply(self) -> bool:
        """Write the settings to the session and to the user settings file.

        Returns
        -------
        bool
            Whether the settings file was written. The session is updated
            either way, so a read-only settings folder costs persistence, not
            the run the user is about to start.
        """
        import chisurf as cs
        from chisurf.core.settings.settings_utils import set_optimization_settings

        sampling, leastsq = self.sampling_settings(), self.leastsq_settings()
        try:
            optimization = cs.core.settings.cs_settings.setdefault("optimization", {})
            optimization.setdefault("sampling", {}).update(sampling)
            optimization.setdefault("leastsq", {}).update(leastsq)
        except Exception:
            cs.logging.exception("could not apply the settings to this session")
            return False
        return bool(set_optimization_settings(sampling=sampling, leastsq=leastsq))


__all__ = ["CHAIN_FORMAT_LABELS", "OptimizationSettingsModel"]
