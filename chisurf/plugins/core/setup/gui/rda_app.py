"""The FRET distance axis, hosted by ChiSurf Settings."""

from emtk import im
from emtk.app import ImApp
from emtk.view_form import FormState, draw_sections

from chisurf.emtk.fit_docks import load_view
from chisurf.emtk.shell_session import RdaAxisForm
from chisurf.plugins.emtk_layout import LabelColumn, labelled


class RdaSettingsApp(ImApp):
    window_title = "FRET distance axis"
    window_size = (600, 340)

    def __init__(self):
        self.model = RdaAxisForm(on_saved=self._update_fits)
        self.form = FormState()
        self.sections = load_view("fret_rda_axis")["sections"]
        self.labels = LabelColumn()
        super().__init__(self.render, continuous=False)

    @staticmethod
    def _update_fits():
        from chisurf.core.api import ChiSurfAPI

        api = ChiSurfAPI(mode="local")
        for row in api.list_fits() or []:
            api.fit_update(fit_uid=str(row.get("uid", "")))

    def render(self):
        viewport = im.get_main_viewport()
        im.begin(self.window_title, (*viewport.pos, *viewport.size))
        x, y = viewport.pos
        width, height = viewport.size
        im.begin_child((x + 10, y + 6, max(1, width - 20), max(1, height - 12)))
        if not self.labels.ready:
            self.labels.measure([field["label"] for field in labelled(self.sections)])
            self.labels.pad(self.sections)
        draw_sections(self.sections, self.model, self.form)
        if self.model.saved is not None:
            im.text_wrapped("Axis saved." if self.model.saved else "Could not save the axis.")
        im.end_child()
        im.end()

    def export_settings(self) -> dict:
        """Which sections are folded (the axis itself lives in the settings file)."""
        return {"folds": dict(self.form.folds)}

    def restore_settings(self, settings: dict) -> None:
        """Restore :meth:`export_settings`."""
        folds = settings.get("folds", {}) if isinstance(settings, dict) else {}
        if isinstance(folds, dict):
            self.form.folds.update({str(k): bool(v) for k, v in folds.items()})

    def close(self):
        """No external resources are held."""


def make_app():
    return RdaSettingsApp()
