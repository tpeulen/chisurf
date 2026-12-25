"""Open one produced science project in the main window; press everything in its model editors.

Child process of ``test_model_editors_all_models.py``::

    python -m test.gui.model_editor_probe <case dir> <out dir> <case>

Opens ``<case dir>/science-0.cs.pto`` (written by ``test.project.scientific_catalogue_probe``) as
*File ▸ Open Project…* does, brings each fit's window forward and, in the *Analysis* dock, unfolds
every group, presses every button but the ones that leave the editor, and last runs the fit.
Writes ``<out dir>/<case>.json``: what was pressed, the errors (raised, logged or shown as text),
the texts that cannot be read whole, and pictures of the editor.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import time
import traceback
from pathlib import Path

#: The main window: tall, so most of an editor is on screen at once.
SIZE = (1500, 1300)
#: Presses per editor; an "Add" that draws another "Add" must not go on for ever.
MAX_PRESSES = 45
#: Controls that write or read files, leave the editor or stop work.
LEAVE_ALONE = re.compile(
    r"(save|load|open|browse|export|import|folder|file|delete|remove|clear|close|quit|stop|cancel|"
    r"run_fit|fetch|download|copy|guide|help|agent)",
    re.I,
)


#: What a control may answer instead of working: the status line says it in these words.
REFUSALS = (
    "BFF model search is unavailable",  # MCTS on a model IMP.bff has no graph for (PDA, reactions)
    "initial model-search structure did not converge",
    "a least-squares fit needs at least as many residuals as parameters",  # the small demo data
    "computes from the fit to remove",  # a mixture's source, or a member another model reads
)


class _Watch(logging.Handler):
    """Errors logged while the editor is used."""

    def __init__(self):
        super().__init__(level=logging.ERROR)
        self.errors: list[str] = []
        self.refused: list[str] = []

    def emit(self, record):
        text = record.getMessage()
        if any(reason in text for reason in REFUSALS):
            self.refused.append(text)
            return
        if record.exc_info:
            text += "\n" + "".join(traceback.format_exception(*record.exc_info))[-2500:]
        self.errors.append(f"{record.name}: {text}")


def main() -> None:
    directory, out, case = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    report = {"case": case, "fits": [], "errors": []}
    try:
        _probe(directory, out, case, report)
    except Exception:  # noqa: BLE001 - recorded, the sweep fails on it
        report["errors"].append(traceback.format_exc()[-3000:])
    (out / f"{case}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    os._exit(0)


def _probe(directory: Path, out: Path, case: str, report: dict) -> None:
    from emtk.testing import Driver

    import chisurf
    from chisurf.core.project import recent
    from chisurf.emtk.fit_docks import ANALYSIS_KEY
    from chisurf.emtk.main_app import EmtkShellApp
    from chisurf.emtk.session import start_session
    from chisurf.server.session import SessionState
    from test.e2e import compute_sweep
    from test.e2e import test_click_all_plugins as harness

    chisurf.working_path = out
    recent.recent_projects_file = lambda: out / "recent_projects.json"
    watch = _Watch()
    logging.getLogger().addHandler(watch)
    session = start_session(state=SessionState())
    report["refused"] = watch.refused
    app = EmtkShellApp({}, loader=lambda plugin_id: None)
    app.data.adopt(session)
    driver = Driver(app, size=SIZE)
    recorder = compute_sweep.control_recorder(harness)

    def idle() -> bool:
        project, data = app.project, app.data
        return not (
            data.busy
            or data._dirty
            or project.busy
            or project._record_topic
            or project._removing_fit
        )

    def settle(what: str, timeout: float = 90.0) -> None:
        end = time.monotonic() + timeout
        driver.frame(2)
        while not idle():
            assert time.monotonic() < end, f"{what}: still busy after {timeout:g} s"
            driver.frame(1)
            time.sleep(0.02)
        driver.frame(2)

    with recorder.installed():
        driver.frame(3)
        assert app.project.open_path(directory / "science-0.cs.pto"), "the project did not open"
        settle("opening the project", 120.0)
        fits = [dict(row) for row in app.data.datasets.fits]
        assert fits, "the project holds no fit"
        for number, row in enumerate(fits):
            record = {"label": row["label"], "pressed": [], "errors": [], "layout": []}
            report["fits"].append(record)
            app.data.show_fit(row["uid"])
            app.docks.focus(ANALYSIS_KEY)
            settle(f"showing {row['label']}")
            _editor(
                app, driver, recorder, settle, watch, record, out, f"{case}_f{number}", row["uid"]
            )
    app.close()
    session.close()


def _editor(app, driver, recorder, settle, watch, record, out, stem, uid) -> None:
    """Unfold, look at, press and run one fit's editor."""
    from chisurf.emtk.fit_docks import ANALYSIS_KEY
    from test.e2e import compute_sweep
    from test.e2e import test_click_all_plugins as harness

    seen: set = set()

    box: list = []
    window = app.docks.window(ANALYSIS_KEY)
    draw = window.draw

    def remember(rect):
        box[:] = [tuple(rect)]
        return draw(rect)

    window.draw = remember
    driver.frame(1)

    def dock_rect():
        return box[0]

    def controls(kinds):
        recorder.rows.clear()
        driver.frame(1)
        x, y, w, h = dock_rect()
        found = []
        for row in recorder.rows:
            if row.get("kind") not in kinds or not row.get("enabled", True) or not row.get("rect"):
                continue
            visible = harness.visible_rectangle(row, SIZE)
            if visible is None:
                continue
            cx, cy = visible[0] + visible[2] / 2.0, visible[1] + visible[3] / 2.0
            if x <= cx <= x + w and y <= cy <= y + h:
                found.append(dict(row, rect=visible))
        return found

    def judge(where):
        for entry in driver.painter.texts:
            text = str(entry[5]).strip()
            if compute_sweep.PROGRAMMING_ERROR.search(text) and text not in seen:
                seen.add(text)
                record["errors"].append(f"{where}: shown: {text[:300]}")
        while watch.errors:
            error = watch.errors.pop(0)
            key = error.strip().splitlines()[-1]
            if key not in seen:
                seen.add(key)
                record["errors"].append(f"{where}: {error}")

    def dismiss():
        for _ in range(3):
            question = app.project.dialogs.current
            if question is None:
                break
            key = next(k for k in ("cancel", "no", "ok") if f"button.{k}" in question.rects)
            driver.click(question.rects[f"button.{key}"])
            driver.frame(2)
        x, y, w, _h = dock_rect()
        driver.hover((x + w - 4.0, y + 4.0))
        driver.escape()
        driver.frame(1)

    def look(where):
        recorder.rows.clear()
        driver.hover((-1, -1))
        driver.frame(1)
        for text in compute_sweep.layout_findings(driver.painter, recorder.rows, dock_rect()):
            if text not in record["layout"]:
                record["layout"].append(text)
        driver.screenshot(out / f"{stem}_{where}.png")

    judge("open")
    look("open")
    for name in [
        n for n in list(app.item_rects) if n.startswith("editor.") and n.endswith(".fold")
    ]:
        rect = app.item_rects.get(name)
        caption = name[len("editor.") : -len(".fold")]
        if rect and any(
            str(e[5]).strip().startswith("▶") and abs(e[1] - rect[1]) < rect[3]
            for e in driver.painter.texts
        ):
            driver.click(rect)
            settle(f"unfold {caption}")
            judge(f"unfold {caption}")
    look("unfolded")
    done: set = set()
    while len(record["pressed"]) < MAX_PRESSES:
        fresh = [
            row
            for row in controls(("button", "small_button", "checkbox", "radio_button"))
            if row["visit_id"] not in done
            and not LEAVE_ALONE.search(f"{row.get('id')} {row.get('label')}")
        ]
        if not fresh:
            break
        row = fresh[0]
        done.add(row["visit_id"])
        name = str(row.get("label") or row.get("id"))
        driver.click(row["rect"])
        settle(name)
        judge(name)
        dismiss()
        settle(f"{name}, dismissed")
        record["pressed"].append(name)
    look("pressed")
    rect = app.item_rects.get("analysis.run_fit")
    if rect is not None:
        driver.click(rect)
        settle("Fit", 240.0)
        judge("Fit")
        dismiss()
        record["chi2r"] = app.data.analysis.info.get("chi2r_current")
        look("fitted")
    # Last, because nothing of this fit's editor can be tested after it.
    rect = app.item_rects.get("analysis.remove_fit")
    assert rect is not None, "the Analysis dock has no Remove fit"
    driver.click(rect)
    settle("Remove fit")
    judge("Remove fit")
    dismiss()
    record["removed"] = not any(row["uid"] == uid for row in app.data.datasets.fits)
    window.draw = draw


if __name__ == "__main__":
    main()
