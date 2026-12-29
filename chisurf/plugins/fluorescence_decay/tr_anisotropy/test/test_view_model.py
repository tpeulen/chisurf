"""Headless tests for the anisotropy view-model + view spec (no window)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from chisurf.plugins.fluorescence_decay.tr_anisotropy.gui.view_model import AnisotropyViewModel

SPEC = json.loads(
    (Path(__file__).parents[1] / "gui" / "anisotropy.view.json").read_text(encoding="utf-8")
)


@pytest.fixture(autouse=True)
def hermetic_settings(tmp_path, monkeypatch):
    """The view-model stores the corrections in the settings folder: keep it out of the user's ``~/.chisurf``."""
    import chisurf.core.settings as settings

    monkeypatch.setattr(settings, "chisurf_settings_path", tmp_path / "settings", raising=False)
    (tmp_path / "settings").mkdir()


def test_the_wizard_has_its_six_steps():
    (wizard,) = SPEC["wizard"]["sections"]
    assert [s["title"] for s in wizard["steps"]] == [
        "Welcome",
        "Data",
        "Normalize IRF",
        "Corrections",
        "Components",
        "Finish",
    ]


def test_every_reference_resolves_on_the_model():
    from chisurf.plugins.fluorescence_decay.tr_anisotropy.gui.model import AnisotropyWindowModel

    model = AnisotropyWindowModel()

    def walk(sections):
        for section in sections:
            yield section
            yield from walk(section.get("sections", []))

    # The two spectra tables are drawn over their own small models.
    own = {"lifetime", "rotation"}
    for name, panel in SPEC["panels"].items():
        if name in own:
            continue
        for section in walk(panel["sections"]):
            if section.get("attr"):
                assert hasattr(model, section["attr"]), section["attr"]


def test_corrections_are_float_properties():
    vm = AnisotropyViewModel()
    vm.g_factor = 1.5
    vm.l1 = 0.11
    vm.l2 = 0.22
    assert vm.g_factor == 1.5
    assert vm._corrections["l1"] == 0.11


def test_apply_region_without_data_is_safe():
    vm = AnisotropyViewModel()
    # no curves loaded → should not raise, corrected IRFs stay None
    vm.apply_region(10, 20)
    assert vm.data["irf_vv_bg_norm"] is None


def test_components_ready_flag():
    vm = AnisotropyViewModel()
    assert vm.components_ready  # defaults have components
    vm.lifetime_spectrum = []
    assert not vm.components_ready


def test_info_sources_return_strings():
    vm = AnisotropyViewModel()
    assert "<" in vm.welcome_html()
    assert "<" in vm.data_html()
    assert "<" in vm.finish_html()


def test_plot_series_empty_without_data():
    assert AnisotropyViewModel().plot_series() == []
