"""A legacy burstwise folder handed over by the drop is imported into the project: its runs
become children of their photon streams in the Datasets workspace, the containers live in those
streams' analysis containers, and nothing is written beside the legacy folder."""

from __future__ import annotations

import re
import time
from pathlib import Path

from chisurf.plugins.core.formats.burst_folders.gui.app import (
    adopt_into_project,
    create_app,
    receive_folder,
)
from test.gui.burst_workspace import restore_workspace


def _converted(app, timeout=60.0):
    app.convert()
    end = time.monotonic() + timeout
    while app.future is not None:
        assert time.monotonic() < end, "the conversion did not finish"
        time.sleep(0.05)
        app.poll()


def test_a_dropped_legacy_folder_is_scanned_and_converted_without_writing_beside_it():
    from chisurf.core.api import dataset_objects
    from chisurf.plugins.core.formats.burst_folders.demo import make_demo

    folder = make_demo()
    before = {p for p in folder.parent.rglob("*.pto")}
    app = create_app()
    try:
        with restore_workspace():
            receive_folder(app, {"folder": str(folder)})  # what the shell's drop hands over
            assert app.model.inventory
            # The shipped sample has no raw photons: the window warns, nothing is converted, and
            # the workspace gains no rows.
            assert app.model.missing_sources()
            _converted(app)
            assert app.model.report is None
            assert any("No measurement file for" in m for m in app.model.messages + [app.status])
            assert not [d for d in dataset_objects() if getattr(d, "data_kind", "") == "bursts"]
        assert {p for p in folder.parent.rglob("*.pto")} == before  # nothing beside the folder
    finally:
        app.close()


def test_the_window_offers_no_input_dialog_or_drop_hook():
    app = create_app()
    try:
        assert not hasattr(app, "browse") and not hasattr(app, "on_paths_dropped")
    finally:
        app.close()


def test_a_container_with_its_photons_becomes_the_runs_parent(tmp_path):
    """With the photon file found, it becomes the photon dataset and the runs its children."""
    from chisurf.core.api import dataset_objects
    from chisurf.plugins.core.formats.fluorescence.burst import read_bur_file
    from chisurf.plugins.core.formats.fluorescence.burst_container import deinterleave_bursts
    from chisurf.core.project.analysis import container_dir
    from chisurf.plugins.burst.burst_2cde.tests.demo_folder import build
    from chisurf.plugins.burst.burst_selection.api.io import write_container

    measurement = build(tmp_path / "measurement")
    photons = measurement.parent / "m000.spc"
    bur = sorted((measurement / "bi4_bur").glob("*.bur"))[0]
    staged = write_container(
        photons,
        deinterleave_bursts(read_bur_file(bur)),
        parameters={"run": 1},
        out_dir=tmp_path / "staging",
        run="runBursts#1",
        raw_data="sidecar",
    )
    with restore_workspace():
        assert adopt_into_project([staged]) == 1
        datasets = list(dataset_objects())
        (stream,) = [d for d in datasets if getattr(d, "data_kind", "") == "photons"]
        (run,) = [d for d in datasets if getattr(d, "data_kind", "") == "bursts"]
        assert run.result_of == stream.unique_identifier
        assert list(container_dir(stream.unique_identifier).glob("*.pto"))
        assert not Path(staged).exists()


def test_receive_enclosing_folder_resolves_and_detects_beside(tmp_path):
    workspace = tmp_path / "exp.sptw"
    burstwise = workspace / "burstwise_All 0.3000#20"
    (burstwise / "bi4_bur").mkdir(parents=True)
    (burstwise / "bi4_bur" / "Split_DNA-000000.bur").write_text("First Photon\tLast Photon\n0\t0\n")
    # Beside TTTR file in workspace
    (workspace / "DNA.ptu").write_bytes(b"PQTTTR")

    app = create_app()
    try:
        receive_folder(app, {"folder": str(workspace)})
        assert Path(app.model.folder).resolve() == burstwise.resolve()
        assert app.model.sources() == {"Split_DNA-000000": workspace / "DNA.ptu"}   # found beside
        assert len(app.model.inventory.get("tables", {})) == 1
    finally:
        app.close()



def test_locating_the_folder_of_the_measurement_files_finds_them_and_is_remembered(tmp_path):
    """The shipped example names its measurements but has no photons beside it: the window warns;
    the folder the user locates is searched by the measurement names and kept in the settings."""
    from chisurf.plugins.core.formats.burst_folders.demo import make_demo

    folder = make_demo()
    app = create_app()
    try:
        receive_folder(app, {"folder": str(folder)})
        missing = app.model.missing_sources()
        assert missing
        app.convert()                                    # refused, with the warning
        assert app.future is None and "locate the folder" in app.status
        located = tmp_path / "raw"
        located.mkdir()
        names = {re.sub(r"-\d+$", "", re.sub(r"^Split_", "", stem)) for stem in missing}
        for name in names:
            (located / f"{name}.spc").write_bytes(b"\0" * 16)
        assert app.model.locate_folder(located) == []
        assert set(app.model.sources().values()) == {located / f"{n}.spc" for n in names}
        assert app.model.export_settings()["search_dirs"] == [str(located)]
        other = create_app()
        other.restore_settings(app.export_settings())
        other.model.folder = app.model.folder
        other.scan()
        assert other.model.missing_sources() == []       # the next folder of this kind: found at once
        other.close()
    finally:
        app.close()
