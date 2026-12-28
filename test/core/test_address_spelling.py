"""A run or a photon stream of a container has one address, on every system.

On Windows a ``Path`` puts ``\\`` before the member, so ``m.pto\\run`` and ``m.pto/run`` were two
runs: removed from Datasets one stayed, a second search was not recognised, and projects and burst
IDs were saved with either. The tests read addresses as Windows does, on every system.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from chisurf.core.data import LinkedDataset
from chisurf.core.project.project import Project
from chisurf.core.project.session import capture_session, restore_session
from chisurf.plugins.core.formats import address as addresses
from chisurf.plugins.core.formats.address import join_address


@pytest.fixture(autouse=True)
def _backslash_separates_folders(monkeypatch):
    if os.name != "nt":
        monkeypatch.setattr(
            addresses, "_parts", lambda a: Path(os.fspath(a).replace("\\", "/")).parts
        )


@pytest.fixture
def container(tmp_path) -> Path:
    path = tmp_path / "study" / "m000.pto"
    path.parent.mkdir()
    path.write_bytes(b"II*\0" + bytes(64))  # what is in it does not matter for its address
    return path


def test_a_dataset_keeps_the_address_in_one_spelling(container):
    wanted = join_address(container, "bursts", "run 1")
    dataset = LinkedDataset(f"{container}\\bursts\\run 1", data_kind="bursts")
    assert dataset.address == dataset.filename == wanted
    assert dataset.link["member"] == "bursts/run 1"
    dataset.address = f"{container}\\run 2"
    assert dataset.address == join_address(container, "run 2")


def test_a_result_named_in_either_spelling_is_one_dataset(container, monkeypatch):
    from chisurf.core.plugin.workspace_input import register_result

    listed = [LinkedDataset(f"{container}\\run", data_kind="bursts")]
    monkeypatch.setattr("chisurf.core.api.dataset_objects", lambda: listed)
    assert register_result(f"{container}\\run", kind="bursts") is listed[0]
    assert register_result(join_address(container, "run"), kind="bursts") is listed[0]


@pytest.mark.parametrize("moved", [False, True], ids=["in place", "moved with its data"])
def test_a_project_saved_with_backslashes_opens(container, moved):
    """What an earlier version wrote on Windows: the dataset's address with ``\\`` before the run."""
    dataset = LinkedDataset(join_address(container, "run"), data_kind="bursts")
    saved = capture_session([dataset], [], name="study")
    (record,) = saved.datasets.values()
    record["address"] = f"{container}\\run"
    project_path = container.parent / "study.cs.pto"
    saved.save(project_path)
    if moved:
        folder = container.parent.with_name("elsewhere")
        container.parent.rename(folder)
        container, project_path = folder / container.name, folder / project_path.name
    (restored,) = restore_session(Project.load(project_path)).datasets
    assert restored.link_status == "ok", restored.link_problem
    assert restored.address == join_address(container.resolve(), "run")


def test_burst_ids_saved_with_backslashes_name_their_run(container, monkeypatch):
    from chisurf.plugins.burst.burst_ids_input import match_streams, selection_payload

    stored = {
        "format": "ndx.burst_selection",
        "schema_version": 1,
        "source": f"{container}\\run",
        "burst_slices": {f"{container}\\m000.ptu": [[0, 9], [20, 31]]},
    }

    class Handle:
        uid, name = 1, "ndx_selection/abc"

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def objects(self):
            return [self]

    monkeypatch.setattr("ndxplorer.io.container.open_container", lambda _path: Handle())
    monkeypatch.setattr("tttrlib.pto_read_blob", lambda *_: json.dumps(stored))
    payload = selection_payload(f"{container}\\ndx_selection\\abc")
    stream = join_address(container, "m000.ptu")
    assert payload["runs"] == [join_address(container, "run")]
    assert payload["burst_slices"] == {stream: [(0, 9), (20, 31)]}
    assert match_streams({f"{container}\\m000.ptu": [[0, 9]]}, []) == {stream: [[0, 9]]}
