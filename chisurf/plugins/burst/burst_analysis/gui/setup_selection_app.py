"""Step 0 of the burst workflow, *Setup Selection*: the shared detector-setup editor, drawn with emtk.

The step is :class:`chisurf.emtk.channel_definition.ChannelDefinitionWidget` -- the same one-page editor the
Setup: Channel Definition tool, the FCS channel presets and the burst tools embed (setup row with Save / Rename /
Delete, TTTR reading routine, PIE windows, detectors with the polarisation switch, LUT handling, optical setup, the
micro-time decay preview) -- under a strip with this step's Guide and Help. It opens the last used setup when it
starts. The workflow reads the chosen setup through :meth:`BurstSetupSelectionApp.selected_setup_name` /
:meth:`selected_setup_data`, and is told of every change by ``on_changed``.

This replaced a 2178-line hand-written duplicate of that editor. Nothing here imports Qt.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from emtk import im
from emtk.i18n import tr
from emtk.view_form import FormState, draw_form, draw_sections
from emtk.widgets.view_spec import load_view_spec

from chisurf.core.setup_channel_definition import ChannelDefinition, copy_setup
from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
from chisurf.emtk.setup_step import SetupStepApp

HERE = Path(__file__).resolve().parent

#: The background a host paints before the first frame.
WINDOW_BG = (30, 32, 38, 255)

TITLE = "Detector setup"


class BurstSetupSelectionApp(SetupStepApp):
    """The detector setup of a burst workflow: the shared editor plus Guide / Help / Proceed.

    Parameters
    ----------
    settings : dict, optional
        A working definition to start from (default: the last used setup of the store).
    model : ChannelDefinition, optional
        The definition and its store (default: built from *settings*).
    on_changed : callable, optional
        Called with the complete definition after every selection or edit.
    on_proceed : callable, optional
        Called by the *Proceed* button (the workflow hub moves on); its label and tooltip are
        :attr:`PROCEED_LABEL` / :attr:`PROCEED_TIP`, so a hub with other step names says where it goes.
    autoload : bool
        List the stored setups (and open the last used one) on the first frame.
    """

    PROCEED_LABEL = "Proceed to Data Selection"
    PROCEED_TIP = "Go on to 1. Data Selection with this setup."

    def __init__(
        self,
        settings: dict | None = None,
        *,
        model: ChannelDefinition | None = None,
        on_changed: Callable[[dict], None] | None = None,
        on_proceed: Callable[[], None] | None = None,
        autoload: bool = True,
    ) -> None:
        self._on_changed = on_changed
        self.on_photons_dropped = None
        #: Loads the workflow's example (the hub sets it); without one the button is not drawn.
        self.on_load_example: Callable[[], None] | None = None
        self.on_proceed = on_proceed
        self.open_last_used = settings is None and (
            model is None or not model.data.get("detectors")
        )
        super().__init__(
            model=model or ChannelDefinition(settings), on_changed=self._changed, autoload=autoload
        )
        self.strip = load_view_spec(str(HERE / "setup_selection_strip.view.json"))["sections"]
        self.start_sections = load_view_spec(str(HERE / "setup_selection_start.view.json"))[
            "sections"
        ]
        self.start_form = FormState()
        self.help_window = EmTkHelpWindow(
            title="Setup Selection - Help",
            resource=HERE / "setup_selection_help.md",
            owner=self,
            size=(660.0, 480.0),
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "setup_selection_guide.json",
            owner=self,
            wait_for_controls=True,
            get_target_rect=lambda key: self.item_rects.get(key),
        )
        self.page.on_used = self.tour.notify_used
        self.strip_form = FormState(on_used=self.tour.notify_used)
        # The Input section: a detector setup of the Datasets workspace (a ``setup`` row).
        from chisurf.plugins.burst.workspace_io import NamedWorkspaceInput, input_spec

        self.setup_input = NamedWorkspaceInput("burst_analysis", "setup", app=self)
        self.setup_input.workspace_input_on_used = self.tour.notify_used
        self.setup_input_spec = input_spec(
            HERE.parent / "manifest.json", "setup", title="Setup from the workspace"
        )
        self.setup_input_form = FormState()

    # -- the workflow's view of the step ------------------------------------------------------------------- #
    def _changed(self, settings: dict) -> None:
        if callable(self._on_changed):
            self._on_changed(settings)

    def selected_setup_name(self) -> str:
        """Name of the setup on the page ('' for an unsaved working definition)."""
        return str(self.model.current_name or "")

    def selected_setup_data(self) -> dict[str, Any]:
        """The complete working definition (windows, detectors, reading, LUTs, optical setup)."""
        return self.model.get_settings()

    def get_settings(self) -> dict[str, Any]:
        """The working definition: the selected setup's detectors and windows."""
        return self.selected_setup_data()

    def refresh_setups(self) -> list[str]:
        """Re-read the store; the stored setup names."""
        return self.model.refresh_setups()

    def select_setup(self, name: str) -> bool:
        """Show the stored setup *name*; ``False`` when the store has none of that name."""
        if not name or name == self.selected_setup_name():
            return bool(name)
        try:
            self.page.select_setup(name)
        except ValueError:
            return False
        # a setup chosen by the workflow wins over "open the last used one"; the stored setups are
        # still listed on the first frame, so every one of them stays selectable
        self.open_last_used = False
        return True

    def load_data_into_tables(self, settings: dict) -> None:
        """Show the workflow's setup here: select it by name, else show its definition as a working copy."""
        settings = settings or {}
        name = str(settings.get("setup_name") or "")
        if name and self.select_setup(name):
            return
        if settings.get("detectors") or settings.get("windows"):
            self.page.load_definition(copy_setup(settings))
            self.open_last_used = False

    # -- frame --------------------------------------------------------------------------------------------- #
    def _render(self) -> None:
        if self.autoload:
            self.autoload = False
            self.page.toolbar.reload_async(open_last=self.open_last_used)
        self.page.toolbar.poll()
        super()._render()
        vp = im.get_main_viewport()
        box = (float(vp.pos[0]), float(vp.pos[1]), float(vp.size[0]), float(vp.size[1]))
        self.help_window.draw(box)
        self.tour.draw(*vp.size)

    #: The workflow's Simple / Advanced mode (standalone: everything).
    advanced = True
    #: What Simple leaves out of the page: setup management, the reading routine, the LUTs, the
    #: JSON / LUT / light-path tools and the page's own help (the hub has Help).
    SIMPLE_HIDDEN = (
        "setup_actions",
        "tttr_reading",
        "lut",
        "definition_tools",
        "help",
        "add_inputs",
        "detector_actions",  # no Add / Calc G / Delete: the setup is shown, not edited
    )

    def set_advanced(self, advanced: bool) -> None:
        """Simple: pick a setup and see its detectors. Advanced: edit and manage it all."""
        self.advanced = bool(advanced)
        for key in self.SIMPLE_HIDDEN:
            if advanced:
                self.page.visibility.pop(key, None)
            else:
                self.page.visibility[key] = False

    def _draw_window(self, box: Any = None) -> None:
        if not self.has_detectors():
            draw_sections(self.start_sections, self, self.start_form)
            self.item_rects.update({f"start.{k}": v for k, v in self.start_form.rects.items()})
            im.separator()
        if not self.advanced:
            # Simple: no Guide / Help / Proceed (the hub's), no setup from the workspace; and the
            # page (a choice and a table) only once it has a setup to choose or to show
            if self.has_detectors() or self.model.setups or self.page.toolbar.loading:
                SetupStepApp._draw_window(self, box)
            return
        # in a workflow Help, Guide and the way on (Next) are the hub's: the setup's name remains
        strip = self.strip
        if getattr(self, "workflow_step", False):
            strip = [section for section in strip if section.get("type") != "button_row"]
        self.strip_form.rects.clear()
        draw_sections(strip, self, self.strip_form)
        self.item_rects.update(self.strip_form.rects)
        self.setup_input_form.rects.clear()
        draw_form(self.setup_input_spec, self.setup_input, self.setup_input_form)
        self.item_rects.update(self.setup_input_form.rects)
        super()._draw_window(box)

    def take_setup(self, path: str) -> bool:
        """Load the detector setup file *path* (a workspace ``setup`` row) into the editor."""
        return bool(self.page.files_dropped([str(path)]))

    def files_dropped(self, paths):
        """Accept measurement files at setup and queue them for Data Selection."""
        from .data_selection_app import _EXTENSIONS, expand_paths

        paths = list(paths)
        measurements = [
            p for p in expand_paths(paths) if p.suffix.lower().lstrip(".") in _EXTENSIONS
        ]
        if measurements and callable(self.on_photons_dropped):
            self.on_photons_dropped(measurements)
            self.page.files_dropped([str(measurements[0])])
            return True
        return super().files_dropped(paths)

    on_files_dropped = files_dropped

    def start_guide(self):
        """Start the existing workflow setup guide."""
        self.tour.start()

    def show_help(self):
        """Open the existing setup reference."""
        self.help_window.show()

    def proceed(self):
        """Advance only after the user presses the declared Proceed action."""
        if callable(self.on_proceed):
            self.on_proceed()

    def has_detectors(self) -> bool:
        """Whether a setup is open: the first steps are shown until then."""
        return bool(self.model.data.get("detectors"))

    def choose_files(self):
        """First step without a setup: on to the files, whose first one proposes it."""
        self.proceed()

    def start_example(self):
        """First step without data: the workflow's example."""
        if callable(self.on_load_example):
            self.on_load_example()

    def proceed_label(self):
        """Keep the caller's existing next-step label."""
        return tr(self.PROCEED_LABEL)

    def setup_status(self):
        """Display the current shared definition's name."""
        return tr("Setup: {name}").format(name=self.selected_setup_name() or tr("Unsaved"))

    def enabled(self, name):
        """Proceed requires a detector and a real next-step callback."""
        if name == "proceed":
            return self.has_detectors() and callable(self.on_proceed)
        if name == "choose_files":
            return callable(self.on_proceed)
        if name == "start_example":
            return callable(self.on_load_example)
        return True

    # -- host input / persistence -------------------------------------------------------------------------- #
    def export_settings(self) -> dict[str, Any]:
        return {
            "setup_name": self.selected_setup_name(),
            "channel_definition": self.model.get_settings(),
            "page": self.page.export_state(),
        }

    def restore_settings(self, state: dict[str, Any] | None) -> None:
        state = state or {}
        self.page.restore_state(state.get("page"))
        if not self.select_setup(str(state.get("setup_name") or "")) and isinstance(
            state.get("channel_definition"), dict
        ):
            self.page.load_definition(state["channel_definition"])
            self.open_last_used = False

    def close(self) -> None:
        self.page.close()


def make_app(**kwargs: Any) -> BurstSetupSelectionApp:
    """The setup step alone."""
    from chisurf.emtk.i18n import install

    install()
    return BurstSetupSelectionApp(**kwargs)


__all__ = ["BurstSetupSelectionApp", "TITLE", "WINDOW_BG", "make_app"]
