"""Press what the click sweep leaves out: every button that computes, on the tool's own example.

The click sweep (:mod:`test.e2e.test_click_all_plugins`) skips controls named *run*, *fit*,
*compute*, *simulate* or *apply*: it checks delivery and layout, not science. So a calculation that
raises on the tool's own example was in no test. This sweep loads the example the way the guided
tour does, walks the pages (rail entries and tabs) and on each page presses the computing buttons
from top to bottom, waits for the job and reads the window:

* an exception, in the frame, on a worker thread or logged with a traceback;
* a programming error shown as the message to the user (``'NoneType' object has no attribute ...``);
* drawn text that is an unfilled template or an object's ``repr``.

Messages that say what is missing ("Load a decay first") are the tool answering, not a defect; they
are kept in the result under ``messages``. The harness's guards stay in place: no network, no other
process, dialogs take the example's files or cancel.
"""

from __future__ import annotations

import logging
import re
import threading
import time
import traceback
from pathlib import Path

from test.e2e.clipped import clipped
from test.e2e.usability_rules import (
    REPEATABLE,
    STRICT,
    header_captions,
    is_stop,
    usability_findings,
)

#: What a computing button is called.
COMPUTE = re.compile(
    r"(run|comput|calculat|analy[sz]|fit|simulat|apply|generat|optimi[sz]|estimat|correlat|"
    r"process|build|make|create|refresh|recalc|preview|sampl|scan|find|detect|segment|select|"
    r"classif|cluster|predict|evaluat|start|update|next|plot|show|add|auto|reset|guess|train|"
    r"measure|execute|search|bin|split|merge|convert|import|load example|example|demo)",
    re.I,
)
#: What stays untouched even with the guards: accounts, services, hardware, installs, whole-file or store removal.
FORBIDDEN = re.compile(
    r"(oauth|auth|login|logout|signin|account|credential|token|connect|upload|download|publish|"
    r"deploy|submit|remote|server|hardware|device|acqui|record|shutdown|reset_database|drop|erase|"
    r"terminate|install|archive|sync|send|commit|capture|laser|shutter|user[ _-]*editor|"
    r"switch[ _-]*user|lsp|rpc|secret|reveal|quit|close_(window|about|app|host)|delete|remove|"
    r"clear|(^|[^a-z])(save|export|browse|stop|cancel)([^a-z]|$))",
    re.I,
)
#: Tools whose computing buttons drive an instrument, a package manager or a service.
EXCLUDED_TOOLS = re.compile(r"(^|_)(acq|acquisition|updater|laser|shutter|instrument|stage)(_|$)")
#: Pages of a hub that drive the package manager: drawn, their buttons left alone.
EXCLUDED_PAGES = re.compile(r"^\W*(packages|environments|updates)\b", re.I)
#: A programming error that reached the user as text.
PROGRAMMING_ERROR = re.compile(
    r"(NoneType|has no attribute|unexpected keyword|positional argument|not subscriptable|"
    r"object is not (iterable|callable)|Traceback \(most|\b(Key|Type|Attribute|Name|Index|Value|"
    r"Assertion|Runtime|ZeroDivision|Import|ModuleNotFound|NotImplemented)Error\b|"
    r"name '\w+' is not defined|index out of range|out of bounds for axis|could not be broadcast|"
    r"division by zero|unsupported operand|zero-size array|setting an array element|"
    r"truth value of an array|<[\w.]+ object at 0x|wrong number or types of arguments)"
)
#: A template nobody filled: ``{0}``, ``{name}``, ``%s``, ``%(x)d``.
TEMPLATE = re.compile(r"(\{\d*\}|\{[a-z_]+(:[^}]*)?\}|%\(\w+\)[sdf]|%[sd](?![a-z]))")
#: A message worth reading in the result.
MESSAGE = re.compile(
    r"(error|fail|cannot|can't|could not|couldn't|invalid|missing|no data|not found)", re.I
)
#: Pages, buttons per page and pictures one tool may take.
MAX_PAGES, MAX_BUTTONS, MAX_SHOTS = 40, 14, 10
#: Seconds one job may take on the example.
JOB_TIMEOUT = 90.0
#: A job shorter than this (in seconds) needs no Stop.
NO_STOP_SECONDS = 5.0


class _Watch(logging.Handler):
    """Collect tracebacks from the log and from worker threads."""

    def __init__(self):
        super().__init__(level=logging.WARNING)
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def emit(self, record):
        """Keep a record with a traceback as an error, the rest as a warning."""
        message = record.getMessage()
        if record.exc_info and record.exc_info[1] is not None:
            text = "".join(traceback.format_exception(*record.exc_info))
            self.errors.append(f"{record.name}: {message}\n{text}"[-3000:])
        elif PROGRAMMING_ERROR.search(message):
            self.errors.append(f"{record.name}: {message}"[-3000:])
        else:
            self.warnings.append(f"{record.name}: {message}"[:300])


def _animating(driver):
    """Whether a worker runs: the tool asks for frames by itself, or says that it is busy (one that
    looks again every tenth of a second does not animate)."""
    from chisurf.emtk.busy_overlay import busy_state

    animating = getattr(driver.app, "animating", None)
    return bool(callable(animating) and animating()) or busy_state(driver.app) is not None


def _wait(driver, seconds, always_animated=False):
    """Draw until no job is left; whether that happened within *seconds*.

    Workers that bypass the job gate show only in the tool's request for frames, so that counts
    too -- unless the tool animates all the time (*always_animated*: a game).
    """
    from chisurf.emtk import idle, job_gate

    end = time.monotonic() + seconds
    driver.frame(2)
    while time.monotonic() < end:
        try:
            driver.settle(timeout=max(0.1, min(5.0, end - time.monotonic())))
        except TimeoutError:
            continue
        at_work = job_gate.active() or idle.at_work(driver.app) or _animating(driver)
        if not job_gate.active() and (always_animated or not at_work):
            driver.frame(3)
            return True
        time.sleep(0.01)
        driver.frame()
    return False


def _busy_with(driver):
    """What a tool that did not come to rest is waiting for, for the finding's text."""
    from chisurf.emtk import idle, job_gate

    app = driver.app
    held = [name for name in idle._OWNERS if idle.at_work(getattr(app, name, None))]
    if job_gate.active():
        held.append("a job of the gate")
    if getattr(app, "wants_frame", False):
        held.append("a widget asks for frames")
    return ", ".join(held) or "its own animating()"


def control_recorder(harness):
    """A recorder of the controls each frame draws: kind, label, rectangle and whether enabled."""
    from emtk import im

    from test.gui.emtk_port_parity import ControlRecorder

    class Recorder(ControlRecorder):
        """Rows with the rectangle and the enabled state of each control."""

        def _wrap(self, kind, func):
            wrapped = super()._wrap(kind, func)

            def record(*args, **kwargs):
                outer = self._depth == 0
                value = wrapped(*args, **kwargs)
                if outer and self.rows:
                    from emtk.im_core import ItemFlags

                    ctx = im.get_current_context()
                    self.rows[-1].update(
                        rect=harness.painter_rectangle(ctx.p, im.get_item_rect()),
                        clip_rect=harness.painter_rectangle(ctx.p, ctx.clip_rect),
                        visit_id=f"{kind}:{id(ctx.storage)}:{im.get_item_id()!r}",
                        enabled=not bool(ctx.item_flags & ItemFlags.DISABLED),
                        scrollable=any(len(child) > 6 and child[6] for child in ctx._child),
                    )
                return value

            return record

    return Recorder()


def layout_findings(painter, rows, region=None) -> list[str]:
    """Texts of the drawn frame a user cannot read whole: cut, clipped or on top of each other.

    Table cells and list rows hold content and are cut by design, with the whole text in the
    tooltip; what is left are captions, hints, status lines and results. For a person to look at,
    not judged. *region* ``(x, y, w, h)`` limits the search to a part of the window.
    """
    from emtk.testing_realistic import clipped_texts

    from test.gui.emtk_layout_checks import boxes

    content = [
        row["rect"]
        for row in rows
        if row.get("kind") in ("begin_table", "selectable", "tree_node", "list_box")
        and row.get("rect")
    ]

    def inside(rect, x, y):
        return rect[0] <= x <= rect[0] + rect[2] and rect[1] <= y <= rect[1] + rect[3]

    def wanted(x, y):
        return (region is None or inside(region, x, y)) and not any(
            inside(rect, x, y) for rect in content
        )

    shown = [b for b in boxes(painter) if wanted(b[0] + 1.0, b[1] + b[3] / 2.0)]
    found = [f"cut: {b[4].strip()}" for b in shown if b[4].strip().endswith("\u2026")]
    found += [
        f"clipped {hit['hidden_px']:.0f} px: {hit['text'].strip()}"
        for hit in clipped_texts(painter)
        if wanted(hit["visible"][0] + 1.0, hit["visible"][1] + 2.0)
    ]
    for i, a in enumerate(shown):
        for b in shown[i + 1 :]:
            w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
            h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
            if w > 2.0 and h > 3.0 and a[4] != b[4]:
                found.append(f"overlap: {a[4].strip()} / {b[4].strip()}")
    return found


def compute(harness, plugin_id, result, png_path):
    """Load the example of *plugin_id*, press its computing buttons, judge what it shows.

    Parameters
    ----------
    harness : module
        The click sweep running as the worker (its helpers and its variant).
    plugin_id : str
        Manifest id.
    result : dict
        Worker result; findings are appended to ``errors``.
    png_path : Path
        Picture of the last state; the pages go beside it as ``<plugin>__NN.png``.
    """
    from emtk.testing import Driver

    from chisurf.emtk import job_gate
    from chisurf.emtk.busy_overlay import busy_state
    from chisurf.emtk.plugins import load_plugin

    watch = _Watch()
    root = logging.getLogger()
    root.addHandler(watch)
    hook, threading.excepthook = (
        threading.excepthook,
        lambda args: watch.errors.append(
            "worker thread: "
            + "".join(
                traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)
            )[-3000:]
        ),
    )
    result.update(phase="factory", computed=[], messages=[], pages=[], shots=[], empty_plots=[])
    harness.checkpoint(result)
    app = harness.CURRENT_APP = load_plugin(plugin_id, persist=False)
    driver = Driver(app, harness.VARIANT.get("size", harness.SIZE))
    recorder = control_recorder(harness)
    seen_layout: set = set()
    seen_usability: set = set()
    seen_messages: set = set()
    reported: set = set()
    unrested = plugin_id in harness.ALWAYS_ANIMATED

    def rows(kinds):
        """The controls of *kinds* on screen now, in reading order."""
        recorder.rows.clear()
        driver.frame()
        size = harness._layout_size(driver)
        found = {}
        for row in recorder.rows:
            if row.get("kind") in kinds and row.get("enabled", True) and row.get("rect"):
                visible = harness.visible_rectangle(row, size)
                if visible is not None:
                    found[row["visit_id"]] = dict(row, rect=visible)
        return sorted(found.values(), key=lambda r: (round(r["rect"][1] / 8), r["rect"][0]))

    def judge(where):
        """Read the window and the logs after *where*."""
        texts = [str(entry[5]).strip() for entry in driver.painter.texts]
        for text in texts:
            finding = None
            if PROGRAMMING_ERROR.search(text):
                finding = "programming error shown"
            elif TEMPLATE.search(text) and plugin_id not in harness.CONTENT_VIEWERS:
                finding = "unfilled template shown"
            if finding and (finding, text) not in reported:
                reported.add((finding, text))
                kind = "errors" if finding.startswith("programming") else "templates"
                result.setdefault(kind, []).append(f"{where}: {finding}: {text[:400]}")
            if MESSAGE.search(text) and text not in seen_messages:
                seen_messages.add(text)
                result["messages"].append(f"{where}: {text[:300]}")
        while watch.errors:
            error = watch.errors.pop(0)
            last = error.strip().splitlines()[-1]
            if last not in reported:
                reported.add(last)
                result["errors"].append(f"{where}: {error}")

    def dismiss():
        """Close a dialog, guide or help window a press opened."""
        tour = harness.tour_for(app)
        if tour is not None and getattr(tour, "active", False):
            tour.stop()
        for owner in (app, getattr(app, "header_gui", None)):
            for attr in ("help_window", "help"):
                window = getattr(owner, attr, None)
                if callable(getattr(window, "hide", None)):
                    window.hide()
        # Escape closes the window under the pointer: a preview or a question in the middle.
        width, height = harness._layout_size(driver)
        for _ in range(3):
            driver.hover((width / 2.0, height / 2.0))
            driver.escape()
            driver.frame()
            if not harness.dialog_open(app):
                break

    def take_workspace_row():
        """Without an example of its own a tool gets the workspace's: pick the first seeded row."""

        class Waiting:
            """What :func:`pick_workspace_row` asks: whether nothing was handed over yet."""

            @property
            def awaiting(self):
                texts = " ".join(str(entry[5]) for entry in driver.painter.texts)
                return "Using " not in texts

        if harness.pick_workspace_row(driver, Waiting(), result):
            if not _wait(driver, JOB_TIMEOUT, unrested):
                result["errors"].append(f"workspace row: still loading ({_busy_with(driver)})")
            judge("workspace row")
            dismiss()

    def layout(where):
        """Record the texts of this state a user cannot read whole."""
        for text in layout_findings(driver.painter, recorder.rows):
            if text not in seen_layout:
                seen_layout.add(text)
                result.setdefault("layout", []).append(f"{where}: {text[:200]}")

    def usability(where):
        """Hold this state against the rules of :mod:`test.e2e.usability_rules`."""
        size = harness._layout_size(driver)
        if where == "opened":
            result["header"] = header_captions(recorder.rows, size)
        at_rest = not _animating(driver) and not harness.dialog_open(app)
        if at_rest:
            # The work may have ended after the last frame was drawn: judge a frame drawn at rest.
            driver.frame(1)
            at_rest = not _animating(driver)
        for rule, what in usability_findings(
            driver.painter.texts,
            recorder.rows,
            size,
            state=where,
            at_rest=at_rest,
        ):
            if (rule, what) in seen_usability:
                continue
            seen_usability.add((rule, what))
            result.setdefault("usability", []).append(f"{where}: {rule}: {what[:200]}")
            if rule in STRICT:
                result["errors"].append(f"{where}: {rule}: {what[:200]}")

    def shoot(where):
        """Keep a picture of this state."""
        if len(result["shots"]) >= MAX_SHOTS:
            return
        path = Path(png_path).with_name(f"{Path(png_path).stem}__{len(result['shots']):02d}.png")
        driver.hover((-1, -1))
        recorder.rows.clear()
        driver.frame()
        layout(where)
        usability(where)
        cut = clipped(driver)
        for text in cut:
            if text not in seen_layout:
                seen_layout.add(text)
                result.setdefault("clipped", []).append(f"{where}: {text[:200]}")
        driver.frame(2)
        driver.screenshot(path)
        result["shots"].append([where, path.name])

    def drawn():
        """What is on screen with the pointer away: texts, controls, and the picture itself."""
        driver.hover((-1, -1))
        recorder.rows.clear()
        driver.frame()
        controls = [(r.get("label"), r.get("enabled"), r.get("rect")) for r in recorder.rows]
        picture = Path(png_path).with_name(f"{Path(png_path).stem}__press.png")
        driver.screenshot(picture)
        try:
            return [str(t[5]) for t in driver.painter.texts], controls, picture.read_bytes()
        finally:
            picture.unlink(missing_ok=True)

    def stop_in_view():
        """Whether the window itself offers a Stop now (a workflow's *Run remaining* turns into one)."""
        recorder.rows.clear()
        driver.frame()
        return any(r.get("enabled", True) and is_stop(r) for r in recorder.rows)

    def press(row, where):
        """Click one control, wait for its job, judge the window."""
        result.update(phase="compute", current_control=where)
        harness.checkpoint(result)
        before = _animating(driver)
        shown = None if before or REPEATABLE.search(where) else drawn()
        driver.click(row["rect"])
        ran = bool(job_gate.active() or _animating(driver))
        started = time.monotonic()
        endless = busy_state(app) is not None and not stop_in_view()
        work_shown = busy_state(app)  # after a frame: a tool may enable its Stop only then
        endless = endless and work_shown is not None and work_shown.stop is None
        rested = _wait(driver, JOB_TIMEOUT, before)
        lasted = time.monotonic() - started
        if endless and lasted > NO_STOP_SECONDS:
            result.setdefault("usability", []).append(
                f"{where}: no stop: the job ran {lasted:.0f} s and cannot be ended"
            )
        if not rested:
            result["errors"].append(
                f"{where}: still running after {JOB_TIMEOUT:g} s ({_busy_with(driver)})"
            )
            return False
        judge(where)
        if "Load example" in where:
            driver.hover((-1, -1))
            recorder.rows.clear()  # the rows drawn while it loaded, with its Stop, are not this state
            driver.frame()
            usability("example")
        # The same work done again shows the same result: that is an answer, not silence.
        if shown is not None and not ran and not _animating(driver) and drawn() == shown:
            result.setdefault("usability", []).append(f"{where}: silent: nothing changed on screen")
        dismiss()
        return True

    navigation = ("begin_tab_item", "selectable")
    done: set = set()

    def page_key(row):
        """A page's identity: a fold is one page, open (▼) or closed (▶)."""
        return row.get("kind"), str(row.get("id")).lstrip("▼▶ ")

    def work(page):
        """Press the computing buttons of the page that is shown."""
        pressed = 0
        while pressed < MAX_BUTTONS:
            fresh = [
                row
                for row in rows(("button", "small_button"))
                if (row.get("label"), row.get("id")) not in done
                and COMPUTE.search(f"{row.get('id')} {row.get('label')}")
                and not FORBIDDEN.search(f"{row.get('id')} {row.get('label')}")
                and any(c.isalnum() for c in str(row.get("label") or row.get("id")).split("##")[0])
            ]
            if not fresh:
                return pressed
            row = fresh[0]
            done.add((row.get("label"), row.get("id")))
            name = f"{page} / {str(row.get('label') or row.get('id')).split('##')[0] or row['id']}"
            if not press(row, name):
                return pressed
            result["computed"].append(name)
            pressed += 1
        return pressed

    try:
        with recorder.installed(), harness.recorded_plots():
            driver.frame(4)
            shoot("opened")  # what a user meets first, before any data
            job_gate.arm()
            job_gate.release()  # count the jobs, never hold them
            tour = harness.tour_for(app)
            if tour is not None:
                result["phase"] = "example"
                harness.checkpoint(result)
                try:
                    tour.start()
                    driver.frame(2)
                    if tour.active:
                        harness.advance_tour(driver, tour, result, _Rows(recorder), None)
                except AssertionError as error:
                    result["example_not_loaded"] = str(error)[:300]
                tour.stop()
                if not _wait(driver, JOB_TIMEOUT, unrested):
                    result["errors"].append(f"example: still loading ({_busy_with(driver)})")
                judge("example")
                dismiss()
            if result.get("workspace") and (tour is None or "example_not_loaded" in result):
                take_workspace_row()
            # Only a guide that waits for Load example has loaded it by now; a workflow's guide asks for
            # something else first, and its example is judged when the button is pressed below.
            loaded = result.get("tour_await_target") == "load_example"
            shoot("example" if loaded else "guide")
            excluded = bool(EXCLUDED_TOOLS.search(plugin_id))
            if not excluded:
                if work("start"):
                    shoot("start")
                visited: set = set()
                while len(visited) < MAX_PAGES:
                    pages = [
                        row
                        for row in rows(navigation)
                        if page_key(row) not in visited
                        and not FORBIDDEN.search(f"{row.get('id')} {row.get('label')}")
                    ]
                    if not pages:
                        break
                    row = pages[0]
                    visited.add(page_key(row))
                    page = str(row.get("label") or row.get("id")).split("##")[0] or str(row["id"])
                    if not press(row, f"page {page}"):
                        break
                    result["pages"].append(page)
                    pressed = 0 if EXCLUDED_PAGES.search(page) else work(page)
                    if pressed or len(result["pages"]) <= 3:
                        shoot(page)
            job_gate.disarm()
        judge("end")
        result["warnings_logged"] = sorted(set(watch.warnings))[:40]
        assert driver.painter.texts, "the window is empty after the sweep"
    finally:
        threading.excepthook = hook
        root.removeHandler(watch)
        try:
            driver.hover((-1, -1))
            driver.frame(2)
            driver.screenshot(png_path)
        finally:
            close = getattr(app, "close", None)
            if callable(close):
                close()


class _Rows:
    """The recorder as the harness's tour helper reads it."""

    def __init__(self, recorder):
        self._recorder = recorder
        self.input_values: dict = {}

    @property
    def rows(self):
        """Rows of the frames drawn since the last clear."""
        return self._recorder.rows
