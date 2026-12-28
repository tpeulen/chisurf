"""A stack kept as its pixels that are not zero gives the same numbers and the same picture."""

from __future__ import annotations

import pickle

import numpy as np
import pytest

from chisurf.core.frame_stack import FrameStack, compact, join


@pytest.fixture
def scan() -> np.ndarray:
    """Seven frames with 3 % of the pixels set, one frame without any, NaN and negative values."""
    rng = np.random.default_rng(3)
    stack = np.where(rng.random((7, 40, 50)) < 0.03, rng.normal(2.0, 3.0, (7, 40, 50)), 0.0)
    stack[4] = 0.0
    stack[2, 5, 6] = np.nan
    return stack.astype(np.float32)


@pytest.mark.parametrize("empty", [0.0, -1.0, np.nan])
def test_every_value_comes_back(scan, empty):
    scan[scan == 0.0] = empty
    kept = compact(scan, empty)
    assert isinstance(kept, FrameStack) and kept.nbytes < scan.nbytes / 5
    assert (kept.shape, kept.ndim, kept.dtype, len(kept)) == ((7, 40, 50), 3, np.float32, 7)
    assert np.array_equal(np.asarray(kept), scan, equal_nan=True)
    for i in (0, 2, 4, -1, np.int64(3)):
        assert kept[i].dtype == np.float32
        assert np.array_equal(kept[i], scan[i], equal_nan=True)
    assert np.array_equal(kept[1:3], scan[1:3], equal_nan=True)
    assert np.array_equal(kept[:, 5, 6], scan[:, 5, 6], equal_nan=True)
    assert np.asarray(kept, dtype=float).dtype == np.float64
    assert np.shape(kept) == scan.shape
    with pytest.raises(IndexError):
        kept[7]
    again = pickle.loads(pickle.dumps(kept))  # the way back from the worker process
    assert np.array_equal(np.asarray(again), scan, equal_nan=True)


def test_its_smallest_and_largest_value_are_those_of_the_array(scan):
    assert np.isnan(compact(scan).max()) and np.isnan(compact(scan).min())
    scan[2, 5, 6] = 0.0
    kept = compact(scan)
    assert (kept.min(), kept.max()) == (scan.min(), scan.max())
    positive = np.abs(scan)
    assert compact(positive).min() == 0.0  # the empty pixels count


def test_a_stack_that_would_not_shrink_stays_an_array(scan):
    dense = np.ones((3, 8, 9), dtype=np.float32)
    assert compact(dense) is dense
    flat = np.zeros((8, 9))
    assert compact(flat) is flat


def test_blocks_of_frames_join_to_the_whole(scan):
    parts = [compact(scan[a:b]) for a, b in ((0, 3), (3, 6), (6, 7))]
    whole = join(parts)
    assert isinstance(whole, FrameStack)
    assert np.array_equal(np.asarray(whole), scan, equal_nan=True)
    mixed = join([parts[0], scan[3:]])  # one block had too many pixels set
    assert isinstance(mixed, np.ndarray) and np.array_equal(mixed, scan, equal_nan=True)


def test_trimming_the_heap_is_safe_on_every_system():
    from chisurf.core.runtime.heap import trim_heap

    assert trim_heap() is None


def test_the_canvas_draws_the_same_picture(scan):
    from chisurf.emtk.image_canvas import ImageCanvas

    kept, canvas, reference = compact(scan), ImageCanvas(), ImageCanvas()
    for z in (0, 2, 4, 6):
        canvas.z = reference.z = z
        assert canvas.texture(kept).px == reference.texture(scan).px
    assert canvas.texture(kept) is canvas.texture(kept), "made again on every frame"
