"""Stage 2 of a two-stage TAC correction: the reader hands each decay its channels' table.

With a LUT applied and a ``channel_dnl`` table per routing channel, every decay the TTTR
reader builds carries the table of its channels (count-weighted, binned and shifted like the
decay) as ``meta_data["linearization"]``, and a TCSPC fit multiplies its model by it.
"""

import numpy as np
import pytest

tttrlib = pytest.importorskip("tttrlib")

from chisurf.core.experiments.core.experiment import Experiment  # noqa: E402
from chisurf.core.experiments.tcspc.tttr_reader import TCSPCTTTRReader  # noqa: E402

FILE = "test/data/tttr/BH/132/BH_SPC132.spc"
VV, VH = [0, 8], [1, 9]
N = 4096
CODES = np.arange(N)
TABLES = {
    0: 1 + 0.1 * np.sin(CODES / 50.0),
    8: np.full(N, 0.9),
    1: np.full(N, 1.2),
    9: 1 + 0.05 * np.cos(CODES / 30.0),
}


def _counts(ch):
    return float(np.count_nonzero(np.asarray(tttrlib.TTTR(FILE, "SPC-130").routing_channels) == ch))


def _reader(apply_lut=True, **kwargs):
    identity = {ch: np.arange(1, N + 1, dtype=float) for ch in TABLES}
    return TCSPCTTTRReader(
        experiment=Experiment(name="tcspc"),
        record_provenance=False,
        reading_routine="SPC-130",
        channel_numbers=VV,
        channel_luts=identity,
        apply_lut=apply_lut,
        channel_dnl={ch: t.tolist() for ch, t in TABLES.items()},
        **kwargs,
    )


def _mix(chs, weights=None):
    w = [(_counts(c) if weights is None else weights[i]) for i, c in enumerate(chs)]
    return sum(wi * TABLES[c] for wi, c in zip(w, chs)) / sum(w)


def test_no_table_without_the_lut():
    assert "linearization" not in _reader(apply_lut=False).read(FILE)[0].meta_data


def test_a_decay_carries_the_count_weighted_table_of_its_channels_binned_like_it():
    curve = _reader(micro_time_coarsening=4).read(FILE)[0]
    lin = np.asarray(curve.meta_data["linearization"])
    want = _mix(VV).reshape(-1, 4).mean(axis=1)
    assert lin.size == curve.y.size
    np.testing.assert_allclose(lin, want[: lin.size], rtol=1e-12)


def test_vh_table_moves_with_the_vh_shift_and_magic_angle_mixes_both():
    vv, vh = _reader(vh_channel_numbers=VH, polarization="vv/vh", vh_shift=3).read(FILE)
    lin_vh = np.asarray(vh.meta_data["linearization"])
    np.testing.assert_allclose(lin_vh[:3], 1.0)  # bins shifted in are one, not zero
    np.testing.assert_allclose(lin_vh[3:], _mix(VH)[: lin_vh.size - 3])
    (vm,) = _reader(vh_channel_numbers=VH, polarization="vm", g_factor=1.5).read(FILE)
    n_vv, n_vh = sum(_counts(c) for c in VV), sum(_counts(c) for c in VH)
    want = (n_vv * _mix(VV) + 3.0 * n_vh * _mix(VH)) / (n_vv + 3.0 * n_vh)
    lin = np.asarray(vm.meta_data["linearization"])
    np.testing.assert_allclose(lin, want[: lin.size], rtol=1e-9)


def test_a_fit_multiplies_its_model_by_the_readers_table_and_keeps_a_hand_loaded_one():
    pytest.importorskip("IMP.bff")
    import chisurf.core.curve
    import chisurf.core.data
    from chisurf.core.fitting.fit import Fit
    from chisurf.core.models.description import for_family

    t = np.arange(512) * 0.032
    irf = np.exp(-0.5 * ((t - 1.0) / 0.1) ** 2) * 1e4
    y = np.convolve(np.exp(-t / 4.0), irf / irf.sum())[:512] * 1e5 + 10
    table = 1 + 0.2 * np.sin(np.arange(512) / 15.0)

    def model(meta):
        fit = Fit(
            model_class=for_family("tcspc_lifetime"),
            data=chisurf.core.data.DataCurve(x=t, y=y, ey=np.sqrt(y), meta_data=meta),
            xmin=0,
            xmax=511,
        )
        m = fit.model
        m.set_dataset("response", chisurf.core.curve.Curve(x=t, y=irf))
        m.set_scalar("period", 25.0)
        m.set_scalar("periodic_excitation", 0.0)
        m.update()
        return m

    plain = model({})
    with_table = model({"linearization": table.tolist()})
    assert not plain.has_dataset("linearization") and with_table.has_dataset("linearization")
    ratio = np.asarray(with_table.y) / np.asarray(plain.y)
    inner = slice(60, 450)  # away from the smoothing edges
    assert np.corrcoef(ratio[inner], table[inner])[0, 1] > 0.95
    hand = chisurf.core.curve.Curve(x=t, y=np.ones(512) * 2.0)
    with_table.set_dataset("linearization", hand)
    with_table._bind_reader_linearization(with_table.fit.data)
    assert with_table._sources["linearization"] is hand
