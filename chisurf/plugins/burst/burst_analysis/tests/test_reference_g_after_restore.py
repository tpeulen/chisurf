"""The reference dye's G reaches the setup after a session is restored.

The owner's session (2026-11-05): Data Selection restored ``applied_g = {G|G: 1.436}`` with the
session, while the setup came back from the setup library at G 1.0. The G written last no longer
matched the setup, so it was read as a hand edit and never written again: Burst MLE and the IRF
tool fitted at G 1.0 while the reference dye gave 1.436.
"""

from types import SimpleNamespace

from chisurf.plugins.burst.burst_analysis.gui.data_selection_app import BurstDataSelectionApp


def _app(setup_g: dict, applied: dict, computed: dict):
    written: dict = {}
    calibration = {"colours": {"G": {"g_factor": {d: {"g": g} for d, g in computed.items()}}}}
    app = SimpleNamespace(
        source=SimpleNamespace(applied_g=dict(applied), calibration=calibration),
        on_apply_g=written.update,
        setup=lambda: {"detectors": {d: {"g_factor": g} for d, g in setup_g.items()}},
        UNCALIBRATED_G=BurstDataSelectionApp.UNCALIBRATED_G,
    )
    for name in ("setup_g", "computed_g", "_edited_by_hand", "apply_all_g", "hand_edited_g"):
        setattr(app, name, getattr(BurstDataSelectionApp, name).__get__(app))
    return app, written


def test_a_setup_reloaded_at_g_1_takes_the_reference_g_again():
    app, written = _app({"G|G": 1.0}, applied={"G|G": 1.436}, computed={"G|G": 1.436})
    assert app.hand_edited_g() == []
    assert app.apply_all_g() == 1
    assert written == {"G|G": 1.436}


def test_a_g_edited_by_hand_is_kept():
    app, written = _app({"G|G": 1.2}, applied={"G|G": 1.436}, computed={"G|G": 1.436})
    assert app.hand_edited_g() == ["G|G"]
    assert app.apply_all_g() == 0
    assert written == {}


def test_a_first_calibration_is_written():
    app, written = _app({"G|G": 1.0}, applied={}, computed={"G|G": 1.436})
    assert app.apply_all_g() == 1
    assert written == {"G|G": 1.436}


def test_cached_calibration_is_reapplied_after_library_setup_restore(tmp_path, monkeypatch):
    import copy

    from chisurf.plugins.burst.burst_analysis import sample_session as demo
    from chisurf.plugins.burst.burst_analysis.gui.native import create_app

    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path))
    hub = create_app()
    try:
        hub.setup_model.data = copy.deepcopy(demo.SETUP)
        hub.context.channel_settings = hub.setup_model.get_settings()
        data = hub.ensure_child("data")
        data.source.calibration = {"colours": {"G": {"g_factor": {"G|G": {"g": 1.436}}}}}
        data.source.applied_g = {"G|G": 1.436}
        received = []
        mle = SimpleNamespace(
            ahead_key=None,
            pending=False,
            model=SimpleNamespace(
                session=SimpleNamespace(bur_files=[]),
                burst_results=[],
                set_setup=lambda settings: received.append(copy.deepcopy(settings)),
            ),
        )
        hub.children["mle"] = mle
        # A restored result is already marked current, so no calibration job completes.
        data._calibrated_for = data.calibration_input()[3]
        data.poll_calibration()
        assert hub.setup_model.data["detectors"]["G|G"]["g_factor"] == 1.436
        assert hub.context.channel_settings["detectors"]["G|G"]["g_factor"] == 1.436
        assert received[-1]["detectors"]["G|G"]["g_factor"] == 1.436
        # Reopening the setup library can reset it after Data Selection was restored.
        hub.setup_model.data["detectors"]["G|G"]["g_factor"] = 1.0
        hub.context.channel_settings = hub.setup_model.get_settings()
        data.poll_calibration()
        assert hub.context.channel_settings["detectors"]["G|G"]["g_factor"] == 1.436
        # A non-default manual edit still wins over the cached calibration.
        hub.setup_model.data["detectors"]["G|G"]["g_factor"] = 1.2
        hub.context.channel_settings = hub.setup_model.get_settings()
        data.poll_calibration()
        assert hub.context.channel_settings["detectors"]["G|G"]["g_factor"] == 1.2
    finally:
        hub.children.pop("mle", None)  # the test double is not a window
        hub.close()
