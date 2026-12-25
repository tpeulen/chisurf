"""Every connected head stays visible; no color/laser combobox hides it."""

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver


def make(tmp_path):
    m = RecordModel(output_dir=tmp_path)
    assert m.connect_instrument_simulator()
    m.ui_mode = "advanced"  # Pulsed, Calibrate, Full pwr: Advanced (Simple: power and On)
    app = RecordApp(m)
    app.focus_dock("laser")
    return app, Driver(app, (1500, 950))


def test_all_connected_lasers_are_stacked_with_power_switch_pulsed_and_calibration(tmp_path):
    app, ui = make(tmp_path)
    try:
        ui.draw(3)
        strings = ui.strings()
        assert "Green 488 nm" in strings and "Red 640 nm" in strings
        assert "Color / laser" not in strings
        assert "power_selected_slot" not in app.item_rects
        for slot in (200, 300):
            for prefix in ("laser_target", "laser_on", "laser_pulsed", "laser_calibrate"):
                assert f"{prefix}_{slot}" in app.item_rects
        assert app.item_rects["laser_target_300"][1] > app.item_rects["laser_target_200"][1]
    finally:
        app.close()


def test_each_calibration_button_opens_that_heads_calibration(tmp_path):
    app, ui = make(tmp_path)
    try:
        ui.draw(3)
        ui.click("laser_calibrate_300")
        assert app.power_panel.model.laser_name == "Red 640 nm"
        assert app.model.power_selected_slot == 300
        assert app.model.laser.state().emission_blocked
    finally:
        app.close()


def test_uncalibrated_heads_have_percentage_controls_and_explicit_on(tmp_path):
    app, ui = make(tmp_path)
    try:
        app.model.power_book.records.clear()
        ui.draw(3)
        assert "laser_drive_200" in app.item_rects and "laser_drive_300" in app.item_rects
        x, y, w, h = ui.rect("laser_drive_200")
        ui.drag((x + 5, y + h / 2), (x + w * 0.35, y + h / 2))
        assert app.model.laser.state().heads[0].intensity_pct > 0
        assert app.model.laser.state().emission_blocked
        ui.click("laser_on_200")
        assert not app.model.laser.state().emission_blocked
    finally:
        app.close()


def test_per_head_pulsed_switch_changes_only_that_head(tmp_path):
    app, ui = make(tmp_path)
    try:
        ui.draw(3)
        ui.click("laser_pulsed_200")
        heads = app.model.laser.state().heads
        assert heads[0].pulsed is False and heads[1].pulsed is True
        assert app.model.laser.state().emission_blocked
    finally:
        app.close()


def test_off_keeps_the_heads_power_and_on_works_without_shutters(tmp_path):
    """Off stops the head and keeps its drive (greyed); On brings it back as it was -- also on a
    setup without a shutter controller (the TimeHarp PC), where there is nothing to confirm."""
    app, ui = make(tmp_path)
    try:
        m = app.model
        m.power_book.records.clear()
        m.shutters = None
        ui.draw(3)
        x, y, w, h = ui.rect("laser_drive_200")
        ui.drag((x + 5, y + h / 2), (x + w * 0.6, y + h / 2))
        drive = m.laser.state().heads[0].intensity_pct
        assert drive > 0
        ui.draw(2)
        ui.click("laser_on_200")
        ui.draw(2)
        st = m.laser.state()
        assert not st.emission_blocked and st.oscillator.output_enabled[st.heads[0].output]
        ui.click("laser_on_200")
        ui.draw(2)  # off
        st = m.laser.state()
        assert st.heads[0].intensity_pct == drive  # the power is kept
        assert not st.oscillator.output_enabled[st.heads[0].output]
        ui.click("laser_on_200")
        ui.draw(2)  # on again, as it was
        st = m.laser.state()
        assert (
            st.heads[0].intensity_pct == drive and st.oscillator.output_enabled[st.heads[0].output]
        )
        assert not st.emission_blocked
    finally:
        app.close()
