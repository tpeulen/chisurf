"""App-wide translation seam.

ChiSurf's user-facing text lives in two places: the data-driven ``*.view.json``
(AutoForm) and ``manifest.json`` plugin specs parsed under :mod:`chisurf.core`,
and ``i18n.tr(...)`` calls in the window code. Every *data-driven* string goes
through :func:`tr`, so the whole interface is translated from one place.

:func:`tr` asks the toolkit's :mod:`emtk.i18n` under the ``"chisurf"`` domain, with
``chisurf/gui/i18n/*.ts`` registered as that domain's catalogues. The language is read
from the ChiSurf settings under ``gui.language`` (a two-letter code such as ``"en"`` or
``"de"``); ``"en"`` is the source language and needs no catalogue.

Examples
--------
>>> from chisurf.core.support import i18n
>>> i18n.tr("Convolution")            # the default English setting
'Convolution'
"""

from __future__ import annotations

import typing

#: Default UI language (the canonical source language; needs no catalogue).
DEFAULT_LOCALE = "en"

#: Translation context used for every data-driven ChiSurf string. Keeping a
#: single context keeps the extractor and the ``.ts`` catalogue flat and simple.
DEFAULT_CONTEXT = "chisurf"

#: The :mod:`emtk.i18n` domain ChiSurf's catalogues are registered under.
DOMAIN = "chisurf"


@typing.overload
def tr(text: str, context: str = ...) -> str: ...


@typing.overload
def tr(text: None, context: str = ...) -> None: ...


def tr(text: str | None, context: str = DEFAULT_CONTEXT) -> str | None:
    """Translate ``text`` through :mod:`emtk.i18n`.

    Empty/``None`` values pass straight through so call sites can wrap optional
    fields unconditionally. Any exception falls back to the source text
    — a missing translation must never break the UI.

    Parameters
    ----------
    text
        The canonical (English) source string, or ``None``/``""``.
    context
        Translation context; defaults to :data:`DEFAULT_CONTEXT`.

    Returns
    -------
    str or None
        The translated string, or the input unchanged.
    """
    if not text:
        return text
    try:
        return (_registered_toolkit or _toolkit()).tr(text, context=context, domain=DOMAIN)
    except Exception:
        return text


_registered = False
#: :mod:`emtk.i18n` once :func:`register_catalogues` ran (a label is translated every frame:
#: the seam then costs one lookup, not an import and a registration check).
_registered_toolkit = None


def catalogue_directory():
    """Return the directory of ChiSurf's ``chisurf_<code>.ts`` catalogues."""
    import pathlib

    return pathlib.Path(__file__).resolve().parents[2] / "gui" / "i18n"


def register_catalogues():
    """Register ChiSurf's catalogues and language setting with :mod:`emtk.i18n`.

    Idempotent. The catalogues are parsed lazily by the toolkit,
    one language at a time; ``gui.language`` becomes the toolkit's default
    language (an explicit ``emtk.i18n.set_language`` or ``EMTK_LANG`` wins).
    Returns the :mod:`emtk.i18n` module.
    """
    global _registered
    from emtk import i18n as toolkit

    if not _registered:
        toolkit.add_catalogue(DOMAIN, catalogue_directory())
        toolkit.set_language_provider(get_locale)
        if toolkit.default_domain() is None:
            toolkit.set_default_domain(DOMAIN)
        _registered = True
    global _registered_toolkit
    _registered_toolkit = toolkit
    return toolkit


def _toolkit():
    """Return :mod:`emtk.i18n` with ChiSurf's catalogues registered."""
    return register_catalogues()


def get_locale() -> str:
    """Return the configured UI language code (``gui.language``, default ``en``).

    Reads the ChiSurf settings YAML lazily so importing this module stays cheap.
    Any failure falls back to :data:`DEFAULT_LOCALE`.
    """
    try:
        from chisurf.core.settings import cs_settings

        gui = cs_settings.get("gui", {}) if hasattr(cs_settings, "get") else {}
        code = str((gui or {}).get("language", DEFAULT_LOCALE) or DEFAULT_LOCALE).strip()
        return code or DEFAULT_LOCALE
    except Exception:
        return DEFAULT_LOCALE


def set_locale(code: str) -> None:
    """Persist the UI language code to the ChiSurf settings (``gui.language``).

    The change takes effect on the next GUI start (the translator is installed
    once at startup). Silently ignores persistence failures.
    """
    try:
        # Import from the submodule (not the settings package __init__) to avoid
        # touching a file other agent instances may be editing in this shared tree.
        from chisurf.core.settings.settings_utils import set_language

        set_language(str(code).strip() or DEFAULT_LOCALE)
    except Exception:
        pass
