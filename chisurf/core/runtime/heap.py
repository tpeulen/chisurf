"""Give freed memory back to the system."""

from __future__ import annotations

import ctypes
import functools
from collections.abc import Callable


@functools.cache
def _release() -> Callable[[], object] | None:
    """The C library's call that returns freed pages, if it has one."""
    try:
        library = ctypes.CDLL(None)
    except (OSError, TypeError):  # Windows returns them itself
        return None
    if hasattr(library, "malloc_trim"):  # glibc
        return functools.partial(library.malloc_trim, ctypes.c_size_t(0))
    if hasattr(library, "malloc_zone_pressure_relief"):  # macOS
        return functools.partial(
            library.malloc_zone_pressure_relief, ctypes.c_void_p(None), ctypes.c_size_t(0)
        )
    return None


def trim_heap() -> None:
    """Return the freed part of the heap to the system.

    tttrlib's image of a scan is a small vector per pixel of every frame, 380 MB for 93 frames of
    512 x 512 px. The C libraries of Linux and macOS keep such pieces when the image is freed.
    Call it after dropping one; it takes milliseconds.
    """
    release = _release()
    if release is not None:
        release()
