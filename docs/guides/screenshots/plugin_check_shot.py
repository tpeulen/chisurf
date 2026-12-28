"""Pictures of Plugin Check (guide 96): a safe sweep on the real plugin list, and a failed check.

The sweeps are the tool's own: **Test safe plugins** is pressed, and every checked plugin is built in a child process.
For the second picture one demonstration entry is put in front of the list: a plugin whose native factory raises on
purpose (``broken_native.py`` in a scratch folder that is put on the child's path). No shipped plugin is changed, and
the guide's caption says that the failing row is a demonstration.

Writes ``plugin_check.png`` and ``plugin_check_failure.png``. Run from the repository root with
``CHISURF_SETTINGS_DIR`` pointing at a scratch folder::

    QT_QPA_PLATFORM=offscreen PYTHONPATH=docs/guides:. python docs/guides/screenshots/plugin_check_shot.py
"""

from __future__ import annotations

import os
import pathlib
import sys
import tempfile
import time

REPO = pathlib.Path(__file__).resolve().parents[3]
for entry in (REPO, REPO / "docs" / "guides"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from emtk.testing import Driver  # noqa: E402
from screenshots.emtk_shot import FIG, app_from  # noqa: E402

SIZE = (1200, 800)
DEMO = "demo_broken"
DEMO_NAME = "Demo:Broken plugin"


def _sweep(driver, app) -> None:
    """Press Test safe plugins, wait for the sweep, rest the pointer on an empty place."""
    driver.click("test_safe")
    end = time.monotonic() + 600.0
    driver.frame()
    while app.model.running:
        if time.monotonic() > end:
            raise TimeoutError("the sweep did not finish")
        time.sleep(0.05)
        driver.frame()
    driver.hover((float(SIZE[0]) - 12.0, float(SIZE[1]) - 8.0))
    for _ in range(30):
        time.sleep(0.02)
        driver.frame()
    print("sweep:", app.model.message, flush=True)


def main() -> None:
    """Write the two pictures of guide 96."""
    app = app_from("plugin_check")
    try:
        driver = Driver(app, SIZE)
        driver.frame(3)
        _sweep(driver, app)
        failed = []
        for key in list(app.model.catalog)[:10]:
            status, error = app.model.status_of(key), app.model.results.get(key, {}).get("error")
            print("  ", status, "|", app.model.name_of(key), "|", error or "", flush=True)
            if status == "fail":
                failed.append((key, error))
        # a safe sweep allows each plugin 5 s: on a busy machine a slow start is a failure of the machine
        assert not failed, f"the picture of a clean sweep would show a failure: {failed}"
        driver.screenshot(FIG / "plugin_check.png")
        print("wrote plugin_check.png", flush=True)
    finally:
        app.close()

    # a new window, so that the status line counts one sweep
    app = app_from("plugin_check")
    try:
        driver = Driver(app, SIZE)
        driver.frame(3)
        # a plugin that cannot start, for the picture of a failure
        folder = pathlib.Path(tempfile.mkdtemp(prefix="plugin_check_demo_"))
        (folder / "broken_native.py").write_text(
            '"""A demonstration plugin whose native factory raises."""\n\n\n'
            "def make_app():\n"
            '    raise RuntimeError("boom: the factory could not build its window")\n',
            encoding="utf-8",
        )
        os.environ["PYTHONPATH"] = str(folder) + os.pathsep + os.environ.get("PYTHONPATH", "")
        demo = {
            "id": DEMO,
            "plugin_name": DEMO_NAME,
            "source": "demo",
            "module_path": "broken_native",
            "version": "0.1.0",
            "description": "A demonstration plugin whose native factory raises.",
            "entrypoints": {"emtk": "broken_native:make_app"},
        }
        app.model.catalog = {DEMO: demo, **app.model.catalog}
        driver.frame(3)
        _sweep(driver, app)
        result = app.model.results[DEMO]
        assert result.get("status") == "fail", result
        driver.click(DEMO_NAME)
        driver.hover((float(SIZE[0]) - 12.0, float(SIZE[1]) - 8.0))
        for _ in range(30):
            time.sleep(0.02)
            driver.frame()
        assert app.model.selected_key == DEMO, app.model.selected_key
        print("failure:", app.model.status_of(DEMO), "|", result.get("error"), flush=True)
        print(app.model.error_text, flush=True)
        driver.screenshot(FIG / "plugin_check_failure.png")
        print("wrote plugin_check_failure.png", flush=True)
    finally:
        app.close()


if __name__ == "__main__":
    main()
