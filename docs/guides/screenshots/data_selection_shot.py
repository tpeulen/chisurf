"""Guide 13 figures: Burst Analysis' step 1, *Data Selection*, with a file on every role.

A simulated session (``burst_analysis/sample_session.py``) on its two-colour PIE setup: three
measurements of the dilute sample dropped together (one workspace group), the buffer, the water
IRF and the reference dyes of green (Rh110) and red (Alexa 647). The files are handed over from
the workspace, as *Use selected* does; their names decide the roles. Run from the repository
root, headless::

    CHISURF_SETTINGS_DIR=$(mktemp -d) MMFDB_SETTINGS_DIR=$(mktemp -d) \
        python docs/guides/screenshots/data_selection_shot.py

The session is written into ``CHISURF_SHOT_DATA`` (by default ``/tmp/chisurf-pictures``), so the
**Details** panel shows no user's folder. Writes ``13_data_selection_roles.png`` (Advanced) and
``13_data_selection_roles_simple.png`` and prints the numbers of the table. Read the PNGs
afterwards.
"""

from __future__ import annotations

import copy
import os
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2]))

SIZE = (1400, 860)
DATA = pathlib.Path(os.environ.get("CHISURF_SHOT_DATA", "/tmp/chisurf-pictures"))
GROUP = "dsDNA sample"


def main() -> None:
    from emtk.testing import Driver
    from emtk_shot import FIG

    from chisurf.core.fluorescence import dyes
    from chisurf.core.plugin.workspace_input import _api, register_result
    from chisurf.plugins.burst.burst_analysis import sample_session as demo
    from chisurf.plugins.burst.burst_analysis.gui.native import create_app

    dyes._entries_from_database = lambda: None  # the dye database as ChiSurf ships it
    folder = DATA / "burst_session"
    files = demo.make_demo(folder)
    more = demo.make_more_samples(folder)
    red = demo.make_red_reference(folder)
    measurements = [files["measurement"], *more]
    others = [files["buffer"], files["irf"], files["reference"], red]

    hub = create_app()
    driver = Driver(hub, SIZE)
    driver.frame(3)
    # the setup, as Load example hands it to step 0
    hub.ensure_child("setup").page.load_definition(copy.deepcopy(demo.SETUP_PIE))
    driver.frame(2)

    # the files are in the workspace: the three measurements as one group, as dropped together
    uids: dict[str, str] = {}

    def register(paths) -> None:
        for path in paths:
            dataset = register_result(str(path), kind="photons", name=pathlib.Path(path).stem)
            uids[str(path)] = str(getattr(dataset, "unique_identifier", ""))

    register(measurements)
    api = _api()
    listed = [str(d.get("uid", "")) for d in api.list_datasets()]
    answer = api.group_datasets(
        [listed.index(uids[str(p)]) for p in measurements], group_name=GROUP
    )
    assert answer.get("ok") and answer.get("member_count") == 3, answer
    register(others)

    data = hub.ensure_child("data")
    paths = [str(p) for p in (*measurements, *others)]
    data.take_photons(paths, [uids[p] for p in paths])
    hub.select("data")
    end = time.monotonic() + 300
    while (data.job.busy or not hub.context.calibration) and time.monotonic() < end:
        time.sleep(0.1)
        data.poll_calibration()
        driver.frame()
    assert not data.job.busy, "the calibration did not finish"
    print("rows:", data.source.rows(), flush=True)
    for record in data.assignment_rows():
        print(
            {k: v for k, v in record.items() if v not in ("", None) and k != "children"}, flush=True
        )

    hub.set_advanced(True)
    driver.frame(6)
    driver.hover((float(SIZE[0]) - 12.0, 8.0))
    driver.frame(3)
    driver.screenshot(FIG / "13_data_selection_roles.png")
    print("wrote 13_data_selection_roles.png", flush=True)
    hub.set_advanced(False)
    driver.frame(6)
    driver.screenshot(FIG / "13_data_selection_roles_simple.png")
    print("wrote 13_data_selection_roles_simple.png", flush=True)
    hub.close()


if __name__ == "__main__":
    main()
