"""The formats window: one dock per task, each a view spec over its model. Files dropped on the
window go to the dock that takes them (today: decay import)."""

from __future__ import annotations

import json
from pathlib import Path

from emtk import im
from emtk.app import ImApp
from emtk.docking import DockManager, Region
from emtk.view_form import FormState, draw_sections

from chisurf.core.plugin.workspace_input import spec_for, with_workspace_input
from chisurf.plugins.emtk_layout import window_size

from .decays import DecaysModel

HERE = Path(__file__).parent


class FormatsApp(ImApp):
    def __init__(self) -> None:
        self.decays = DecaysModel()
        spec = json.loads((HERE / "decays.view.json").read_text(encoding="utf-8"))
        self.window_size = window_size(spec, (1250, 820))
        manifest = json.loads((HERE.parent / "manifest.json").read_text(encoding="utf-8"))
        found = spec_for(manifest, kind="decay")
        if found is not None:
            spec = with_workspace_input(spec, found[1])
        self.decay_sections = spec["sections"]
        self.form = FormState()
        self.decays.workspace_input_app = self
        self.docks = DockManager(Region("decays"))
        self.docks.add_window("decays", "Decay import", self.draw_decays, dock="decays")
        super().__init__(self.render, continuous=True)

    @property
    def model(self) -> DecaysModel:
        return self.decays

    def render(self) -> None:
        vp = im.get_main_viewport()
        self.form.rects.clear()
        self.docks.draw((*vp.pos, *vp.size))

    def draw_decays(self, box) -> None:
        draw_sections(self.decay_sections, self.decays, self.form, titles=True)

    def on_files_dropped(self, paths) -> bool:
        return self.decays.add_paths([str(p) for p in paths or ()])

    def add_paths(self, paths) -> bool:
        return self.decays.add_paths(paths)

    def export_settings(self) -> dict:
        m = self.decays
        return {"decays": {"setup_name": m.setup_name, "layout": m.layout, "dt_ns": m.dt_ns,
                           "info_path": m.info_path}}

    def restore_settings(self, settings: dict) -> None:
        s = (settings or {}).get("decays") or {}
        for key in ("layout", "dt_ns", "info_path"):
            if key in s:
                setattr(self.decays, key, s[key])
        if s.get("setup_name") in self.decays.setups:
            self.decays.setup_name = s["setup_name"]


def receive_decays(app: FormatsApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``decays``): the picked decays' files are added."""
    from chisurf.core.plugin.workspace_input import read_address

    addresses = payload.get("decays")
    addresses = [addresses] if isinstance(addresses, str) else list(addresses or [])
    paths = [p for p in (read_address(a) for a in addresses) if Path(p).is_file()]
    if not paths:
        raise ValueError("none of the picked decays is a file")
    app.decays.add_paths(paths)


def create_app() -> FormatsApp:
    return FormatsApp()


make_app = create_app
