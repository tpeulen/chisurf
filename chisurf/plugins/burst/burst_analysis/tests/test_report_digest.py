"""The calibration report's file hashes are the project's digests: the same SHA-256, read once."""

import hashlib
import os


def test_file_entry_is_the_sha256_and_reuses_the_project_digest(tmp_path, monkeypatch):
    from chisurf.core.project import links
    from chisurf.plugins.burst.burst_analysis.calibration_report import file_entry

    path = tmp_path / "m.ptu"
    path.write_bytes(bytes(range(256)) * 5000)
    os.utime(path, (1e9, 1e9))  # a file written a moment ago is not remembered
    entry = file_entry(path)
    assert entry["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert entry["size"] == path.stat().st_size
    reads = []
    monkeypatch.setattr(links, "_hash_file", lambda *a, **k: reads.append(a) or (0, "x"))
    assert file_entry(path)["sha256"] == entry["sha256"] and reads == []  # not read again
    assert file_entry(tmp_path / "missing.ptu")["sha256"] is None


def test_a_report_on_the_ui_thread_reads_no_file(tmp_path, monkeypatch):
    """A checksum nobody made yet is left out (and filled in by a worker), not read for."""
    from chisurf.core.project import links
    from chisurf.plugins.burst.burst_analysis.calibration_report import build_report

    path = tmp_path / "large.ptu"
    path.write_bytes(b"photons" * 100)
    os.utime(path, (1e9, 1e9))
    monkeypatch.setattr(links, "_DIGESTS", type(links._DIGESTS)())
    rows = {str(path): "measurement"}
    assert build_report({}, rows, {}, read_files=False)["files"][0]["sha256"] is None
    digest = links.file_digest(path)[1]
    monkeypatch.setattr(links, "_hash_file", lambda *a: 1 / 0)
    assert build_report({}, rows, {}, read_files=False)["files"][0]["sha256"] == digest
