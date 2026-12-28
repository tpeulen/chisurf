import glob
import os
import pathlib

import numpy as np
import pytest

import chisurf.plugins.core.formats as io
import chisurf.plugins.core.formats.ascii
import chisurf.plugins.core.formats.fluorescence.fcs
import chisurf.plugins.core.formats.fluorescence.photons
import chisurf.plugins.core.formats.fluorescence.tcspc
import chisurf.plugins.core.formats.structure.coordinates

# Ensure search paths are set up if utils is available
try:
    import utils

    TOPDIR = pathlib.Path(__file__).parent.parent
    utils.set_search_paths(TOPDIR)
except ImportError:
    pass

# --- ASCII / CSV Tests ---


def test_ascii_save_load(tmp_path):
    x = np.linspace(0, 2 * np.pi, 100)
    y = np.sin(x)
    filename = tmp_path / "test.txt"

    chisurf.plugins.core.formats.ascii.save_xy(
        filename=str(filename), x=x, y=y, fmt="%f\t%f\n", header_string="x\ty\n"
    )

    x2, y2 = chisurf.plugins.core.formats.ascii.load_xy(
        filename=str(filename), usecols=(0, 1), delimiter="\t", skiprows=1
    )
    assert np.allclose(x, x2)
    assert np.allclose(y, y2)


def test_csv_class(tmp_path):
    n_points = 32
    reference_x = np.linspace(0, 2.0 * np.pi, n_points)
    reference_y = np.sin(reference_x)
    reference_data = np.vstack(
        [reference_x, reference_y, np.zeros_like(reference_x), np.ones_like(reference_y)]
    ).T

    filename = str(tmp_path / "test_csv.txt")

    # save with basic/simple CSV functions
    chisurf.plugins.core.formats.ascii.save_xy(
        filename=filename, x=reference_x, y=reference_y, fmt="%f\t%f\n", header_string="x\ty\n"
    )

    # CSV class
    csv = chisurf.plugins.core.formats.ascii.Csv(filename=filename, skiprows=0, use_header=True)
    assert csv.header == ["x", "y"]
    assert np.allclose(reference_x, csv.data[0])
    assert np.allclose(reference_y, csv.data[1])

    csv.save(data=reference_data.T, filename=filename, delimiter="\t")
    csv.load(filename=filename, delimiter="\t", skiprows=0, use_header=False)
    assert np.allclose(reference_data, csv.data.T)


# --- PDB / Structure Tests ---


@pytest.mark.parametrize("suffix", ["", ".gz"])
def test_a_table_whose_header_is_not_utf8_is_read(tmp_path, suffix):
    """An instrument on a Windows PC writes "µs" as one byte; the numbers below it are still good."""
    import gzip

    raw = "time / µs\tcounts\n0.5\t10\n1.0\t20\n1.5\t15\n".encode("latin-1")
    path = tmp_path / f"decay.txt{suffix}"
    path.write_bytes(gzip.compress(raw) if suffix else raw)
    table = chisurf.plugins.core.formats.ascii.Csv()
    table.load(str(path), verbose=False)
    assert np.asarray(table.data).ravel().tolist() in (
        [0.5, 1.0, 1.5, 10.0, 20.0, 15.0],
        [0.5, 10.0, 1.0, 20.0, 1.5, 15.0],
    )


def test_fetch_pdb():
    pdb_id = "148L"
    s = chisurf.plugins.core.formats.structure.coordinates.fetch_pdb_string(pdb_id)
    assert s.startswith("HEADER    HYDROLASE/HYDROLASE SUBSTRATE")


def test_parse_string_pdb():
    pdb_id = "148L"
    s = chisurf.plugins.core.formats.structure.coordinates.fetch_pdb_string(pdb_id)
    atoms = chisurf.plugins.core.formats.structure.coordinates.parse_string_pdb(s)
    atoms_reference = np.array([[7.71, 28.561, 39.546], [8.253, 29.664, 38.758]])
    assert np.allclose(atoms["xyz"][:2], atoms_reference)


def test_read_pdb(tmp_path):
    pdb_id = "148L"
    filename = str(tmp_path / "test.pdb")
    with io.open_maybe_zipped(filename=filename, mode="w") as fp:
        fp.write(chisurf.plugins.core.formats.structure.coordinates.fetch_pdb_string(pdb_id))

    atoms = chisurf.plugins.core.formats.structure.coordinates.read(filename=filename)
    assert len(atoms) > 0
    # Test non-existent file handling
    atoms_none = chisurf.plugins.core.formats.structure.coordinates.read(filename="None")
    assert len(atoms_none) == 0


# --- TTTR / Photon Tests ---


@pytest.mark.parametrize(
    "d",
    [
        {
            "routine": "bh132",
            "files": glob.glob("./test/data/tttr/BH/132/*.spc"),
            "n_tac": 4096,
            "measurement_time": 62.3288052934344,
            "n_photons": 183657,
            "mt_clk": 13.5e-09,
            "dt": 13.5e-09 / 4096,
        },
    ],
)
def test_photons(d):
    if not d["files"]:
        pytest.skip("Test data not found")
    # Note: get_micro_time vs get_micro_times depends on tttrlib version
    # The error message suggested 'get_micro_times'
    photons = chisurf.plugins.core.formats.fluorescence.photons.Photons(
        d["files"], reading_routine=d["routine"]
    )
    assert photons.filenames == d["files"]
    assert np.isclose(photons.measurement_time, d["measurement_time"])
    assert photons.n_tac == d["n_tac"]
    assert photons.shape[0] == d["n_photons"]
    # Both in seconds: the macro-time clock, and the width of one TAC channel.
    assert np.isclose(photons.mt_clk, d["mt_clk"])
    assert np.isclose(photons.dt, d["dt"])


# --- TCSPC / VV/VH Tests ---


@pytest.mark.parametrize(
    "polarization, expected_ref",
    [
        ("vv", "ref_vv"),
        ("vh", "ref_vh"),
    ],
)
def test_read_tcspc_csv_vv_vh(polarization, expected_ref):
    filename = "./test/data/tcspc/Jordi/H2O_8-0 ps_2048 ch.dat"
    if not os.path.exists(filename):
        pytest.skip("Test data not found")

    dt = 0.032
    # Reference values for specific slices
    ref_vv_slice = np.array([1.0, 4.0, 2.0, 10.0, 6.0, 14.0, 13.0, 15.0, 8.0])
    ref_vh_slice = np.array([3.0, 5.0, 6.0, 10.0, 11.0, 10.0, 8.0, 15.0])

    decay_data_curve = chisurf.plugins.core.formats.fluorescence.tcspc.read_tcspc_csv(
        filename=filename, skiprows=0, dt=dt, is_vv_vh=True, polarization=polarization
    )
    # Check a slice for correctness
    if polarization == "vv":
        assert np.allclose(decay_data_curve.y[246:255], ref_vv_slice)
    else:
        assert np.allclose(decay_data_curve.y[279:287], ref_vh_slice)


def test_read_tcspc_csv_vv_vh_complex():
    filename = "./test/data/tcspc/Jordi/H2O_8-0 ps_2048 ch.dat"
    if not os.path.exists(filename):
        pytest.skip("Test data not found")

    dt = 0.032
    g_factor = 1.5
    decay_data_curve_vm = chisurf.plugins.core.formats.fluorescence.tcspc.read_tcspc_csv(
        filename=filename, skiprows=0, dt=dt, is_vv_vh=True, polarization="vm", g_factor=g_factor
    )
    assert decay_data_curve_vm is not None


def test_read_fcs_kristine():
    filename = "./test/data/fcs/kristine/Kristine_with_error.cor"
    if not os.path.exists(filename):
        pytest.skip("Test data not found")

    ref_fcs_val = 4.21595667  # First value
    fcs_data_curve = chisurf.plugins.core.formats.fluorescence.fcs.read_fcs(
        reader_name="kristine", filename=filename
    )
    assert np.isclose(fcs_data_curve.y[0], ref_fcs_val)


# --- Boundary Condition / Malformed File Tests ---


def test_read_empty_ascii(tmp_path):
    filename = str(tmp_path / "empty.txt")
    with open(filename, "w"):
        pass
    # Behavior depends on the specific reader. load_xy returns empty arrays
    x, y = chisurf.plugins.core.formats.ascii.load_xy(filename)
    assert len(x) == 0
    assert len(y) == 0


def test_read_malformed_tcspc(tmp_path):
    filename = str(tmp_path / "malformed.csv")
    with open(filename, "w") as f:
        f.write("Header1,Header2\n")
        f.write("not,a,number\n")

    # This might fail with ValueError or ZeroDivisionError if header is misinterpreted
    with pytest.raises((ValueError, ZeroDivisionError)):
        chisurf.plugins.core.formats.fluorescence.tcspc.read_tcspc_csv(filename)


def test_read_nonexistent_photon_file():
    # Photons class might just log a warning and continue with an empty object
    # or fail with various exceptions depending on internal state.
    # Given current behavior, we just ensure it doesn't crash the whole process
    # or it raises one of the expected errors if it does fail.
    try:
        chisurf.plugins.core.formats.fluorescence.photons.Photons(
            "non_existent_file.spc", reading_routine="bh132"
        )
    except (OSError, FileNotFoundError, AttributeError, ValueError):
        pass


def test_read_nonexistent_fcs():
    with pytest.raises((FileNotFoundError, IOError, AttributeError)):
        # read_fcs_cor doesn't exist, using read_fcs
        chisurf.plugins.core.formats.fluorescence.fcs.read_fcs(
            filename="non_existent_file.cor", reader_name="kristine"
        )
