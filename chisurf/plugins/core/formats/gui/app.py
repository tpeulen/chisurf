"""The formats window: one dock per task -- curve import, and the burst-folder import (setup,
results, log). Files dropped on the window go to the curve import; a legacy burst folder handed
over by the shell's drop goes to the burst-folder import."""

from __future__ import annotations

import json
from pathlib import Path

from emtk import im
from emtk.app import ImApp
from emtk.docking import DockManager, Region
from emtk.view_form import FormState, draw_sections

from chisurf.core.plugin.workspace_input import spec_for, with_workspace_input
from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
from chisurf.emtk.idle import RestsWhenIdle
from chisurf.plugins.emtk_layout import action_button, window_size

from .curves import CurvesModel

HERE = Path(__file__).parent


class FormatsApp(RestsWhenIdle, ImApp):
    def __init__(self) -> None:
        self.curves = CurvesModel()
        spec = json.loads((HERE / "curves.view.json").read_text(encoding="utf-8"))
        self.window_size = window_size(spec, (1250, 820))
        manifest = json.loads((HERE.parent / "manifest.json").read_text(encoding="utf-8"))
        found = spec_for(manifest)
        if found is not None:
            spec = with_workspace_input(spec, found[1])
        self.curve_sections = spec["sections"]
        self.form = FormState()
        self.item_rects: dict[str, tuple] = {}
        self.curves.workspace_input_app = self
        from chisurf.plugins.core.formats.burst_folders.gui.app import (
            create_app as burst_folders_app,
        )

        self.burst_folders = burst_folders_app()
        self.docks = DockManager(Region("main"), name="formats")
        self.docks.add_window("curves", "Curve import", self.draw_curves, dock="main")
        self.docks.add_window(
            "burst_setup", "Burst folder", self.burst_folders.draw_setup, dock="main"
        )
        self.docks.add_window(
            "burst_results", "Burst folder: results", self.burst_folders.draw_results, dock="main"
        )
        self.docks.add_window(
            "burst_log", "Burst folder: log", self.burst_folders.draw_log, dock="main"
        )
        self.docks.focus("curves")
        self.help_window = EmTkHelpWindow(
            title="Formats — Help", resource=HERE / "help.md", owner=self
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "guide.json",
            owner=self,
            wait_for_controls=True,
            get_target_rect=lambda name: self.item_rects.get(name) or self.form.rects.get(name),
        )
        self.form.on_used = self.tour.notify_used
        super().__init__(self.render)

    @property
    def model(self) -> CurvesModel:
        return self.curves

    def render(self) -> None:
        self.burst_folders.poll()
        vp = im.get_main_viewport()
        self.form.rects.clear()
        box = (*vp.pos, *vp.size)
        self.docks.draw(box)
        self.burst_folders.draw_overlays(box)
        # one help window and one tour per tool; only an opened one draws anything
        for tool in (self, self.burst_folders):
            tool.help_window.draw(box)
            tool.tour.draw(*vp.size)

    def draw_curves(self, box) -> None:
        if action_button("guide"):
            self.tour.start()
        im.same_line()
        if action_button("help"):
            self.help_window.show()
        im.same_line()
        if action_button("example"):
            self.load_example()
        self.item_rects["load_example"] = im.get_item_rect()
        im.separator()
        draw_sections(self.curve_sections, self.curves, self.form, titles=True)

    def load_example(self) -> None:
        self.curves.load_example()
        self.tour.notify_used("load_example")

    def add_paths(self, paths) -> bool:
        return self.curves.add_paths([str(p) for p in paths or ()])

    def export_settings(self) -> dict:
        m = self.curves
        return {
            "curves": {
                "setup_name": m.setup_name,
                "layout": m.layout,
                "dx": m.dx,
                "info_path": m.info_path,
            },
            "burst_folders": self.burst_folders.export_settings(),
        }

    def restore_settings(self, settings: dict) -> None:
        s = (settings or {}).get("curves") or {}
        for key in ("layout", "dx", "info_path"):
            if key in s:
                setattr(self.curves, key, s[key])
        if s.get("setup_name") in self.curves.setups:
            self.curves.setup_name = s["setup_name"]
        self.burst_folders.restore_settings((settings or {}).get("burst_folders") or {})

    def close(self) -> None:
        self.burst_folders.close()


def receive_curves(app: FormatsApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``curves``): the picked or dropped curves' files are
    added; ``setups`` (setup files dropped with them) set the setup first."""
    from chisurf.core.plugin.workspace_input import read_address

    def files(key):
        value = payload.get(key)
        values = [value] if isinstance(value, str) else list(value or [])
        return [p for p in (read_address(v) for v in values) if Path(p).is_file()]

    for setup in files("setups"):
        app.curves.read_info_file(setup)
    paths = files("curves")
    if payload.get("curves") and not paths:
        raise ValueError("none of the picked curves is a file")
    if paths:  # none given: the Curves dock opens empty (a tool asking for a curve set)
        app.curves.add_paths(paths)


def receive_burst_folder(app: FormatsApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``legacy_folder``): a legacy burstwise folder dropped
    on ChiSurf; it is scanned in the burst-folder dock (its TTTR files found through the .mti)."""
    from chisurf.plugins.core.formats.burst_folders.gui.app import receive_folder

    receive_folder(app.burst_folders, payload)
    app.docks.focus("burst_setup")


def create_app() -> FormatsApp:
    return FormatsApp()


make_app = create_app
