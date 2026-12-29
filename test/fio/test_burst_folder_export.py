"""The export of a measurement container as a burst folder.

Every burst step writes a run into the ``.pto``; a companion exists only because
somebody asked for one. These tests state what that export promises: one row per
burst of the measurement -- the skipped ones as sentinel rows -- directory names
that end in ``4``, and values equal to the run tables they were made from.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pytest

from chisurf.core.datastore import numeric_column, store_from_arrays
from chisurf.plugins.core.formats.fluorescence.burst_companion import (
    CompanionError,
    is_companion_dir,
    read_companion,
)
from chisurf.plugins.core.formats.fluorescence.burst_container import (
    container_for,
    write_burst_artifact,
)
from chisurf.plugins.core.formats.fluorescence.burst_folder_export import (
    COMPANION_ENDINGS,
    COMPANIONS,
    export_burst_folder,
)

DATA = Path(__file__).resolve().parents[1] / "data"
PTU = DATA / "clsm" / "Leica_SP5.ptu"
RUN = "countrate_All 0.1000#60"
N = 20

pytestmark = pytest.mark.skipif(not PTU.exists(), reason="no instrument test data")


def _interleaved_bursts(n: int = N):
    """A burst table as the ``.bur`` file holds it: ``2n + 1`` rows, data on the odd ones."""
    first = np.zeros(2 * n + 1)
    first[1::2] = np.arange(n) * 100.0
    photons = np.zeros(2 * n + 1)
    photons[1::2] = np.arange(n) + 60.0
    return store_from_arrays({"First Photon": first, "Number of Photons": photons})


@pytest.fixture
def measurement(tmp_path: Path) -> Path:
    raw = tmp_path / "m000.ptu"
    shutil.copy(PTU, raw)
    write_burst_artifact(
        raw,
        _interleaved_bursts(),
        name=f"{RUN}/bi4_bur/m000.bur",
        deinterleave=False,
        artifact_kind="burst_table",
        operation_type="burst_selection",
        row_grain="burst",
        parameters={"min_photons": 60},
        derived_from=(),
    )
    return raw


def _write(raw: Path, name: str, columns: dict, operation: str, **kwargs):
    write_burst_artifact(
        raw,
        store_from_arrays(columns),
        name=name,
        artifact_kind=kwargs.pop("artifact_kind", "burst_table"),
        operation_type=operation,
        row_grain=kwargs.pop("row_grain", "burst"),
        derived_from=(),
        **kwargs,
    )


def test_bursts_bva_and_2cde_export_to_companions_equal_to_the_run_tables(
    measurement: Path, tmp_path: Path
):
    mean = np.linspace(0.1, 0.9, N)
    std = np.linspace(0.01, 0.05, N)
    cde = np.linspace(8.0, 40.0, N)
    cde[[3, 11]] = np.nan  # two bursts the 2CDE could not score
    _write(
        measurement,
        "bva",
        {"Proximity Ratio Mean": mean, "SD(Proximity Ratio)": std},
        "burst_variance_analysis",
        parameters={"window": 5},
    )
    _write(measurement, "2cde fret", {"FRET-2CDE": cde}, "burst_2cde", parameters={"tau": 50})

    out = tmp_path / "folder"
    written = export_burst_folder(container_for(measurement), out)

    bur = out / RUN / "bi4_bur" / "m000.bur"
    assert bur in written and bur.is_file()
    # the companions sit beside the burst table that defines their grid
    bva = out / RUN / "bv4" / "m000.bv4"
    two = out / RUN / "2c4" / "m000.2c4"
    assert bva.is_file() and two.is_file()
    assert is_companion_dir(bva.parent.name) and is_companion_dir(two.parent.name)

    columns, rows = read_companion(bva)
    assert columns == ["Proximity Ratio Mean", "SD(Proximity Ratio)"]
    assert rows.shape == (N, 2)  # one row per burst
    np.testing.assert_allclose(rows[:, 0], mean, atol=1e-6)
    np.testing.assert_allclose(rows[:, 1], std, atol=1e-6)

    columns, rows = read_companion(two)
    assert rows.shape == (N, 1)
    expected = np.nan_to_num(cde, nan=0.0)  # skipped bursts: sentinel rows, not absent rows
    np.testing.assert_allclose(rows[:, 0], expected, atol=1e-6)
    assert rows[3, 0] == 0.0 and rows[11, 0] == 0.0
    # the physical file is the 2N+1 zero-interleaved layout the readers stride over
    assert len(two.read_text().splitlines()) == 1 + (2 * N + 1)


def test_a_keyed_result_is_placed_on_the_full_burst_grid(measurement: Path, tmp_path: Path):
    """H2MM keeps only the bursts it fitted; the key puts them back, skipped ones as zeros."""
    kept = np.array([0, 2, 3, 7, 19])
    _write(
        measurement,
        "h2mm",
        {
            "Burst": kept.astype(float),
            "H2MM State": np.array([0, 1, 1, 0, 1], dtype=float),
            "H2MM Fitted": np.ones(kept.size),
        },
        "photon_hmm",
        parameters={"states": 2},
        source_row_column="Burst",
    )
    out = tmp_path / "folder"
    written = export_burst_folder(container_for(measurement), out)
    bh4 = next(p for p in written if p.suffix == ".bh4")
    columns, rows = read_companion(bh4)
    assert columns == ["H2MM State", "H2MM Fitted"]  # the key is not a column
    assert rows.shape == (N, 2)
    fitted = rows[:, columns.index("H2MM Fitted")]
    assert fitted[kept].tolist() == [1.0] * kept.size
    assert fitted.sum() == kept.size  # every other burst: the sentinel row
    assert rows[7, 0] == 0.0 and rows[19, 0] == 1.0  # burst 19 is not shifted up


def test_a_per_detector_fit_goes_to_its_colours_ending(measurement: Path, tmp_path: Path):
    for detector, tau in (("G|G", 2.0), ("R|G", 1.0)):
        _write(
            measurement,
            f"mle {detector}",
            {f"Tau ({detector})": np.full(N, tau)},
            "burst_lifetime_fitting",
            artifact_kind="fit_result",
            algorithm="mle",
            parameters={"detector": detector},
        )
    written = export_burst_folder(container_for(measurement), tmp_path / "folder")
    endings = {p.suffix for p in written if p.suffix.endswith("4")}
    assert {".bg4", ".br4"} <= endings


def test_every_exported_ending_is_discoverable():
    assert COMPANION_ENDINGS and all(is_companion_dir(e) for e in COMPANION_ENDINGS)
    assert {"bv4", "2c4", "bg4", "br4", "by4", "bh4", "td4", "bf4"} <= set(COMPANION_ENDINGS)
    assert set(COMPANIONS) >= {"burst_2cde", "burst_variance_analysis", "photon_hmm"}


def test_an_unregistered_operation_is_refused_not_guessed(measurement: Path, tmp_path: Path):
    _write(measurement, "ebfret fit", {"X": np.arange(N, dtype=float)}, "model_fitting")
    with pytest.raises(CompanionError, match="no registered companion"):
        export_burst_folder(
            container_for(measurement), tmp_path / "a", operations=["model_fitting"]
        )
    # without naming it, it is skipped (and logged), and nothing is written for it
    written = export_burst_folder(container_for(measurement), tmp_path / "b")
    assert not any("ebfret" in str(p) for p in written if p.suffix.endswith("4"))


def test_a_result_that_does_not_fit_the_grid_is_refused(measurement: Path, tmp_path: Path):
    """Three rows for twenty bursts, with no key: exporting it would shift the rest."""
    _write(
        measurement,
        "bva",
        {"Proximity Ratio Mean": np.arange(3.0)},
        "burst_variance_analysis",
        parameters={"window": 5},
    )
    with pytest.raises(CompanionError, match="no burst table in the container has that many"):
        export_burst_folder(container_for(measurement), tmp_path / "folder")


def test_the_companion_values_read_back_from_the_container(measurement: Path, tmp_path: Path):
    from chisurf.plugins.core.formats.pto import Measurement

    values = np.linspace(0, 1, N)
    _write(
        measurement,
        "bva",
        {"Proximity Ratio Mean": values},
        "burst_variance_analysis",
        parameters={"window": 5},
    )
    with Measurement.open(container_for(measurement)) as m:
        stored = numeric_column(m.get_store("bva"), "Proximity Ratio Mean")
    written = export_burst_folder(container_for(measurement), tmp_path / "folder")
    bv4 = next(p for p in written if p.suffix == ".bv4")
    np.testing.assert_allclose(read_companion(bv4)[1][:, 0], np.asarray(stored), atol=1e-6)


def test_mle_h2mm_fcs_are_runs_of_their_own_derived_from_the_burst_table(
    measurement: Path, tmp_path: Path
):
    """H2MM and FCS are picker rows of their own; Burst MLE's lifetimes are members of the burst run
    they were fitted from (``<run>/mle G|G``). Each traces to the photons through the search and
    exports."""
    from chisurf.plugins.burst.burst_fcs_correlator.core.export import write_fcs_container
    from chisurf.plugins.burst.burst_h2mm.core.export import write_h2mm_container
    from chisurf.plugins.burst.burst_mle_analysis.core.export import write_mle_container
    from chisurf.plugins.core.formats.pto import Measurement
    from chisurf.plugins.core.pto_inspector.core import run_rows_for

    box = container_for(measurement)
    green = store_from_arrays({"Tau (G|G)": np.linspace(1.0, 4.0, N)})
    write_mle_container(box, {"G|G": green}, parameters={"model": "a"})
    write_h2mm_container(
        box,
        store_from_arrays({"H2MM State": np.arange(N, dtype=float)}),
        None,
        parameters={"states": 2},
    )
    write_fcs_container(
        box,
        store_from_arrays({"Burst Index": np.array([0.0, 5.0]), "td_a": np.array([1.0, 2.0])}),
        parameters={"pairs": "a"},
    )

    rows = run_rows_for(box, operation="")
    assert len(rows) == 3 and all(r["run_name"] for r in rows), rows
    assert sorted(r["operation"] for r in rows) == [
        "burst_correlation",
        "burst_selection",
        "photon_hmm",
    ], rows
    with Measurement.open(box, writable=False) as m:
        assert f"{RUN}/mle G|G" in [obj.name for obj in m.artifacts()]
    with Measurement.open(box, writable=False) as m:
        for obj in m.artifacts():
            if obj.kind in ("readme", "tttr_photon_stream"):
                continue
            chain = m.lineage(obj.uid)
            assert chain[-1]["name"] == "m000.ptu", chain
            if obj.name.rpartition("/")[2] in ("mle g|g", "h2mm", "burst fcs"):
                assert chain[1]["name"].endswith("m000.bur"), chain
    out = tmp_path / "folder"
    export_burst_folder(box, out)
    assert (out / RUN / "bg4" / "m000.bg4").is_file()
    assert (out / RUN / "bh4" / "m000.bh4").is_file()
    assert (out / RUN / "td4" / "m000.td4").is_file()


@pytest.fixture(scope="module")
def exported(tmp_path_factory) -> tuple[Path, Path]:
    """The export plugin's demo (12 planted bursts, a variance analysis) and its burst folder."""
    from chisurf.plugins.core.burst_folder_export.demo import make_demo
    from chisurf.plugins.core.formats.pto import Measurement

    work = tmp_path_factory.mktemp("export")
    container = make_demo(work / "demo")
    with Measurement.open(container) as m:
        m.extract("bs_demo.spc", container.with_name("bs_demo.spc"))
    out = work / "out"
    export_burst_folder(container, out)
    return container, out


def test_info_names_the_photon_file_its_length_and_how_it_was_read(exported):
    import tttrlib

    from chisurf.plugins.core.formats.fluorescence.burst_manifest import read_analysis_manifest

    container, out = exported
    (tree,) = (p for p in out.iterdir() if (p / "bi4_bur").is_dir())
    assert tree.name == "burstwise"
    path, length_ms = (tree / "Info" / "bs_demo.mti").read_text(encoding="utf-8").split("\t")
    photons = tttrlib.TTTR(str(container.with_name("bs_demo.spc")), "SPC-130")
    seconds = photons.macro_times[-1] * photons.header.macro_time_resolution
    assert Path(path).name == "bs_demo.spc"
    assert float(length_ms) == pytest.approx(seconds * 1e3)  # the format counts in milliseconds
    (source,) = read_analysis_manifest(tree)["sources"]
    assert source["n_photons"] == len(photons)
    assert source["macro_time_resolution"] == photons.header.macro_time_resolution


def test_a_table_over_several_photon_files_becomes_one_bur_per_file(measurement: Path, tmp_path):
    files = np.array(["a.spc"] * 8 + ["b.spc"] * 12, dtype=object)
    write_burst_artifact(
        measurement,
        store_from_arrays({"First Photon": np.arange(20) * 10, "First File": files}),
        name="two files/bursts",
        artifact_kind="burst_table",
        operation_type="burst_selection",
        row_grain="burst",
        derived_from=(),
    )
    _write(
        measurement,
        "two files/bva",
        {"SD(Proximity Ratio)": np.arange(20.0) + 1},
        "burst_variance_analysis",
    )
    out = tmp_path / "folder"
    export_burst_folder(container_for(measurement), out)
    from chisurf.plugins.core.formats.fluorescence.burst_folder_import import (
        read_burst_folder_table,
    )

    for stem, rows in (("a", np.arange(8)), ("b", np.arange(8, 20))):
        bur = read_burst_folder_table(out / "two files" / "bi4_bur" / f"{stem}.bur")
        assert bur["First Photon"].tolist() == (rows * 10).tolist()
        assert set(bur["First File"]) == {f"{stem}.spc"}
        _columns, values = read_companion(out / "two files" / "bv4" / f"{stem}.bv4")
        assert values[:, 0].tolist() == (rows + 1.0).tolist()


def test_the_way_out_and_back_gives_the_same_folder(exported, tmp_path: Path):
    """Export, import, export: the burst table and the companion are the same bytes of numbers."""
    from chisurf.plugins.core.formats.burst_folders.api import import_folder

    container, out = exported
    shutil.copy(container.with_name("bs_demo.spc"), out / "bs_demo.spc")
    report = import_folder(out / "burstwise", {"out_dir": str(tmp_path / "back")})
    (imported,) = report.containers
    export_burst_folder(imported, tmp_path / "again")
    from chisurf.plugins.core.formats.fluorescence.burst_folder_import import (
        read_burst_folder_table,
    )

    for name in ("bi4_bur/bs_demo.bur", "bv4/bs_demo.bv4"):
        first = read_burst_folder_table(out / "burstwise" / name)
        second = read_burst_folder_table(tmp_path / "again" / "burstwise" / name)
        assert list(first) == list(second)
        for column in first:
            np.testing.assert_array_equal(first[column], second[column])


def test_skipped_bursts_keep_their_place_on_the_way_out_and_back(exported, tmp_path: Path):
    """An analysis that skipped bursts comes back with fewer rows and says which bursts they are."""
    from chisurf.plugins.core.formats.burst_folders.api import import_folder
    from chisurf.plugins.core.formats.pto import Measurement

    container = tmp_path / exported[0].name
    shutil.copy(exported[0], container)
    cde = np.linspace(8.0, 40.0, 12)
    cde[[0, 5, 11]] = np.nan
    write_burst_artifact(
        container,
        store_from_arrays({"FRET-2CDE": cde}),
        name="burstwise/2cde",
        artifact_kind="burst_table",
        operation_type="burst_2cde",
        derived_from="burstwise/bursts",
    )
    out = tmp_path / "out"
    export_burst_folder(container, out)
    shutil.copy(exported[0].with_name("bs_demo.spc"), out / "bs_demo.spc")
    (imported,) = import_folder(out / "burstwise", {"out_dir": str(tmp_path / "back")}).containers
    with Measurement.open(imported, writable=False) as m:
        (uid,) = (obj.uid for obj in m.artifacts() if obj.name.endswith("/2cde"))
        table = m.get_store(uid)
        assert numeric_column(table, "Burst Index").tolist() == [1, 2, 3, 4, 6, 7, 8, 9, 10]
        assert m.provenance(uid)["source_row_column"] == "Burst Index"
    export_burst_folder(imported, tmp_path / "again")
    # the burst table has the rows of its companions: a reader joins them by position
    for table in ("bi4_bur/bs_demo.bur", "2c4/bs_demo.2c4", "bv4/bs_demo.bv4"):
        lines = (out / "burstwise" / table).read_text().splitlines()
        assert len(lines) == 1 + (2 * 12 + 1), table
        assert lines[0].endswith("\t"), table
    first, second = (
        read_companion(p / "burstwise" / "2c4" / "bs_demo.2c4") for p in (out, tmp_path / "again")
    )
    assert first[0] == second[0] == ["FRET-2CDE"]
    np.testing.assert_array_equal(first[1], second[1])
    assert first[1][[0, 5, 11], 0].tolist() == [0.0, 0.0, 0.0]


def test_an_imported_measurement_of_two_files_reads_each_burst_from_its_own_photons(
    exported, tmp_path: Path
):
    """Photon numbers of a burst folder count within each file: a burst of the second file was
    read from the photons of the first."""
    import tttrlib

    from chisurf.plugins.core.formats.burst_folders.api import import_folder
    from chisurf.plugins.core.formats.fluorescence.burst import read_burst_analysis

    container, out = exported
    work = tmp_path / "day"
    text = (out / "burstwise" / "bi4_bur" / "bs_demo.bur").read_text(encoding="utf-8")
    photons = container.with_name("bs_demo.spc").read_bytes()
    (work / "burstwise" / "bi4_bur").mkdir(parents=True)
    # the second file is the first half of the first: 4 bytes a record
    for stem, size in (("one", len(photons)), ("two", len(photons) // 8 * 4)):
        (work / f"{stem}.spc").write_bytes(photons[:size])
        (work / "burstwise" / "bi4_bur" / f"{stem}.bur").write_text(
            text.replace("bs_demo.spc", f"{stem}.spc"), encoding="utf-8"
        )
    (imported,) = import_folder(work / "burstwise").containers
    _bursts, tttrs = read_burst_analysis(Path(imported), "SPC-130")
    lengths = {n: len(tttrlib.TTTR(str(work / n), "SPC-130")) for n in ("one.spc", "two.spc")}
    assert lengths["two.spc"] < lengths["one.spc"]
    assert {n: len(tttrs[n]) for n in lengths} == lengths
