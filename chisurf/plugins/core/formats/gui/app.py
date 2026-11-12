"""The formats window: one dock per task, each a view spec over its model. Files dropped on the
window go to the dock that takes them (today: curve import)."""

from __future__ import annotations

import json
from pathlib import Path

from emtk import im
from emtk.app import ImApp
from emtk.docking import DockManager, Region
from emtk.view_form import FormState, draw_sections

from chisurf.core.plugin.workspace_input import spec_for, with_workspace_input
from chisurf.plugins.emtk_layout import window_size

from .curves import CurvesModel

HERE = Path(__file__).parent


class FormatsApp(ImApp):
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
        self.curves.workspace_input_app = self
        self.docks = DockManager(Region("curves"))
        self.docks.add_window("curves", "Curve import", self.draw_curves, dock="curves")
        super().__init__(self.render, continuous=True)

    @property
    def model(self) -> CurvesModel:
        return self.curves

    def render(self) -> None:
        vp = im.get_main_viewport()
        self.form.rects.clear()
        self.docks.draw((*vp.pos, *vp.size))

    def draw_curves(self, box) -> None:
        draw_sections(self.curve_sections, self.curves, self.form, titles=True)

    def on_files_dropped(self, paths) -> bool:
        return self.curves.add_paths([str(p) for p in paths or ()])

    def add_paths(self, paths) -> bool:
        return self.curves.add_paths(paths)

    def export_settings(self) -> dict:
        m = self.curves
        return {"curves": {"setup_name": m.setup_name, "layout": m.layout, "dx": m.dx,
                           "info_path": m.info_path}}

    def restore_settings(self, settings: dict) -> None:
        s = (settings or {}).get("curves") or {}
        for key in ("layout", "dx", "info_path"):
            if key in s:
                setattr(self.curves, key, s[key])
        if s.get("setup_name") in self.curves.setups:
            self.curves.setup_name = s["setup_name"]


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
    if not paths:
        raise ValueError("none of the picked curves is a file")
    app.curves.add_paths(paths)


def create_app() -> FormatsApp:
    return FormatsApp()


make_app = create_app
