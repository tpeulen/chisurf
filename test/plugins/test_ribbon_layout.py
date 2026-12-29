"""The ribbon as shipped: which tab, which group, which button.

The ribbon has no layout file — a plugin's manifest ``display_name`` is its
address, so moving one tool is a one-line manifest edit that nothing reviews as
a layout change. This pins the result, computed with the shipped default
settings through :func:`chisurf.core.plugin.ribbon_layout.plugin_layout`, the
function the ribbon itself builds from. A deliberate move updates ``EXPECTED``
in the same change; an accidental one fails here.
"""

from __future__ import annotations

import pathlib

import pytest
import yaml

import chisurf.plugins
from chisurf.core.plugin.ribbon_layout import (
    TAB_ORDER,
    group_records,
    ordered_tabs,
    plugin_layout,
    split_address,
)

SETTINGS = pathlib.Path(chisurf.__file__).parent / "core" / "settings" / "settings_chisurf.yaml"

#: tab → group → button labels, in ribbon order.
EXPECTED = {
    "File": {
        "Setup": ["Excitation Windows", "Menu Switch", "Settings", "Switch User"],
        "Data": [
            "BID\u2192Analysis",
            "Burst folder export",
            "Formats",
            "MFD Prepare",
            "Metadata Editor",
            "PTO Inspector",
            "Project data",
            "Split/Convert",
            "TTTR Inspector",
            "TTTR\u2192Time-Window BIDs",
            "Table Viewer",
            "Zenodo deposit",
            "\u21c4 .pto",
        ],
    },
    "Main": {
        "Help": ["AI Agent", "About ChiSurf", "Documentation"],
    },
    "Spectroscopy": {
        "Decay": [
            "Histogram-Microtime",
            "IRF Estimation",
            "Lazy Lifetime Analysis",
            "MaxEnt MEM",
            "Synthetic Decay Generator",
            "VV/VH Anisotropy Decay",
            "VV/VH G-Factor Calculator",
        ],
        "Correlation": [
            "2D-FLCS",
            "Burst-wise FCS",
            "Diffusion/Volume Calculator",
            "FCS",
            "FCS Filter Calculator",
            "Lifetime-FCS Simulator",
            "PCH",
        ],
        "Single-Molecule": [
            "ALEX Suite",
            "Burst Analysis",
            "Burst Variance",
            "FRET check",
            "Intensity trace",
            "PDA histograms",
            "Trace Browser",
            "ebFRET",
        ],
        "Kinetics": ["Hidden Markov model"],
        "Imaging": [
            "CLSM Simulator",
            "Drift Correction",
            "Image Tools",
            "PSF Determination",
            "Particle Tracking",
        ],
    },
    "Structure": {
        "Modelling": ["ChiMOL"],
        "FRET": ["Docking & Screening"],
        "Computation": ["HydroPro", "QuEst"],
        "Trajectory": [
            "Align",
            "Convert",
            "Energy Calculator",
            "FRET",
            "Join",
            "Remove Clashed",
            "Rotate/Translate",
            "Save Topol",
        ],
    },
    "Tools": {
        "Photon data": [
            "ALEX Creator",
            "Audifier",
            "Count Rate Analysis",
            "Microtime Shifter",
            "Photon Table",
        ],
        "Calculators": [
            "F-Test",
            "FCS Saturation",
            "FRET Calculator",
            "FRET Line Generator",
            "Kappa2 Distribution",
            "Light Path Simulator",
            "PSF Calculator",
            "Phasor Calculator",
            "RICS Precision",
            "Spectra Downloader",
        ],
        "Wizards": ["Anisotropy Wizard", "Batch Analysis"],
        "Views": ["Acquisition", "Global View", "ndX"],
        "System": ["Code Editor", "MMFDB Admin", "Python Terminal", "Terminal"],
        "Games": ["Breakout", "Minesweeper", "Number Quest", "Pong", "Tetris"],
    },
}


def shipped_layout() -> dict[str, dict[str, list[str]]]:
    """The layout of the built-in plugins under the shipped default settings."""
    settings = yaml.safe_load(SETTINGS.read_text(encoding="utf-8"))
    built_in = [i for i in chisurf.plugins.iter_plugins() if i.get("source") == "built-in"]
    layout = plugin_layout(built_in, settings.get("plugins", {}), experimental=False)
    return {
        tab: {
            group: [split_address(r["plugin_name"])[2] for r in records]
            for group, records in groups.items()
        }
        for tab, groups in layout.items()
    }


def test_the_shipped_ribbon_is_the_reviewed_one():
    layout = shipped_layout()
    assert layout == EXPECTED
    # Dict equality ignores order; the order of tabs and groups is part of the layout.
    assert [(t, list(g)) for t, g in layout.items()] == [(t, list(g)) for t, g in EXPECTED.items()]


def test_authored_group_order_wins_and_unknown_groups_follow():
    layout = group_records(
        [
            {"plugin_name": "Tools:Zeta:z"},
            {"plugin_name": "Tools:System:s"},
            {"plugin_name": "Tools:Photon data:p"},
        ]
    )
    assert list(layout["Tools"]) == ["Photon data", "System", "Zeta"]


def test_tabs_appear_in_the_declared_order():
    assert list(shipped_layout()) == [t for t in TAB_ORDER if t in EXPECTED]


@pytest.mark.parametrize(
    "address, expected",
    [
        ("Tab:Name", ("Tab", "Tab", "Name")),
        ("Tab:Group:Name", ("Tab", "Group", "Name")),
        # Four and more segments used to be dropped by the ribbon without a word.
        ("Tab:A:B:Name", ("Tab", "A › B", "Name")),
        ("Tab:A:B:C:Name", ("Tab", "A › B › C", "Name")),
        ("Name", ("Main", "Main", "Name")),
    ],
)
def test_an_address_of_any_depth_has_a_tab_a_group_and_a_label(address, expected):
    assert split_address(address) == expected


def test_setup_and_help_land_in_the_tabs_the_ribbon_builds():
    layout = group_records(
        [{"plugin_name": "Setup:Settings"}, {"plugin_name": "Help:Docs"}, {"plugin_name": "Zeta:X"}]
    )
    assert list(layout) == ["File", "Main", "Zeta"]
    assert list(layout["File"]) == ["Setup"] and list(layout["Main"]) == ["Help"]


def test_unknown_tabs_follow_the_domain_tabs_and_dev_is_last():
    assert ordered_tabs(["Dev", "Zeta", "Tools", "Alpha", "File"]) == [
        "File",
        "Tools",
        "Alpha",
        "Zeta",
        "Dev",
    ]


def test_the_group_named_after_its_tab_comes_first():
    layout = group_records([{"plugin_name": "T:A:x"}, {"plugin_name": "T:y"}])
    assert list(layout["T"]) == ["T", "A"]


def test_hidden_disabled_and_cli_only_plugins_have_no_button():
    infos = [
        {"plugin_name": "T:Shown"},
        {"plugin_name": "T:Hidden", "menu_hidden": True},
        {"plugin_name": "T:Broken", "manifest_id": "broken"},
        {"plugin_name": "T:Cli", "cli_only": True},
    ]
    settings = {"disabled_plugins": ["broken"], "hide_disabled_plugins": False}
    shown = lambda exp: [  # noqa: E731
        split_address(r["plugin_name"])[2]
        for r in plugin_layout(infos, settings, experimental=exp)["T"]["T"]
    ]
    assert shown(False) == ["Shown"]
    assert shown(True) == ["Broken", "Cli", "Shown"]


def test_the_order_of_the_plugin_manager_goes_before_the_name():
    infos = [{"plugin_name": f"T:{name}", "manifest_id": name.lower()} for name in ("A", "B", "C")]
    rows = plugin_layout(infos, {"plugin_order": {"b": 0, "c": 1, "a": 2}})["T"]["T"]
    assert [r["manifest_id"] for r in rows] == ["b", "c", "a"]


def test_imaging_subgroups_follow_the_existing_spectroscopy_methods():
    """Deep method addresses remain intact inside the folded domain tab."""
    layout = group_records(
        [
            {"plugin_name": "Spectroscopy:Imaging:Simulate:Generator"},
            {"plugin_name": "Spectroscopy:Imaging:Lifetime:Pixel MLE"},
            {"plugin_name": "Spectroscopy:Correlation:FCS"},
            {"plugin_name": "Spectroscopy:Imaging:Tools:Browser"},
            {"plugin_name": "Spectroscopy:Decay:IRF Estimation"},
            {"plugin_name": "Spectroscopy:Imaging:Image Tools"},
        ]
    )
    assert list(layout) == ["Spectroscopy"]
    assert list(layout["Spectroscopy"]) == [
        "Decay",
        "Correlation",
        "Imaging",
        "Imaging › Lifetime",
        "Imaging › Tools",
        "Imaging › Simulate",
    ]
    assert (
        split_address(layout["Spectroscopy"]["Imaging › Lifetime"][0]["plugin_name"])[2]
        == "Pixel MLE"
    )
