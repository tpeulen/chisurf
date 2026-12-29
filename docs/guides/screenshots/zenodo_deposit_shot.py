"""Guide 109: the Zenodo deposit tool on its own example record (headless emtk).

``main`` writes three figures into ``docs/guides/figures``:

* ``109_zenodo_deposit_create.png`` -- tab *1 · Create* with the example record open, *Add data*
  and *Zenodo metadata* unfolded;
* ``109_zenodo_deposit_review.png`` -- tab *2 · Review*, the item *Zenodo metadata* selected;
* ``109_zenodo_deposit_upload.png`` -- tab *3 · Upload*: what is sent, what blocks the upload,
  and *DOI & publish* unfolded.

The record is the one **Load example** writes: two made-up files and a made-up creator. So no
picture shows a person, an institute or a measurement. Read every PNG afterwards. Run from the
repository root, with scratch settings::

    CHISURF_SETTINGS_DIR=$(mktemp -d) python docs/guides/screenshots/zenodo_deposit_shot.py
"""

from __future__ import annotations

import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from emtk_shot import FIG, app_from, wait  # noqa: E402

#: Tab, picture and window size: each window is as tall as its tab's content.
SHOTS = (
    ("page.create", "109_zenodo_deposit_create.png", (1280, 1080)),
    ("page.review", "109_zenodo_deposit_review.png", (1280, 350)),
    ("page.upload", "109_zenodo_deposit_upload.png", (1280, 1000)),
)


def main() -> None:
    """Load the example, open its record and grab the three tabs."""
    from emtk.testing import Driver

    from chisurf.plugins.core.zenodo_deposit.demo import RECORD

    app = app_from("zenodo_deposit")
    model = app.model
    for tab, name, size in SHOTS:
        driver = Driver(app, size)
        driver.frame(4)
        if model.record is None:
            driver.click("load_example")
            wait(driver, lambda: any(row["name"] == RECORD for row in model.records))
            driver.click(RECORD)
            wait(driver, lambda: model.record is not None)
        driver.click(tab)
        driver.frame(3)
        if tab == "page.create":
            # step 2 open beside step 3: the two items of the record and its metadata
            driver.click("Add data.fold")
            driver.frame(3)
        if tab == "page.review":
            driver.click("Zenodo metadata")
            driver.frame(3)
        if tab == "page.upload":
            driver.click("DOI & publish.fold")
            driver.frame(3)
        # the pointer rests on the empty end of the title line until the last tooltip has faded
        driver.hover((float(driver.size[0]) - 12.0, 8.0))
        for _ in range(40):
            time.sleep(0.02)
            driver.frame()
        driver.screenshot(FIG / name)
        print("wrote", name, flush=True)
    app.close()


if __name__ == "__main__":
    main()
