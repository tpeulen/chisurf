"""The chrome draws every state of the frozen reference, and no control is missing.

``InternalGui`` is a layout and hit-test engine that paints through the
operations in :mod:`emtk.painter`. The reference pictures
(:data:`chrome_baseline.BASELINE_DIR`, frozen) were taken with another painter,
so the painter is judged against them by **control inventory**, not by pixels: a
glyph atlas has its own text metrics, and what must not change is what is there
and reachable.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from chisurf.plugins.chimol.test import chrome_baseline

#: Where the committed, frozen before-half lives.
_BASELINE = pathlib.Path(chrome_baseline.BASELINE_DIR)


@pytest.fixture(scope="module")
def captured(tmp_path_factory):
    """One capture of every state through the quad painter (no toolkit, no GPU)."""
    pytest.importorskip("PIL")
    out = tmp_path_factory.mktemp("chrome_quads")
    try:
        record = chrome_baseline.capture(out)
    except FileNotFoundError as exc:  # the glyph atlas is not baked here
        pytest.skip(str(exc))
    return out, record


@pytest.mark.parametrize("state", chrome_baseline.STATES)
def test_every_frozen_state_is_photographed_again_at_its_size(state, captured):
    """Each reference state has its quad-painter photograph, same size, with ink in it."""
    import numpy as np
    from PIL import Image

    out, _record = captured
    expected = _BASELINE / f"{state}.png"
    if not expected.exists():
        pytest.skip(f"no frozen baseline for {state}")
    got = np.asarray(Image.open(out / f"{state}.png"))
    before = Image.open(expected)
    assert (got.shape[1], got.shape[0]) == before.size
    assert got[..., 3].max() > 0, f"the {state} chrome painted nothing"


def test_the_capture_never_writes_the_frozen_baseline():
    with pytest.raises(ValueError, match="frozen"):
        chrome_baseline.capture(_BASELINE)


def test_no_control_the_baseline_could_reach_has_been_lost(captured):
    """Every control the baseline could reach is still reachable.

    The inventory, not the image, is what parity is judged on once the GPU
    painter lands -- a glyph atlas moves text metrics on purpose. Pinned here
    so the two halves of the port are compared on the same list.

    **A missing control fails; a new one does not.** The rule this enforces is
    that nothing was *lost*, which is what a migration can silently do. Equality
    was the wrong shape for it: the baseline is the before-half of the painter
    port and cannot be re-captured once that lands -- the PNGs beside it would
    be overwritten with after-images -- so a feature that legitimately adds a
    control had no way past an equality check except by corrupting the record
    it is compared against. Adding `selecting:` (the block's selection-level
    row, which was drawn and unreachable) is what surfaced this.
    """
    expected_path = _BASELINE / "inventory.json"
    if not expected_path.exists():
        pytest.skip("no baseline inventory")

    out, _record = captured
    got = json.loads((out / "inventory.json").read_text(encoding="utf-8"))
    expected = json.loads(expected_path.read_text(encoding="utf-8"))

    for state in sorted(expected):
        was = set(expected[state]["reachable"])
        now = set(got[state]["reachable"])
        assert not (was - now), (
            f"{state}: controls the baseline could reach are gone: {sorted(was - now)}"
        )


def test_the_disabled_colour_button_greys_by_its_brightest_component():
    """``_grey_of`` is ``max(r, g, b) // 3 + 60``: every rainbow stop greys to the same 145."""
    from chimol.ui.gui import COLOR_BUTTON_STOPS, _grey_of

    assert all(_grey_of(stop) == (145, 145, 145) for stop in COLOR_BUTTON_STOPS)
    assert _grey_of((0, 0, 0)) == (60, 60, 60)
