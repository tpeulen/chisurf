"""A native tool hub: a searchable rail of tools on the left, the selected tool's own emtk app on the right.

The emtk counterpart of the Qt ``NavigationPanelTool`` shell (FCS, Image Tools, ...). Each panel names a child app by
a factory: ``"factory"`` (a callable) or ``"plugin"`` (a plugin folder under ``chisurf/plugins``, whose manifest's
``entrypoints.emtk`` is the factory). Children are made on first selection and kept, so a tool keeps its state while
the user looks at another one. ``{"separator": true, "name": "Tools"}`` groups the rail under a caption.

The tool shown when the hub opens is built on a worker thread (its imports and construction cost a few hundred ms,
which the hub's first frame must not pay); the hub draws an "Opening" placeholder until it lands. Building a tool on
demand (:meth:`ToolHubApp.ensure_child`, a click on the rail) stays synchronous and joins a build that is under way.

A hub that is a *workflow* (the FCS correlator steps) overrides :meth:`ToolHubApp.panel_enabled` (a step that is
switched off is grey and skipped by Back / Next) and :meth:`ToolHubApp.on_select` (hand the previous steps' results
to the step being opened).
"""

from __future__ import annotations

import copy
import functools
import importlib
import json
import re
from pathlib import Path
from typing import Any, Callable

from emtk import im
from emtk import style as _style
from emtk.app import ImApp
from emtk.i18n import tr

from chisurf.emtk.background_build import BackgroundBuild, draw_opening
from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
from chisurf.emtk.side_rail import SideRail
from chisurf.plugins.emtk_layout import (
    WINDOW_MARGIN,
    action_button,
    action_caption,
    begin_with_margin,
    button_width,
    example_in_use,
    same_line_or_wrap,
    window_size,
)

PLUGINS = Path(__file__).resolve().parents[1] / "plugins"
#: Least height of the window naming the selected tool; a description of more lines makes it taller.
HEADER = 40.0
#: Height of the status bar with Back / Next.
BAR = 30.0
#: The rail's (the steps') width until the user drags its edge (:class:`~chisurf.emtk.side_rail.SideRail`).
RAIL_WIDTH = 230.0
#: What a row has beside its name: the icon and the margins; and how wide the rail grows for a long name.
RAIL_AROUND = 48.0
RAIL_WIDEST = 290.0


def plugin_factory(panel: dict) -> tuple[Callable[[], Any] | None, str]:
    """The child factory of a panel: its ``factory``, else its plugin's ``entrypoints.emtk`` (``None`` if it has none)."""
    if callable(panel.get("factory")):
        return panel["factory"], getattr(panel["factory"], "__qualname__", "factory")
    manifest = PLUGINS / str(panel["plugin"]) / "manifest.json"
    spec = json.loads(manifest.read_text(encoding="utf-8")).get("entrypoints", {}).get("emtk")
    if not spec:
        return None, ""
    module, attribute = spec.split(":", 1)
    return getattr(importlib.import_module(module), attribute), spec


#: The maturity flags a plugin manifest may set, with the default banner of each (the Qt rail's markers).
MATURITY = {
    "experimental": ("⚠", "This tool is experimental: validate its results on known controls."),
    "deprecated": ("⛔", "This tool is deprecated and will be removed."),
}


def _with_icon(panel: dict) -> dict:
    """A plugin panel without an icon of its own takes its manifest / package icon, as every hub list does."""
    if not panel.get("icon") and panel.get("plugin"):
        from chisurf.emtk.plugin_icons import entry_icon

        panel["icon"] = entry_icon(panel, panel["plugin"]) or None
    return panel


def _with_maturity(panel: dict) -> dict:
    """Copy the ``experimental`` / ``deprecated`` flags (and messages) of a panel's plugin manifest onto it, as the Qt
    ``apply_manifest_flags`` does: the flag lives in the manifest, not in every host that embeds the tool."""
    if panel.get("separator") or not panel.get("plugin"):
        return panel
    try:
        data = json.loads(
            (PLUGINS / str(panel["plugin"]) / "manifest.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return panel
    for flag, (_mark, default) in MATURITY.items():
        if data.get(flag):
            panel[flag] = True
            panel[flag + "_message"] = str(data.get(flag + "_message") or default)
    return panel


_STEP_NUMBER = re.compile(r"^\s*\d+(?:\.\d+)*\.?\s+")


def number_steps(panels: list[dict]) -> list[dict]:
    """Number the numbered steps (a name starting ``"N. "``) gaplessly, in rail order.

    A step every mode shows gets the next whole number, counting on from the first step's own
    number (``0`` or ``1``); a step only Advanced shows (``"advanced"`` or ``"background"``) gets a
    sub-number of the step before it (``2.1``, ``2.2``). A step keeps its number in both modes, and
    Simple, which hides the sub-steps, has no gap. Names without a number are left alone.
    """
    main: int | None = None
    sub = 0
    for panel in panels:
        name = panel.get("name") or ""
        found = _STEP_NUMBER.match(name)
        if panel.get("separator") or not found:
            continue
        if main is None:
            main = int(found.group(0).strip().split(".")[0]) - 1
        bare = name[found.end() :]
        if panel.get("advanced") or panel.get("background"):
            sub += 1
            panel["name"] = f"{max(main, 0)}.{sub} {bare}"
        else:
            main, sub = main + 1, 0
            panel["name"] = f"{main}. {bare}"
    return panels


def _marker(panel: dict) -> str:
    return "".join(f" {mark}" for flag, (mark, _msg) in MATURITY.items() if panel.get(flag))


def step_windows(child) -> list:
    """The app of a step and the window it draws (many tools keep theirs in ``self.<name>_gui``)."""
    inner = [v for name, v in getattr(child, "__dict__", {}).items() if name.endswith("gui")]
    return [child, *(w for w in inner if hasattr(w, "start_guide"))]


def mark_step(child) -> None:
    """Tell a tool that a workflow shows it: no Help / Guide / Load example of its own (``tool_header``)."""
    for target in step_windows(child):
        try:
            target.workflow_step = True
        except Exception:  # noqa: BLE001 - a tool without attributes stays as it is
            pass


def start_step_guide(child) -> None:
    """Start a step's own tour, without its cards on the header a step does not draw (:func:`mark_step`)."""
    for target in step_windows(child):
        tour = getattr(target, "tour", None)
        if tour is not None and getattr(tour, "steps", None):
            tour.steps = [
                step
                for step in tour.steps
                if str((step.get("target") or {}).get("name")).lower()
                not in ("load_example", "help", "guide")
            ]
    start = getattr(child, "start_guide", None) or child.tour.start
    start()


def draw_step_help(child, item_rects: dict, example: bool = False) -> None:
    """Step help and Step guide beside the name of the step a collection shows (:func:`mark_step`:
    the step draws none); with *example* also its Load example, where the collection has none."""
    help_window = getattr(child, "help_window", None) or getattr(child, "help", None)
    if help_window is not None and hasattr(help_window, "show"):
        im.same_line()
        if action_button("step_help", id="tool_help"):
            help_window.show()
        item_rects["tool_help"] = im.get_item_rect()
    if getattr(child, "tour", None) is not None:
        im.same_line()
        if action_button("step_guide", id="tool_guide"):
            start_step_guide(child)
        item_rects["tool_guide"] = im.get_item_rect()
    load = getattr(child, "load_example", None)
    if example and callable(load):
        im.same_line()
        if action_button("example", enabled=not getattr(child, "running", False)):
            load()
            example_in_use(child)
        item_rects["load_example"] = im.get_item_rect()


class ToolHubApp(ImApp):
    """The rail, the destination header, the selected child and a status bar with Back / Next."""

    #: The button that runs the steps from the open one to the last (a hub of steps).
    fast_forward_caption = "Run remaining"

    #: Whether a restored session drops an unsaved (unnamed) shared setup, so the setup library's
    #: last used one opens instead; a named setup is always restored.
    library_setup_wins = False

    @staticmethod
    def _library_version(setup_state: dict) -> dict:
        """A restored named setup as the library holds it now: the session's copy may carry edits
        never saved under that name (detected windows taken in), which then came back on every
        start under a name that says otherwise. Unchanged when the library lacks the name."""
        from chisurf.core.setup_channel_definition import ChannelDefinition

        name = str(setup_state.get("setup_name") or "")
        try:
            stored = (ChannelDefinition().read_setups_payload().get("setups") or {}).get(name)
        except Exception:  # noqa: BLE001 - the library is unreachable: the session's copy
            return setup_state
        if not isinstance(stored, dict):
            return setup_state
        return {**stored, "setup_name": name}

    def __init__(
        self,
        title: str,
        panels: list[dict],
        *,
        help_resource: Path | None = None,
        guide: Path | None = None,
        resolver: Callable[[dict], tuple[Any, str]] = plugin_factory,
        initial: str | None = None,
        steps: bool = False,
    ) -> None:
        self.window_size = window_size(
            json.loads(Path(__file__).with_suffix(".view.json").read_text(encoding="utf-8")),
            (1100, 720),
        )
        self.title = title
        #: A hub of steps (Next runs a step): it shows the fast-forward button; a hub of tools does not.
        self.steps = steps
        from chisurf.core.setup_channel_definition import ChannelDefinition

        self.uses_setup = [p["role"] for p in panels if p.get("uses_setup")]
        self.setup_model = ChannelDefinition()
        self.setup_model.on_changed = self._shared_setup_changed
        self._hosted: dict[str, list[Any]] = {}
        self._setup_handed: dict[str, str] = {}
        panels = list(panels)
        if self.uses_setup and not any(p.get("role") == "setup" for p in panels):
            panels.insert(
                0,
                {
                    "name": "0. Setup",
                    "role": "setup",
                    "optional": True,
                    "factory": self._make_setup_step,
                    "description": tr(
                        "Detector setup shared by every step: routing, PIE windows and LUTs."
                    ),
                },
            )
        self.panels = number_steps([_with_icon(_with_maturity(dict(p))) for p in panels])
        self.tools = [p for p in self.panels if not p.get("separator")]
        self.selected = initial or (self.tools[0]["role"] if self.tools else None)
        #: Simple (False) or Advanced (True): a panel marked ``"advanced"`` (a step only an expert
        #: needs) or ``"background"`` (a step that runs with its defaults without being shown) is
        #: in the rail only in Advanced; every tool hears the mode (``set_advanced``) and shows
        #: only its essential inputs in Simple.
        self.advanced = False
        #: The rail: resized by its edge, folded to its icons when narrow.
        self.rail = SideRail("hub_rail", lambda total: min(self._rail_natural, total * 0.26))
        self._rail_natural = RAIL_WIDTH
        #: Set by Finish (after the user confirmed): the shell closes the hub.
        self.close_requested = False
        from emtk.message_dialog import MessageDialogs

        self.dialogs = MessageDialogs(wake=lambda: self.request_frame())
        self.children: dict[str, Any] = {}
        self.routes: dict[str, str] = {}
        self.errors: dict[str, str] = {}
        self.filter = ""
        self.status = "Ready"
        self.item_rects: dict[str, tuple] = {}
        self.resolver = resolver
        self.child_box = (230.0, HEADER, 970.0, 688.0)
        self._painter = None
        self._child_focus = False
        #: Key -> the tool that took its press: the release goes there, even after a switch.
        self._child_keys: dict[int, Any] = {}
        self._child_capture = False
        #: Steps still to walk (fast-forward), and whether Next waits for the current step's run to end.
        self._ff_queue: list[str] = []
        self._ff_total = 0
        #: What the walk did with each step so far, for the line it ends with (:meth:`_walk_report`).
        self._ff_ran: list[str] = []
        self._ff_skipped: list[tuple[str, str]] = []
        self._ff_closing = False
        self._pending_next = False
        #: The tool shown when the hub opens, made off the UI thread (see :mod:`chisurf.emtk.background_build`).
        self._builder = BackgroundBuild(wake=self.request_frame)
        self.help = EmTkHelpWindow(title=f"{title} — Help", resource=help_resource, owner=self)
        self.child_help = None
        self.tour = EmTkGuidedTour(
            guide if guide is not None else [],
            owner=self,
            on_step_change=self._tour_step,
            get_target_rect=self._target_rect,
            wait_for_controls=True,
        )
        super().__init__(self.render, continuous=False)

    # ── Simple / Advanced ─────────────────────────────────────────────────

    @property
    def has_modes(self) -> bool:
        """Whether any panel differs between Simple and Advanced (else no switch is shown)."""
        return any(p.get("advanced") or p.get("background") for p in self.tools)

    def shown(self, panel: dict) -> bool:
        """Whether *panel* is in the rail (and on Back / Next) in the current mode."""
        return self.advanced or not (panel.get("advanced") or panel.get("background"))

    def shown_roles(self) -> list[str]:
        return [p["role"] for p in self.tools if self.shown(p)]

    def set_advanced(self, value: bool) -> None:
        """Switch Simple / Advanced: the rail, and every tool's own view (``set_advanced``)."""
        self.advanced = bool(value)
        for child in list(self.children.values()):
            self._tell_mode(child)
        if self.selected not in self.shown_roles() and self.shown_roles():
            self.select(self.shown_roles()[0], by_user=False)
        self.request_frame()

    def _tell_mode(self, child: Any) -> None:
        hook = getattr(child, "set_advanced", None)
        if callable(hook):
            try:
                hook(self.advanced)
            except Exception:  # noqa: BLE001 - a tool's view must not break the hub
                pass

    # ── Finish ────────────────────────────────────────────────────────────

    def finish_ready(self) -> bool:
        """Whether the last mandatory step is done (a workflow hub says; a hub of tools never is)."""
        return False

    def show_finish(self) -> bool:
        """Whether the workflow offers Finish at this point."""
        return self.finish_ready()

    def finish_message(self) -> str:
        return tr("Close this workflow? Its results are kept.")

    def finish(self) -> None:
        """Ask, then close the hub (the shell closes a tool that requests it)."""

        def answered(yes):
            if yes:
                self.close_requested = True
                self.request_frame()

        self.dialogs.confirm(tr("Finish"), self.finish_message(), on_answer=answered)

    # ── what a workflow hub overrides ─────────────────────────────────────

    def panel_enabled(self, role: str) -> bool:
        """Whether a tool can be opened (a switched-off workflow step cannot)."""
        return True

    def left_out(self, role: str) -> bool:
        """Whether the user switched the step off (it is then passed over without a word)."""
        return False

    def disabled_reason(self, role: str) -> str:
        """Why a tool cannot be opened, appended to its rail tooltip (a workflow hub names where it is switched)."""
        return tr("(switched off)")

    def on_select(self, role: str, child: Any) -> None:
        """Called each time a tool is opened, after its child exists (hand it the earlier steps' results)."""

    # ── selection ─────────────────────────────────────────────────────────

    @property
    def child(self):
        return self.children.get(self.selected)

    @property
    def panel(self):
        return next((p for p in self.tools if p["role"] == self.selected), None)

    @property
    def native_layouts(self):
        layouts = {}
        for role, child in self.children.items():
            if hasattr(child, "docks"):
                layouts[role] = child.docks
            for name, manager in getattr(child, "native_layouts", {}).items():
                layouts[role + "/" + name] = manager
        return layouts

    def requires(self, role: str) -> tuple[str, ...]:
        """The tools opening *role* builds (in order, *role* last). A workflow hub whose :meth:`on_select` reads an
        earlier step (the FCS channel step) names it here, so the background build makes it too."""
        return (role,)

    def _construct(self, panel: dict) -> tuple[Any, str, str]:
        """Make a tool: ``(child, route, error)``. Runs on the UI thread or on the build thread; touches no hub state."""
        try:
            factory, route = (
                plugin_factory(panel) if callable(panel.get("factory")) else self.resolver(panel)
            )
            if factory is None:
                return None, route, "This tool has no native emtk app yet."
            return factory(), route, ""
        except Exception as exc:  # noqa: BLE001 - shown in place of the tool, with Retry
            return None, "", f"{type(exc).__name__}: {exc}"

    def _adopt(self, role: str, child: Any, route: str, error: str) -> None:
        """Keep a made tool (UI thread): host the shared setup editor in it, or record why it is missing."""
        if role in self.children or role in self.errors:
            return
        self.routes[role] = route
        if error:
            self.errors[role] = error
            return
        self.children[role] = child
        if isinstance(getattr(child, "tour", None), EmTkGuidedTour):
            child.tour.parent = self.tour  # the hub's tour may wait for a control of this tool
        mark_step(child)
        self._tell_mode(child)
        if role in self.uses_setup:
            try:
                self._host_setup(role, child)
            except Exception as exc:  # noqa: BLE001 - recorded as a synchronous build always did (the tool stays)
                self.errors[role] = f"{type(exc).__name__}: {exc}"

    def _start_build(self, role: str) -> None:
        """Make *role* (and what it :meth:`requires`) on a worker thread; :meth:`_collect_build` adopts it."""
        panels = [
            p
            for r in self.requires(role)
            for p in self.tools
            if p["role"] == r and r not in self.children and r not in self.errors
        ]
        self._builder.start(
            {p["role"]: functools.partial(self._construct, p) for p in panels},
            name=f"chisurf-hub-{role}",
        )

    def _collect_build(self, wait: bool = False) -> bool:
        """Adopt a finished background build (with *wait*, finish it first); whether one was adopted."""
        built = self._builder.collect(wait=wait)
        if built is None:
            return False
        for role, (made, _exc) in built.items():  # _construct never raises: its error is in *made*
            self._adopt(str(role), *made)
        return True

    @property
    def building(self) -> bool:
        """Whether a tool is being made in the background (the hub shows an "Opening" placeholder)."""
        return self._builder.busy

    def ensure_child(self, role: str):
        """The child app of *role*, made now if it was not (``None`` if it cannot be; the reason is in :attr:`errors`)."""
        panel = next((p for p in self.tools if p["role"] == role), None)
        if panel is None:
            raise ValueError(f"Unknown {self.title} panel: {role}")
        if self._builder.building(role):
            self._collect_build(wait=True)
        if role not in self.children and role not in self.errors:
            self._adopt(role, *self._construct(panel))
        return self.children.get(role)

    def _make_setup_step(self):
        """Create the only complete setup editor for this hub."""
        from chisurf.emtk.setup_step import SetupStepApp

        return SetupStepApp(model=self.setup_model, on_changed=self._shared_setup_changed)

    def _host_setup(self, role, child):
        """Find the child's real editor, including its bounded tool/controller owner."""
        from chisurf.emtk.channel_definition import ChannelDefinitionWidget

        editors = []
        # A step may keep its editor one nesting level deep (BVA's native app inside
        # its compatibility wrapper), so search the child, its tool/controller and
        # every object it directly holds.
        owners = [child, getattr(child, "tool", None), getattr(child, "controller", None)]
        if hasattr(child, "__dict__"):
            owners += [v for v in vars(child).values() if hasattr(v, "__dict__")]
        for owner in owners:
            for value in vars(owner).values() if hasattr(owner, "__dict__") else ():
                if isinstance(value, ChannelDefinitionWidget) and value not in editors:
                    editors.append(value)
        if not editors:
            raise ValueError(f"Setup-using child {role!r} has no detector editor.")

        def can_apply():
            for owner in (child, getattr(child, "controller", None), getattr(child, "tool", None)):
                for target in (owner, getattr(owner, "job", None)):
                    if any(getattr(target, name, False) is True for name in ("running", "busy")):
                        return False
            return True

        rebound = any(editor.model is not self.setup_model for editor in editors)
        for editor in editors:
            editor.host(
                self.setup_model, on_edit_setup=lambda: self.select("setup"), can_apply=can_apply
            )
        self._hosted[role] = editors
        if rebound:
            self._setup_handed.pop(role, None)
        self._shared_setup_changed(self.setup_model.get_settings())

    def _shared_setup_changed(self, settings):
        """Deliver a complete private definition once per revision to every opened child."""
        # LUT arrays must retain all values: their truncated repr is not an identity. The
        # setup's micro-time previews enter by fingerprint (1.3 MB of JSON a call otherwise).
        from chisurf.core.setup_channel_definition import setup_signature

        signature = setup_signature(settings)
        for role, editors in self._hosted.items():
            if self._setup_handed.get(role) == signature:
                continue
            for editor in editors:
                editor.hosted_changed(settings)
            self._setup_handed[role] = signature

    def select(self, role: str, retry: bool = False, by_user: bool = True):
        panel = next((p for p in self.tools if p["role"] == role), None)
        if panel is None:
            raise ValueError(f"Unknown {self.title} panel: {role}")
        if not self.panel_enabled(role):
            self.status = f"{tr(panel['name'])}: {self.disabled_reason(role)}"
            return self.child
        self.selected = role
        self._child_focus = self._child_capture = False
        if retry:
            self.errors.pop(role, None)
        child = self.ensure_child(role)
        if child is not None:
            try:
                self.on_select(role, child)
            except Exception as exc:  # noqa: BLE001 - the tool still opens; the bar says what went wrong
                self.status = f"{type(exc).__name__}: {exc}"
            else:
                self.status = "Ready"
        if by_user:
            # picking a step by hand stops a fast-forward
            self._ff_queue, self._ff_closing, self._pending_next = [], False, False
            self.tour.notify_used(panel["name"])
            self.tour.notify_used("nav." + role)
            if self.tour.active:  # a step names its panel by a part of the name ("Files & Steps")
                key = self.tour._target_key(self.tour.steps[self.tour.step_idx].get("target"))
                if key and key.casefold() in panel["name"].casefold():
                    self.tour.notify_used(key)
        self.child_help = None
        self.wants_frame = True
        return self.child

    def step(self, delta: int) -> None:
        """Back / Next: the neighbouring tool that can be opened (Back also stops a fast-forward)."""
        if delta < 0:
            self._ff_queue, self._ff_closing, self._pending_next = [], False, False
        roles = self.shown_roles()
        index = roles.index(self.selected) if self.selected in roles else 0
        index += delta
        while 0 <= index < len(roles) and not self.panel_enabled(roles[index]):
            index += delta
        if 0 <= index < len(roles):
            self.select(roles[index])

    # ── Next runs the step, >> walks the rest (the Qt rail's Next and fast-forward) ─────────────────────────────────

    def _busy(self) -> bool:
        return bool(self.child and getattr(self.child, "running", False))

    def _cannot_run(self) -> str:
        """Why the open step has nothing to run on (its ``cannot_run()``); empty when it can."""
        reason = getattr(self.child, "cannot_run", None)
        return str(reason() or "") if callable(reason) else ""

    def _run_current(self) -> bool:
        """Run the open step's own action (``run_step()``, e.g. Correlate) unless it is ``optional``; whether it ran."""
        panel = self.panel
        run = getattr(self.child, "run_step", None)
        if panel is None or panel.get("optional") or not callable(run):
            return False
        return run() is not False

    def next_step(self) -> None:
        """Next: run this step, then go on once it is done."""
        self._ff_queue, self._ff_closing = [], False
        self._run_current()
        self._pending_next = True
        self._advance()

    @property
    def fast_forwarding(self) -> bool:
        """Whether the walk goes on: steps are left, or the last one is still running."""
        return bool(self._ff_queue) or self._ff_closing

    def fast_forward(self) -> None:
        """Run every remaining step of this group in order, waiting for each; pressed again (Stop), end the walk and
        ask the step that is running to stop, as its own Stop does."""
        if self.fast_forwarding:
            self._ff_queue, self._ff_closing = [], False
            self.status = tr("Stopped.") + " " + self._walk_report()
            stop = getattr(self.child, "stop", None)
            if self._busy() and callable(stop):
                stop()
            return
        queue = []
        started = False
        for panel in self.panels:
            if panel.get("separator"):
                if started:
                    break
                continue
            if panel["role"] == self.selected:
                started = True
            # every shown step: one that cannot open yet (its input comes from a step before it
            # in the walk) is checked when the walk gets there
            if started and self.shown(panel):
                queue.append(panel["role"])
        self._ff_queue = queue
        self._ff_total = len(queue)
        self._ff_ran, self._ff_skipped, self._ff_closing = [], [], False
        self._advance()

    def _step_name(self, role: str) -> str:
        """The step's name without what the rail appends to it (a check, a count)."""
        name = next((p["name"] for p in self.tools if p["role"] == role), role)
        return tr(re.split(r"\s[✓•]", name)[0])

    def _walk_report(self) -> str:
        """What "Run remaining" did: the steps that ran, and why the others could not.

        One reason only -- the first: a step without its input leaves the ones after it without theirs."""
        parts = []
        if self._ff_ran:
            parts.append(tr("Done: {steps}.").format(steps=", ".join(self._ff_ran)))
        if self._ff_skipped:
            step, reason = self._ff_skipped[0]
            parts.append(tr("Not run: {step}. {reason}").format(step=step, reason=tr(reason)))
        return " ".join(parts) or tr("There was nothing to run from this step on.")

    def _advance(self) -> None:
        """One tick of Next / fast-forward: nothing while the step is busy, then the next move."""
        if self._busy():
            self.wants_frame = True
            return
        if self._pending_next:
            self._pending_next = False
            self.step(1)
            self.tour.notify_used("next")  # only now: the tour's card is about the step it opened
            return
        if self._ff_queue:
            role = self._ff_queue.pop(0)
            self._ff_closing = not self._ff_queue
            self.wants_frame = True
            if not self.panel_enabled(role):
                if not self.left_out(role):
                    self._ff_skipped.append((self._step_name(role), self.disabled_reason(role)))
                return
            if role != self.selected:
                self.select(role, by_user=False)
            self.status = tr("Running step {n} of {total}: {step}").format(
                n=self._ff_total - len(self._ff_queue),
                total=self._ff_total,
                step=self._step_name(role),
            )
            if self._run_current():
                self._ff_ran.append(self._step_name(role))
            elif self._cannot_run():
                self._ff_skipped.append((self._step_name(role), self._cannot_run()))
            return
        if self._ff_closing:  # the last step has finished too
            self._ff_closing = False
            self.status = self._walk_report()
            self.wants_frame = True

    def _can_go_on(self) -> bool:
        """Whether Next does something: a later step can be opened, or the open step has a run of
        its own -- running it is what opens the next one (Burst MLE greys out until Burst Selection
        has found bursts), and the last step's run (the fit) is the point of pressing Next there."""
        if self._neighbour(1):
            return True
        panel = self.panel
        return bool(
            panel is not None
            and not panel.get("optional")
            and callable(getattr(self.child, "run_step", None))
        )

    def _neighbour(self, delta: int) -> bool:
        roles = self.shown_roles()
        index = (roles.index(self.selected) if self.selected in roles else 0) + delta
        while 0 <= index < len(roles):
            if self.panel_enabled(roles[index]):
                return True
            index += delta
        return False

    # ── tour ──────────────────────────────────────────────────────────────

    def _target_rect(self, key):
        """A step's target: a control of the hub, a rail row (by part of its name), or a control of the open tool."""
        if key in self.item_rects:
            return self.item_rects[key]
        panel = next(
            (p for p in self.tools if key and key.casefold() in p["name"].casefold()), None
        )
        if panel is not None:
            return self.item_rects.get("nav." + panel["role"])
        child = self.child
        rect = (getattr(child, "item_rects", None) or {}).get(key)
        lookup = getattr(getattr(child, "tour", None), "get_target_rect", None)
        if rect is None and callable(lookup):  # whatever the tool's own tour can point at
            rect = lookup(key)
        if rect is None:
            return None
        x, y, w, h = rect
        return (x + self.child_box[0], y + self.child_box[1], w, h)

    def _tour_step(self, index, step):
        page = step.get("page")
        if page in {panel["role"] for panel in self.tools}:
            self.select(page, by_user=False)
            return
        target = step.get("target") or {}
        target = target.get("panel", "") if isinstance(target, dict) else ""
        panel = next(
            (p for p in self.tools if target and target.casefold() in p["name"].casefold()), None
        )
        if panel and not step.get("await"):
            self.select(panel["role"], by_user=False)

    # ── frame ─────────────────────────────────────────────────────────────

    def matching_panels(self):
        query = self.filter.casefold()
        return [
            p
            for p in self.tools
            if query
            in (tr(p["name"]) + " " + tr(p.get("description", "")) + " " + p["role"]).casefold()
        ]

    def child_has_guide(self) -> bool:
        """Whether the open step has a guided tour of its own."""
        child = self.children.get(self.selected or "")
        return callable(getattr(child, "start_guide", None))

    def start_child_guide(self) -> None:
        """Start the open step's own tour."""
        child = self.children.get(self.selected or "")
        if child is not None:
            start_step_guide(child)

    def show_child_help(self):
        panel = self.panel
        if panel is None:
            return
        path = Path(panel["help"]) if panel.get("help") else None
        if path is None and panel.get("plugin"):
            for candidate in ("gui/help.md", "help.md"):
                if (PLUGINS / panel["plugin"] / candidate).is_file():
                    path = PLUGINS / panel["plugin"] / candidate
                    break
        self.child_help = EmTkHelpWindow(
            title=panel["name"] + " — Help",
            resource=path if path is not None and path.is_file() else None,
            text="" if path is not None and path.is_file() else panel.get("description", ""),
            owner=self,
        )
        self.child_help.show()

    def draw(self, painter, x, y, w, h):
        self._painter = painter
        if self._collect_build() and self.selected in self.children:
            self.select(
                self.selected, by_user=False
            )  # the tool landed: hand it the workflow, as a selection does
        if (
            self.selected
            and self.selected not in self.children
            and self.selected not in self.errors
            and not self.building
        ):
            self._start_build(self.selected)
        try:
            super().draw(painter, x, y, w, h)
        finally:
            self._painter = None

    @property
    def rail_folded(self) -> bool:
        """The rail is folded: only the icons of the steps show."""
        return self.rail.folded

    def rail_width_now(self, width: float) -> float:
        """The rail's width in a window *width* wide."""
        return self.rail.width_now(width)

    def render(self):
        width, height = im.get_main_viewport().size
        self._rail_natural = self._names_width()
        left = self.rail.width_now(width)
        folded = self.rail.folded
        im.set_next_window_pos((0, 0), im.Cond.ALWAYS)
        im.set_next_window_size((left, height), im.Cond.ALWAYS)
        begin = im.begin if folded else begin_with_margin  # folded, the icons fill the strip
        if begin(self.title, flags=im.WindowFlags.NO_RESIZE):
            if folded:
                self._folded_rail(left)
            else:
                self._rail(left)
        im.end()

        header = self._header_height(width - left)
        im.set_next_window_pos((left, 0), im.Cond.ALWAYS)
        im.set_next_window_size((width - left, header), im.Cond.ALWAYS)
        if begin_with_margin(
            f"{self.title} destination",
            flags=im.WindowFlags.NO_TITLE_BAR | im.WindowFlags.NO_RESIZE,
        ):
            if self.panel:
                im.text_unformatted(tr(self.panel["name"]))
                im.same_line()
                if action_button("step_help", id="tool_help"):
                    self.show_child_help()
                self.item_rects["tool_help"] = im.get_item_rect()
                if self.child_has_guide():
                    im.same_line()
                    if action_button("step_guide", id="tool_guide"):
                        self.start_child_guide()
                    self.item_rects["tool_guide"] = im.get_item_rect()
                text, warning = self._header_text()
                if warning:
                    im.push_style_color(im.Col.TEXT, _style.TEXT_WARNING)
                    im.text_wrapped(text)
                    im.pop_style_color(1)
                    self.item_rects["maturity"] = im.get_item_rect()
                else:
                    im.text_wrapped(text)
        im.end()
        self.child_box = (left, header, max(1.0, width - left), max(1.0, height - header - BAR))
        im.set_next_window_pos((left, height - BAR), im.Cond.ALWAYS)
        im.set_next_window_size((width - left, BAR), im.Cond.ALWAYS)
        if begin_with_margin(
            f"{self.title} status", flags=im.WindowFlags.NO_TITLE_BAR | im.WindowFlags.NO_RESIZE
        ):
            forward = tr("Stop" if self.fast_forwarding else self.fast_forward_caption)
            # The status keeps to the room left of Back / Run remaining / Next (cut, whole text as tooltip):
            # it must not run under the buttons, however long a step's message is.
            captions = [tr("Back"), *([forward] if self.steps else []), tr("Next")]
            captions += [tr("Finish")] if self.show_finish() else []
            gap = im.get_style().item_spacing[0]
            row = sum(button_width(text) + gap for text in captions)
            buttons_x = max(120.0, im.get_content_region_avail()[0] - row)
            im.text_ellipsis(tr(self.status), buttons_x - 2.0 * im.get_style().item_spacing[0])
            self.item_rects["status"] = im.get_item_rect()
            im.same_line(buttons_x)
            im.begin_disabled(not self._neighbour(-1))
            if im.button(tr("Back")):
                self.step(-1)
            self.item_rects["back"] = im.get_item_rect()
            im.set_item_tooltip(tr("Go to the previous step or tool."))
            im.end_disabled()
            im.same_line()
            if self.steps:
                # neutral: Next is the one step to press; Stop keeps its red
                if im.button(forward, role=None if self.fast_forwarding else "default"):
                    self.fast_forward()
                self.item_rects["fast_forward"] = im.get_item_rect()
                im.set_item_tooltip(
                    tr(
                        "Run this step and every step after it in order, waiting for each to "
                        "finish. Press again to stop."
                    )
                )
                im.same_line()
            im.begin_disabled(not self._can_go_on())
            # after the last step there is nothing next: the results are in, Finish is the way on
            last = self.finish_ready() and not self._neighbour(1)
            if im.button(tr("Next"), role="primary" if self.steps and not last else None):
                self.next_step()
            self.item_rects["next"] = im.get_item_rect()
            im.set_item_tooltip(tr("Run this step (where it has a run), then go to the next one."))
            im.end_disabled()
            if self.show_finish():
                im.same_line()
                if im.button(tr("Finish"), role="primary" if last else None):
                    self.finish()
                self.item_rects["finish"] = im.get_item_rect()
                im.set_item_tooltip(tr("Finish the workflow and keep its results."))
        im.end()
        if self.child:
            self.draw_child(self._painter, self.child, *self.child_box, local_coordinates=True)
        elif self.building and self.panel:
            draw_opening(tr(self.panel["name"]), self.child_box, f"{self.title} opening")
        elif self.selected in self.errors:
            im.set_next_window_pos((left, header), im.Cond.ALWAYS)
            im.set_next_window_size((width - left, height - header - BAR), im.Cond.ALWAYS)
            if im.begin(f"{self.title} tool unavailable", flags=im.WindowFlags.NO_RESIZE):
                im.text_wrapped(tr("The selected tool could not be opened."))
                im.text_wrapped(tr(self.errors[self.selected]))
                if im.button(tr("Retry")):
                    self.select(self.selected, retry=True)
                self.item_rects["retry"] = im.get_item_rect()
                im.set_item_tooltip(tr("Build the tool again."))
            im.end()
        if self._pending_next or self.fast_forwarding:
            self._advance()
        self.rail.draw_grip(left, 0.0, height, width)
        self.help.draw((0, 0, width, height))
        self.dialogs.draw((0, 0, width, height))
        if self.child_help:
            self.child_help.draw((0, 0, width, height))
        self.tour.draw(width, height)

    def _header_text(self) -> tuple[str, bool]:
        """What the header says of the open tool: its maturity warning (True), else its description."""
        panel = self.panel or {}
        flags = [flag for flag in MATURITY if panel.get(flag)]
        if flags:
            message = " ".join(panel[flag + "_message"] for flag in flags)
            return f"{MATURITY[flags[0]][0]} {tr(message)}", True
        return tr(panel.get("description", "")), False

    def _header_height(self, width: float) -> float:
        """The header's height in a pane *width* wide: the name's row and the whole description."""
        side, top = WINDOW_MARGIN
        text = im.calc_text_size(
            self._header_text()[0] or " ", wrap_width=max(1.0, width - 2.0 * side)
        )[1]
        return max(HEADER, 2.0 * top + im.get_frame_height_with_spacing() + text)

    def _names_width(self) -> float:
        """The rail's width in which every step's name can be read, also with its check behind it.

        Over the steps of both modes, so that Advanced does not move the tool."""
        longest = max(
            (
                im.calc_text_size(self._step_name(p["role"]) + _marker(p) + " ✓")[0]
                for p in self.tools
            ),
            default=0.0,
        )
        return min(max(RAIL_WIDTH, longest + RAIL_AROUND), RAIL_WIDEST)

    def _rail(self, left: float) -> None:
        """The rail unfolded: help, guide, example, mode, the search field and the steps by name."""
        if action_button("help"):
            self.help.show()
        self.item_rects["help"] = im.get_item_rect()
        im.same_line()
        if action_button("guide"):
            self.tour.start()
        self.item_rects["guide"] = im.get_item_rect()
        if callable(getattr(self, "load_example", None)):
            same_line_or_wrap(action_caption("example"))
            if action_button("example", enabled=not getattr(self, "example_busy", False)):
                self.load_example()
            # "load_example" is what the guides call it, the same as in a single tool
            self.item_rects["load_example"] = self.item_rects["example"] = im.get_item_rect()
        if self.has_modes:
            changed, value = im.checkbox(tr("Advanced") + "##hub_mode", self.advanced)
            if changed:
                self.set_advanced(value)
            self.item_rects["mode"] = im.get_item_rect()
            im.set_item_tooltip(
                tr(
                    "Simple: only the essential steps and inputs (the setup of step 0 covers the "
                    "detectors; checks run with their defaults in the background). Advanced: every "
                    "step, every setting."
                )
            )
        # The rail scrolls under the search field: more tools than the window is tall (a small
        # window, the interface magnified) stay reachable, and the field stays in sight.
        _, self.filter = im.begin_filtered_list(
            "rail",
            self.filter,
            tr("Search…"),
            tooltip=tr("Find tools by name or description."),
        )
        self.item_rects["search"] = im.get_item_rect()
        matching = {p["role"] for p in self.matching_panels()}
        for panel in self.panels:
            if panel.get("separator"):
                if not self.filter and self.shown(
                    panel
                ):  # an Advanced group has an Advanced caption
                    if panel.get("name"):
                        im.text_disabled(tr(panel["name"]))
                    else:
                        im.separator()
                continue
            if panel["role"] not in matching or not self.shown(panel):
                continue
            enabled = self.panel_enabled(panel["role"])
            im.begin_disabled(not enabled)
            if im.selectable(
                tr(panel["name"]) + _marker(panel) + "##" + panel["role"],
                self.selected == panel["role"],
                size=(im.get_content_region_avail()[0], 28),
                icon=panel.get("icon"),
            ):
                self.select(panel["role"])
            im.end_disabled()
            tip = " ".join(
                [tr(panel.get("description", ""))]
                + [panel[flag + "_message"] for flag in MATURITY if panel.get(flag)]
            )
            if not enabled:
                tip += " " + self.disabled_reason(panel["role"])
            im.set_item_tooltip(tip)
            self.item_rects["nav." + panel["role"]] = im.get_item_rect()
        if not matching:
            im.text_wrapped(tr("No matching tools."))
        im.end_filtered_list()

    def _folded_rail(self, left: float) -> None:
        """The rail folded to a strip: one icon per step, its name and state in the tooltip."""
        matching = {p["role"] for p in self.matching_panels()}
        for panel in self.panels:
            if panel.get("separator") or panel["role"] not in matching or not self.shown(panel):
                continue
            enabled = self.panel_enabled(panel["role"])
            im.begin_disabled(not enabled)
            name = tr(panel["name"]) + _marker(panel)
            if not enabled:
                name += " " + self.disabled_reason(panel["role"])
            if self.rail.item(
                name, self.selected == panel["role"], panel["role"], panel.get("icon")
            ):
                self.select(panel["role"])
            im.end_disabled()
            self.item_rects["nav." + panel["role"]] = im.get_item_rect()

    # ── input: the child gets what lands on it ────────────────────────────

    def _overlay_open(self, x: float | None = None, y: float | None = None) -> bool:
        """Whether input at (x, y) belongs to a window over the tool: a help window, or the guide's card. The rest of
        the screen stays live during a tour, so an awaited step's control (in the tool) can be pressed."""
        if self.help.open or bool(self.child_help and self.child_help.open):
            return True
        if not self.tour.active:
            return False
        card = self.tour.card_rect
        if x is None or y is None or card is None:
            return False
        return card[0] <= x < card[0] + card[2] and card[1] <= y < card[1] + card[3]

    def _inside(self, x, y):
        bx, by, bw, bh = self.child_box
        if self.rail.on_grip(x):  # the rail's grip on the edge, not the tool
            return False
        return bx <= x < bx + bw and by <= y < by + bh

    def pointer_press(self, x, y, button, modifiers=0, clicks=1):
        self._child_focus = self._inside(x, y) and not self._overlay_open(x, y)
        self._child_capture = self._child_focus
        super().pointer_press(x, y, button, modifiers, clicks)
        if self.child and self._child_capture:
            self.child.pointer_press(
                x - self.child_box[0], y - self.child_box[1], button, modifiers, clicks
            )

    def pointer_release(self, x, y, button, modifiers=0):
        super().pointer_release(x, y, button, modifiers)
        if self.child and self._child_capture:
            self.child.pointer_release(
                x - self.child_box[0], y - self.child_box[1], button, modifiers
            )
        self._child_capture = False

    def pointer_move(self, x, y, buttons=0, modifiers=0):
        super().pointer_move(x, y, buttons, modifiers)
        if self.child:
            self.child.pointer_move(
                x - self.child_box[0], y - self.child_box[1], buttons, modifiers
            )

    def wheel(self, x, y, steps, modifiers=0):
        if self.child and self._inside(x, y) and not self._overlay_open(x, y):
            self.child.wheel(x - self.child_box[0], y - self.child_box[1], steps, modifiers)
        else:
            super().wheel(x, y, steps, modifiers)

    def scroll(self, rows):
        if self.child and self._child_focus and not self._overlay_open():
            return self.child.scroll(rows)
        return super().scroll(rows)

    def key(self, key, text="", modifiers=0):
        if self.child and self._child_focus and not self._overlay_open():
            self._child_keys[int(key)] = self.child
            return self.child.key(key, text, modifiers)
        return super().key(key, text, modifiers)

    def key_release(self, key, text="", modifiers=0):
        """A key whose press went to a tool comes up there too, or a game keeps it held."""
        child = self._child_keys.pop(int(key), None)
        release = getattr(child, "key_release", None) if child is not None else None
        if callable(release):
            return release(key, text, modifiers)
        return False

    def focus_lost(self):
        """The window lost the keyboard: every key a tool still holds goes up there."""
        owners, self._child_keys = self._child_keys, {}
        for key, child in owners.items():
            release = getattr(child, "key_release", None)
            if callable(release):
                release(key, "", 0)

    def animating(self):
        # a walk (Run remaining, Next) goes on by the frames that ask whether the step is done
        busy = self.building or self.fast_forwarding or self._pending_next
        busy = busy or bool(getattr(self, "example_busy", False))  # its example is being made
        return bool(super().animating() or busy or (self.child and self.child.animating()))

    def next_frame_in(self):
        delays = [super().next_frame_in()]
        if self.child:
            delays.append(self.child.next_frame_in())
        return min((d for d in delays if d is not None), default=None)

    def on_files_dropped(self, paths):
        if not self.child or self._overlay_open():
            return False
        for name in ("on_paths_dropped", "on_files_dropped", "files_dropped"):
            handler = getattr(self.child, name, None)
            if callable(handler):
                return handler(paths) is not False
        return False

    def on_paths_dropped(self, paths):
        return self.on_files_dropped(paths)

    # ── persistence ───────────────────────────────────────────────────────

    def export_settings(self):
        children = {}
        for role, child in self.children.items():
            export = getattr(child, "export_settings", None) or getattr(child, "export_state", None)
            if callable(export):
                children[role] = export()
        state = {"selected": self.selected, "children": children, "advanced": self.advanced}
        if self.rail.export() is not None:
            state["rail_width"] = self.rail.export()
        if self.uses_setup:
            state["setup"] = json.loads(
                json.dumps(self.setup_model.get_settings(), default=lambda value: value.tolist())
            )
        return state

    def restore_settings(self, state):
        self.advanced = bool((state or {}).get("advanced", self.advanced))
        self.rail.restore((state or {}).get("rail_width"))
        setup_state = (state or {}).get("setup") if self.uses_setup else None
        dropped_setup = False
        if (
            isinstance(setup_state, dict)
            and self.library_setup_wins
            and not str(setup_state.get("setup_name") or "")
        ):
            # An unsaved working copy (e.g. detectors proposed from a file) does not outlive the
            # session: the library's last used setup opens instead, and every stored one is listed.
            setup_state, dropped_setup = None, True
        elif isinstance(setup_state, dict) and self.library_setup_wins:
            setup_state = self._library_version(setup_state)
        if isinstance(setup_state, dict):
            from chisurf.core.setup_channel_definition import ChannelDefinition

            restored = ChannelDefinition(setup_state)
            self.setup_model.data = restored.data
            self.setup_model.current_name = restored.current_name
            self._shared_setup_changed(self.setup_model.get_settings())
        roles = {p["role"] for p in self.tools}
        for role, data in (state or {}).get("children", {}).items():
            if role in roles:
                child = self.ensure_child(role)
                restore = getattr(child, "restore_settings", None) or getattr(
                    child, "restore_state", None
                )
                if callable(restore):
                    if (
                        role == "setup"
                        and (isinstance(setup_state, dict) or dropped_setup)
                        and getattr(child, "model", None) is self.setup_model
                    ):
                        child.page.restore_state(data.get("page", data))
                        # The store is still listed on the step's first frame (every stored setup
                        # stays selectable); only "open the last used one" yields to a restored setup.
                        if isinstance(setup_state, dict) and hasattr(child, "open_last_used"):
                            child.open_last_used = False
                        continue
                    # A child may restore in place, not only assign a new model.
                    # Detach it so saved child state cannot corrupt hub authority.
                    if role in self.uses_setup:
                        from chisurf.core.setup_channel_definition import ChannelDefinition

                        for editor in self._hosted.get(role, []):
                            editor.model = ChannelDefinition(self.setup_model.get_settings())
                            editor.model.on_changed = editor._own_on_changed
                    restore(data)
                    if role in self.uses_setup:
                        self._host_setup(role, child)
        if (state or {}).get("selected") in roles:
            self.select(state["selected"], by_user=False)

    def close(self):
        self._collect_build(wait=True)
        for child in self.children.values():
            close = getattr(child, "close", None)
            if callable(close):
                close()
        self.children.clear()
        self._hosted.clear()
        self._setup_handed.clear()


__all__ = ["BAR", "HEADER", "ToolHubApp", "plugin_factory"]
