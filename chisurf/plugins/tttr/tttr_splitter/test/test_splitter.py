"""Tests for the AutoForm-based TTTR Split / Convert tool."""

from __future__ import annotations

import pathlib

import pytest

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[5]
_PTU = _REPO_ROOT / "test" / "data" / "clsm" / "Leica_SP5.ptu"


def test_view_model_defaults_and_options():
    from chisurf.plugins.tttr.tttr_splitter.gui.view_model import SplitterViewModel

    m = SplitterViewModel()
    assert m.input_format == "Auto"
    assert m.output_format == "PTU"
    assert m.photons_per_file == 300_000
    assert m.split_files and m.reset_macro_times and m.keep_original
    assert m.input_format_options()[0] == "Auto"
    assert "PTU" in m.output_format_options()
    # No file loaded yet → a split is refused with a reason.
    assert m.can_split() is not None


def test_view_spec_loads():
    from chisurf.plugins.tttr.tttr_splitter.gui.view_model import SplitterViewModel

    spec = SplitterViewModel().view_spec()
    assert spec is not None


@pytest.mark.skipif(not _PTU.exists(), reason="sample PTU not available")
def test_split_preserves_photons(tmp_path):
    import tttrlib

    from chisurf.plugins.tttr.tttr_splitter.gui.view_model import SplitterViewModel

    src = str(_PTU)
    n = len(tttrlib.TTTR(src))

    m = SplitterViewModel()
    m.set_tttr(tttrlib.TTTR(src), src)
    m.output_folder = str(tmp_path)
    m.split_files = True
    m.photons_per_file_k = max(1, n // 3000)  # ~3 chunks
    m.output_format = "PTU"

    seen: list[int] = []
    sub = m.do_split(progress_cb=seen.append)
    files = sorted(sub.glob("*.ptu"))

    assert len(files) >= 2
    assert seen and seen[-1] == 100
    total = sum(len(tttrlib.TTTR(str(f))) for f in files)
    assert total == n


# -- what a conversion does to the photons ------------------------------------------------------


@pytest.fixture
def ht3(tmp_path):
    """An HT3 file of 1 ps channels over 32 ns, with a marker every 100 events."""
    import numpy as np
    import tttrlib

    n = 5000
    kind = np.zeros(n, dtype=np.int8)
    kind[::100] = 1
    data = tttrlib.TTTR()
    data.append_events(
        np.arange(n, dtype=np.uint64) * 40,
        (np.arange(n) * 6 % 31000).astype(np.uint16),
        (np.arange(n) % 2).astype(np.int8),
        kind,
        False,
        0,
    )
    data.header.set_macro_time_resolution(32e-9)
    data.header.set_micro_time_resolution(1e-12)
    data.header.set_number_of_micro_time_channels(32768)
    path = tmp_path / "scan.ht3"
    assert data.write(str(path), "HT3")
    return path


def _splitter(path, output_format, **options):
    from chisurf.plugins.tttr.tttr_splitter.gui.view_model import SplitterViewModel, read_tttr

    m = SplitterViewModel()
    m.output_folder = str(path.parent / "out")
    m.output_format = output_format
    m.split_files = False
    for name, value in options.items():
        setattr(m, name, value)
    m.set_tttr(read_tttr(str(path)), str(path))
    return m


def _photons(tttr):
    import numpy as np

    return np.asarray(tttr.micro_times)[np.asarray(tttr.event_types) == 0]


@pytest.mark.parametrize(
    "output_format,joined", [("SPC-130", 8), ("SPC-600_4096", 8), ("SPC-600_256", 128)]
)
def test_micro_times_are_joined_to_fit_a_narrower_format(ht3, output_format, joined):
    """Written as they are, all photons after the last channel ended up in it."""
    import numpy as np
    import tttrlib

    m = _splitter(ht3, output_format)
    before = _photons(m.tttr)
    m.do_split()
    after = _photons(tttrlib.TTTR(m.last_written[0], output_format))
    np.testing.assert_array_equal(after, before // joined)
    assert f"{joined} channels were joined into one" in m.note


def test_the_chosen_binning_is_applied(ht3):
    """The setting was read by nothing."""
    import numpy as np
    import tttrlib

    m = _splitter(ht3, "PTU", microtime_binning="4")
    before = _photons(m.tttr)
    m.do_split()
    back = tttrlib.TTTR(m.last_written[0])
    np.testing.assert_array_equal(_photons(back), before // 4)
    assert back.header.micro_time_resolution == pytest.approx(4e-12)
    assert back.header.number_of_micro_time_channels == 8192
    assert m.note == ""


@pytest.mark.parametrize("output_format", ["SM", "CZ-RAW", "SPC-600_4096", "PHOTON-HDF5"])
def test_the_original_is_kept_if_the_new_file_holds_less(ht3, output_format):
    import tttrlib

    m = _splitter(ht3, output_format, keep_original=False)
    photons = len(_photons(m.tttr))
    m.do_split()
    assert ht3.is_file()
    assert "The original file is kept." in m.note and "markers" in m.note
    # a marker is not written as a photon
    assert len(tttrlib.TTTR(m.last_written[0], output_format)) == photons


@pytest.mark.parametrize("output_format", ["PTU", "SPC-130", "SPC-600_4096"])
def test_an_sm_file_is_converted_with_all_its_photons(tmp_path, output_format):
    """tttrlib up to 0.26.2 reads arbitrary event types; the format has photons only."""
    import numpy as np
    import tttrlib

    n = 900
    kind = np.zeros(n, dtype=np.int8)
    kind[::3] = 1
    data = tttrlib.TTTR()
    data.append_events(
        np.arange(n, dtype=np.uint64) * 40,
        np.zeros(n, dtype=np.uint16),
        (np.arange(n) % 2).astype(np.int8),
        kind,
    )
    data.header.set_macro_time_resolution(12.5e-9)
    data.header.tttr_container_type, data.header.tttr_record_type = 7, 11
    path = tmp_path / "alex.sm"
    assert data.write(str(path), "SM")
    m = _splitter(path, output_format)
    m.set_tttr(data, str(path))
    m.do_split()
    back = tttrlib.TTTR(m.last_written[0], output_format)
    assert len(back) == n
    assert np.count_nonzero(back.event_types) == 0
    assert "markers" not in m.note


def test_the_original_is_deleted_only_after_the_files_were_read_back(ht3, monkeypatch):
    import tttrlib

    m = _splitter(ht3, "PTU", keep_original=False)
    monkeypatch.setattr(tttrlib.TTTR, "write", lambda *args: False)
    with pytest.raises(OSError, match="could not be written"):
        m.do_split()
    assert ht3.is_file()
    monkeypatch.undo()

    write = tttrlib.TTTR.write
    monkeypatch.setattr(tttrlib.TTTR, "write", lambda t, *args: write(t[0:10], *args))
    with pytest.raises(OSError, match="10 of 5000 events"):
        m.do_split()
    assert ht3.is_file()
    monkeypatch.undo()

    m.do_split()
    assert not ht3.is_file()


def test_a_second_conversion_starts_from_the_file_as_read(ht3):
    """The first one had changed the header of the loaded photons: an .ht3 with a PTU inside."""
    m = _splitter(ht3, "PTU")
    m.do_split()
    m.output_format = "HT3"
    m.do_split()
    assert pathlib.Path(m.last_written[0]).read_bytes().startswith(b"HydraHarp")


def test_only_formats_that_can_be_written_are_offered(ht3):
    for name in _splitter(ht3, "PTU").output_format_options():
        m = _splitter(ht3, name)
        m.do_split()
        assert m.last_written, name


def test_a_batch_names_the_files_it_could_not_convert(ht3, tmp_path):
    broken = tmp_path / "broken.ptu"
    broken.write_bytes(b"not a measurement")
    m = _splitter(ht3, "SPC-130")
    m.batch_files = [str(broken), str(ht3)]
    assert m.run_batch() == 1
    assert list(m.batch_failed) == [str(broken)]
    assert "joined into one" in m.note
