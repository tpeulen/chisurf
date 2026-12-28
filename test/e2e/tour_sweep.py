"""Walk a tool's guided tour from its first to its last step, the way a user does.

The click sweep (:mod:`test.e2e.test_click_all_plugins`) follows a tour only to the first step that
waits for an action. This one goes to *Finish*: on each step the highlighted control must be drawn,
a step that waits must be satisfied by operating exactly that control, the job it starts must come to
an end, and *Next* must then lead on. A step that fails is recorded and passed by force, so one run
names every broken step of the tour.

What it finds per step (``result["steps"]``):

* ``no target``: the step names a control the window does not draw, so the card points at nothing;
* ``cannot be done``: the highlighted control was used, or is greyed, and *Next* is still grey;
* ``still running``: the job the step started did not end;
* ``the hint names``: the hint says "press **X**" and nothing in the window is called X;
* ``text cut``: the card holds more text than it shows;
* a traceback, in the frame, on a worker thread or in the log.
"""

from __future__ import annotations

import html
import importlib
import logging
import os
import re
import threading
import time
import traceback
from contextlib import contextmanager
from pathlib import Path

from test.e2e.compute_sweep import PROGRAMMING_ERROR, _busy_with, _Rows, _wait, _Watch

#: Seconds the job one step starts may take on the tool's own example; most of the time a whole tool
#: has where a slow computer gives it more (``CHISURF_E2E_TIMEOUT``). The longest is ebFRET's: 25 s of
#: computing on a laptop, 130 s on an old server core.
STEP_TIMEOUT = max(150.0, 0.75 * float(os.environ.get("CHISURF_E2E_TIMEOUT") or 0.0))
#: Seconds a tool that runs until the user stops it is watched after its start, and at each later step.
WATCH_AFTER_START, WATCH_LATER = 25.0, 3.0
#: What stands around the name on a button, a tab or a page: a pictogram, a number, a tick.
CAPTION_SIGN = re.compile(r"^(?:\d+\.\s+|[^\w\s(]+\s+)+|(?:\s*[…:.]|\s+[^\w\s)]+|\s+\(\d+\))+$")
#: Frames drawn before a step's target must be there (a page opens, a picture is uploaded).
SETTLE_FRAMES = 14


#: Tours of windows inside a tool, which its manifest does not name: ``<tool>.<part>`` -> factory.
PARTS = {
    "formats.burst_folders": "chisurf.plugins.core.formats.burst_folders.gui.app:create_app",
    "fret_check.page": "chisurf.plugins.burst.fret_check.app.frame:make_app",
    "fret_docking.docking": "chisurf.plugins.modelling.fret.gui.docking_card:make_app",
    "fret_docking.pair_selection": "chisurf.plugins.modelling.fret.gui.pair_selection_app:make_app",
    "quenching_estimator.analysis": "test.e2e.tour_sweep:short_quenching_analysis",
    "setup.acquisition": "chisurf.plugins.core.setup.gui.acq_app:make_app",
    "setup.fonts": "chisurf.plugins.core.setup.gui.fonts_app:make_app",
    "updater.packages": "chisurf.plugins.core.updater.gui.package_app:PackageApp",
}


def short_quenching_analysis():
    """The Analysis page of the quenching tool with a run of seconds: the shipped measurements, a
    stand-in for the site tables and few searches. The quick preset itself takes about 20 minutes."""
    from chisurf.plugins.quenching_estimator.gui.analysis_card import AnalysisModel, make_card
    from chisurf.plugins.quenching_estimator.test.test_emtk_analysis_card import FAST
    from chisurf.plugins.quenching_estimator.test.test_inference_graph_fit import FakeLibrary

    model = AnalysisModel(library=FakeLibrary(), fit_overrides=FAST)
    model.workers = 1
    return make_card(model)


#: Tours of the steps only a workflow has: ``<workflow>.<step>`` -> (workflow, role of the step).
#: They are walked inside the workflow, on its example.
WORKFLOW_STEPS = {
    "burst_analysis.setup_selection": ("burst_analysis", "setup"),
    "burst_analysis.data_selection": ("burst_analysis", "data"),
    "burst_analysis.more_samples": ("burst_analysis", "more"),
}


def open_step(driver, role: str):
    """Load the workflow's example, open the step *role* and return the step's tour.

    A step that waits for results of the earlier ones (*More samples*) gets them: they are run.
    """
    from chisurf.emtk.tool_hub import start_step_guide

    app = driver.app

    def until(done):
        end = time.monotonic() + STEP_TIMEOUT
        driver.frame(2)
        while time.monotonic() < end and not done():
            driver.frame()
            time.sleep(0.01)

    app.load_example()
    until(lambda: getattr(app, "example_busy", False) is not True and not app.animating())
    if not app.panel_enabled(role):
        app.fast_forward()
        until(lambda: app.panel_enabled(role))
    app.select(role)
    driver.frame(4)
    child = app.ensure_child(role)
    start_step_guide(child)  # as *Step guide* does: without cards on buttons a step does not draw
    return child.tour


def open_tool(tool: str):
    """The window of a tool, or of the part of one (:data:`PARTS`)."""
    from chisurf.emtk.plugins import load_plugin

    if tool not in PARTS:
        return load_plugin(WORKFLOW_STEPS.get(tool, (tool, ""))[0], persist=False)
    module, factory = PARTS[tool].split(":")
    return getattr(importlib.import_module(module), factory)()


def tour_card_overflow(driver, tour) -> float:
    """Height in pixels of the card's text that lies below the card's own text area."""
    return float(getattr(tour, "overflow", 0.0) or 0.0)


def stopped_by_a_later_step(app, steps, index) -> bool:
    """Whether the tool runs now and goes on until a step after *index* asks the user to press Stop."""
    owners = (app, getattr(app, "model", None))
    runs = any(getattr(o, name, False) is True for o in owners for name in ("running", "busy"))
    return runs and any(
        step.get("await") and (step.get("target") or {}).get("name") == "stop"
        for step in steps[index + 1 :]
    )


def shown_rect(driver, tour, harness):
    """The rectangle the tour highlights now, or ``None``: what the user sees, not a cached one."""
    target = tour._target_key(tour.steps[tour.step_idx].get("target"))
    if not target:
        return None
    rect = tour.target_rect()
    if rect is None:
        return None
    return harness.visible_rectangle(
        {"rect": rect, "clip_rect": (0, 0, *harness._layout_size(driver))},
        harness._layout_size(driver),
    )


def number_shown(driver, rect):
    """The number a field shows (``4.0000 ns`` -> 4.0), or ``None`` when it shows something else."""
    if rect is None or rect[3] > 40.0:
        return None
    x, y, w, h = rect
    shown = [
        str(entry[5]).strip()
        for entry in driver.painter.texts
        if x <= entry[0] <= x + w and y - 2 <= entry[1] + entry[3] / 2 <= y + h + 2
    ]
    found = re.fullmatch(r"([-+]?\d+(?:\.\d*)?(?:[eE][-+]?\d+)?)(\s*\D{0,6})?", " ".join(shown))
    if found is None:
        return None
    text = found.group(1)
    return float(text) if re.search(r"[.eE]", text) else int(text)


def value_to_enter(app, step, target, driver=None, rect=None):
    """What to type into the step's field, or ``None`` when the target is not a field.

    The step says it (``await.value``) when the value matters for what comes next; else a number of
    the model is moved by a tenth, as a user trying the field out would.
    """
    given = step["await"].get("value") if isinstance(step.get("await"), dict) else None
    if given is not None:
        return str(given)
    values = [getattr(owner, target, None) for owner in (getattr(app, "model", None), app)]
    if driver is not None:
        values.append(number_shown(driver, rect))
    for value in values:
        if isinstance(value, bool) or callable(value):
            return None
        if isinstance(value, int):
            return str(value + 1)
        if isinstance(value, float):
            return f"{value * 1.1 if value else 1.0:.6g}"
    return None


def enter(driver, rect, text):
    """Click a field, replace what it holds and press Enter; in a choice, take the entry *text*."""
    from emtk import keys
    from emtk.events import CONTROL_MODIFIER

    x, y, w, h = rect
    drawn = [
        e
        for e in driver.painter.texts
        if x <= e[0] <= x + w and y - 2 <= e[1] + e[3] / 2 <= y + h + 2 and str(e[5]).strip()
    ]
    option = next((e for e in drawn if str(e[5]).strip() == text), None)
    if len(drawn) > 1 and option is not None:  # options side by side: click the one named
        driver.click((option[0] + option[2] / 2, option[1] + option[3] / 2))
        driver.frame(2)
        return
    # The left part of the field: number fields have their arrows on the right.
    driver.click((x + w * 0.3, y + min(h * 0.5, 14.0)))
    driver.frame(2)
    entry = next(  # a choice opened its list: take the entry with these words
        (
            e
            for e in driver.painter.texts
            if str(e[5]).strip() == text and not y - 2 <= e[1] + e[3] / 2 <= y + h + 2
        ),
        None,
    )
    if entry is not None:
        driver.click((entry[0] + entry[2] / 2, entry[1] + entry[3] / 2))
        driver.frame(2)
        return
    driver.press(ord("A"), CONTROL_MODIFIER)
    driver.type(text)
    driver.press(keys.KEY_RETURN)
    driver.frame(2)


def drag(driver, start, end):
    """Press at *start*, move to *end* in steps and release there."""
    from emtk.events import LEFT_BUTTON

    driver.hover(start)
    surface = driver.surface
    surface.on_pointer_press(*start, LEFT_BUTTON, 0)
    driver.frame()
    for part in (0.25, 0.5, 0.75, 1.0):
        at = tuple(a + (b - a) * part for a, b in zip(start, end))
        surface.on_pointer_move(*at, LEFT_BUTTON, 0)
        driver.frame()
    surface.on_pointer_release(*end, LEFT_BUTTON, 0)
    driver.frame(2)


def free_point(tour, rect):
    """A point of *rect* the tour's card does not cover (the user moves the card otherwise)."""
    x, y, w, h = rect
    card = tour.card_rect
    for fy in (0.5, 0.25, 0.75, 0.1, 0.9):
        for fx in (0.5, 0.25, 0.75, 0.1, 0.9):
            px, py = x + w * fx, y + h * fy
            if card is None or not (
                card[0] <= px <= card[0] + card[2] and card[1] <= py <= card[1] + card[3]
            ):
                return px, py
    return None


def try_as_a_user(driver, tour, app, step, target):
    """What a user does with a field or a picture; ``True`` when the step took it."""
    rect = tour.target_rect()
    if rect is None:
        return False
    text = value_to_enter(app, step, target, driver, rect)
    if text is not None:
        enter(driver, rect, text)
        if not tour.awaiting:
            return True
    at = free_point(tour, rect)
    if at is None:
        raise AssertionError(f"the tour's card covers {target!r}")
    if min(rect[2], rect[3]) > 60.0:
        drag(driver, at, (at[0] + 30.0, at[1] + 12.0))
        if tour.awaiting:
            driver.wheel(1, at)
            driver.frame(2)
    else:
        driver.click(at)
        driver.frame(2)
        if tour.awaiting:  # a line of a plot is dragged, not clicked
            drag(driver, at, (at[0] + 30.0, at[1]))
    return not tour.awaiting


def names_not_drawn(driver, tour, step) -> list[str]:
    """The names in bold in the hint of an awaited step that stand nowhere in the window: a reader
    told to "press **run**" looks for a button of that name, not for *Compute*. The value to
    choose or to type (``value``, a number) is not there yet."""
    awaited = step["await"] if isinstance(step.get("await"), dict) else {}
    hint, value = step.get("hint") or awaited.get("hint"), str(awaited.get("value", ""))
    left, top, width, height = tour.card_rect or (0.0, 0.0, 0.0, 0.0)

    def bare(caption: str) -> str:
        return CAPTION_SIGN.sub("", caption.strip()) or caption.strip()

    drawn = {
        bare(str(text))
        for x, y, _w, _h, _align, text, *_ in driver.painter.texts
        if not (left <= x < left + width and top <= y < top + height)  # the card names it itself
    }
    names = [html.unescape(name) for name in re.findall(r"<b>([^<]+)</b>", str(hint or ""))]
    wanted = [name for name in names if name != value and not name.replace(".", "").isdigit()]
    return [name for name in wanted if bare(name) not in drawn]


def hold_at_greyed_controls(tour):
    """Take from *tour* the way past a greyed control: here a step that can only be passed that way
    is a finding, not a step a user has done."""
    kind = type(tour)
    tour.__class__ = type(
        kind.__name__, (kind,), {"_refused": property(lambda _: False, lambda _, value: None)}
    )
    return tour


def load_example(driver, tour, step):
    """Press *Load example* when the step's hint says so; ``True`` when it was pressed.

    The tour is walked as by a new user: the workspace is empty, so a step "pick a row" can only
    be done with an example. The button is found as a user finds it: by its words, the one nearest
    to what the step points at.
    """
    hint = step["await"].get("hint", "") if isinstance(step.get("await"), dict) else ""
    if "Load example" not in hint:
        return False
    drawn = [e for e in driver.painter.texts if str(e[5]).strip().endswith("Load example")]
    # a sentence that ends with the words is not the button: a button's caption is short
    drawn = [e for e in drawn if len(str(e[5]).strip()) < 20]
    if not drawn:
        raise AssertionError("the step says 'Load example' and no such button is drawn")
    x, y, w, h = tour.target_rect() or drawn[0][:4]
    button = min(
        drawn,
        key=lambda e: abs(e[0] + e[2] / 2 - x - w / 2) * 0.1 + abs(e[1] + e[3] / 2 - y - h),
    )
    driver.click((button[0] + button[2] / 2, button[1] + button[3] / 2))
    driver.frame(2)
    return True


def other_tabs_in_front(tour):
    """Leave the windows of the tool as a user may have: in every region the last tab in front."""
    for manager in {id(m): m for m, _key, _title in tour._dock_windows()}.values():
        for keys in manager.tabs.values():
            if len(keys) > 1:
                manager.focus(keys[-1])


@contextmanager
def plot_scraps():
    """The size of what each plot leaves as the last item: after ``implot.end_plot()`` that is an
    entry of its legend or a line in it. A tool that takes ``get_item_rect()`` there for the place
    of the plot marks this scrap. A plot without a legend leaves the item before it: not counted."""
    from emtk import im, implot

    scraps, end_plot = {}, implot.end_plot

    def noting():
        end_plot()
        rect, plot = im.get_item_rect(), implot.gp.last_plot
        scraps.pop(plot.id, None)
        if rect is not None:
            (x, y, w, h), (left, top, right, bottom) = rect, plot.frame_rect
            if left <= x + w / 2 <= right and top <= y + h / 2 <= bottom:
                scraps[plot.id] = (float(w), float(h))

    implot.end_plot = noting
    try:
        yield scraps
    finally:
        implot.end_plot = end_plot


def only_a_scrap(rect, scraps):
    """Whether *rect* is what a plot left behind (:func:`plot_scraps`), not the plot."""
    return rect is not None and any(
        h < 40.0 and abs(rect[2] - w) < 0.5 and abs(rect[3] - h) < 0.5 for w, h in scraps.values()
    )


def page_mismatch(app, step):
    """What the card and the window disagree about, or ``""``.

    A card headed "5. Accurate FRET" in a window of numbered steps belongs to step 5: with another
    step open it describes what the user does not see. A card that asks to select its step in the
    list comes before the step is open.
    """
    pages = getattr(app, "tools", None)
    number = re.match(r"\d+(?:\.\d+)?(?=[. ])", str(step.get("title", "")))
    if number is None or not isinstance(pages, (list, tuple)):
        return ""
    names = {p.get("role"): str(p.get("name", "")) for p in pages if isinstance(p, dict)}
    wanted = [r for r, n in names.items() if re.match(rf"{re.escape(number.group())}[. ]+\D", n)]
    target = step.get("target") or {}
    if not wanted or (step.get("await") and set(target) == {"panel"}):
        return ""
    selected = getattr(app, "selected", None)
    if selected in wanted:
        return ""
    return f"the card is about {names[wanted[0]]!r}, the window shows {names.get(selected)!r}"


def close_help(app, driver):
    """Close a help window the step opened, with Escape, as a user does before reading on."""
    owners = [app, *(v for k, v in vars(app).items() if k.endswith("gui") and v is not None)]
    for owner in owners:
        for name in ("help_window", "help"):
            if getattr(getattr(owner, name, None), "open", False) is True:
                driver.escape()
                driver.frame(2)
                return


def walk_tour(harness, plugin_id, result, png_path):
    """Open *plugin_id* fresh, start its tour and do every step; findings go to ``errors``.

    Parameters
    ----------
    harness : module
        The click sweep running as the worker (its helpers and its variant).
    plugin_id : str
        Manifest id, or a name of :data:`PARTS` or :data:`WORKFLOW_STEPS`.
    result : dict
        Worker result; ``steps`` gets one record per tour step.
    png_path : Path
        Picture of the last step; the steps go beside it as ``<plugin>__NN.png``.
    """
    from emtk.testing import Driver

    from chisurf.emtk import job_gate
    from test.e2e.compute_sweep import control_recorder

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
    result.update(phase="factory", steps=[], shots=[])
    harness.checkpoint(result)
    app = harness.CURRENT_APP = open_tool(plugin_id)
    driver = Driver(app, harness.VARIANT.get("size", harness.SIZE))
    recorder = control_recorder(harness)
    animated = plugin_id in harness.ALWAYS_ANIMATED
    seen: set = set()
    tour = None
    started: set[int] = set()

    def came_to_rest(driver, index):
        """Whether the job of step *index* ended in time. A run that only a later step stops is
        watched for a while instead: it brings in the data the next steps speak about."""
        end = time.monotonic() + STEP_TIMEOUT
        while time.monotonic() < end:
            if stopped_by_a_later_step(app, tour.steps, index):
                watch_it_run(driver)
                return True
            if _wait(driver, 5.0, animated) and getattr(app, "example_busy", False) is not True:
                return True
        return False

    def watch_it_run(driver):
        seconds = WATCH_LATER if tour.step_idx in started else WATCH_AFTER_START
        started.update(range(tour.step_idx, len(tour.steps)))
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            driver.frame()
            time.sleep(0.01)

    def wait_while_grey(driver, recorder, target):
        """A person waits for a grey button while the card says that the tool still calculates."""
        from chisurf.emtk.idle import at_work

        end = time.monotonic() + STEP_TIMEOUT
        while time.monotonic() < end and at_work(tour.owner):
            recorder.rows.clear()
            driver.frame()
            rect = tour.target_rect()
            grey = [
                row for row in recorder.rows if row.get("rect") and not row.get("enabled", True)
            ]
            if rect is None or not any(
                all(abs(a - b) < 0.5 for a, b in zip(row["rect"], rect)) for row in grey
            ):
                return
            time.sleep(0.01)

    def wait_for_the_job(driver, recorder, result):
        """A tour waits for the result of the step; the click sweep would press Stop after 30 s."""
        if not came_to_rest(driver, tour.step_idx):
            raise TimeoutError(f"still running after {STEP_TIMEOUT:g} s ({_busy_with(driver)})")

    harness.settle_with_cancel = wait_for_the_job

    def operate(driver, tour, record, rows, spec):
        """The click sweep's way to use the awaited control, then a field's or a picture's."""
        index = tour.step_idx
        try:
            harness.operate_awaited_tour_step(driver, tour, record, rows, spec)
        except AssertionError:
            if not tour.active or tour.step_idx != index:
                raise
            if tour.awaiting and not try_as_a_user(
                driver, tour, app, tour.steps[index], record["target"]
            ):
                raise
            wait_for_the_job(driver, recorder, record)
            close_help(app, driver)
            tour.next()
            driver.frame(2)

    def fail(record, text):
        record.setdefault("errors", []).append(text)
        result["errors"].append(f"step {record['index'] + 1} {record['title']!r}: {text}")

    def errors_of(record):
        while watch.errors:
            error = watch.errors.pop(0)
            last = error.strip().splitlines()[-1]
            if last not in seen:
                seen.add(last)
                fail(record, error)
        for entry in driver.painter.texts:
            text = str(entry[5]).strip()
            if PROGRAMMING_ERROR.search(text) and text not in seen:
                seen.add(text)
                fail(record, f"programming error shown: {text[:300]}")

    try:
        with recorder.installed(), plot_scraps() as scraps:
            driver.frame(4)
            job_gate.arm()
            job_gate.release()  # count the jobs, never hold them
            if plugin_id in WORKFLOW_STEPS:
                tour = open_step(driver, WORKFLOW_STEPS[plugin_id][1])
            else:
                tour = harness.tour_for(app)
            if tour is None:
                if plugin_id not in harness.NO_GUIDE:
                    result["errors"].append("the tool has no guided tour")
                return
            hold_at_greyed_controls(tour)
            if os.environ.get("CHISURF_TOUR_TABS") == "other":
                other_tabs_in_front(tour)
                driver.frame(2)
            tour.start()
            driver.frame(3)
            if not tour.active:
                result["errors"].append("the tour did not start")
                return
            rows = _Rows(recorder)
            for index in range(len(tour.steps)):
                step = tour.steps[index]
                target = tour._target_key(step.get("target"))
                record = {
                    "index": index,
                    "title": str(step.get("title", "")),
                    "target": target,
                    "await": bool(step.get("await")),
                }
                result["steps"].append(record)
                result.update(phase=f"step {index + 1}", current_control=target)
                harness.checkpoint(result)
                if tour.step_idx != index:
                    tour.start(index)
                close_help(app, driver)
                began = time.monotonic()
                rect = None
                for _ in range(SETTLE_FRAMES):
                    driver.frame()
                    rect = shown_rect(driver, tour, harness)
                    if rect is not None or not target:
                        break
                record["drawn"] = rect is not None
                if target and rect is None:
                    fail(record, f"no target: {target!r} is not drawn")
                elif only_a_scrap(rect, scraps):
                    fail(record, f"{target!r} marks {rect[2]:.0f} x {rect[3]:.0f} px, not the plot")
                if mismatch := page_mismatch(app, step):
                    fail(record, mismatch)
                overflow = tour_card_overflow(driver, tour)
                if overflow > 1.0:
                    fail(record, f"text cut: {overflow:.0f} px of the card's text are not shown")
                if names := names_not_drawn(driver, tour, step) if step.get("await") else []:
                    fail(record, f"the hint names {names}, which the window does not show")
                shot = Path(png_path).with_name(f"{Path(png_path).stem}__{index + 1:02d}.png")
                driver.frame()
                driver.screenshot(shot)
                result["shots"].append(shot.name)
                before = tour.step_idx
                result["dialog_choice"] = (
                    step["await"].get("value") if isinstance(step.get("await"), dict) else None
                )
                try:
                    text = (
                        value_to_enter(app, step, target, driver, rect)
                        if step.get("await")
                        else None
                    )
                    if step.get("await") and rect is not None and load_example(driver, tour, step):
                        wait_for_the_job(driver, recorder, result)
                    elif text is not None and rect is not None:
                        try_as_a_user(driver, tour, app, step, target)
                        wait_for_the_job(driver, recorder, result)
                    if step.get("await") and tour.awaiting:
                        wait_while_grey(driver, recorder, target)
                        operate(
                            driver,
                            tour,
                            {
                                "demo_dir": result.get("demo_dir"),
                                "workspace": result.get("workspace"),
                            }
                            | record,
                            rows,
                            getattr(app, "spec", {}),
                        )
                    elif tour.active and tour.step_idx == before:
                        close_help(app, driver)
                        tour.next()
                        driver.frame(2)
                except (AssertionError, TimeoutError, LookupError) as error:
                    fail(record, f"cannot be done: {error}")
                if not came_to_rest(driver, index):
                    fail(record, f"still running after {STEP_TIMEOUT:g} s ({_busy_with(driver)})")
                record["seconds"] = round(time.monotonic() - began, 1)
                errors_of(record)
                for _ in range(3):
                    if not harness.dialog_open(app):
                        break
                    driver.escape()
                    driver.frame(2)
                last = index == len(tour.steps) - 1
                if last:
                    if tour.active:
                        fail(record, "Finish does not end the tour")
                        tour.stop()
                elif not tour.active or tour.step_idx != before + 1:
                    if "errors" not in record:
                        fail(record, "Next did not lead to the following step")
                    tour.start(index + 1)
                    driver.frame(2)
            result["tour_completed"] = not result["errors"]
            job_gate.disarm()
    finally:
        threading.excepthook = hook
        root.removeHandler(watch)
        try:
            driver.hover((-1, -1))
            driver.frame(2)
            driver.screenshot(png_path)
            result["last_texts"] = [str(e[5]).strip() for e in driver.painter.texts][:400]
        finally:
            close = getattr(app, "close", None)
            if callable(close):
                close()
