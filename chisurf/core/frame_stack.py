"""A stack of images whose pixels are mostly empty, kept as the pixels that are not.

The per-frame maps of a photon-counting scan (the mean micro time or the phasor of every frame)
hold one value, 0 or NaN, wherever a frame has fewer photons than the map needs, which is nearly
everywhere. As arrays, the three maps of one detection window take 280 MB for 93 frames of 512 x 512 px, in the
process that computes them, on the way to the program and there. A :class:`FrameStack` keeps the
same values, to the bit, and makes the image of a frame when it is asked for.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np


class FrameStack:
    """A read-only ``(frame, y, x)`` stack; ``stack[i]`` is the image of frame *i*.

    ``shape``, ``ndim``, ``dtype``, ``len``, ``min`` and ``max`` are those of the array, and
    ``np.asarray(stack)`` is the whole array. Make one with :func:`compact`.

    Parameters
    ----------
    shape : tuple of int
        Frames, lines and pixels.
    pixels : sequence of numpy.ndarray
        Per frame, the flat indices of the pixels that are not empty.
    values : sequence of numpy.ndarray
        Per frame, the values of these pixels.
    empty : float
        The value of every other pixel.
    """

    ndim = 3

    def __init__(
        self,
        shape: tuple[int, int, int],
        pixels: Sequence[np.ndarray],
        values: Sequence[np.ndarray],
        empty: float = 0.0,
    ) -> None:
        self.shape = (int(shape[0]), int(shape[1]), int(shape[2]))
        self.pixels = list(pixels)
        self.values = list(values)
        self.dtype = self.values[0].dtype
        self.empty = empty

    @property
    def nbytes(self) -> int:
        """Bytes of the kept pixels and their values."""
        return sum(a.nbytes for a in (*self.pixels, *self.values))

    def __len__(self) -> int:
        return self.shape[0]

    def frame(self, i: int) -> np.ndarray:
        """The image of frame *i*, a new array."""
        image = np.full(self.shape[1] * self.shape[2], self.empty, dtype=self.dtype)
        image[self.pixels[i]] = self.values[i]
        return image.reshape(self.shape[1:])

    def _ends(self) -> np.ndarray:
        """The smallest and the largest value of every frame, and the empty one."""
        ends = [end for v in self.values if v.size for end in (v.min(), v.max())]
        if sum(v.size for v in self.values) < self.shape[0] * self.shape[1] * self.shape[2]:
            ends.append(self.empty)
        return np.asarray(ends, dtype=self.dtype)

    def min(self) -> Any:
        """The smallest value of the stack (NaN if there is one, as numpy's)."""
        return self._ends().min()

    def max(self) -> Any:
        """The largest value of the stack (NaN if there is one, as numpy's)."""
        return self._ends().max()

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, (int, np.integer)):
            return self.frame(int(key))
        return np.asarray(self)[key]

    def __iter__(self):
        return (self.frame(i) for i in range(len(self)))

    def __array__(self, dtype: Any = None, copy: bool | None = None) -> np.ndarray:
        if copy is False:
            raise ValueError("a FrameStack has no array to share: it is made on request")
        whole = np.empty(self.shape, dtype=self.dtype if dtype is None else dtype)
        for i, image in enumerate(self):
            whole[i] = image
        return whole


def compact(stack: np.ndarray, empty: float = 0.0) -> np.ndarray | FrameStack:
    """*stack* as a :class:`FrameStack` when that takes at most half the memory, else as it is.

    *empty* is the value that most pixels have.
    """
    stack = np.asarray(stack)
    if stack.ndim != 3 or not stack.size:
        return stack
    index = np.min_scalar_type(stack.shape[1] * stack.shape[2] - 1)
    flat = stack.reshape(len(stack), -1)
    filled = (lambda image: ~np.isnan(image)) if np.isnan(empty) else (lambda image: image != empty)
    pixels = [np.flatnonzero(filled(image)).astype(index) for image in flat]
    if 2 * sum(p.size for p in pixels) * (index.itemsize + stack.itemsize) > stack.nbytes:
        return stack
    return FrameStack(stack.shape, pixels, [image[p] for image, p in zip(flat, pixels)], empty)


def join(blocks: Sequence[np.ndarray | FrameStack]) -> np.ndarray | FrameStack:
    """The frames of all *blocks* (:func:`compact`) in one stack."""
    if len(blocks) == 1:
        return blocks[0]
    kept = [b for b in blocks if isinstance(b, FrameStack)]
    first = kept[0].empty if kept else 0.0
    if len(kept) < len(blocks) or not all(
        np.array_equal(b.empty, first, equal_nan=True) for b in kept
    ):
        return np.concatenate([np.asarray(b) for b in blocks])
    return FrameStack(
        (sum(len(b) for b in kept), *kept[0].shape[1:]),
        [p for b in kept for p in b.pixels],
        [v for b in kept for v in b.values],
        first,
    )
