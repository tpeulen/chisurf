"""The Burst Variance Analysis (BVA) tool, drawn with emtk.

An immediate-mode emtk application (:class:`BurstBvaApp`) over
:class:`~.view_model.BvaViewModel`:
- Left pane: the Input section (the workspace's burst runs), actions (Run, Restart, Stop), tabbed settings
  (BVA Settings and Channel Definitions), and status.
- Right pane: BVA 2D plot with static line, scatter bursts, and profile mean ± std error.

Runs toolkit-free in a desktop window (:mod:`emtk.native`), or in a WebGPU browser page (:mod:`emtk.web`).
"""

import json
from pathlib import Path
from typing import Any, Callable

import numpy as np
from emtk import im, implot, style
from emtk.app import ImApp
from emtk.i18n import tr
from emtk.im_core import get_current_context
from emtk.view_form import FormState, draw_form, draw_sections
from tttrlib import ranges_from_inclusive, ranges_to_inclusive

from chisurf.core.fluorescence.burst.streams import FULL_MICRO_TIME
from chisurf.core.plugin.workspace_input import (
    WorkspaceInputMixin,
    input_section,
    read_address,
    spec_for,
)
from chisurf.emtk.advanced import advanced_mode
from chisurf.emtk.display_units import ScaledParameters
from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
from chisurf.plugins.emtk_layout import (
    action_caption,
    action_tooltip,
    button_row,
    icon_label,
    window_size,
)

from .view_model import BvaViewModel

PLUGIN = Path(__file__).resolve().parents[1]
#: The excitation-window check under the Input section (an AutoForm spec of its own).
CHECK_SPEC = Path(__file__).resolve().with_name("windows_check.view.json")

__all__ = ["BurstBvaApp", "BurstBvaGui", "WINDOW_BG", "receive_bursts"]

WINDOW_BG = (30, 32, 38, 255)
ACCENT_BLUE = (31, 119, 180, 255)
ACCENT_GRAY = (158, 158, 158, 255)
ACCENT_RED = (214, 39, 40, 255)


#: The analysis parameters as spin fields: typed values commit on Enter, the
#: arrows step, the bounds are the Qt tool's spin ranges (applied on commit).
PARAM_SECTIONS = [
    {
        "type": "toggle",
        "attr": "slice_by_photons",
        "label": "Slice by photons",
        "call": "on_param_edited",
        "description": "On: slices of a fixed number of photons of the two streams (the trailing "
        "partial slice is dropped). Off: windows of a fixed time.",
    },
    {
        "type": "value",
        "attr": "window_length",
        "label": "Min window length:",
        "kind": "float",
        "style": "spin",
        "minimum": 0.1,
        "maximum": 10000.0,
        "decimals": 2,
        "suffix": " ms",
        "call": "on_param_edited",
        "description": "Minimum window length used to slice bursts into photon subsets "
        "(kept in seconds, shown in ms).",
    },
    {
        "type": "value",
        "attr": "photons_per_slice",
        "label": "Photons per slice:",
        "kind": "int",
        "style": "spin",
        "minimum": 1,
        "maximum": 500,
        "call": "on_param_edited",
        "description": "Number of photons per slice when splitting bursts for the variance analysis.",
    },
    {
        "type": "value",
        "attr": "quantile",
        "label": "Static bound:",
        "kind": "float",
        "style": "spin",
        "minimum": 0.5,
        "maximum": 0.9999,
        "decimals": 4,
        "step": 0.005,
        "call": "on_param_edited",
        "description": "A burst is dynamic (BVA Class 0, red) when its SD is above this quantile of "
        "static simulations with its own slice photon numbers and proximity ratio. The red line "
        "is the mean scatter of a static molecule, which about half of all static bursts exceed.",
    },
    {
        "type": "toggle",
        "attr": "fold_alternation",
        "label": "Fold ALEX alternation",
        "call": "on_param_edited",
        "description": "\u00b5s-ALEX data: time windows on the folded clock, the two laser half-periods "
        "overlaid, so a window samples donor-excitation time only (its length stays in real "
        "time). Photon slices are unaffected; no effect on PIE/TCSPC data.",
    },
]
BINS_SECTIONS = [
    {
        "type": "value",
        "attr": "bins_x",
        "label": "Bins X:",
        "kind": "int",
        "style": "spin",
        "minimum": 10,
        "maximum": 500,
        "call": "on_bins_edited",
        "description": "Number of histogram bins along the mean proximity-ratio axis.",
    },
    {
        "type": "value",
        "attr": "bins_y",
        "label": "Bins Y:",
        "kind": "int",
        "style": "spin",
        "minimum": 10,
        "maximum": 500,
        "call": "on_bins_edited",
        "description": "Number of histogram bins along the standard-deviation axis.",
    },
]


class _Input(WorkspaceInputMixin):
    """The Input section's model: the workspace's burst runs, a pick handed to :func:`receive_bursts`."""

    workspace_input_plugin = "burst_bva"


def _input_spec() -> dict:
    """The generated Input section of the manifest's ``accepts[].from_workspace``."""
    found = spec_for(json.loads((PLUGIN / "manifest.json").read_text(encoding="utf-8")))
    return {"sections": [input_section(found[1])]} if found else {"sections": []}


class BurstBvaGui:
    """The immediate-mode GUI logic and rendering for BVA."""

    INVALID_RANGES = "Invalid microtime range; use increasing start:end pairs."

    def __init__(
        self,
        model: BvaViewModel | None = None,
        on_run: Callable[[], None] | None = None,
        on_restart: Callable[[], None] | None = None,
        on_stop: Callable[[], None] | None = None,
        on_clear: Callable[[], None] | None = None,
        on_save: Callable[[], None] | None = None,
        on_save_settings: Callable[[], None] | None = None,
        on_guide: Callable[[], None] | None = None,
        on_help: Callable[[], None] | None = None,
    ) -> None:
        self.model = model if model is not None else BvaViewModel()
        self.on_run = on_run
        self.on_restart = on_restart
        self.on_stop = on_stop
        self.on_clear = on_clear
        self.on_save = on_save
        self.on_save_settings = on_save_settings
        self.on_guide = on_guide
        self.on_help = on_help

        self.region_rect: list[float] = [0.2, 0.05, 0.8, 0.35]
        self.selected_settings_tab = "BVA Settings"
        #: The spin fields of the parameters (view-form: typed + arrows + Enter).
        self.param_form = FormState(on_used=self.track)
        #: The Input section: which burst run of the workspace BVA reads.
        self.input = _Input()
        self.input.workspace_input_on_used = lambda name: self.track(name)
        self.input_spec = _input_spec()
        self.input_form = FormState(on_used=self.track)
        self._microtime_text: dict[str, str] = {}
        #: The excitation-window check under the Input section (declared in windows_check.view.json).
        self.check_sections = json.loads(CHECK_SPEC.read_text(encoding="utf-8"))["sections"]
        self.check_form = FormState(on_used=self.track)
        #: The shared detector editor (``chisurf.emtk.channel_definition``) and the detectors picked from it.
        self.editor: Any = None
        self.donor_detector = ""
        self.acceptor_detector = ""
        self._syncing = False
        self._seen_editor: tuple | None = None
        self.item_rects: dict[str, tuple[float, float, float, float]] = {}
        self.on_used: Callable[[str], None] | None = None
        help_resource = Path(__file__).parent / "help.md"
        guide_resource = Path(__file__).parent / "guide.json"
        self.help_window = EmTkHelpWindow(
            title="Burst Variance Analysis (BVA) — Help & Reference",
            resource=help_resource,
            owner=self.model,
            on_start_guide=self.start_guide,
            size=(700.0, 520.0),
        )
        self.tour = EmTkGuidedTour(
            steps=guide_resource,
            get_target_rect=lambda k: self.item_rects.get(k),
            owner=self.model,
            wait_for_controls=True,
        )
        self.on_used = self.tour.notify_used  # the Folder and Run steps wait for their control
        self.model.add_observer(self._on_model_event)

    def remember(self, name: str, rect: tuple[float, float, float, float] | None = None) -> None:
        r = rect if rect is not None else im.get_item_rect()
        if r is not None:
            self.item_rects[name] = tuple(r)

    def start_guide(self) -> None:
        """Start the in-EMTK guided tour."""
        self.tour.start()

    def show_help(self) -> None:
        """Show the in-EMTK help window."""
        self.help_window.show()

    def _on_model_event(self, event: str) -> None:
        hosted = self.editor is not None and getattr(self.editor, "hosted", False)
        if event == "detector_settings" and self.editor is not None and not self._syncing:
            if hosted:
                # In a pipeline the editor is the hub's: the workflow's setup is the
                # authority, this step never writes its own definition back into it.
                return
            self._syncing = True  # a workflow hand-off: the editor shows what the model now holds
            try:
                self.editor.load_definition(self._editor_settings())
            finally:
                self._syncing = False
            self._sync_pair(self.editor.model.get_settings(), assign=False)

    # ── the shared detector editor and the FRET pair picked from it ──────
    def _editor_settings(self) -> dict:
        """The definition the editor starts from: the model's donor and acceptor detectors and file type."""
        detectors = {}
        for role in ("donor", "acceptor"):
            detectors[role] = {
                "chs": list(getattr(self.model, f"{role}_channels")),
                # the model holds BVA's inclusive ranges, the editor setup gates [start, stop)
                "micro_time_ranges": ranges_from_inclusive(
                    getattr(self.model, f"{role}_micro_time_ranges")
                ),
                "g_factor": 1.0,
                "l1": 0.0,
                "l2": 0.0,
            }
        return {
            "windows": {},
            "detectors": detectors,
            "tttr_reading": {
                "file_type": self.model.file_type,
                "macro_time_resolution": 0.0,
                "micro_time_resolution": 0.0,
                "micro_time_binning": 1,
            },
        }

    def attach_editor(self, host_app: Any) -> None:
        """Create the shared detector editor (the Qt tool's Channels tab) and list the saved setups."""
        from chisurf.core.setup_channel_definition import ChannelDefinition
        from chisurf.emtk.channel_definition import ChannelDefinitionWidget

        self.editor = ChannelDefinitionWidget(
            model=ChannelDefinition(self._editor_settings()),
            on_changed=self._editor_changed,
            host_app=host_app,
        )
        self.editor.on_used = self.track
        self.editor.toolbar.reload(open_last=False)
        settings = self.editor.model.get_settings()
        self._seen_editor = (
            json.dumps(settings.get("detectors"), sort_keys=True, default=str),
            (settings.get("tttr_reading") or {}).get("file_type"),
        )
        self.donor_detector, self.acceptor_detector = self._default_pair(
            list(settings["detectors"])
        )

    @staticmethod
    def _default_pair(names: list[str]) -> tuple[str, str]:
        """The donor and acceptor among *names*: by their role (G|G, R|G or a donor/acceptor name),
        else the first two."""
        from chisurf.core.fluorescence.detector_names import detector_of_role

        donor = detector_of_role(names, "donor") or ""
        acceptor = detector_of_role(names, "acceptor") or ""
        donor = donor or (names[0] if names else "")
        acceptor = acceptor or next((n for n in names if n != donor), donor)
        return donor, acceptor

    def _editor_changed(self, settings: dict) -> None:
        """A detector, window or setup of the editor changed: refresh the pair choices and the model."""
        if self._syncing:
            return
        # An event that carries no change of detectors or file type must not overwrite routing typed by hand.
        seen = (
            json.dumps((settings or {}).get("detectors"), sort_keys=True, default=str),
            ((settings or {}).get("tttr_reading") or {}).get("file_type"),
        )
        changed, self._seen_editor = seen != self._seen_editor, seen
        self._sync_pair(settings, assign=changed)

    def _sync_pair(self, settings: dict, assign: bool) -> None:
        """Keep the chosen donor/acceptor detectors valid for *settings*; push them into the model when *assign*."""
        names = list((settings or {}).get("detectors") or {})
        default_donor, default_acceptor = self._default_pair(names)
        if self.donor_detector not in names:
            self.donor_detector = default_donor
        if self.acceptor_detector not in names:
            self.acceptor_detector = default_acceptor
        if assign:
            self._assign_pair(settings)

    def _assign_pair(self, settings: dict) -> None:
        """Take the picked detectors' channels and micro-time gates, and the file type, into the model."""
        detectors = (settings or {}).get("detectors") or {}
        from tttrlib import setup_micro_time_resolution

        width = setup_micro_time_resolution(settings)
        self.model.micro_time_resolution_ps = width * 1e12 if width else None
        self.model.setup_detectors = {str(k): dict(v) for k, v in detectors.items()}
        self.model.pair_names = (
            self.donor_detector or "donor",
            self.acceptor_detector or "acceptor",
        )
        for role, name in (("donor", self.donor_detector), ("acceptor", self.acceptor_detector)):
            det = detectors.get(name)
            if det is None:
                continue
            chs = ",".join(str(c) for c in det.get("chs", []))
            ranges = ranges_to_inclusive(det.get("micro_time_ranges")) or [FULL_MICRO_TIME]
            setattr(self.model, f"{role}_channels_text", chs)
            setattr(self.model, f"{role}_micro_time_ranges", ranges)
            self._microtime_text.pop(role, None)
        file_type = ((settings or {}).get("tttr_reading") or {}).get("file_type")
        if file_type and file_type != "auto" and file_type != self.model.file_type:
            self.model.set_file_type(file_type)
        self.model.notify("channel")

    def track(self, name: str) -> None:
        """Record usage of a named control."""
        if callable(self.on_used):
            self.on_used(name)

    def draw(self, w: float = 0.0, h: float = 0.0) -> None:
        """Draw the BVA GUI into (w, h) display pixels."""
        im.dock_space_over_viewport(1)

        vp = im.get_main_viewport()
        vw, vh = vp.size
        width = float(w or vw or 800.0)
        height = float(h or vh or 600.0)

        left_w = min(max(340.0, width * 0.34), 440.0)
        right_w = max(width - left_w - 12.0, 200.0)

        # ── Left pane: Controls & Settings (Dockable) ───────────────────
        im.set_next_window_pos((4.0, 4.0), im.Cond.ALWAYS)
        im.set_next_window_size((left_w, height - 8.0), im.Cond.ALWAYS)
        if im.begin("BVA Controls"):
            self._draw_action_buttons()
            im.spacing()
            self._draw_input()
            im.spacing()
            self._draw_windows_check()

            # The settings tabs scroll inside the pane: an emtk window has no scrollbar, and the channel
            # and detector editors are taller than the window.
            im.begin_child("bva_settings_body")
            if im.begin_tab_bar("bva_settings_tabs"):
                opened = im.begin_tab_item("BVA Settings")
                im.set_item_tooltip(
                    tr("Adjust analysis and display parameters.")
                )  # selected or not
                if opened:
                    self.selected_settings_tab = "BVA Settings"
                    self.remember("BVA Settings")
                    self._draw_bva_parameters()
                    im.end_tab_item()
                else:
                    self.remember("BVA Settings")

                # In the pipeline the setup comes from the pipeline's Setup Selection
                # step: the hosted editor shows which one, editing happens there.
                # The raw channel controls are advanced (off by default).
                hosted = self.editor is not None and getattr(self.editor, "hosted", False)
                if advanced_mode() or not hosted:
                    opened = im.begin_tab_item("Detectors")
                    im.set_item_tooltip(
                        tr(
                            "The detector setup this analysis uses. In the pipeline it is "
                            "the one Setup Selection chose."
                        )
                    )
                    if opened:
                        self.selected_settings_tab = "Detectors"
                        self.remember("Detectors")
                        if self.editor is not None:
                            self.editor.draw()
                            self.item_rects.update(
                                {f"detectors.{k}": v for k, v in self.editor.item_rects.items()}
                            )
                        im.end_tab_item()
                    else:
                        self.remember("Detectors")
                if advanced_mode():
                    opened = im.begin_tab_item("Channel Definitions")
                    im.set_item_tooltip(tr("Set detector routing and microtime gates."))
                    if opened:
                        self.selected_settings_tab = "Channel Definitions"
                        self.remember("Channel Definitions")
                        self._draw_channel_definitions()
                        im.end_tab_item()
                    else:
                        self.remember("Channel Definitions")
                im.end_tab_bar()

            im.spacing()
            self._draw_status()
            im.end_child()
            self.remember("controls", (4.0, 4.0, left_w, height - 8.0))

        im.end()

        # ── Right pane: Plot (Dockable) ──────────────────────────────────
        plots_x = left_w + 8.0
        im.set_next_window_pos((plots_x, 4.0), im.Cond.ALWAYS)
        im.set_next_window_size((right_w, height - 8.0), im.Cond.ALWAYS)
        if im.begin("BVA Plot Window"):
            if im.begin_tab_bar("bva_plot_tabs"):
                opened = im.begin_tab_item("Plot")
                im.set_item_tooltip(
                    tr(
                        "Std of the proximity ratio per burst against its mean, with the static line."
                    )
                )
                if opened:
                    self.remember("Plot")
                    avail_w, avail_h = im.get_content_region_avail()
                    avail_h = max(avail_h, 250.0)
                    self._draw_plot(avail_w, avail_h)
                    im.end_tab_item()
                else:
                    self.remember("Plot")
                im.end_tab_bar()
            self.remember("PlotWindow", (plots_x, 4.0, right_w, h - 8.0))

        im.end()

        if self.help_window.open:
            self.help_window.draw((0.0, 0.0, width, height))

        if self.tour.active:
            self.tour.draw(width, height)

    def _draw_action_buttons(self) -> None:
        """The actions in three wrapped rows: the run controls, the saves, then guide and help."""
        running = bool(self.model.is_running)
        attention = bool(
            getattr(self.model, "restart_attention", False)
        )  # the Qt tool's flag_attention
        pressed = button_row(
            [
                {
                    "label": action_caption("run"),
                    "key": "run",
                    "keys": ("toolAction_run",),
                    "enabled": not running,
                    "role": "primary",
                    "tip": "Compute the per-burst standard deviation of the proximity ratio (BVA) for the loaded bursts.",
                },
                {
                    "label": action_caption("restart"),
                    "key": "restart",
                    "keys": ("toolAction_restart",),
                    "enabled": not running,
                    "colours": ((200, 120, 20, 255), (220, 140, 40, 255), (180, 100, 10, 255))
                    if attention
                    else None,
                    "tip": "Reset the analysis state and recompute from scratch.",
                },
                {
                    "label": icon_label("⏹", "Stop"),
                    "key": "stop",
                    "keys": ("toolAction_stop",),
                    "enabled": running,
                    "colours": (ACCENT_RED, (234, 59, 60, 255), (180, 20, 20, 255))
                    if running
                    else None,
                    "tip": "Stop the running BVA computation."
                    if running
                    else "Nothing is running; a BVA computation in progress can be stopped here.",
                },
            ],
            remember=self.remember,
        )
        if pressed == "run":
            self.track("toolAction_run")
            self.track("run")
            if callable(self.on_run):
                self.on_run()
        elif pressed == "restart":
            self.track("toolAction_restart")
            self.track("restart")
            if callable(self.on_restart):
                self.on_restart()
        elif pressed == "stop":
            self.track("toolAction_stop")
            self.track("stop")
            if callable(self.on_stop):
                self.on_stop()

        # These actions previously lived only in the hidden Qt toolbar.
        pressed = button_row(
            [
                {
                    "label": icon_label("🗑", "Clear"),
                    "key": "clear",
                    "tip": "Clear the plotted BVA results and invalidate the cached analysis.",
                },
                {
                    "label": icon_label("💾", "Save plot"),
                    "key": "save_plot",
                    "tip": "Save the displayed BVA plot as a PNG image.",
                },
                {
                    "label": icon_label("⚙", "Save defaults"),
                    "key": "save_defaults",
                    "tip": "Save the current analysis and display settings as defaults.",
                },
            ],
            remember=self.remember,
        )
        actions = {
            "clear": self.on_clear,
            "save_plot": self.on_save,
            "save_defaults": self.on_save_settings,
        }
        action = actions.get(pressed) if pressed else None
        if callable(action):
            action()
        pressed = button_row(
            [
                {
                    "label": action_caption("guide"),
                    "key": "guide",
                    "tip": action_tooltip("guide"),
                },
                {
                    "label": action_caption("help"),
                    "key": "help",
                    "tip": action_tooltip("help"),
                },
            ],
            remember=self.remember,
        )
        if pressed == "guide":
            self.track("guide")
            self.start_guide()
        elif pressed == "help":
            self.track("help")
            self.show_help()

    def _draw_input(self) -> None:
        """The generated Input section (the workspace's burst runs), then the run BVA reads."""
        self.input_form.rects.clear()
        if getattr(self, "pipeline", False):
            # In the pipeline the bursts are Burst Selection's: no Input to pick from.
            run = Path(str(self.model.analysis_folder or "")).name or tr("none yet")
            im.text_wrapped(tr("Bursts: {run} from Burst Selection").format(run=run))
            return
        draw_form(self.input_spec, self.input, self.input_form)
        for name, rect in self.input_form.rects.items():
            self.item_rects[name] = tuple(rect)
        folder = str(self.model.analysis_folder or "")
        im.text_wrapped(tr("Burst run: {run}").format(run=folder or tr("none picked")))
        self.remember("folder_path")

    def _draw_bva_parameters(self) -> None:
        """Draw BVA parameter controls: spin fields (typed or stepped, keyboard-editable)."""
        im.spacing()
        im.text_colored(style.HEADING_4, "Analysis Parameters")
        draw_sections(
            PARAM_SECTIONS, ScaledParameters(self.model, {"window_length": 1e3}), self.param_form
        )
        im.spacing()
        im.text_colored(style.HEADING_4, "Display Options")
        draw_sections(BINS_SECTIONS, self.model, self.param_form)
        self.item_rects.update(self.param_form.rects)

        # Toggles
        if im.checkbox(tr("Show static line"), self.model.show_static_line)[0]:
            self.model.show_static_line = not self.model.show_static_line
            self.model.notify("display")
        im.set_item_tooltip(tr("Overlay the shot-noise limited static line on the BVA plot."))
        self.remember("show_static_line")

        if im.checkbox(tr("Auto update"), self.model.auto_update)[0]:
            self.model.auto_update = not self.model.auto_update
            self.model.notify("display")
        im.set_item_tooltip(tr("Recompute the BVA automatically whenever a parameter changes."))
        self.remember("auto_update")

    @staticmethod
    def _parse_ranges(text: str) -> list[tuple[int, int]] | None:
        """``"10:20, 30:40"`` as ``[(10, 20), (30, 40)]``; ``None`` unless every pair is increasing start:end."""
        try:
            parsed = [tuple(int(v.strip()) for v in part.split(":")) for part in text.split(",")]
        except ValueError:
            return None
        if not parsed or any(len(p) != 2 or p[0] < 0 or p[1] <= p[0] for p in parsed):
            return None
        return [(pair[0], pair[1]) for pair in parsed]

    def _draw_pair_assignment(self) -> None:
        """Setup, donor detector and acceptor detector: choose them, do not type routing numbers."""
        if self.editor is None:
            return
        from chisurf.emtk.channel_setup_bar import UNSAVED

        im.text_colored(style.HEADING_4, tr("FRET Pair Assignment"))
        bar = self.editor.toolbar
        setups = [UNSAVED, *bar.names]
        index = setups.index(bar.selected) if bar.selected in setups else 0
        im.text(tr("Setup:"))
        changed, picked = im.combo("##bva_setup", index, [tr(setups[0]), *setups[1:]])
        im.set_item_tooltip(
            tr(
                "Choose a saved detector setup; its detectors become the donor and acceptor choices."
            )
        )
        self.remember("bva_setup")
        if changed:
            bar.select("" if picked == 0 else setups[picked])
            self._sync_pair(self.editor.model.get_settings(), assign=True)
            self.track("bva_setup")
        names = list(self.editor.model.get_settings().get("detectors") or {})
        for role, label, tip in (
            (
                "donor",
                "Donor detector:",
                "The detector whose photons are the donor channel (I_DD, I_DA).",
            ),
            (
                "acceptor",
                "Acceptor detector:",
                "The detector whose photons are the acceptor channel.",
            ),
        ):
            current = getattr(self, f"{role}_detector")
            im.text(tr(label))
            changed, picked = im.combo(
                f"##bva_{role}_detector", names.index(current) if current in names else 0, names
            )
            im.set_item_tooltip(tr(tip))
            self.remember(f"{role}_detector")
            if changed and names:
                setattr(self, f"{role}_detector", names[picked])
                self._assign_pair(self.editor.model.get_settings())
                self.track(f"{role}_detector")

    def _draw_channel_definitions(self) -> None:
        """Draw detector channel controls."""
        im.spacing()
        self._draw_pair_assignment()
        im.spacing()
        opened = im.collapsing_header(tr("Manual routing"), im.TreeNodeFlags.DEFAULT_OPEN)
        im.set_item_tooltip(
            tr(
                "Type the donor and acceptor routing channels by hand instead of picking a detector pair."
            )
        )
        self.remember("manual_routing")
        if not opened:
            return
        im.text_colored(style.HEADING_4, "Detector Routing")

        im.text(tr("Donor routing channels:"))
        changed, donor = im.input_text("##donor_ch", self.model.donor_channels_text, hint="0,8")
        im.set_item_tooltip(
            tr("Comma-separated TTTR routing channels assigned to the donor (e.g. 0,8).")
        )
        self.remember("donor_channels")
        if changed:
            self.model.donor_channels_text = donor
            self.model.notify("channel")

        im.text(tr("Acceptor routing channels:"))
        changed, acc = im.input_text("##acceptor_ch", self.model.acceptor_channels_text, hint="1,9")
        im.set_item_tooltip(
            tr("Comma-separated TTTR routing channels assigned to the acceptor (e.g. 1,9).")
        )
        self.remember("acceptor_channels")
        if changed:
            self.model.acceptor_channels_text = acc
            self.model.notify("channel")

        for name, label in (
            ("donor", "Donor microtime ranges:"),
            ("acceptor", "Acceptor microtime ranges:"),
        ):
            im.text(label)
            ranges = getattr(self.model, f"{name}_micro_time_ranges")
            # What is typed is kept as typed until the model differs from it: re-formatting the model's ranges
            # every frame reverted each half-typed (invalid) state, so no range could be typed at all.
            typed = self._microtime_text.get(name)
            if typed is None or self._parse_ranges(typed) not in (ranges, None):
                typed = self._microtime_text[name] = ", ".join(f"{lo}:{hi}" for lo, hi in ranges)
            changed, text = im.input_text(f"##{name}_microtime", typed, hint="0:32768")
            im.set_item_tooltip(
                tr(
                    "Microtime gates in channel bins, written as start:end pairs separated by commas."
                )
            )
            self.remember(f"{name}_microtime")
            if changed:
                self._microtime_text[name] = text
                parsed = self._parse_ranges(text)
                if parsed is None:
                    self.model.status_text = self.INVALID_RANGES
                else:
                    if self.model.status_text == self.INVALID_RANGES:
                        self.model.status_text = (
                            "Ready"  # the message was about the half-typed value
                        )
                    setattr(self.model, f"{name}_micro_time_ranges", parsed)
                    self.model.notify("channel")

        im.text(tr("File type:"))
        changed, ft = im.input_text("##file_type", self.model.file_type, hint=tr("SPC-130"))
        im.set_item_tooltip(tr("TTTR file type of the source measurements (e.g. SPC-130)."))
        self.remember("file_type")
        if changed:
            self.model.set_file_type(ft)

    def _draw_windows_check(self) -> None:
        """The shared excitation-window pre-flight of the last run: its line and the offer."""
        if self.model.windows_check_quiet:
            return
        draw_sections(self.check_sections, self.model, self.check_form)
        self.remember("windows_check")
        im.spacing()

    def _draw_status(self) -> None:
        """Status readout."""
        if self.model.status_text:
            im.separator()
            im.text_wrapped(self.model.status_text)

    #: The BVA plane the histogram covers (mean proximity ratio x std) and its default bins
    #: (the tool's Bins X / Bins Y settings win).
    HIST_X, HIST_Y, HIST_BINS = (0.0, 1.0), (0.0, 0.44), (60, 44)

    def _burst_histogram(self, xs, ys):
        """The bursts binned on the BVA plane, cached per result: ``(grid, (rows, cols), bounds)``
        with row zero at the top (as the heatmap draws it); ``(None, ...)`` for no bursts."""
        nx = max(2, int(getattr(self.model, "bins_x", self.HIST_BINS[0]) or self.HIST_BINS[0]))
        ny = max(2, int(getattr(self.model, "bins_y", self.HIST_BINS[1]) or self.HIST_BINS[1]))
        key = (id(xs), id(ys), len(xs) if xs is not None else 0, nx, ny)
        cached = getattr(self, "_hist_cache", None)
        if cached is not None and cached[0] == key:
            return cached[1]
        x = np.asarray(xs, dtype=float)
        y = np.asarray(ys, dtype=float)
        ok = np.isfinite(x) & np.isfinite(y)
        bounds = ((self.HIST_X[0], self.HIST_Y[0]), (self.HIST_X[1], self.HIST_Y[1]))
        if not ok.any():
            result = (None, (ny, nx), bounds)
        else:
            counts, _, _ = np.histogram2d(
                y[ok], x[ok], bins=(ny, nx), range=(self.HIST_Y, self.HIST_X)
            )
            # log scale: a few dense cells would otherwise leave every other burst near black
            grid = np.log1p(np.flipud(counts)).astype(np.float64)  # row zero: the largest std
            result = (grid.ravel(), (ny, nx), bounds)
        self._hist_cache = (key, result)
        return result

    def _draw_plot(self, w: float, h: float) -> None:
        """Plot the computed BVA results."""
        origin = im.get_cursor_screen_pos()
        plot_data = self.model.get_plot_data() or {}

        if implot.begin_plot("Burst Variance Analysis##bva_plot", (w, h)):
            implot.setup_axes("Proximity Ratio Mean", "SD(Proximity Ratio)")
            implot.setup_axis_limits(implot.AXIS_X1, -0.05, 1.05)
            implot.setup_axis_limits(implot.AXIS_Y1, -0.01, 0.44)

            # Data
            if plot_data.get("has_data"):
                # The bursts as a 2D histogram: thousands of circles were unreadable (overlapping)
                # and cost the window a polygon per burst every frame; a grid costs the same
                # however many bursts there are.
                grid, (rows, cols), bounds = self._burst_histogram(
                    plot_data["scatter_x"], plot_data["scatter_y"]
                )
                if grid is not None:
                    implot.plot_heatmap(
                        "Bursts", grid, rows, cols, 0.0, 0.0, None, bounds[0], bounds[1]
                    )

            # Static line (drawn after the heatmap so the tiles don't occlude the line)
            if self.model.show_static_line and "static_x" in plot_data:
                implot.set_next_line_style((255, 107, 107, 255), 2.5)
                implot.plot_line("Shot noise (mean)", plot_data["static_x"], plot_data["static_y"])

            dyn_x, dyn_y = plot_data.get("dynamic", (np.zeros(0), np.zeros(0)))
            if len(dyn_x):
                # the bursts above their own static bound (BVA Class 0)
                step = max(1, int(np.ceil(len(dyn_x) / 4000)))
                implot.set_next_marker_style(
                    implot.MARKER_CIRCLE, 2.5, (214, 39, 40, 230), 0.0, (214, 39, 40, 230)
                )
                implot.plot_scatter("Dynamic (BVA Class 0)", dyn_x[::step], dyn_y[::step])

            if plot_data.get("has_data"):
                # Profile mean
                prof_x = plot_data.get("profile_x")
                prof_y = plot_data.get("profile_mean")
                prof_sd = plot_data.get("profile_sd")
                if prof_x is not None and len(prof_x) > 0:
                    implot.set_next_line_style((0, 255, 255, 255), 2.0)
                    implot.set_next_marker_style(implot.MARKER_CIRCLE, 4.0, fill=(0, 255, 255, 220))
                    implot.plot_line("Profile mean", prof_x, prof_y)

                    if prof_sd is not None and len(prof_sd) > 0:
                        implot.set_next_error_bar_style((0, 255, 255, 160))
                        implot.plot_error_bars("##profile_err", prof_x, prof_y, prof_sd)

            # Interactive draggable region
            r_res = implot.drag_rect(
                0,
                float(self.region_rect[0]),
                float(self.region_rect[1]),
                float(self.region_rect[2]),
                float(self.region_rect[3]),
                col=(46, 117, 182, 60),
            )
            if r_res.modified:
                self.region_rect = [
                    min(r_res.x_min, r_res.x_max),
                    min(r_res.y_min, r_res.y_max),
                    max(r_res.x_min, r_res.x_max),
                    max(r_res.y_min, r_res.y_max),
                ]
            implot.tag_x(self.region_rect[0], (90, 160, 240, 255), f"E: {self.region_rect[0]:.2f}")
            implot.tag_x(self.region_rect[2], (90, 160, 240, 255), f"E: {self.region_rect[2]:.2f}")
            implot.tag_y(
                self.region_rect[3], (90, 160, 240, 255), f"Std: {self.region_rect[3]:.2f}"
            )

            implot.end_plot()

        # Region Drop Target
        if im.begin_drag_drop_target():
            payload = im.accept_drag_drop_payload("BURST_REGION")
            if payload:
                try:
                    data = json.loads(
                        payload.decode("utf-8") if isinstance(payload, bytes) else str(payload)
                    )
                    if "min" in data and "max" in data:
                        self.region_rect[0] = float(data["min"])
                        self.region_rect[2] = float(data["max"])
                except Exception:
                    pass
            im.end_drag_drop_target()

        self.remember("bva_plot", (origin[0], origin[1], w, h))


class BurstBvaApp(ImApp):
    """The EMTK App for Burst Variance Analysis (BVA)."""

    def __init__(
        self,
        model: BvaViewModel | None = None,
        on_run: Callable[[], None] | None = None,
        on_restart: Callable[[], None] | None = None,
        on_stop: Callable[[], None] | None = None,
        on_clear: Callable[[], None] | None = None,
        on_save: Callable[[], None] | None = None,
        on_save_settings: Callable[[], None] | None = None,
        on_guide: Callable[[], None] | None = None,
        on_help: Callable[[], None] | None = None,
    ) -> None:
        primary = json.loads(
            Path(__file__).with_name("window.view.json").read_text(encoding="utf-8")
        )
        self.window_size = window_size(primary, (1100, 720))
        self.controller = None
        if all(callback is None for callback in (on_run, on_restart, on_stop, on_clear)):
            from .controller import BvaController

            model = model if model is not None else BvaViewModel()
            self.controller = BvaController(model)
            on_run, on_restart = self.controller.run, self.controller.restart
            on_stop, on_clear = self.controller.stop, self.controller.clear
            on_save, on_save_settings = self.controller.save_plot, self.controller.save_settings
        self.bva_gui = BurstBvaGui(
            model=model,
            on_run=on_run,
            on_restart=on_restart,
            on_stop=on_stop,
            on_clear=on_clear,
            on_save=on_save,
            on_save_settings=on_save_settings,
            on_guide=on_guide,
            on_help=on_help,
        )
        self.model = self.bva_gui.model
        self.bva_gui.input.workspace_input_app = self  # a pick goes to receive_bursts(self, ...)
        #: The workspace dataset it reads (what *Open in…* or the Input section handed over).
        self.source_uid = ""
        self.item_rects = self.bva_gui.item_rects
        self._size = (1200, 800)
        super().__init__(gui=self._render)
        self.bva_gui.attach_editor(self)

    def start_guide(self) -> None:
        """Start guided tour inside EMTK."""
        self.bva_gui.start_guide()

    def show_help(self) -> None:
        """Show help documentation inside EMTK."""
        self.bva_gui.show_help()

    def close(self) -> None:
        """Cancel pending work and release the analysis executor."""
        if self.controller is not None:
            self.controller.close()
        if self.bva_gui.editor is not None:
            self.bva_gui.editor.close()

    def draw(self, painter, x, y, w, h) -> None:
        super().draw(painter, x, y, w, h)
        self._size = (max(1, int(w)), max(1, int(h)))
        controller = self.controller
        if controller is not None and controller.pending_export is not None:
            # Outside the frame: the picture of the window, as the Qt tool's host grab.
            path = controller.pending_export
            controller.pending_export = None
            controller.write_window_png(self, path, self._size)

    def _render(self) -> None:
        if self.controller is not None:
            self.controller.poll()
            if self.controller.running:  # look again in 0.1 s while BVA runs
                ctx = get_current_context()
                ctx.request_frame_at(ctx.io.now + 0.1)
        w, h = im.get_main_viewport().size
        if self.bva_gui.editor is not None:
            self.bva_gui.editor.poll()
        self.bva_gui.draw(float(w), float(h))
        if self.bva_gui.editor is not None:
            self.bva_gui.editor.draw_dialogs((0.0, 0.0, float(w), float(h)))
        if self.controller is not None:
            self.controller.draw_dialog((0.0, 0.0, float(w), float(h)))


def create_app(**kwargs):
    """Create the toolkit-free plugin control."""
    return BurstBvaApp(**kwargs)


def receive_bursts(app: BurstBvaApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``bursts``): analyse the burst run ``payload["folder"]``.

    ``folder`` is an address -- a run of a measurement container (``m000.pto/<run>``) or a legacy
    burst folder -- as the Input section, *Open in…* or a drag from the Datasets view hands it
    (``datasets``: its uid). The donor and acceptor streams become the ones the run was searched
    with, where it records them.
    """
    from chisurf.plugins.burst.workspace_io import run_setup

    if app.controller is None:
        raise RuntimeError("this BVA window has no controller to run the analysis")
    address = read_address(str(payload["folder"]))
    setup = run_setup(address)
    if setup.get("detectors"):
        app.model.apply_channel_settings(setup)  # first: a new folder is computed on arrival
    if not app.controller.set_folder(address):
        raise ValueError(f"{address} is not a burst run")
    app.source_uid = str((payload.get("datasets") or [""])[0])
