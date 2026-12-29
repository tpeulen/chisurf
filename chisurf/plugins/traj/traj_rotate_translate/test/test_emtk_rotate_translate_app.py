"""The native Rotate/Translate tool on the hgbp1 test trajectory.

A planted 90-degree rotation about z and a 10 Angstrom shift along x are applied; the
saved file is checked against x' = R x + t computed here. Nothing chosen, a cancelled
dialog and a failed write are each answered in the log and the status line.
"""

from __future__ import annotations

import json
import re
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from emtk.testing import PixelPainter, RecordingPainter

HERE = Path(__file__).parent
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
DATA = REPO / "test" / "data" / "atomic_coordinates" / "trajectory" / "hgbp1"
TRAJ, TOP = str(DATA / "hgbp1_transition.dcd"), str(DATA / "topol.pdb")
R = [[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]  # 90 degrees about z
T = [10.0, 0.0, 0.0]
STRIDE = 4

from chisurf.plugins.traj.traj_rotate_translate.app import (  # noqa: E402
    RotateTranslateApp,
    rotation_problem,
)


def _draw(app, size=(1200, 800), n=2, painter=RecordingPainter):
    out = None
    for _ in range(n):
        out = painter(*size) if painter is PixelPainter else painter()
        app.draw(out, 0, 0, *size)
    return out


def _settle(app, timeout=120.0):
    end = time.monotonic() + timeout
    while app.running:
        assert time.monotonic() < end, "the transform did not finish"
        time.sleep(0.02)
        _draw(app, n=1)
    _draw(app, n=1)


def _pick(app, path):
    app.dialog.draw = lambda: [str(path)]
    _draw(app, n=1)
    assert app.dialog is None


def _messages(log):
    return [re.sub(r"^\[\d\d:\d\d:\d\d\] ", "", line) for line in log]


def _loaded():
    app = RotateTranslateApp()
    app.model.set_trajectory(TRAJ)
    app.model.set_topology(TOP)
    app.model.set_rotation_matrix(R)
    app.model.set_translation_vector(T)
    app.model.stride = STRIDE
    return app


def _read(path):
    from chisurf.core.structure import trajectory_data as md

    return md.load(str(path), top=TOP)


# 1. the saved file is R x + t of the source
def test_a_save_writes_the_rotated_translated_trajectory(tmp_path):
    from chisurf.core.structure import trajectory_data as md

    app = _loaded()
    try:
        app.begin_save()
        assert app.dialog.title == "Save trajectory" and app.dialog.filters == [
            ("DCD trajectory", ["*.dcd"])
        ]
        assert app.dialog.filename == "hgbp1_transition_moved.dcd"
        target = tmp_path / "moved.dcd"
        _pick(app, target)
        _settle(app)
        ours = _read(target)
        source = np.asarray(md.load(TRAJ, top=TOP, stride=STRIDE).xyz, dtype=float)
        expected = source @ np.asarray(R).T + np.asarray(T)
        assert ours.n_frames == 116
        assert np.asarray(ours.xyz) == pytest.approx(expected, abs=1e-3)
        x, y, z = source[0, 0]  # (10 - y, x, z), the help page's example
        assert np.asarray(ours.xyz)[0, 0] == pytest.approx([10 - y, x, z], abs=1e-3)
        assert (
            _messages(app.model.log_text())[-1] == f"Rotated/translated trajectory saved: {target}"
        )
    finally:
        app.close()


# 2. actions and errors are answered in the status line and the log
def test_nothing_chosen_a_cancel_and_a_failure_are_answered(tmp_path):
    app = RotateTranslateApp()
    try:
        app.begin_save()
        assert app.status == "Pick a trajectory in the Input section first."
        app.model.set_trajectory(TRAJ)
        app.model.set_topology(TOP)
        app.begin_save()
        app.dialog.draw = lambda: False
        _draw(app, n=1)
        assert app.dialog is None and "Save cancelled" in _messages(app.model.log_text())
        (tmp_path / "file").write_text("x")
        app.save(str(tmp_path / "file" / "inside_a_file.dcd"))
        _settle(app)
        assert app.status.startswith("Save failed: ")
        assert _messages(app.model.log_text())[-1].startswith("Save failed: ")
        assert any(
            s.startswith("Save failed: ") for s in _draw(app).strings
        )  # shown, not only stored
    finally:
        app.close()


# the matrix and translation editors write the model; a non-rotation is named
def test_the_editors_write_the_matrix_and_translation(monkeypatch):
    from emtk import im

    app = RotateTranslateApp()
    try:
        # the cells are typed fields: Enter in them hands the text over
        answers = {"##r01": "-1", "##r10": "1", "##r00": "0", "##r11": "0", "##t0": "10"}
        original = im.input_text
        monkeypatch.setattr(
            im,
            "input_text",
            lambda label, v, *a, **k: (
                (True, answers[label]) if label in answers else original(label, v, *a, **k)
            ),
        )
        _draw(app, n=1)
        monkeypatch.setattr(im, "input_text", original)
        assert np.asarray(app.model.rotation_matrix).tolist() == R
        assert np.asarray(app.model.translation_vector).tolist() == T
        assert {"rotation_matrix", "translation"} <= set(app.item_rects)
    finally:
        app.close()


@pytest.mark.parametrize(
    "matrix, words",
    [
        ([[1, 0.5, 0], [0, 1, 0], [0, 0, 1]], "sheared"),
        ([[-1, 0, 0], [0, 1, 0], [0, 0, 1]], "mirrored"),
        (R, ""),
    ],
)
def test_a_matrix_that_is_not_a_rotation_is_named(matrix, words):
    assert (words in rotation_problem(matrix)) and (bool(rotation_problem(matrix)) == bool(words))
    app = RotateTranslateApp()
    try:
        app.model.set_rotation_matrix(matrix)
        strings = " ".join(_draw(app).strings)
        assert ("Not a rotation" in strings) == bool(words)
    finally:
        app.close()


def test_frames_are_requested_and_the_form_disabled_while_saving(monkeypatch, tmp_path):
    import threading

    from chisurf.plugins.traj.traj_rotate_translate import view_model

    gate = threading.Event()
    original = view_model.RotateTranslateViewModel.save_rotated_translated
    monkeypatch.setattr(
        view_model.RotateTranslateViewModel,
        "save_rotated_translated",
        lambda self, target: (gate.wait(10), original(self, target))[1],
    )
    app = _loaded()
    try:
        app.save(str(tmp_path / "moved.dcd"))
        assert app.running and app.animating() and "Working…" in _draw(app).strings
        app.save(str(tmp_path / "second.dcd"))
        gate.set()
        _settle(app)
        assert (tmp_path / "moved.dcd").exists() and not (tmp_path / "second.dcd").exists()
    finally:
        gate.set()
        app.close()


# guide: every target drawn; the matrix step waits for an edit, the save step for a press
def test_the_guide_points_at_real_controls_and_waits(monkeypatch):
    from emtk import im

    app = RotateTranslateApp()
    # the action is greyed without a trajectory (Load example gives one, one step earlier)
    app.action = replace(app.action, missing=lambda model: None, run=lambda model, path: None)
    size = (800, 600)
    try:
        _draw(app, size, painter=PixelPainter)
        keys = {app.tour._target_key(s.get("target")) for s in app.tour.steps} - {""}
        assert keys == {
            "load_example",
            "trajectory",
            "topology",
            "rotation_matrix",
            "translation",
            "stride",
            "save",
            "log",
        }
        assert keys <= set(app.item_rects)
        steps = app.tour.steps
        index = next(
            i for i, s in enumerate(steps) if s.get("target", {}).get("name") == "rotation_matrix"
        )
        app.tour.start(index)
        assert steps[index]["title"] in " ".join(_draw(app, size, n=1).strings)
        original = im.input_text
        monkeypatch.setattr(
            im,
            "input_text",
            lambda label, v, *a, **k: (
                (True, "0.5") if label == "##r22" else original(label, v, *a, **k)
            ),
        )
        _draw(app, size, n=1)
        monkeypatch.setattr(im, "input_text", original)
        assert not app.tour.awaiting

        def press(key):
            x, y, w, h = app.item_rects[key]
            app.pointer_move(x + w / 2, y + h / 2)
            app.press(x + w / 2, y + h / 2)
            _draw(app, size, n=1, painter=PixelPainter)
            app.release()
            _draw(app, size, n=1, painter=PixelPainter)

        # Load example fills the file rows, so their step explains rather than waits.

        app.tour.start(
            next(i for i, s in enumerate(steps) if s.get("target", {}).get("name") == "trajectory")
        )

        assert not app.tour.awaiting

        for target, button in (("save", "save"),):
            index = next(
                i for i, s in enumerate(steps) if s.get("target", {}).get("name") == target
            )
            app.tour.start(index)
            assert app.tour.awaiting
            _draw(app, size, n=1, painter=PixelPainter)
            press(button)
            assert not app.tour.awaiting, target
            app.dialog = None
    finally:
        app.close()


# 4. draws, empty and populated, at both sizes
@pytest.mark.parametrize("size", [(1200, 800), (800, 600)])
def test_draws_empty_and_populated(size, tmp_path):
    app = RotateTranslateApp()
    try:
        strings = _draw(app, size).strings
        assert {
            "Rotation matrix",
            "Translation (Å)",
            "💾  Save rotated/translated…",
            "Stride",
            "Log",
        } <= {s.strip() for s in strings}
        app = _loaded()
        app.save(str(tmp_path / "moved.dcd"))
        _settle(app)
        assert "Rotated/translated trajectory saved" in " ".join(_draw(app, size).strings)
        log = app.item_rects["log"]
        assert log[1] + log[3] <= size[1] + 1 and log[3] > 100
    finally:
        app.close()


def test_settings_round_trip():
    app = _loaded()
    other = RotateTranslateApp()
    other.restore_settings(json.loads(json.dumps(app.export_settings())))
    m = other.model
    assert (m.trajectory_filename, m.topology_filename, m.stride) == (TRAJ, TOP, STRIDE)
    assert (
        np.asarray(m.rotation_matrix).tolist() == R
        and np.asarray(m.translation_vector).tolist() == T
    )


def test_help_opens_with_its_page():
    app = RotateTranslateApp()
    app.show_help()
    assert app.help_window.open and "R·x + t" in " ".join(_draw(app).strings)


# 6/7. clean start, tooltips
def test_the_window_opens_in_a_fresh_process():
    sys.path.insert(0, str(REPO))
    from test.gui.emtk_port_parity import opens_in_fresh_process

    result = opens_in_fresh_process("traj_rotate_translate")
    assert result["ok"], result["output"]


def test_every_control_has_a_tooltip():
    sys.path.insert(0, str(REPO))
    from test.gui.emtk_port_parity import build_emtk_app, emtk_inventory

    app = build_emtk_app("traj_rotate_translate")
    try:
        assert emtk_inventory(app)["controls_without_tooltip"] == []
    finally:
        app.close()
