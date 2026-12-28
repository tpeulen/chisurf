"""Photons are saved completely and as they are, or the save is an error."""

import numpy as np
import pytest
import tttrlib

from chisurf.plugins.core.formats.staging import save_tttr


def _photons(largest):
    data = tttrlib.TTTR()
    n = 1000
    data.append_events(
        np.arange(n, dtype=np.uint64) * 40,
        np.linspace(0, largest, n).astype(np.uint16),
        np.zeros(n, dtype=np.int8),
        np.zeros(n, dtype=np.int8),
    )
    data.header.set_macro_time_resolution(32e-9)
    data.header.set_micro_time_resolution(1e-12)
    data.header.set_number_of_micro_time_channels(largest + 1)
    return data


@pytest.mark.parametrize(
    "suffix,container,largest",
    [(".spc", "SPC-130", 4095), (".ptu", "PTU", 32767), (".ht3", "HT3", 32767)],
)
def test_micro_times_that_do_not_fit_are_refused(tmp_path, suffix, container, largest):
    """tttrlib stores them as the largest one the record holds."""
    path = tmp_path / f"a{suffix}"
    save_tttr(_photons(largest), path)
    back = np.asarray(tttrlib.TTTR(str(path), container).micro_times)
    np.testing.assert_array_equal(back, np.asarray(_photons(largest).micro_times))
    with pytest.raises(ValueError, match=f"holds {largest + 1} micro-time channels"):
        save_tttr(_photons(largest + 1), tmp_path / f"b{suffix}")
    assert not (tmp_path / f"b{suffix}").exists()


def test_a_write_that_failed_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(tttrlib.TTTR, "write", lambda *args: False)
    with pytest.raises(OSError, match="could not be written completely"):
        save_tttr(_photons(100), tmp_path / "a.ptu")


def test_a_failed_shift_keeps_the_earlier_result(tmp_path, monkeypatch):
    """The earlier file was removed before the new one was looked at."""
    from chisurf.plugins.tttr.tttr_microtime_shifter.api.shift import shift_file

    source = tmp_path / "m.ptu"
    save_tttr(_photons(1000), source)
    result, _ = shift_file(str(source), global_shift=3)
    before = open(result, "rb").read()
    monkeypatch.setattr(
        tttrlib.TTTR, "write", lambda t, path, *a: open(path, "wb").close() or False
    )
    with pytest.raises(OSError):
        shift_file(str(source), global_shift=5)
    assert open(result, "rb").read() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["m.ptu", "m_shifted.ptu"]


def test_the_image_generator_says_that_a_format_is_too_narrow(tmp_path):
    from types import SimpleNamespace

    from chisurf.plugins.microscopy.clsm_generator.gui.view_model import ClsmGeneratorViewModel

    model = ClsmGeneratorViewModel()
    model._sim = SimpleNamespace(tttr=_photons(8000), intensity=np.zeros((2, 2)))
    assert model.save(str(tmp_path / "scan.spc")) == ""
    assert "holds 4096 micro-time channels" in model.status_text
