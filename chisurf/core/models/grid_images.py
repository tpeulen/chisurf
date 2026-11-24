"""Images of a flattened multi-dimensional fit, for any experiment.

A measurement recorded on a grid -- an image, a correlation carpet -- is fitted
as one flat vector, and its reader describes the grid under
``meta_data['grid']`` (``shape``, ``order``). These accessors reshape the data,
the model curve and the residual back onto that grid for the 2D plot. Nothing
here knows which experiment produced the grid: the leading axes of a grid with
more than two dimensions are frames, and the last two are the image (rows along y,
columns along x). The image's axes are read from ``meta_data['coordinates']`` when the
reader recorded where each value sits (a coordinate that varies only along the last grid
axis is x, one that varies only along the second-to-last is y); otherwise they are the
pixel indices.
"""

from __future__ import annotations

import numpy as np


def _fit_of(fit_group):
    return getattr(fit_group, "selected_fit", fit_group)


def _grid(fit_group):
    data = getattr(_fit_of(fit_group), "data", None)
    grid = (getattr(data, "meta_data", None) or {}).get("grid") or {}
    shape = tuple(int(n) for n in grid.get("shape", ()) or ())
    return shape, str(grid.get("order", "C") or "C")


def _on_grid(values, fit_group):
    shape, order = _grid(fit_group)
    if len(shape) < 2 or values is None:
        return None
    values = np.asarray(values, dtype=float)
    if values.size != int(np.prod(shape)):
        return None
    stack = values.reshape(shape, order=order)
    return stack.reshape((-1,) + stack.shape[-2:])


def _axes(fit_group, ny: int, nx: int) -> tuple[np.ndarray, np.ndarray]:
    """The image's ``(x, y)`` axes: recorded coordinates where they say, else pixel indices."""
    x_axis = np.arange(nx, dtype=float)
    y_axis = np.arange(ny, dtype=float)
    data = getattr(_fit_of(fit_group), "data", None)
    coordinates = (getattr(data, "meta_data", None) or {}).get("coordinates") or {}
    shape, order = _grid(fit_group)
    if not isinstance(coordinates, dict) or len(shape) < 2:
        return x_axis, y_axis
    found_x = found_y = False
    for values in coordinates.values():
        values = np.asarray(values, dtype=float)
        if values.size != int(np.prod(shape)):
            continue
        plane = values.reshape(shape, order=order).reshape((-1, ny, nx))[0]
        along_x = np.allclose(plane, plane[:1, :]) and not np.allclose(plane, plane[0, 0])
        along_y = np.allclose(plane, plane[:, :1]) and not np.allclose(plane, plane[0, 0])
        if along_x and not found_x:
            x_axis, found_x = plane[0, :].copy(), True
        elif along_y and not found_y:
            y_axis, found_y = plane[:, 0].copy(), True
    return x_axis, y_axis


def _slice(stack, frame_index, fit_group=None):
    if stack is None:
        return None, None, None
    image = stack[int(np.clip(frame_index, 0, stack.shape[0] - 1))]
    x_axis, y_axis = _axes(fit_group, *image.shape)
    return image, x_axis, y_axis


def get_grid_index_image(fit_group, frame_index: int = 0):
    """Each pixel's index into the fitted vector, as ``(indices, x, y)`` on the image's grid.

    The flat vector's positions go through the same reshape as the data, so a selection on the
    image maps to fit-range indices for any grid order and any frame.
    """
    data = getattr(_fit_of(fit_group), "data", None)
    y = getattr(data, "y", None)
    if y is None:
        return None, None, None
    return _slice(_on_grid(np.arange(np.size(y), dtype=float), fit_group), frame_index, fit_group)


def get_grid_n_frames(fit_group) -> int:
    """How many images the grid holds along its leading axes (0 without a grid)."""
    shape, _ = _grid(fit_group)
    return int(np.prod(shape[:-2])) if len(shape) >= 2 else 0


def get_grid_data_image(fit_group, frame_index: int = 0):
    """One measured image as ``(image, x, y)``, or ``(None, None, None)``."""
    data = getattr(_fit_of(fit_group), "data", None)
    return _slice(_on_grid(getattr(data, "y", None), fit_group), frame_index, fit_group)


def get_grid_model_image(fit_group, frame_index: int = 0):
    """One model image as ``(image, x, y)``, or ``(None, None, None)``."""
    model = getattr(_fit_of(fit_group), "model", None)
    return _slice(_on_grid(getattr(model, "y", None), fit_group), frame_index, fit_group)


def get_grid_residual_image(fit_group, weighted: bool = True, frame_index: int = 0):
    """One residual image as ``(image, x, y)``, weighted by the data's errors."""
    fit = _fit_of(fit_group)
    data = getattr(fit, "data", None)
    model = getattr(fit, "model", None)
    y = getattr(data, "y", None)
    m = getattr(model, "y", None)
    if y is None or m is None or np.size(y) != np.size(m):
        return None, None, None
    residual = np.asarray(y, dtype=float) - np.asarray(m, dtype=float)
    if weighted:
        ey = np.asarray(getattr(data, "ey", np.ones_like(residual)), dtype=float)
        residual = residual / np.where(ey > 0, ey, 1.0)
    return _slice(_on_grid(residual, fit_group), frame_index, fit_group)
