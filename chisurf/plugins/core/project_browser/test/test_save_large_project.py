"""A project larger than one request is saved to a separate MMFDB server.

The server takes 1 MiB in one RPC request and closes the connection on more, unread: a
project with a few measurements could not be saved, and the message was "Broken pipe".
"""

from __future__ import annotations

import json

import pytest

MIB = 2**20


@pytest.mark.parametrize("size", [0, 3 * MIB], ids=["small", "large"])
def test_a_project_of_any_size_is_saved_and_comes_back(
    authenticated_browser, sample_project_payload, tmp_path, size
):
    client = authenticated_browser["client"]
    measured = tmp_path / "measured.dat"
    measured.write_bytes(bytes(range(256)) * (size // 256 + 1))
    payload = {
        **sample_project_payload,
        "extra": {"notes": "n" * size, "source_file": str(measured)},
    }
    saved = client.save_project(project_name="Sample Project", project_payload=payload)
    assert saved["ok"] is True
    assert client.restore_project(saved["version_id"])["project_payload"] == payload

    archive = tmp_path / "project.cs.pto"
    assert client.export_csp(version_id=saved["version_id"], target_path=str(archive))["ok"]
    from chisurf.core.project.archive import ProjectArchive

    written = json.dumps(str(measured))  # JSON doubles the backslashes of a Windows path
    assert written.strip('"') in ProjectArchive.open(archive).read_text("mmfdb_export.json")

    names = [row.get("original_filename") for row in client.list_objects()["objects"]]
    assert "project.json" not in names, "the copy that carried the project stays behind"


def test_a_failed_save_of_a_large_project_leaves_nothing_behind(
    authenticated_browser, sample_project_payload
):
    client = authenticated_browser["client"]
    payload = {**sample_project_payload, "extra": {"notes": "n" * 3 * MIB}}
    with pytest.raises(RuntimeError, match="visibility"):
        client.save_project(project_name="S", project_payload=payload, visibility="everybody")
    assert client.list_objects()["objects"] == []
