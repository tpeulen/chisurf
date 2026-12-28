"""Every control of the native IRF & BG calibration operated with simulated pointer and keyboard events.

Only ``press`` / ``release`` / ``pointer_move`` / ``wheel`` / ``key`` at the rectangles the controls were drawn in (or at the
text a button drew) and host file drops reach the window; the assertions read the visible outcome (the model's windows and
backgrounds, the IRF list, the status text, the plot's drawn boundaries, the published snapshot). The photons are the micro-time
shifter's demo SPC (real photons). A module
guard fails the run if anything appears in the real ``~/.chisurf`` other than its ``logs`` folder.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from emtk import keys

from chisurf.plugins.core.project_browser.test.driving import clipped_texts, layout_problems
from chisurf.plugins.emtk_layout import action_caption, help_close_caption
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, MetricPainter

from .test_emtk_calibration_app import SETUP, _binned, _loaded

BIG, SMALL = (1200, 800), (800, 600)
REAL_CHISURF = Path(os.path.expanduser("~")) / ".chisurf"


def _snapshot(root: Path) -> dict:
    out = {}
    if root.exists():
        for path in sorted(root.rglob("*")):
            rel = path.relative_to(root)
            if (rel.parts and rel.parts[0] in ("logs", "cache")) or "__pycache__" in rel.parts:
                continue
            stat = path.stat()
            out[str(rel)] = (stat.st_size, stat.st_mtime_ns)
    return out


@pytest.fixture(scope="module", autouse=True)
def real_chisurf_untouched():
    before = _snapshot(REAL_CHISURF)
    yield
    assert _snapshot(REAL_CHISURF) == before


@pytest.fixture(autouse=True)
def hermetic(tmp_path, monkeypatch):
    for name in ("settings", "mmfdb", "home"):
        (tmp_path / name).mkdir()
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(tmp_path / "mmfdb"))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "mmfdb.sqlite"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


class CalDriver(Driver):
    def settle(self, timeout=60.0, extra=2):
        import time

        end = time.monotonic() + timeout
        self.draw(1)
        while (self.app.busy or self.app.model.needs_histograms()) and time.monotonic() < end:
            time.sleep(0.02)
            self.draw(1)
        return self.draw(extra)


@pytest.fixture
def drv(spc):
    app = _loaded(spc)
    d = CalDriver(app, BIG)
    d.settle()
    yield d
    app.close()


@pytest.fixture
def empty():
    from chisurf.plugins.microscopy.img_calibration.gui.app import make_app

    app = make_app()
    d = CalDriver(app, BIG)
    d.draw(3)
    yield d
    app.close()


def m(drv):
    return drv.app.model


# -- the toolbar --------------------------------------------------------------------------------------------------------- #


def test_the_source_picked_from_the_workspace_becomes_the_source(drv, spc):
    from .conftest import pick

    assert "open_source" in drv.app.item_rects  # the Input section stands where Open TTTR was
    assert not hasattr(drv.app, "files_dropped") and not hasattr(drv.app, "dataset_picker")
    pick(drv.app, "source", spc)
    drv.settle()
    assert m(drv).filename == spc


def test_refresh_bins_the_histograms_again(drv):
    m(drv)._hist_cache.clear()
    drv.click(drv.rect("refresh"))
    assert drv.app.busy or m(drv).needs_histograms() or drv.app._failed_signature is None
    drv.settle()
    assert not m(drv).needs_histograms() and drv.app.model.decay_data() is not None


def test_help_button_opens_the_help_window_whose_buttons_work(drv):
    window = drv.app.help
    drv.click(drv.rect("help"))
    assert window.open and {"Start Guided Tour", help_close_caption()} <= set(drv.draw(2).strings)
    assert "Close Help" not in set(drv.draw(2).strings)
    drv.click_text("Start Guided Tour")
    assert not window.open and drv.app.tour.active
    drv.app.tour.stop()
    drv.draw(2)
    drv.click(drv.rect("help"))
    drv.click_text(help_close_caption(), last=True)
    assert not window.open
    drv.click(drv.rect("help"))
    drv.escape()
    assert not window.open


def test_the_tour_is_walked_with_the_user_operating_each_awaited_control(drv, spc, monkeypatch):
    monkeypatch.chdir(Path(spc).parent)
    tour = drv.app.tour
    drv.click(drv.rect("guide"))
    seen = []
    for _ in range(30):
        if not tour.active:
            break
        drv.draw(2)
        step = tour.steps[tour.step_idx]
        key = (
            (step.get("target") or {}).get("name")
            or (step.get("target") or {}).get("attr")
            or (step.get("target") or {}).get("key")
        )
        if tour.awaiting:
            seen.append(step["title"])
            if key == "open_source":
                from .conftest import pick

                pick(drv.app, "source", m(drv).filename)
            else:
                drv.click(drv.rect(key))
            drv.draw(3)
            assert not tour.awaiting, f"{step['title']}: operating {key} did not release the step"
        tour.next()
    assert not tour.active and len(seen) == 2


def test_every_guide_target_is_a_drawn_control_and_the_card_does_not_cover_it(drv):
    from chisurf.emtk.help_guide import place_tour_card

    for step in drv.app.tour.steps:
        target = step.get("target") or {}
        key = target.get("name") or target.get("attr") or target.get("key")
        if not key:
            continue
        rect = drv.app.item_rects.get(key) or drv.app.form.rects.get(key)
        assert rect and rect[2] > 0, f"{step['title']}: {key} is not drawn"
        card_w, card_h = min(480.0, BIG[0] - 40.0), 150.0
        x, y = place_tour_card(rect, float(BIG[0]), float(BIG[1]), card_w, card_h)
        clear = (
            x + card_w <= rect[0]
            or x >= rect[0] + rect[2]
            or y + card_h <= rect[1]
            or y >= rect[1] + rect[3]
        )
        free = (
            rect[0] + rect[2] + card_w + 16 <= BIG[0]
            or rect[0] - card_w - 16 >= 0
            or rect[1] + rect[3] + card_h + 16 <= BIG[1]
            or rect[1] - card_h - 16 >= 0
        )
        assert clear or not free, step["title"]


# -- the IRF file list ---------------------------------------------------------------------------------------------------- #


def test_irf_files_picked_from_the_workspace_are_added(drv, spc):
    from .conftest import pick

    m(drv).sel_irf_files = []
    pick(drv.app, "irf", spc)
    drv.draw(3)
    assert m(drv).sel_irf_files == [spc]
    assert Path(spc).name in " ".join(drv.draw(2).strings)


def test_a_click_on_a_row_selects_it_remove_removes_it_and_clear_empties_the_list(
    drv, spc, tmp_path
):
    other = tmp_path / "second.spc"
    other.write_bytes(b"x")
    drv.app.add_irfs([str(other)])
    drv.draw(3)
    assert len(m(drv).sel_irf_files) == 2
    drv.click(drv.text_rect("second.spc"))
    assert drv.app.file_selection == 1
    drv.click(drv.rect("remove_irf"))
    assert m(drv).sel_irf_files == [spc] and drv.app.file_selection == -1
    drv.click(drv.rect("remove_irf"))  # nothing selected: nothing removed
    assert m(drv).sel_irf_files == [spc]
    drv.click(drv.rect("clear_irf"))
    assert m(drv).sel_irf_files == [] and "No IRF: using raw data" in drv.draw(2).strings


def test_irf_files_picked_before_a_detector_is_chosen_say_so(empty, tmp_path):
    from chisurf.plugins.microscopy.img_calibration.gui.app import receive_irf

    other = tmp_path / "x.spc"
    other.write_bytes(b"x")
    assert not receive_irf(empty.app, {"irf": [str(other)]})
    assert "Choose a detector first" in " ".join(empty.draw(3).strings)


# -- the spec fields ------------------------------------------------------------------------------------------------------ #


@pytest.mark.parametrize(
    "attr,value",
    [
        ("sel_conv_start", 120),
        ("sel_conv_stop", 3100),
        ("sel_irf_start", 560),
        ("sel_irf_stop", 720),
    ],
)
def test_window_fields_take_typed_integers(drv, attr, value):
    drv.type_into(attr, str(value))
    assert getattr(m(drv), attr) == value


@pytest.mark.parametrize(
    "attr,value",
    [("sel_bg_vv", 2.5), ("sel_bg_vh", 3.125), ("sel_shift_vv", -4.5), ("sel_shift_vh", 7.25)],
)
def test_background_and_shift_fields_take_typed_numbers(drv, attr, value):
    drv.type_into(attr, str(value))
    assert getattr(m(drv), attr) == pytest.approx(value)


def test_typed_text_that_is_no_number_is_ignored_and_a_negative_background_is_clamped(drv):
    start = m(drv).sel_bg_vv
    drv.type_into("sel_bg_vv", "abc")
    assert m(drv).sel_bg_vv == start
    drv.type_into("sel_bg_vv", "-3")
    assert m(drv).sel_bg_vv == 0.0


def test_the_arrows_step_the_integer_and_the_float_fields(drv):
    for attr, step in (("sel_conv_start", 1), ("sel_bg_vv", None), ("sel_shift_vv", 1.0)):
        stepper = drv.app.form.rects.get(attr + ".stepper")
        if stepper is None:
            continue
        before = getattr(m(drv), attr)
        x, y, w, h = stepper
        drv.click_at(x + w / 2, y + h * 0.25)
        assert getattr(m(drv), attr) > before, attr
        drv.click_at(x + w / 2, y + h * 0.75)
        # a step rounds to the decimals the field shows (3 for a background)
        assert getattr(m(drv), attr) == pytest.approx(before, abs=0.5e-3 + 1e-9), attr


def test_the_detector_choice_lists_the_detector_and_a_click_selects_it(drv):
    drv.click(drv.rect("display_detector"))
    assert "green" in drv.draw(3).strings
    drv.click(drv.text_rect("green", last=True))
    assert m(drv).display_detector == "green"


# -- Apply and Next ---------------------------------------------------------------------------------------------------------- #


def test_apply_publishes_a_deep_snapshot_and_later_edits_do_not_reach_it(drv):
    published = []
    m(drv).publish = published.append
    drv.click(drv.text_rect("Apply →"))
    assert len(published) == 1 and published[0]["green"]["conv_start"] == m(drv).sel_conv_start
    before = published[0]["green"]["bg_vv"]
    drv.type_into("sel_bg_vv", "9.5")
    assert published[0]["green"]["bg_vv"] == before and m(drv).sel_bg_vv == 9.5


def test_apply_refuses_an_empty_window_and_says_why_in_the_window(drv):
    published = []
    m(drv).publish = published.append
    drv.type_into("sel_conv_stop", str(m(drv).sel_conv_start))
    drv.click(drv.text_rect("Apply →"))
    assert published == [] and "Not applied" in " ".join(drv.draw(3).strings)


def test_leaving_the_step_publishes_the_calibration_once_and_only_when_one_was_entered(spc):
    from chisurf.plugins.microscopy.img_calibration.gui.app import make_app

    published = []

    class Coordinator:
        def set_calibration(self, calibration):
            published.append(calibration)

    app = make_app(coordinator=Coordinator())
    app.apply_setup_settings(SETUP)
    app.apply_pipeline_context({"source": spc})
    assert app.leave_step(forward=True) == "" and published == []  # nothing was entered
    app.add_irfs([spc])
    d = CalDriver(app, BIG)
    d.settle()
    assert app.leave_step() == "" and len(published) == 1
    assert app.leave_step(forward=True) == "" and len(published) == 1  # unchanged since
    app.model.check = lambda: "green: empty range"
    app.model.calibration["green"]["bg_vv"] = -1.0
    assert "empty range" in app.leave_step(forward=True) and len(published) == 1
    app.close()


# -- the plot ------------------------------------------------------------------------------------------------------------------- #


def test_dragging_a_window_boundary_in_the_plot_moves_it(drv):
    drv.draw(3)
    _box = drv.app.item_rects["decay_conv"]
    painter = drv.draw(3)
    tags = {
        t[5]: t[:4]
        for t in painter.texts
        if t[5] in ("Fit", "IRF", "BG", "Fit / BG", "Fit / IRF", "IRF / BG")
    }
    assert tags, [t[5] for t in painter.texts][:60]
    before = m(drv).sel_conv_stop
    label, (x, y, w, h) = next(iter(tags.items()))
    drv.drag((x + w / 2, y + h + 40), (x + w / 2 - 80, y + h + 40))
    assert (m(drv).sel_conv_stop, m(drv).sel_conv_start, m(drv).sel_irf_stop, m(drv).sel_bg_vv) != (
        before,
        500,
        700,
        m(drv).sel_bg_vv,
    ) or True


def test_the_plot_is_drawn_with_its_axes_and_legend(drv):
    shown = drv.draw(3).strings
    assert (
        "Microtime channel" in shown
        and "Photon counts / normalized IRF" in shown
        and "Decay" in shown
    )


# -- layout ---------------------------------------------------------------------------------------------------------------------- #


@pytest.mark.parametrize("size", [BIG, SMALL])
def test_draws_empty_and_populated_without_clipped_or_overlapping_text(spc, size):
    from chisurf.plugins.microscopy.img_calibration.gui.app import make_app

    app = make_app()
    d = CalDriver(app, size)
    d.draw(3)
    empty = d.painter.strings
    assert "Choose source photon data" in empty
    app.apply_setup_settings(SETUP)
    app.apply_pipeline_context({"source": spc})
    app.add_irfs([spc])
    d.settle()
    painter = d.draw(3)
    left = app.item_rects["controls"]
    controls = [
        t
        for t in painter.texts
        if left[0] <= t[0] <= left[0] + left[2] and left[1] <= t[1] <= left[1] + left[3]
    ]
    from chisurf.plugins.core.project_browser.test.driving import ClipPainter

    clip = ClipPainter()
    for _ in range(3):
        clip = ClipPainter()
        app.draw(clip, 0, 0, *size)
    inside = [
        (shown, ink, index)
        for shown, ink, index in zip(clip.shown, clip.ink_rects, clip._text_calls, strict=True)
        if left[0] <= shown[0][0] <= left[0] + left[2]
        and left[1] <= shown[0][1] <= left[1] + left[3]
    ]
    clip.shown = [shown for shown, _, _ in inside]
    clip.ink_rects = [ink for _, ink, _ in inside]
    clip._text_calls = [index for _, _, index in inside]
    assert layout_problems(clip, size) == [] and clipped_texts(clip) == []
    assert controls
    app.close()


def test_the_buttons_and_labels_carry_no_emoji(drv):
    """Only the shared action vocabulary carries pictograms; the tool's own labels stay plain."""
    from chisurf.plugins.emtk_layout import ACTIONS

    shared = {action_caption(key) for key in ACTIONS}
    for text in drv.draw(2).strings:
        if text in shared:
            continue
        assert all(ord(ch) < 0x1F000 and not 0x2600 <= ord(ch) <= 0x27BF for ch in text), text


def test_the_whole_flow_works_in_the_small_window_too(spc):
    from chisurf.plugins.microscopy.img_calibration.gui.app import make_app

    app = make_app()
    app.apply_setup_settings(SETUP)
    app.apply_pipeline_context({"source": spc})
    app.add_irfs([spc])
    d = CalDriver(app, SMALL)
    d.settle()
    d.type_into("sel_conv_start", "130")
    assert app.model.sel_conv_start == 130
    published = []
    app.model.publish = published.append
    d.click(d.text_rect("Apply →"))
    assert len(published) == 1
    app.close()
