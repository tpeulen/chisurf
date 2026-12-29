"""The native Photon Table: rows, summary, actions, errors, drawing, no Qt import.

Hermetic: the settings folder is a temporary one, the data is a private copy of
``test/data/tttr/BH/132/BH_SPC132.spc`` (183,657 photons on routing channels 0, 1, 8 and 9).
The reference numbers are read straight from tttrlib for the same file: rows, counts,
the acquisition time (last macro time x the header's macro-time resolution) and the
micro-time channel count.

The table lists every record, markers too, so it counts *records*: the first column is
``Record``, the page field ``First record``, the range line ``records 0:200``. A ``Kind``
column (photon / pixel / line start / line stop / frame / marker, marker kinds coloured),
a ``Kind`` filter beside ``Channel`` and a per-kind count line sit in the summary; Copy
visible writes a ``kind`` column. This sample has no markers, so its summary reads
``183,657 photons, ...``; a file with markers says ``N photons + M markers``.
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import numpy as np
import pytest
from emtk.testing import RecordingPainter

from chisurf.plugins.emtk_layout import action_caption
from chisurf.plugins.tttr.photon_table.gui.app import PhotonTableApp, make_app
from chisurf.plugins.tttr.photon_table.gui.model import PhotonTableViewModel

HERE = Path(__file__).parent
GUI = HERE.parent / "gui"
SPEC_FILE = GUI / "photon_table.view.json"
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
SAMPLE = REPO / "test" / "data" / "tttr" / "BH" / "132" / "BH_SPC132.spc"
TABLE = "rows"

needs_sample = pytest.mark.skipif(not SAMPLE.exists(), reason="test data not available")


# ── helpers ─────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def hermetic(tmp_path, monkeypatch):
    """Settings in a temporary folder: nothing reads or writes ``~/.chisurf``."""
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))


@pytest.fixture
def sample(tmp_path):
    """A private copy of the BH sample (with its companion files)."""
    for src in SAMPLE.parent.glob("BH_SPC132*"):
        shutil.copy(src, tmp_path / src.name)
    return tmp_path / "BH_SPC132.spc"


@pytest.fixture(scope="module")
def reference():
    """The photons of the sample as tttrlib reads them: the independent source of truth."""
    import tttrlib

    t = tttrlib.TTTR(str(SAMPLE))
    return {
        "micro": np.asarray(t.micro_times),
        "macro": np.asarray(t.macro_times),
        "routing": np.asarray(t.routing_channels),
        "res": float(t.header.macro_time_resolution),
    }


def draw(app, size=(1200, 800), frames=3):
    painter = None
    for _ in range(frames):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, *size)
    return painter


def pump(app, seconds=30.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        draw(app, frames=1)
        if not app.job.busy:
            return
        time.sleep(0.01)
    raise AssertionError("the load did not finish")


def loaded(sample):
    app = make_app()
    assert app.load_file(str(sample))
    pump(app)
    assert app.model.loaded, app.model.notice
    return app


def table(app):
    return app.form.tables[TABLE].control


def press(app, action):
    """Press a spec button the way the form does: its model method, then a frame."""
    getattr(app.model, action)()
    draw(app, frames=1)


# ── 1. rows and summary equal tttrlib's ──────────────────────────────────


@needs_sample
def test_rows_equal_tttrlib_for_the_same_file(sample, reference):
    app = loaded(sample)
    m = app.model
    assert m.table.n_photons == len(reference["micro"]) == 183_657
    for r in m.rows:
        i = r["idx"]
        assert r["photon"] == i  # no filter: Photon is the file index
        assert r["micro"] == int(reference["micro"][i])
        assert r["channel"] == int(reference["routing"][i])
        assert r["macro"] == pytest.approx(float(reference["macro"][i]) * reference["res"] * 1e3)
    assert len(m.rows) == 200
    assert m.table.used_channels == [0, 1, 8, 9]
    assert m.range_text == "records 0:200"
    assert {r["kind"] for r in m.rows} == {"photon"}  # the sample holds no markers
    assert m.kinds_text == "Records: photon 183,657"


@needs_sample
def test_filtered_rows_equal_tttrlib(sample, reference):
    app = loaded(sample)
    m = app.model
    m.set_channel(9)
    expected = np.flatnonzero(reference["routing"] == 9)
    assert m.count == len(expected) == 24_652
    assert [r["idx"] for r in m.rows] == [int(i) for i in expected[:200]]
    assert [r["photon"] for r in m.rows] == list(range(200))  # renumbered within the filter
    assert {r["channel"] for r in m.rows} == {9}
    m.set_first(1000)
    assert [r["idx"] for r in m.rows] == [int(i) for i in expected[1000:1200]]
    assert m.range_text == "records 1,000:1,200"


@needs_sample
def test_summary_and_drawn_cells_are_the_files_numbers(sample, reference):
    """Summary, notice and the drawn first rows, all derived from the file."""
    import tttrlib

    header = tttrlib.TTTR(str(sample)).header
    n = len(reference["micro"])
    duration = float(reference["macro"][-1]) * reference["res"]
    n_micro = int(header.get_effective_number_of_micro_time_channels())
    app = loaded(sample)
    m = app.model
    assert m.file_name == sample.name and m.file_path == str(sample)
    assert m.summary_text == f"{n:,} photons, {duration:.3g} s, {n_micro} µ-channels"
    used = sorted(int(c) for c in np.unique(reference["routing"]))
    assert m.channels_text == "Routing channels: " + ", ".join(str(c) for c in used)
    assert m.notice == f"{n:,} photons from {Path(sample).name}"
    strings = set(draw(app).strings)
    # the first rows as drawn: thousands separators, macro time in ms to 6 decimals
    for r in m.rows[:25]:
        assert f"{r['photon']:,}" in strings and f"{r['idx']:,}" in strings
        assert f"{r['micro']}" in strings and f"{r['macro']:.6f}" in strings
    assert [r["idx"] for r in m.rows] == list(range(200))  # no filter: the first 200 records


@needs_sample
def test_the_native_table_binds_the_same_rows_and_columns(sample):
    app = loaded(sample)
    draw(app)
    control = table(app)
    assert control.row_count() == 200
    assert [c.title for c in control.visible_columns()] == [
        "Record",  # deliberate: was "Photon"
        "File idx",
        "Kind",  # new
        "Channel",
        "Micro time",
        "Macro time (ms)",
    ]


SCAN = REPO / "test" / "data" / "clsm" / "Leica_SP5.ptu"


@pytest.mark.skipif(not SCAN.exists(), reason="test data not available")
def test_a_scan_lists_its_markers_coloured_and_filterable():
    """Marker records are rows with a coloured Kind cell and a filter."""
    import tttrlib

    from chisurf.plugins.tttr.photon_table.gui.app import kind_backgrounds

    if not hasattr(tttrlib.CLSMImage, "get_record_kinds"):
        pytest.skip("tttrlib predates CLSMImage.get_record_kinds: rebuild tttrlib")
    app = loaded(SCAN)
    m = app.model
    assert m.table.n_markers > 0
    assert m.summary_text.startswith(
        f"{m.table.n_photons:,} photons + {m.table.n_markers:,} markers"
    )
    assert m.kinds_text.startswith("Records: photon ") and "line start" in m.kinds_text
    values = [v for v, _ in m.kind_labels()]
    assert values[:3] == ["all", "photon", "markers"]
    assert {"line_start", "line_stop", "frame"} <= set(values)
    m.set_kind("frame")
    assert m.count == m.table.kind_counts()["frame"] and {r["kind"] for r in m.rows} == {"frame"}
    m.set_kind("no such kind")
    assert m.kind_filter == "all" and m.count == m.table.n_records
    draw(app)
    kind = next(c for c in table(app).visible_columns() if c.key == "kind")
    colours = kind_backgrounds()
    assert kind.background is not None
    for label in ("pixel", "line start", "line stop", "frame", "other marker"):
        assert label in kind.background and label in colours
    assert "photon" not in kind.background  # photons keep the plain row
    assert (
        len(
            {
                kind.background[k]
                for k in ("pixel", "line start", "line stop", "frame", "other marker")
            }
        )
        == 5
    )


# ── 2. every action ─────────────────────────────────────────────────────


@needs_sample
def test_navigation_buttons_page_through_the_file(sample):
    app = loaded(sample)
    m = app.model
    press(app, "go_next")
    assert m.first_index == 200
    press(app, "go_next")
    assert m.first_index == 400
    press(app, "go_prev")
    assert m.first_index == 200
    press(app, "go_first")
    assert m.first_index == 0
    press(app, "go_prev")  # the first page has no page before it
    assert m.first_index == 0
    press(app, "go_last")
    assert m.first_index == 183_657 - 200
    press(app, "go_next")  # nor after the last
    assert m.first_index == 183_657 - 200
    assert m.rows[-1]["idx"] == 183_656


@needs_sample
def test_the_fields_clamp_to_the_file_and_the_page_limits(sample):
    app = loaded(sample)
    m = app.model
    m.set_first(10**9)
    assert m.first_index == 183_657 - 200
    m.set_first(-5)
    assert m.first_index == 0
    m.set_first("not a number")
    assert m.first_index == 0
    m.set_rows(0)
    assert m.rows_per_page == 1 and len(m.rows) == 1
    m.set_rows(10**6)
    assert m.rows_per_page == 20_000 and len(m.rows) == 20_000
    m.set_first(183_000)  # a bigger page pulls the first row back so it stays full
    assert m.first_index == 183_657 - 20_000
    m.set_rows(50)
    assert m.rows_per_page == 50


@needs_sample
def test_the_channel_filter_resets_the_page_and_ignores_an_unknown_channel(sample):
    app = loaded(sample)
    m = app.model
    m.set_first(5000)
    m.set_channel(1)
    assert m.channel_filter == 1 and m.first_index == 0
    assert {r["channel"] for r in m.rows} == {1}
    assert [v for v, _ in m.channel_labels()] == [-1, 0, 1, 8, 9]
    assert m.channel_labels()[0][1] == "All channels"
    m.set_channel(7)  # not in the file
    assert m.channel_filter == -1
    assert m.count == 183_657


@needs_sample
def test_load_resets_the_view_and_remembers_the_file(sample, tmp_path):
    app = loaded(sample)
    m = app.model
    m.set_channel(9)
    m.set_first(300)
    other = tmp_path / "again.spc"
    for src in sample.parent.glob("BH_SPC132*"):
        shutil.copy(src, tmp_path / src.name.replace("BH_SPC132", "again"))
    assert app.load_file(str(other))
    pump(app)
    assert (m.first_index, m.channel_filter) == (0, -1)
    assert m.input_file == str(other)
    assert m.notice == f"183,657 photons from {Path(other).name}"


@needs_sample
def test_a_second_load_is_refused_while_one_runs(sample, monkeypatch):
    import threading

    from chisurf.plugins.tttr.photon_table.core.model import PhotonTableModel

    gate = threading.Event()
    real = PhotonTableModel.load_file

    def slow(self, path, tttr_type=None):
        gate.wait(10)
        real(self, path, tttr_type)

    monkeypatch.setattr(PhotonTableModel, "load_file", slow)
    app = make_app()
    assert app.load_file(str(sample))
    draw(app, frames=1)
    assert app.job.busy and app.model.busy
    assert app.load_file(str(sample)) is False
    assert app.model.enabled("load_example") is False
    assert any("Loading the records" in s for s in draw(app).strings)
    gate.set()
    pump(app)
    assert app.model.loaded and app.model.enabled("load_example")


@needs_sample
def test_copy_visible_puts_the_page_on_the_clipboard(sample, monkeypatch):
    import emtk.im as im

    copied = []
    monkeypatch.setattr(im, "set_clipboard_text", lambda s: copied.append(s))
    app = loaded(sample)
    app.model.set_rows(5)
    app.model.set_channel(9)
    press(app, "request_copy")
    assert len(copied) == 1
    lines = copied[0].splitlines()
    assert lines[0] == "photon\tidx\tkind\tchannel\tmicro\tmacro_ms"  # new kind column
    assert len(lines) == 6
    # the core table's TSV of the same page
    assert copied[0] == app.model.table.page_tsv(0, 5, 9)
    assert app.model.notice == "Copied 5 rows to the clipboard."
    assert lines[1].split("\t")[0] == "0" and lines[1].split("\t")[3] == "9"
    assert lines[1].split("\t")[2] == "photon"


def test_copy_with_nothing_loaded_does_nothing(monkeypatch):
    import emtk.im as im

    copied = []
    monkeypatch.setattr(im, "set_clipboard_text", lambda s: copied.append(s))
    app = make_app()
    assert app.model.enabled("request_copy") is False
    press(app, "request_copy")
    assert copied == [] and app.model.request == ""


def test_there_is_no_open_dialog_and_no_drop_hook():
    """The input is the Datasets workspace: files enter ChiSurf by the shell's drop."""
    app = make_app()
    for name in ("files_dropped", "on_files_dropped", "on_paths_dropped", "dialog"):
        assert not hasattr(app, name), name
    assert not hasattr(app.model, "request_open")
    strings = draw(app).strings
    assert "Open TTTR..." not in strings
    assert "workspace_input_rows" in app.item_rects


@needs_sample
def test_a_photon_stream_picked_in_the_workspace_is_shown(sample):
    from chisurf.core.api import dataset_container
    from chisurf.core.plugin.workspace_input import register_result

    held = dataset_container()
    before = list(held)
    held[:] = []  # the list is process-wide: a test before this one may have left its rows
    try:
        stream = register_result(str(sample), kind="photons")  # what the shell's drop does
        app = make_app()
        draw(app)
        rows = app.model.workspace_input_rows()
        assert [r["uid"] for r in rows] == [stream.unique_identifier]
        app.model.workspace_input_selected(rows[0])  # the row clicked in the Input section
        pump(app)
        assert app.model.table.n_photons == 183_657
        assert app.model.workspace_input_status == f"Using {stream.name}"
    finally:
        held[:] = before


# ── 3. error paths ──────────────────────────────────────────────────────


def test_a_missing_file_is_reported_and_nothing_loads(tmp_path):
    app = make_app()
    missing = tmp_path / "nope.ptu"
    assert app.load_file(str(missing))
    pump(app)
    assert app.model.notice == f"Could not open {Path(missing).name}: file does not exist"
    assert not app.model.loaded and app.model.rows == []
    assert app.model.input_file == ""


@needs_sample
def test_an_unreadable_file_keeps_the_old_table_and_says_what_tttrlib_said(sample, tmp_path):
    """The status line carries tttrlib's reason, and the table that was shown stays."""
    bad = tmp_path / "broken.ptu"
    bad.write_text("this is not a TTTR file")
    app = loaded(sample)
    app.model.set_first(400)
    assert app.load_file(str(bad))
    pump(app)
    assert app.model.table.n_photons == 183_657 and app.model.first_index == 400
    assert app.model.notice.startswith(f"Could not open {Path(bad).name}: ")
    assert app.model.input_file == str(sample)
    assert "nothing was read" in app.model.notice
    # the window still draws the old table after the error
    assert any("183,657 photons" in s for s in draw(app).strings)


def test_the_error_does_not_cover_the_window(tmp_path):
    """The earlier standalone app replaced the whole window by an undismissable error box."""
    app = make_app()
    app.load_file(str(tmp_path / "gone.ptu"))
    pump(app)
    strings = draw(app).strings
    assert any("Could not open" in s for s in strings)
    assert "Copy visible" in strings  # the controls are still there
    app.load_file(str(tmp_path / "gone2.ptu"))  # and a new try is possible
    pump(app)
    assert app.model.notice.endswith("gone2.ptu: file does not exist")


# ── 4. no invented data, drawing ────────────────────────────────────────


def test_the_empty_state_is_a_message_and_no_rows():
    app = make_app()
    painter = draw(app)
    assert app.model.rows == []
    assert any("Pick a photon stream in the Input section" in s for s in painter.strings)
    assert not any("photons from" in s for s in painter.strings)
    assert app.model.range_text == "no records"
    assert app.model.channel_labels() == [[-1, "All channels"]]
    assert app.model.enabled("go_next") is False


@needs_sample
@pytest.mark.parametrize("size", [(1200, 800), (800, 600), (500, 500)])
def test_draws_empty_and_populated_at_both_sizes(sample, size):
    empty = draw(make_app(), size)
    assert len(empty.texts) > 5
    app = loaded(sample)
    painter = draw(app, size)
    assert len(painter.texts) > len(empty.texts)
    assert any("183,657 photons" in s for s in painter.strings)
    assert "0.768366" in painter.strings  # the first macro time in ms


@needs_sample
def test_the_page_table_notices_a_new_page(sample):
    m = loaded(sample).model
    first = m.rows
    assert m.rows is first  # unchanged page: same object, no rebuild
    m.go_next()
    second = m.rows
    assert second is not first and second.revision != first.revision
    assert second[0]["photon"] == 200


# ── 5. tooltips, spec, guide, help ──────────────────────────────────────


def _walk(sections):
    for section in sections:
        yield section
        yield from _walk(section.get("sections", []))


def test_every_spec_key_exists_on_the_model():
    model = PhotonTableViewModel()
    spec = json.loads(SPEC_FILE.read_text())
    for section in _walk(spec["sections"]):
        for key in ("attr", "call", "source", "options_source"):
            if section.get(key):
                assert hasattr(model, section[key]), (key, section[key])
        for button in section.get("buttons", []):
            assert callable(getattr(model, button["action"])), button["action"]
        hidden = section.get("hidden_when")
        if hidden:
            assert hasattr(model, hidden["attr"]), hidden
        options = section.get("options") or {}
        if options.get("source"):
            assert hasattr(model, options["source"])
        for column in options.get("columns", []):
            assert column.get("tooltip"), column
    row_keys = {"photon", "idx", "kind", "channel", "micro", "macro"}
    columns = {
        c["key"]
        for s in _walk(spec["sections"])
        for c in (s.get("options") or {}).get("columns", [])
    }
    assert columns == row_keys


def test_every_control_has_a_tooltip():
    from test.gui.emtk_port_parity import build_emtk_app, emtk_inventory

    inventory = emtk_inventory(build_emtk_app("photon_table"))
    assert inventory["controls_without_tooltip"] == []
    spec = json.loads(SPEC_FILE.read_text())
    for section in _walk(spec["sections"]):
        if section.get("type") in (
            "value",
            "choice",
            "toggle",
            "custom",
            "info",
            "button_row",
            "panel",
        ):
            assert section.get("description"), section.get("attr") or section.get("key") or section
        for button in section.get("buttons", []):
            assert button.get("description"), button


@needs_sample
def test_the_populated_app_has_no_untooltipped_control_either(sample):
    from test.gui.emtk_port_parity import emtk_inventory

    inventory = emtk_inventory(loaded(sample))
    assert inventory["controls_without_tooltip"] == []
    labels = {row["label"] for row in inventory["interactive"]}
    assert {
        "Copy visible",
        "First",
        "Prev",
        "Next",
        "Last",
        action_caption("guide"),
        action_caption("help"),
    } <= labels


@needs_sample
def test_guide_steps_point_at_controls_the_app_draws(sample):
    from chisurf.emtk.help_guide import EmTkGuidedTour

    app = loaded(sample)
    draw(app)
    steps = json.loads((GUI / "guide.json").read_text())["steps"]
    assert len(steps) == 7
    for step in steps:
        name = EmTkGuidedTour._target_key(step["target"])
        rect = app.item_rects.get(name) or app.form.rects.get(name)
        assert rect is not None, f"{step['title']}: nothing drawn for {name!r}"
    awaiting = [EmTkGuidedTour._target_key(s["target"]) for s in steps if s.get("await")]
    assert awaiting == ["load_example", "go_next", "channel_filter", "kind_filter", "request_copy"]


@needs_sample
def test_the_tour_hears_the_buttons_and_the_channel(sample):
    from emtk.view_form import _commit

    app = loaded(sample)
    draw(app)
    heard = []
    app.tour.notify_used = heard.append
    app.form.on_used = app.tour.notify_used
    app.form.used("load_example")
    section = next(
        s for s in _walk(app.panels["photons"]["sections"]) if s.get("attr") == "channel_filter"
    )
    _commit(app.model, section, 8, app.form)
    assert "channel_filter" in heard and "load_example" in heard
    assert app.model.channel_filter == 8


def test_help_exists_and_draws():
    text = (GUI / "help.md").read_text()
    for word in (
        "Input",
        "Open in…",
        "Copy visible",
        "Channel",
        "Kind",
        "Rows",
        "line start",
        "frame",
    ):
        assert word in text
    app = make_app()
    app.help_window.show()
    assert draw(app).strings
    app.tour.start()
    assert draw(app).strings


# ── 6. persistence, no Qt import ───────────────────────────────────────────────


def test_settings_round_trip(sample):
    app = make_app()
    app.model.rows_per_page = 77
    app.model.input_file = str(sample)
    saved = json.loads(json.dumps(app.export_settings()))
    assert saved == {"rows_per_page": 77, "input_file": str(sample)}
    other = make_app()
    other.restore_settings(saved)
    assert other.model.rows_per_page == 77 and other.model.input_file == str(sample)
    assert not other.model.loaded  # remembered, not reopened
    other.restore_settings({"rows_per_page": 10**9})
    assert other.model.rows_per_page == 20_000


def test_the_window_opens_in_a_fresh_process():
    from test.gui.emtk_port_parity import opens_in_fresh_process

    result = opens_in_fresh_process("photon_table")
    assert result["ok"], result["output"]


def test_the_manifest_opens_the_native_app():
    manifest = json.loads((HERE.parent / "manifest.json").read_text())
    assert manifest["entrypoints"]["emtk"] == "chisurf.plugins.tttr.photon_table.gui.app:make_app"
    assert isinstance(make_app(), PhotonTableApp)
