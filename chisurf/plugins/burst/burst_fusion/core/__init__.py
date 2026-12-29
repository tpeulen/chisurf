"""GUI-free burst-fusion computation."""

from .fusion import (
    FusionError,
    analyze,
    bur_files,
    fuse_folder,
    read_measurements,
    write_fused_runs,
)

__all__ = [
    "FusionError",
    "analyze",
    "bur_files",
    "fuse_folder",
    "read_measurements",
    "write_fused_runs",
]
