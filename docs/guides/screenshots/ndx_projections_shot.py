"""Picture of ndX's ranking of projections (guide 46): the cal1 ALEX measurement ranked by Separation.

ChiSurf's ndX window is built without the autosave of the analysis view (a capture never writes into a measurement),
the measurement ``sm/cal1/001_60g_25r_cal1_cy3b_8_18_33bp_atto647n_alex.pto`` of the tttr-data collection is
opened as **File → Open** does, **View → Find informative
projections…** is run, and when the ranking has finished the row of stoichiometry against proximity ratio is picked
and **Show islands on the map** is switched on. Writes ``ndxplorer_find_projections.png``.

The data folder is taken from ``TTTRLIB_DATA`` (or ``CHISURF_TTTR_DATA``). Run from the repository root with
``CHISURF_SETTINGS_DIR`` pointing at a scratch folder::

    QT_QPA_PLATFORM=offscreen PYTHONPATH=docs/guides:. python docs/guides/screenshots/ndx_projections_shot.py
"""

from __future__ import annotations

import os
import pathlib
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[3]
for entry in (REPO, REPO / "docs" / "guides"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from emtk.testing import Driver  # noqa: E402
from screenshots.emtk_shot import FIG  # noqa: E402

SIZE = (1500, 950)
PAIR = ("Stoichiometry", "Proximity ratio")


def main() -> None:
    """Write ndxplorer_find_projections.png."""
    from ndxplorer.analysis.vizrank import RunState

    from chisurf.plugins.ndxplorer.gui.app import make_app, receive_path

    data = os.environ.get("TTTRLIB_DATA") or os.environ.get("CHISURF_TTTR_DATA")
    assert data, "set TTTRLIB_DATA to the tttr-data collection"
    measurement = (
        pathlib.Path(data) / "sm" / "cal1" / "001_60g_25r_cal1_cy3b_8_18_33bp_atto647n_alex.pto"
    )
    app = make_app(session_autosave=False)
    try:
        driver = Driver(app, SIZE)
        driver.frame(3)
        receive_path(app, {"path": str(measurement)})
        end = time.monotonic() + 300.0
        while not app.panel.available("find_projections"):  # the table is read in the background
            if time.monotonic() > end:
                raise TimeoutError("the burst table did not load")
            time.sleep(0.05)
            driver.frame()
        driver.frame(3)
        print("opened:", measurement.name, flush=True)
        assert app.run_action("find_projections"), "the ranking panel did not open"
        feature = next(f for f in app.features if f.name == "playback_export")
        model = feature.rankings[True].model
        started = time.monotonic()
        while model.run_state != RunState.Done:
            if time.monotonic() - started > 600.0:
                raise TimeoutError(f"the ranking did not finish: {model.status_text()}")
            time.sleep(0.02)
            driver.frame()
        print(
            "ranking:",
            model.method,
            "|",
            model.status_text(),
            "|",
            round(time.monotonic() - started, 1),
            "s",
        )
        for rank, row in enumerate(model.rows[:6]):
            print(
                "  ", rank + 1, row["name0"], "|", row["name1"], "|", row.get("name2"), flush=True
            )
        record = next(
            r for r in model.rows if all(any(w in r[k] for k in ("name0", "name1")) for w in PAIR)
        )
        print(
            "picked:", record["name0"], "|", record["name1"], "|", record.get("name2"), flush=True
        )
        # a click on the row picks its view: the row is the line that shows both names
        texts = driver.frame().texts
        rows_of = {
            name: {round(t[1]) for t in texts if t[5] == name}
            for name in (record["name0"], record["name1"])
        }
        line = sorted(rows_of[record["name0"]] & rows_of[record["name1"]])
        assert line, "the row is not drawn (scrolled out?)"
        cell = next(t for t in texts if t[5] == record["name1"] and round(t[1]) == line[0])
        driver.click((cell[0] + 4.0, cell[1] + cell[3] / 2.0))
        driver.frame(3)
        shown = f"{app.model.x.name} | {app.model.y.name}"
        assert all(w in shown for w in PAIR), shown
        if not model.show_islands:
            driver.click("Show islands on the map")
            driver.frame(3)
        assert model.show_islands, "the islands are not shown"
        driver.hover(
            (float(SIZE[0]) - 12.0, 8.0)
        )  # the pointer rests on an empty place: no tooltip
        for _ in range(40):
            time.sleep(0.02)
            driver.frame()
        print("note:", model.note(), flush=True)
        driver.screenshot(FIG / "ndxplorer_find_projections.png")
        print("wrote ndxplorer_find_projections.png", flush=True)
        # the panel closed (its x): the view it set
        feature.rankings[True].close()
        for _ in range(20):
            time.sleep(0.02)
            driver.frame()
        driver.screenshot(FIG / "ndxplorer_find_projections_map.png")
        print("wrote ndxplorer_find_projections_map.png", flush=True)
    finally:
        app.close()


if __name__ == "__main__":
    main()
