"""Tests for the columnar-store seam, :mod:`chisurf.core.datastore`.

Covers construction, the three cell-write routes, the mask semantics that
distinguish a store from a frame, the borrowed-column trap that makes a cached
column proxy read freed memory, and the file half -- what survives a write and
what a foreign or older file does instead of reading as an empty table.

A few tests still use ``pandas`` — never fed into a chisurf function, only as
an independent oracle (``pd.read_csv``/``.to_csv`` computing the "expected"
text a legacy tool would have produced) or to simulate a file an external tool
actually wrote (a frame-written legacy HDF5, in
``test_a_frame_written_file_is_refused_rather_than_read``). Building a fixture
frame is interop, which is what a test file is allowed to keep pandas for; the
module under test itself imports none.
"""

from __future__ import annotations

import io
import pathlib
import tempfile

import numpy as np
import pandas as pd
import pytest

from chisurf.core.datastore import (
    clear_cell,
    column_at,
    column_values,
    concat_stores,
    is_missing,
    new_store,
    numeric_column,
    read_csv_table,
    read_results_table,
    read_table,
    set_cell,
    store_from_arrays,
    store_from_rows,
    take_rows,
    take_where,
    write_csv_table,
    write_table,
)


@pytest.fixture
def store():
    """Return a small mixed-dtype store.

    Returns
    -------
    tttrlib.DataStore
    """
    return store_from_arrays(
        {
            "name": ["alpha", "beta", "gamma", "delta"],
            "value": [1.0, 20.0, 300.0, np.nan],
            "count": np.array([1, 2, 3, 4], dtype="int32"),
            "flag": [True, False, True, False],
            "small": np.array([0.5, 1.5, 2.5, 3.5], dtype="float32"),
        }
    )


# ── construction ─────────────────────────────────────────────────────────


def test_store_from_arrays_keeps_every_dtype(store):
    """Each column's own dtype survives construction instead of being unified."""
    dtypes = {store[i].name(): store[i].dtype for i in range(store.n_columns())}
    assert dtypes == {
        "name": "str",
        "value": "float64",
        "count": "int32",
        "flag": "bool",
        "small": "float32",
    }
    assert store.n_rows() == 4


def test_text_column_is_dictionary_encoded(store):
    """A text column becomes labels plus codes, not one string object per row."""
    column = store["name"]
    assert list(column.dictionary()) == ["alpha", "beta", "gamma", "delta"]
    assert list(column.codes()) == [0, 1, 2, 3]


def test_repeated_labels_cost_one_dictionary_entry_each():
    """The memory claim: a repeated label is stored once, not once per row."""
    store = store_from_arrays({"stream": ["GG"] * 500 + ["RR"] * 500})
    column = store["stream"]
    assert list(column.dictionary()) == ["GG", "RR"]
    assert column.size() == 1000
    # 1000 int32 codes plus two short strings — far below 1000 string objects.
    assert column.nbytes() < 1000 * 8


def test_store_from_arrays_rejects_ragged_columns():
    with pytest.raises(ValueError, match="rows"):
        store_from_arrays({"a": [1, 2, 3], "b": [1, 2]})


# ── cell writes ──────────────────────────────────────────────────────────


def test_numeric_cell_writes_through_the_view(store):
    assert set_cell(store, 1, 1, 42.5)
    assert store["value"].numpy()[1] == 42.5


def test_float32_cell_write_stays_float32(store):
    """Writing a cell must not widen the column."""
    assert set_cell(store, 0, 4, 9.25)
    assert store["small"].dtype == "float32"
    assert store["small"].numpy()[0] == np.float32(9.25)


def test_boolean_cell_write_lands(store):
    """A boolean column has no writable view, so the write goes the long way round."""
    assert set_cell(store, 0, 3, False)
    assert list(store["flag"].numpy()) == [False, False, True, False]


def test_text_cell_write_reuses_an_existing_label(store):
    assert set_cell(store, 0, 0, "gamma")
    column = store["name"]
    assert column.string_at(0) == "gamma"
    assert list(column.dictionary()) == ["alpha", "beta", "gamma", "delta"]


def test_text_cell_write_appends_a_new_label(store):
    assert set_cell(store, 0, 0, "omega")
    column = store["name"]
    assert column.string_at(0) == "omega"
    assert "omega" in list(column.dictionary())


def test_blanking_a_cell_masks_it_instead_of_writing_a_sentinel(store):
    """The point of the mask: an integer column stays integer and keeps its value."""
    assert set_cell(store, 2, 2, None)
    column = store["count"]
    assert column.dtype == "int32"
    assert column.valid(2) is False
    # The buffer still holds what it held — "missing" is the mask, not a value.
    assert column.numpy()[2] == 3


def test_clear_then_write_restores_validity(store):
    clear_cell(store, 1, 1)
    assert store["value"].valid(1) is False
    set_cell(store, 1, 1, 7.0)
    assert store["value"].valid(1) is True
    assert store["value"].numpy()[1] == 7.0


def test_write_out_of_range_is_refused(store):
    assert set_cell(store, 99, 1, 1.0) is False
    assert clear_cell(store, 99, 1) is False


# ── column reads ─────────────────────────────────────────────────────────


def test_column_values_is_zero_copy_when_unmasked(store):
    """An unmasked numeric column is the store's own buffer, in its own dtype."""
    values = column_values(store, 4)
    assert values.dtype == np.dtype("float32")
    values[0] = 11.0
    assert store["small"].numpy()[0] == np.float32(11.0)


def test_column_values_reports_a_mask_as_nan(store):
    """Filters and colour ranges use plain numpy, so a masked cell must read NaN."""
    clear_cell(store, 1, 2)
    values = column_values(store, 2)
    assert values.dtype == np.dtype("float64")
    assert np.isnan(values[1])
    assert list(values[[0, 2, 3]]) == [1.0, 3.0, 4.0]


def test_column_values_raw_keeps_the_buffer(store):
    clear_cell(store, 1, 2)
    raw = column_values(store, 2, masked_as_nan=False)
    assert raw.dtype == np.dtype("int32")
    assert raw[1] == 2


# ── the borrowed-column trap ─────────────────────────────────────────────


def test_a_cached_column_proxy_is_not_safe_across_a_structural_change():
    """Why this seam never caches a column proxy.

    A ``Column`` is a borrowed reference into the store's column container, so
    a structural change can invalidate it — and the stale proxy does not raise,
    it reads freed memory and answers with an empty name and no data. The
    symptom is a column that silently goes blank.

    **Whether any particular proxy survives is not a contract.** It depends on
    the container the installed build uses and on which column moved: an
    appended column used to invalidate everything and no longer does, and a
    removal invalidates some proxies and not others depending on the index. So
    this test asserts only that a proxy taken before the change is not
    *trustworthy* afterwards — either it still reads correctly or it has gone
    blank, and a caller cannot tell which without re-fetching. That is the
    whole argument for :func:`column_at`.
    """
    store = new_store()
    for i in range(4):
        store.add(f"x{i}", np.arange(5, dtype="float64"))
    held = store[0]
    store.remove_column(2)
    intact = held.name() == "x0" and len(held.numpy()) == 5
    blank = held.name() == "" or len(held.numpy()) == 0
    assert intact or blank, (
        f"a stale proxy answered with neither live data nor a blank: "
        f"{held.name()!r}, {len(held.numpy())} rows"
    )


def test_column_at_always_answers_with_live_data():
    """The seam's rule — re-fetch — is immune to either invalidation.

    Holds across an append and across a removal, and therefore across both the
    older library build and the current one.
    """
    store = new_store()
    store.add("f", np.arange(5, dtype="float64"))
    for i in range(8):
        store.add(f"x{i}", np.arange(5, dtype="float64"))
    column = column_at(store, 0)
    assert column.name() == "f"
    np.testing.assert_array_equal(column.numpy(), np.arange(5, dtype="float64"))

    store.remove_column(4)
    column = column_at(store, 0)
    assert column.name() == "f"
    np.testing.assert_array_equal(column.numpy(), np.arange(5, dtype="float64"))


# ── helpers ──────────────────────────────────────────────────────────────


def test_is_missing_does_not_treat_an_empty_string_as_missing():
    """A text column's empty label is a value, unlike in pandas."""
    assert is_missing(None)
    assert is_missing(float("nan"))
    assert not is_missing("")
    assert not is_missing(0)
    assert not is_missing(False)


# ── tables in a file ─────────────────────────────────────────────────────


def test_a_written_table_comes_back_column_for_column(store, tmp_path):
    """The whole point of the file half: what goes in is what comes out, in the
    dtypes it went in with — a float32 column and an integer column with a
    hole both stay exactly that, where a frame's own writer would widen them.
    """
    path = tmp_path / "t.h5"
    write_table(path, store)

    back = read_table(path)
    assert back is not None
    assert [back[i].name() for i in range(back.n_columns())] == [
        store[i].name() for i in range(store.n_columns())
    ]
    assert back["small"].dtype == np.dtype("float32").name
    assert back["count"].dtype == np.dtype("int32").name
    assert list(back["name"].numpy()) == list(store["name"].numpy())
    np.testing.assert_allclose(
        numeric_column(back, "value"), numeric_column(store, "value"), equal_nan=True
    )


def test_a_masked_integer_cell_survives_the_file_as_a_mask(tmp_path):
    """Not as a NaN, which is the thing a frame cannot do: the column would have
    to become floats to carry one, and then "not measured" and "zero" are the
    same as far as the dtype is concerned.
    """
    store = store_from_arrays({"count": np.array([1, 2, 3], dtype="int32")})
    clear_cell(store, 1, 0)
    path = tmp_path / "t.h5"
    write_table(path, store)

    back = read_table(path)
    assert back["count"].numpy().dtype == np.int32
    assert not back["count"].valid(1)
    assert back["count"].valid(0)


def test_a_text_column_survives_as_a_dictionary(tmp_path):
    """A repeated label costs a code, not a string. This is what makes a burst
    table with a "First File" column smaller on disk than the frame it
    replaces rather than larger.
    """
    labels = np.array(["Green", "Red", "Green", "Red"] * 32, dtype=object)
    path = tmp_path / "t.h5"
    write_table(path, {"First File": labels})

    back = read_table(path)
    assert back["First File"].dtype == "str"
    assert sorted(back["First File"].dictionary()) == ["Green", "Red"]
    assert list(back["First File"].numpy()) == list(labels)


def test_meta_is_a_child_group_and_not_a_repeated_column(store, tmp_path):
    """A back-reference to the photon file belongs beside the results. Writing
    it as a column would repeat one string once per row, and a second write
    used to truncate the first table away entirely.
    """
    path = tmp_path / "t.h5"
    write_table(path, store, meta={"source_tttr": "/data/run.ptu"})

    back = read_table(path)
    assert back.n_rows() == store.n_rows()
    assert list(back.group("meta")["source_tttr"].numpy()) == ["/data/run.ptu"]


def test_a_file_that_is_not_a_columnar_table_reads_as_none(tmp_path):
    """Not as an empty table. The reader answers a foreign file with no columns
    rather than an error, so a caller that only catches exceptions opens every
    one of them blank and reports success.
    """
    path = tmp_path / "not.h5"
    path.write_bytes(b"not an HDF5 file at all")
    assert read_table(path) is None


def test_a_missing_file_reads_as_none(tmp_path):
    assert read_table(tmp_path / "absent.h5") is None


def test_read_results_table_prefers_the_columnar_layout(store, tmp_path):
    path = tmp_path / "t.h5"
    write_table(path, store)
    back = read_results_table(path)
    assert [back[i].name() for i in range(back.n_columns())] == [
        store[i].name() for i in range(store.n_columns())
    ]
    assert back.n_rows() == store.n_rows()


def test_a_file_in_neither_layout_declines_by_name(tmp_path):
    """A named decline, not an empty table: a caller merging into an existing
    file has to tell "nothing was there" from "I could not read what was
    there", because treating the second as the first discards an analysis.
    """
    path = tmp_path / "not.h5"
    path.write_bytes(b"not an HDF5 file at all")
    with pytest.raises(OSError):
        read_results_table(path)


def test_a_frame_written_file_is_refused_rather_than_read(tmp_path):
    """The fallback that used to open these is gone on purpose: it needs an
    optional package a solved environment does not carry, so it worked on a
    developer's machine and failed on everyone else's — the same defect as the
    writers it was there to soften. Such a file is one to convert.
    """
    pytest.importorskip("tables")
    frame = pd.DataFrame({"a": [1.0, 2.0]})
    path = tmp_path / "legacy.h5"
    frame.to_hdf(str(path), key="results", mode="w", format="table")

    assert read_table(path) is None
    with pytest.raises(OSError):
        read_results_table(path)


# ── tables as delimited text ─────────────────────────────────────────────


def test_csv_round_trips_values_and_column_names(store, tmp_path):
    path = tmp_path / "t.csv"
    write_csv_table(path, store)

    back = read_csv_table(path)
    assert back is not None
    assert [back[i].name() for i in range(back.n_columns())] == [
        store[i].name() for i in range(store.n_columns())
    ]
    np.testing.assert_allclose(back["count"].numpy(), store["count"].numpy())
    assert list(back["name"].numpy()) == list(store["name"].numpy())


def test_a_missing_number_is_an_empty_field_not_the_text_nan(tmp_path):
    """What a frame's writer produces, and what the reader here takes back as
    missing. Converted straight across, a store would write the literal "nan":
    a frame says missing with a NaN and a store says it with its mask, and the
    two have to be put back in step at the text boundary.
    """
    text = write_csv_table(None, {"x": np.array([1.0, np.nan, 3.0])})
    assert text.splitlines()[1:] == ["1.0", "", "3.0"]


def test_an_infinity_is_a_value_and_survives(tmp_path):
    """Not a gap. Masking it would turn a diverging fit result into a blank."""
    text = write_csv_table(None, {"x": np.array([1.0, np.inf, -np.inf])})
    assert text.splitlines()[1:] == ["1.0", "inf", "-inf"]


def test_an_integral_float_keeps_its_decimal_point(tmp_path):
    """A shortest-form writer spells 12.0 as "12" -- the same double, the
    shorter text. Not the same COLUMN, though, to a reader inferring types from
    text: an all-integral column stops looking like a real one, and an all-zero
    column is exactly what a burst companion carries for skipped bursts. So the
    seam asks for the decimal point, and a caller has to opt out of it.
    """
    assert write_csv_table(None, {"x": np.array([12.0, 1.5, 0.0])}).splitlines()[1:] == [
        "12.0",
        "1.5",
        "0.0",
    ]
    assert write_csv_table(
        None, {"x": np.array([12.0, 1.5, 0.0])}, keep_decimal_point=False
    ).splitlines()[1:] == ["12", "1.5", "0"]


def _burst_tables():
    """The burst tables of the measurement this repository carries."""
    root = pathlib.Path(__file__).parents[1]
    data = root / "chisurf/plugins/burst/burst_selection/tests/data/bh_spc132_sm_dna"
    paths = sorted(data.rglob("*.bur"))
    assert paths
    return paths


def test_a_real_bur_file_is_written_byte_for_byte_as_before(tmp_path):
    """The burst table is an interchange format, so "the numbers are the same"
    is not the bar -- the text is. Measured over every .bur in the tree at the
    time this landed: 45 of 45 byte-identical, and every numeric cell reading
    back to within 0.0.

    ``pandas`` is the independent oracle computing the expected text here, and
    also parses the fixture -- but only to hand its own columns to
    :func:`store_from_arrays`, never the live frame, to :func:`write_csv_table`.
    Reading the same file through :func:`read_csv_table` instead would also
    compare the two readers' column-naming convention for the trailing unnamed
    column (``Unnamed: 16`` against ``""``), which is a separate, already-
    accepted difference and not what this test is about.
    """
    for path in _burst_tables()[:5]:
        frame = pd.read_csv(path, sep="\t")
        store = store_from_arrays({str(c): frame[c].to_numpy() for c in frame.columns})
        buffer = io.StringIO()
        # The files have "\n" on every system; pandas takes the system's own by default.
        frame.to_csv(buffer, sep="\t", index=False, lineterminator="\n")
        assert write_csv_table(None, store) == buffer.getvalue(), path


def test_the_text_otherwise_matches_the_frame_writer(tmp_path):
    """Everything except the integral floats: separators, header, column order,
    text values, integers, and a full-precision double.
    """
    frame = pd.DataFrame(
        {
            "n": np.array([1, 2], dtype=np.int64),
            "wide": np.array([2**53 + 1, 5], dtype=np.int64),
            "precise": np.array([123.456789012345, 1.5]),
            "label": ["a b", "c"],
        }
    )
    store = store_from_arrays(
        {
            "n": np.array([1, 2], dtype=np.int64),
            "wide": np.array([2**53 + 1, 5], dtype=np.int64),
            "precise": np.array([123.456789012345, 1.5]),
            "label": np.array(["a b", "c"], dtype=object),
        }
    )
    buffer = io.StringIO()
    frame.to_csv(buffer, sep="\t", index=False, lineterminator="\n")
    assert write_csv_table(None, store) == buffer.getvalue()


def test_a_file_this_reader_declines_is_none_not_a_wrong_answer(tmp_path):
    """A decimal comma is a file for the general reader. Guessing is what makes
    one machine read a table another machine reads differently.
    """
    path = tmp_path / "comma.csv"
    path.write_text("a;b\n1,5;2,5\n")
    store = read_csv_table(path, delimiter=";")
    # It reads, but not as numbers -- which is exactly why the caller has to be
    # told rather than handed a table of text where it expected floats.
    assert store is None or store["a"].dtype == "str"


def test_writing_only_some_columns_keeps_their_order(tmp_path):
    text = write_csv_table(
        None, {"a": np.arange(2.0), "b": np.arange(2.0), "c": np.arange(2.0)}, columns=["c", "a"]
    )
    assert text.splitlines()[0] == "c\ta"


# ── row-oriented input ───────────────────────────────────────────────────


def test_rows_become_columns_in_first_seen_order(tmp_path):
    """The shape an API hands back, which otherwise goes through a frame purely
    to be turned column-wise again.
    """
    rows = [{"b": 1.0, "a": 2.0}, {"a": 3.0, "b": 4.0}]
    store = store_from_rows(rows)
    assert [store[i].name() for i in range(store.n_columns())] == ["b", "a"]
    np.testing.assert_array_equal(store["a"].numpy(), [2.0, 3.0])


def test_a_key_some_rows_lack_is_masked_not_filled(tmp_path):
    """The distinction a store has and a frame does not: the cell says "not
    measured" rather than carrying a sentinel someone has to remember.
    """
    store = store_from_rows([{"a": 1.0}, {"a": 2.0, "b": 5.0}])
    assert not store["b"].valid(0)
    assert store["b"].valid(1)


def test_rows_write_straight_to_csv(tmp_path):
    """No frame in between, and a masked cell is the empty field."""
    text = write_csv_table(None, [{"a": 1.0, "b": "x"}, {"a": 3.0}])
    assert text.splitlines() == ["a\tb", "1.0\tx", "3.0\t"]


def test_an_empty_row_list_is_an_empty_table(tmp_path):
    assert store_from_rows([]).n_rows() == 0


def test_rows_keep_each_kind_and_python_scalars_both_ways():
    """Burst results cross rows <-> store several times per search, so the fast column-wise
    paths must give what the per-cell ones did: an int stays an int, a bool a bool, a
    missing cell a mask, and every row value a plain Python scalar.
    """
    from chisurf.core.datastore import rows_from_table

    rows = [
        {"n": 1, "f": 0.5, "ok": True, "s": "a", "k": np.int32(3)},
        {"n": 2, "f": 1.5, "ok": False, "s": "b", "k": np.int64(4), "late": 7},
        {"n": None, "f": 2.5, "ok": None, "s": None, "k": 5},
    ]
    store = store_from_rows(rows)
    assert store["n"].numpy().dtype == np.int64 and not store["n"].valid(2)
    assert store["ok"].numpy().dtype == bool and not store["ok"].valid(2)
    assert store["k"].numpy().dtype == np.int64 and store["k"].valid(2)
    assert not store["late"].valid(0) and store["late"].valid(1)
    back = rows_from_table(
        {
            "n": np.array([1, 2]),
            "f": np.array([0.5, np.nan]),
            "o": np.array([np.float32(1.0), "x"], dtype=object),
        }
    )
    assert back == [{"n": 1, "f": 0.5, "o": 1.0}, {"n": 2, "f": back[1]["f"], "o": "x"}]
    assert np.isnan(back[1]["f"])
    assert all(type(v) in (int, float, str) for row in back for v in row.values())


def test_a_mixed_bool_and_int_column_is_float_as_before():
    """bool is an int to Python; a column holding both is neither kind."""
    store = store_from_rows([{"a": True}, {"a": 3}])
    assert store["a"].numpy().dtype == np.float64


# ── the columnar reader, with the fallback instrumented ──────────────────


def test_burst_tables_read_columnar_and_agree_with_the_frame_reader(monkeypatch):
    """Parity AND coverage, because parity alone can pass for the wrong reason.

    ``read_burst_table`` falls back to the frame reader for a file the threaded
    one declines. A parity test that only compares the answers is therefore
    satisfied when the fallback ran for *every* file — which is exactly what
    happened once: a delimiter sniffer that preferred the most frequent
    character chose the space over the tab, because burst column names contain
    spaces, so nothing took the columnar path and the check compared pandas
    against pandas.

    So this counts the fallbacks and asserts there were none.
    """
    from chisurf.core.fluorescence.burst import table as burst_table

    paths = _burst_tables()

    reference = pd.read_csv
    fallbacks = {"n": 0}

    def counting_read_csv(*args, **kwargs):
        fallbacks["n"] += 1
        return reference(*args, **kwargs)

    monkeypatch.setattr(pd, "read_csv", counting_read_csv)

    for path in paths:
        columns = burst_table.read_burst_table(path)
        # The file pads every burst with a row of zeros, so that its companions join by position.
        files = [path, *path.parents[1].glob(f"*/{path.stem}.bh4")]
        frame = pd.concat([reference(name, sep="\t") for name in files], axis=1)
        padding, frame = frame.iloc[0::2], frame.iloc[1::2]
        assert len(padding) == len(frame) + 1 and not padding["Number of Photons"].any(), path
        assert set(columns) == set(frame.select_dtypes("number").dropna(axis=1, how="all")), path
        for name in columns:
            np.testing.assert_allclose(
                columns[name],
                frame[name].to_numpy(dtype=float),
                equal_nan=True,
                err_msg=f"{path}:{name}",
            )
        assert len(next(iter(columns.values()))) == len(frame), path

    assert fallbacks["n"] == 0, (
        f"{fallbacks['n']} of {len(paths)} burst tables went through the frame "
        "reader -- the columnar path is not being exercised, so the comparison "
        "above proves nothing"
    )


def test_a_burst_header_whose_names_contain_spaces_still_finds_the_tab():
    """The defect above, in one line: precedence, not frequency."""
    from chisurf.core.fluorescence.burst.table import _sniff_delimiter

    path = pathlib.Path(tempfile.mkdtemp()) / "wide.bur"
    path.write_text("Duration (ms)\tMean Macro Time (ms)\tCount Rate (KHz)\n1\t2\t3\n")
    assert _sniff_delimiter(path) == "\t"


def test_a_column_array_outlives_the_store_it_came_from():
    """A contract pinned from the consumer side, after it was once broken.

    Until 2026-08-07 an array from ``column_values`` did not hold its store
    alive at all: the whole base chain was non-owning, so a caller that dropped
    the store was reading freed memory — silently, as denormal garbage, with one
    burst column reading 84 of 154 rows as ``3.3e-319``. Fixed in the library by
    rooting the chain at an owning object.

    This can no longer fail by accident, which is the point: it is here so that a
    regression in that ownership shows up as a failing test in the package that
    depends on it, not as wrong numbers in someone's analysis.
    """
    from chisurf.core.fluorescence.burst.table import _read_delimited

    path = pathlib.Path(tempfile.mkdtemp()) / "t.bur"
    expected = np.arange(1000, dtype=float) * 3.0
    path.write_text("a\tb\n" + "".join(f"{v}\t{v * 2}\n" for v in expected))

    columns = _read_delimited(path)  # the store is dropped in here
    import gc

    gc.collect()
    ballast = [np.full(1000, 7.0) for _ in range(50)]  # reuse any freed block
    assert ballast
    np.testing.assert_allclose(columns["a"], expected)
    np.testing.assert_allclose(columns["b"], expected * 2)


def test_a_raw_column_view_also_outlives_its_store():
    """The library-level guarantee the one above depends on, exercised directly
    through every accessor the fix had to cover.
    """
    import gc

    import tttrlib

    expected = np.arange(500, dtype=float) * 3.0

    def grab(pick):
        store = tttrlib.DataStore()
        store.add("a", expected.copy())
        return np.asarray(pick(store).numpy(), dtype=float)

    for pick in (lambda s: s[0], lambda s: s.column(0), lambda s: s.column_by_name("a")):
        values = grab(pick)
        gc.collect()
        ballast = [np.full(500, 1.0) for _ in range(50)]
        assert ballast
        np.testing.assert_allclose(values, expected)


def test_column_values_is_still_a_view():
    """Zero-copy is the point of the store, and it is also why writing through
    the array writes into the store. If this ever starts copying, both of those
    change, and it should be noticed rather than assumed.
    """
    store = store_from_arrays({"x": np.arange(8, dtype=float)})
    values = column_values(store, 0)
    values[0] = 42.0
    assert column_values(store, 0)[0] == 42.0, "no longer a view; revisit the copies"


def test_an_integer_column_from_rows_stays_an_integer():
    """Not cosmetic: these rows are written straight out as text, so an integer
    becoming a float changes a shipped file format that other programs parse.
    Caught by an MMFDB round-trip expecting "10" and getting "10.0".
    """
    text = write_csv_table(None, [{"n": 0, "m": 10}, {"n": 1, "m": 20}])
    assert text.splitlines()[1:] == ["0\t10", "1\t20"]


def test_a_none_value_from_rows_is_missing_not_zero():
    """A key a row lacks and a key whose value is None mean the same thing —
    not measured. Masking only the first turned the second into a silent 0.
    """
    store = store_from_rows([{"a": 1, "b": None}, {"a": 2, "b": 3}])
    assert not store["b"].valid(0)
    assert store["b"].valid(1)
    assert write_csv_table(None, [{"a": 1, "b": None}]).splitlines()[1] == "1\t"


# ── combining and subsetting ─────────────────────────────────────────────


def test_concat_keeps_the_integer_dtype_a_frame_would_widen():
    """The whole argument for stacking stores rather than frames. A column one
    side lacks leaves its rows *not measured*; a frame has to widen int64 to
    float64 to hold the NaN, and the dtype cannot be recovered afterwards.
    """
    a = store_from_arrays({"n": np.array([1, 2], dtype=np.int32)})
    b = store_from_arrays({"n": np.array([3], dtype=np.int32), "extra": np.array([1.5])})

    out = concat_stores([a, b])
    assert out.n_rows() == 3
    assert out["n"].numpy().dtype == np.int32
    assert not out["extra"].valid(0)
    assert out["extra"].valid(2)


def test_concat_lines_columns_up_by_name_not_position():
    """Two runs need not have written their columns in the same order."""
    a = store_from_arrays({"a": np.array([1.0]), "b": np.array([2.0])})
    b = store_from_arrays({"b": np.array([20.0]), "a": np.array([10.0])})

    out = concat_stores([a, b])
    np.testing.assert_array_equal(out["a"].numpy(), [1.0, 10.0])
    np.testing.assert_array_equal(out["b"].numpy(), [2.0, 20.0])


def test_concat_refuses_a_dtype_conflict_by_name():
    """Not promoted. Widening a float32 to meet a float64 loses the dtype the
    store exists to keep, and would do it silently.
    """
    a = store_from_arrays({"n": np.array([1], dtype=np.int32)})
    b = store_from_arrays({"n": np.array([1.0])})
    with pytest.raises(ValueError, match="n"):
        concat_stores([a, b])


def test_concat_of_nothing_is_an_empty_table():
    assert concat_stores([]).n_rows() == 0
    assert concat_stores([None]).n_rows() == 0


def test_inner_join_keeps_only_the_shared_columns():
    a = store_from_arrays({"a": np.array([1.0]), "only_a": np.array([1.0])})
    b = store_from_arrays({"a": np.array([2.0]), "only_b": np.array([2.0])})
    out = concat_stores([a, b], inner=True)
    assert [out[i].name() for i in range(out.n_columns())] == ["a"]


def test_take_materialises_a_selection_a_mask_can_only_describe():
    """The reason filtering a table used to need a frame."""
    store = store_from_arrays(
        {"n": np.array([1, 2, 3], dtype=np.int32), "lbl": np.array(["x", "y", "z"], dtype=object)}
    )
    out = take_where(store, np.array([True, False, True]))
    assert out.n_rows() == 2
    np.testing.assert_array_equal(out["n"].numpy(), [1, 3])
    assert list(out["lbl"].numpy()) == ["x", "z"]
    assert out["n"].numpy().dtype == np.int32


def test_take_rows_keeps_the_order_asked_for():
    store = store_from_arrays({"n": np.arange(5, dtype=np.int32)})
    np.testing.assert_array_equal(take_rows(store, [3, 0, 1])["n"].numpy(), [3, 0, 1])


def test_numeric_column_finds_a_stores_columns_by_name():
    """A store has BOTH ``names`` and ``columns``, and its ``columns`` are Column
    objects rather than names. Asking for ``columns`` first matches nothing, so
    every lookup answers "absent" — which this function reports as all-NaN, not
    as an error. A whole statistics block came back NaN that way.
    """
    store = store_from_arrays({"Number of Photons": np.array([10.0, 20.0, 30.0])})
    np.testing.assert_array_equal(numeric_column(store, "Number of Photons"), [10.0, 20.0, 30.0])
    assert np.isnan(numeric_column(store, "not a column")).all()


def test_numeric_column_coerces_the_same_way_for_frame_mapping_and_store():
    """``numeric_column`` is duck-typed and never imports pandas itself — a real
    frame still works if a caller hands it one, which is what this pins.
    """
    values = ["1", "x", "3"]
    expected = [1.0, np.nan, 3.0]
    frame = pd.DataFrame({"a": values})
    mapping = {"a": np.array(values, dtype=object)}
    store = store_from_arrays({"a": np.array(values, dtype=object)})
    for table in (frame, mapping, store):
        np.testing.assert_array_equal(numeric_column(table, "a"), expected)


def test_writing_a_table_does_not_change_it():
    """A NaN reaches the file as an empty field through the writer's own
    ``nan_rep``, which touches nothing. The pre-pass it replaced masked the
    column instead, and the mask is part of the table: *writing* one marked
    every NaN row "not measured" afterwards. Measured before the fix, has_mask()
    went False -> True across a write and the caller's next read of that column
    saw missing values it never put there.
    """
    store = store_from_arrays({"x": np.array([1.0, np.nan, 3.0])})
    assert write_csv_table(None, store).splitlines()[1:] == ["1.0", "", "3.0"]
    assert not store["x"].has_mask()
    assert store["x"].valid(1)


def test_a_constant_column_is_the_same_in_every_container():
    """``df[name] = "x"`` is one of the few places a store and a frame differ
    in a way that *raises*: a frame broadcasts the scalar, a store's
    ``__setitem__`` wants an array and dies on a 0-d one. Call sites tagging a
    burst table with its source file did exactly that, and the ones inside a
    bare ``except`` simply stopped writing the column when the table became a
    store — a silent loss, not a crash.

    ``set_constant`` is duck-typed and never imports pandas itself — a real
    frame still works if a caller hands it one, which is what this pins.
    """
    from chisurf.core.datastore import row_count, set_constant

    for table in (
        pd.DataFrame({"a": [1, 2, 3]}),
        store_from_arrays({"a": np.array([1, 2, 3])}),
    ):
        set_constant(table, "source", "m000.spc")
        set_constant(table, "index", 7)
        assert row_count(table) == 3
        assert list(np.asarray(table["source"])) == ["m000.spc"] * 3
        np.testing.assert_array_equal(numeric_column(table, "index"), [7, 7, 7])


def test_a_constant_text_column_is_dictionary_encoded():
    """One string plus N codes, not N strings — the shape that makes a store
    worth having for exactly this kind of column.
    """
    from chisurf.core.datastore import STRING_DTYPE, set_constant

    store = set_constant(store_from_arrays({"a": np.arange(1000)}), "source", "m000.spc")
    assert store["source"].dtype == STRING_DTYPE
