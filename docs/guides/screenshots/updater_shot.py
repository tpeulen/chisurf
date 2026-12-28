"""Pictures of the updater and its package manager (guide 90), on the stand-ins of the plugin's tests.

Nothing is updated, installed or removed and no network is reached: ``chisurf/plugins/core/updater/test/fakes.py``
answers for the download server, the solver and every process start. The release list, the package list, the search
result and the environments in the pictures are therefore the made-up ones of that module, and the guide says so.

The updater is built as the launcher builds it and checks by itself; the message that announces the new version is
closed with **OK**, **Package Manager** is pressed, the pages of the package manager are opened by their tabs, and
``numpy`` is typed into the search field. Writes
``updater_checked.png``, ``updater_pm_installed.png``, ``updater_pm_search_results.png`` and ``updater_pm_envs.png``.
Run from the repository root with ``CHISURF_SETTINGS_DIR`` pointing at a scratch folder::

    QT_QPA_PLATFORM=offscreen PYTHONPATH=docs/guides:. python docs/guides/screenshots/updater_shot.py
"""

from __future__ import annotations

import pathlib
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[3]
for entry in (REPO, REPO / "docs" / "guides"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import pytest  # noqa: E402
from emtk import keys  # noqa: E402
from emtk.testing import Driver  # noqa: E402
from screenshots.emtk_shot import FIG, app_from  # noqa: E402

from chisurf.plugins.core.updater.test.fakes import Fakes  # noqa: E402

SIZE = (1200, 800)


def _idle(driver, busy, timeout: float = 60.0) -> None:
    """Draw until ``busy()`` is false, then let the pointer rest on an empty place (no tooltip)."""
    end = time.monotonic() + timeout
    driver.frame()
    while busy():
        if time.monotonic() > end:
            raise TimeoutError("the window did not come to rest")
        time.sleep(0.01)
        driver.frame()
    driver.hover((float(SIZE[0]) - 12.0, 8.0))
    for _ in range(30):
        time.sleep(0.02)
        driver.frame()


def _shot(driver, name: str) -> None:
    driver.screenshot(FIG / name)
    print("wrote", name, flush=True)


def main() -> None:
    """Write the four pictures of guide 90."""
    patcher = pytest.MonkeyPatch()
    # the commit list of the tests holds a message with markup, which tests the escaping; here plain ones
    commits = [
        {"commit": {"message": text, "author": {"name": name, "date": date}}}
        for text, name, date in (
            ("Add the updater tour", "Ada", "2026-10-01T10:00:00Z"),
            ("Show the solver in the updater window", "Cy", "2026-09-25T08:00:00Z"),
        )
    ]
    fakes = Fakes(commits=commits).install(patcher)
    app = app_from("updater")
    try:
        driver = Driver(app, SIZE)
        driver.frame(3)

        def updater_busy() -> bool:
            return bool(app.job.busy or app.model.busy or app.model.updating)

        # the window checks by itself when it opens; a newer version is announced by a message
        end = time.monotonic() + 30.0
        while app.model.auto_check_pending and time.monotonic() < end:
            time.sleep(0.05)
            driver.frame()
        _idle(driver, updater_busy)
        assert app.model.version_labels, "the check found no version"
        assert app.model.dialog, "no message announced the new version"
        print("message:", app.model.dialog_title, "|", app.model.dialog_text, flush=True)
        driver.click("OK")
        _idle(driver, updater_busy)
        assert not app.model.dialog, "the message did not close"
        print(
            "updater:", app.model.status_text, "| versions:", app.model.version_labels, flush=True
        )
        _shot(driver, "updater_checked.png")

        driver.click("open_package_manager")
        driver.frame(3)
        panel = app.packages
        assert panel is not None, "the package manager did not open"

        def packages_busy() -> bool:
            return bool(panel.job.busy or panel.model.busy)

        _idle(driver, packages_busy)
        assert panel.model.installed_rows, "no installed packages listed"
        print("environment:", panel.model.current_env_text, flush=True)
        _shot(driver, "updater_pm_installed.png")

        driver.click(panel.item_rects["tab_search"])
        driver.frame(3)
        driver.click(panel.form.rects["search_query"])
        driver.type("numpy")
        driver.key(keys.KEY_RETURN, "\r")
        _idle(driver, packages_busy)
        assert panel.model.search_rows, "the search listed nothing"
        driver.click(driver.rect("2.0.1"))
        _idle(driver, packages_busy)
        assert panel.model.sel_search is not None, "no row of the search is selected"
        print(
            "search rows:",
            len(panel.model.search_rows),
            "selected:",
            panel.model.sel_search,
            flush=True,
        )
        _shot(driver, "updater_pm_search_results.png")

        driver.click(panel.item_rects["tab_envs"])
        _idle(driver, packages_busy)
        assert panel.model.env_rows, "no environments listed"
        print("environments:", [row for row in panel.model.env_rows], flush=True)
        _shot(driver, "updater_pm_envs.png")

        changed = fakes.mutating_solver_commands
        assert not changed and not fakes.process_attempts, (changed, fakes.process_attempts)
    finally:
        app.close()
        patcher.undo()


if __name__ == "__main__":
    main()
