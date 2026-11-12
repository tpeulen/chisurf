"""The Burstwise importer's example: a legacy folder written on demand, scanned and converted."""

from pathlib import Path

from chisurf.plugins.core.formats.burst_folders.demo import SIDECAR_NAME, make_demo
from chisurf.plugins.core.formats.burst_folders.gui.app import create_app
from chisurf.plugins.core.formats.burst_folders.sample import FOLDER, write_sample

FIXTURE = Path(__file__).resolve().parent / "data" / "burstwise" / FOLDER


def _files(folder: Path) -> dict[str, bytes]:
    return {
        p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()
    }


def test_make_demo_writes_the_legacy_folder_with_its_sidecar(tmp_path):
    """The example is generated into the given folder, beside a sidecar; a second call reuses it."""
    folder = make_demo(tmp_path)
    assert folder == tmp_path / FOLDER
    assert list(folder.glob("bi4_bur/*.bur"))
    assert list(folder.glob("*.mti"))
    assert (tmp_path / SIDECAR_NAME).is_file()
    stamp = (folder / "Info" / "Paris_info.txt").stat().st_mtime_ns
    assert make_demo(tmp_path) == folder
    assert (folder / "Info" / "Paris_info.txt").stat().st_mtime_ns == stamp


def test_the_shipped_writer_reproduces_the_committed_test_fixture(tmp_path):
    """The test fixture and the example are the same bytes: one writer, no drift."""
    assert _files(write_sample(tmp_path)) == _files(FIXTURE)


def test_load_example_scans_the_folder_and_says_its_photons_are_missing():
    """The shipped example has no measurement files: the scan names every stem as missing and a
    conversion is refused rather than importing bursts without their photons."""
    import pytest

    from chisurf.plugins.core.formats.fluorescence.burstwise_import import BurstwiseImportError

    app = create_app()
    model = app.model
    model.load_example()
    assert model.inventory
    missing = model.missing_sources()
    assert missing and set(missing) == set(model.sources())
    with pytest.raises(BurstwiseImportError, match="No measurement file for"):
        model.convert()
    assert model.report is None
