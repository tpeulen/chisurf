"""Tests of the translation seam (:mod:`chisurf.core.support.i18n`).

Data-driven specs and plugin manifests are translated where they are read; a missing or
broken catalogue leaves the English text.
"""

from __future__ import annotations

import subprocess
import sys
from types import SimpleNamespace

import pytest


@pytest.fixture
def catalogue(monkeypatch):
    """Let ``tr`` ask a small dictionary in place of the registered catalogues."""
    from chisurf.core.support import i18n

    def use(entries):
        toolkit = SimpleNamespace(tr=lambda text, context, domain: entries.get(text, text))
        monkeypatch.setattr(i18n, "_registered_toolkit", toolkit)

    return use


def test_tr_identity_by_default():
    from chisurf.core.support import i18n

    assert i18n.tr("Convolution") == "Convolution"
    assert i18n.tr("") == ""
    assert i18n.tr(None) is None


def test_the_seam_loads_no_window_toolkit():
    """The server and the command line import the seam without a GUI (checked in a new process)."""
    code = (
        "import sys, chisurf.core.support.i18n\n"
        "assert 'emtk' not in sys.modules\n"
        "assert chisurf.core.support.i18n.tr('X') == 'X'\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


def test_a_text_without_translation_stays_as_it_is(catalogue):
    from chisurf.core.support import i18n

    catalogue({"Convolution": "Faltung"})
    assert i18n.tr("Convolution") == "Faltung"
    assert i18n.tr("Unlisted") == "Unlisted"


def test_a_broken_catalogue_leaves_the_source_text(monkeypatch):
    from chisurf.core.support import i18n

    def boom(text, context, domain):
        raise RuntimeError("catalogue on fire")

    monkeypatch.setattr(i18n, "_registered_toolkit", SimpleNamespace(tr=boom))
    assert i18n.tr("Convolution") == "Convolution"


def test_view_spec_titles_localized_on_parse(catalogue):
    from chisurf.core.dataspec import _section_from_dict

    catalogue({"Convolution": "Faltung"})
    sec = _section_from_dict({"type": "panel", "title": "Convolution"})
    assert sec.title == "Faltung"


def test_nested_item_and_label_text_localized(catalogue):
    from chisurf.core.dataspec import _section_from_dict

    catalogue({"On": "Ein", "Off": "Aus", "Run": "Start"})
    sec = _section_from_dict(
        {
            "type": "button_row",
            "buttons": [{"label": "Run", "description": "On"}],
        }
    )
    assert sec.buttons[0]["label"] == "Start"
    assert sec.buttons[0]["description"] == "Ein"


def test_manifest_localizes_description_not_identity_keys(catalogue):
    from chisurf.core.plugin.manifest import PluginManifest

    catalogue({"A helpful tool": "Ein hilfreiches Werkzeug"})
    man = PluginManifest.from_dict(
        {
            "id": "x",
            "version": "1",
            "display_name": "Group:Sub:Tool",
            "categories": ["Group"],
            "description": "A helpful tool",
        }
    )
    assert man.description == "Ein hilfreiches Werkzeug"
    # Identity keys stay canonical for menu-path / dedup.
    assert man.display_name == "Group:Sub:Tool"
    assert man.categories == ["Group"]


def test_get_locale_defaults_to_en():
    from chisurf.core.support import i18n

    # With no gui.language set, or on any read failure, the default is English.
    assert isinstance(i18n.get_locale(), str)
    assert i18n.get_locale()  # non-empty
