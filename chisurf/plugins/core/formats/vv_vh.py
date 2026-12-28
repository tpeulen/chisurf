"""
Utilities for reading and writing VV/VH files.

VV/VH files are simple ASCII text files containing numeric data with optional metadata.
Supports flexible polarization channels (VV, VH, VM) with automatic format detection.
"""

from __future__ import annotations

import io
from collections.abc import Iterable
from pathlib import Path
from typing import Any, Literal, Union, overload

import numpy as np

ArrayLike = Union[np.ndarray, Iterable[float]]


def _parse_footer_metadata(footer_text: str) -> dict[str, Any]:
    """Parse key-value pairs from footer text."""
    if not footer_text:
        return {}

    metadata: dict[str, Any] = {}
    for line in footer_text.strip().split("\n"):
        line = line.strip()
        if ":" in line:
            key, value = line.split(":", 1)
            # savetxt writes each footer line as "# <line>" and write_vv_vh
            # prefixes its own '#', so the key arrives as "# #name". Strip
            # the comment markers or every lookup (g_factor, channels, ...)
            # misses and the calibration silently falls back.
            key = key.strip(" #\t")
            text = value.strip()
            parsed: str | int | float = text
            try:
                number = float(text)
                parsed = int(number) if number.is_integer() else number
            except ValueError:
                pass
            metadata[key] = parsed
    return metadata


def _normalize_vv_vh_array(data: ArrayLike) -> np.ndarray:
    """
    Normalize input into a 1D numpy array.

    For backward compatibility, supports legacy format where first half is VV
    and second half is VH. For the new format, channels are stored sequentially.
    """
    arr = np.asarray(data, dtype=float)
    return arr.reshape(-1)


def write_vv_vh(
    filename: str | Path,
    vv: ArrayLike | None = None,
    vh: ArrayLike | None = None,
    vm: ArrayLike | None = None,
    data: ArrayLike | None = None,
    g_factor: float | None = None,
    metadata: dict[str, Any] | None = None,
    fmt: str | None = None,
    overwrite: bool = True,
    create_dirs: bool = True,
    newline: str = "\n",
    header: str | None = None,
    delimiter: str | None = None,
    footer: str | Iterable[str] | None = None,
) -> Path:
    """
    Write VV/VH data with flexible channel support.

    Parameters
    ----------
    filename : str or Path
        Output file path.
    vv, vh, vm : array-like, optional
        Individual channel data. At least one must be provided unless using 'data'.
    data : array-like, optional
        Legacy format: concatenated array (for backward compatibility).
    g_factor : float, optional
        G-factor used for anisotropy calculations.
    metadata : dict, optional
        Additional metadata to store in the footer.
    **kwargs
        Additional arguments passed to numpy.savetxt.

    Returns
    -------
    Path
        The path to the written file.
    """
    # Collect provided channels
    channels = {}
    if vv is not None:
        channels["VV"] = np.asarray(vv, dtype=float)
    if vh is not None:
        channels["VH"] = np.asarray(vh, dtype=float)
    if vm is not None:
        channels["VM"] = np.asarray(vm, dtype=float)

    # Handle legacy data parameter
    if data is not None:
        if channels:
            raise ValueError("Cannot specify both 'data' and individual channels (vv/vh/vm)")
        arr = _normalize_vv_vh_array(data)
        half = len(arr) // 2
        channels = {"VV": arr[:half], "VH": arr[half:]}

    if not channels:
        raise ValueError("At least one channel (vv, vh, vm) or data must be provided")

    # Validate lengths
    lengths = [len(v) for v in channels.values()]
    if len(set(lengths)) > 1:
        raise ValueError(
            f"All channels must have same length. Got: {dict(zip(channels.keys(), lengths))}"
        )

    # Build metadata
    channel_list = list(channels.keys())
    format_version = "2.0" if len(channel_list) != 2 or set(channel_list) != {"VV", "VH"} else "1.0"

    footer_lines = [f"format_version: {format_version}", f"channels: {', '.join(channel_list)}"]

    if g_factor is not None:
        footer_lines.append(f"g_factor: {g_factor}")

    if metadata:
        for key, value in metadata.items():
            footer_lines.append(f"{key}: {value}")

    # Concatenate data in channel order
    vec = np.concatenate([channels[ch] for ch in channel_list])

    # Ensure parent directories exist
    path = Path(filename)
    if create_dirs:
        path.parent.mkdir(parents=True, exist_ok=True)

    # Check if file exists and handle overwrite
    if path.exists() and not overwrite:
        raise FileExistsError(f"File {path} already exists and overwrite=False")

    # Prepare header and footer
    if header is None:
        header = ""

    # Process footer
    if footer is not None:
        # Any iterable of lines, not only a list/tuple: a generator was
        # concatenated to the str below and raised TypeError.
        extra = footer if isinstance(footer, str) else newline.join(str(line) for line in footer)
        footer = (
            newline.join(f"#{line}" for line in footer_lines) + newline + extra
            if extra
            else newline.join(f"#{line}" for line in footer_lines)
        )
    else:
        footer = newline.join(f"#{line}" for line in footer_lines) if footer_lines else None

    # Write the data to file
    np.savetxt(
        path,
        vec.reshape(-1, 1),  # Save as column vector
        fmt=fmt or "%.6f",
        delimiter=delimiter or "\t",
        header=header,
        footer=footer if footer else "",  # Ensure empty string instead of None
        comments="# ",
        newline=newline,
        encoding="utf-8",
    )

    return path


@overload
def read_vv_vh(
    filename: str | Path,
    channels: str | list[str] | None = None,
    split: Literal[False] = False,
    return_metadata: Literal[False] = False,
    **kwargs,
) -> np.ndarray:
    """Overload: the channels concatenated."""


@overload
def read_vv_vh(
    filename: str | Path,
    channels: str | list[str] | None = None,
    split: Literal[False] = False,
    *,
    return_metadata: Literal[True],
    **kwargs,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Overload: the channels concatenated, with the footer metadata."""


@overload
def read_vv_vh(
    filename: str | Path,
    channels: str | list[str] | None = None,
    *,
    split: Literal[True],
    return_metadata: Literal[False] = False,
    **kwargs,
) -> dict[str, np.ndarray] | tuple[np.ndarray, np.ndarray]:
    """Overload: a channel dict, or ``(vv, vh)`` for a legacy (format 1.0) VV/VH file."""


@overload
def read_vv_vh(
    filename: str | Path,
    channels: str | list[str] | None = None,
    *,
    split: Literal[True],
    return_metadata: Literal[True],
    **kwargs,
) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    """Overload: a channel dict with the footer metadata."""


def read_vv_vh(
    filename: str | Path,
    channels: str | list[str] | None = None,
    split: bool = False,
    return_metadata: bool = False,
    **kwargs,
):
    """
    Read VV/VH data with flexible channel support.

    Parameters
    ----------
    filename : str or Path
        Input file path.
    channels : str or list of str, optional
        Which channels to return. If None, returns all channels.
    split : bool, default False
        If True, returns a dictionary of {channel_name: array}.
        If False, returns a concatenated array.
    return_metadata : bool, default False
        If True, returns a tuple of (data, metadata).
    **kwargs
        Additional arguments passed to numpy.loadtxt.

    Returns
    -------
    np.ndarray or dict or tuple
        If split=False: concatenated 1D array
        If split=True: dict like {'VV': array, 'VH': array, ...}
        If return_metadata=True: returns (data, metadata)
    """
    path = Path(filename)

    # Read file with legacy function
    arr, footer_text = _read_vv_vh_legacy(path, return_footer=True, **kwargs)

    # Parse metadata from footer
    metadata = _parse_footer_metadata(footer_text)

    # Get channel list from metadata or infer from array length
    channel_list = metadata.get("channels", None)
    if channel_list is None:
        # Legacy format: try to infer channels
        if len(arr) % 2 == 0:
            channel_list = ["VV", "VH"]  # Default legacy format
        else:
            channel_list = ["VM"]  # Single channel if odd length

    # Handle case where channel_list is a string
    if isinstance(channel_list, str):
        channel_list = [ch.strip() for ch in channel_list.split(",") if ch.strip()]

    # Calculate points per channel
    n_channels = len(channel_list)
    if n_channels == 0:
        raise ValueError("No channels found in file")

    n_points = len(arr) // n_channels
    if n_points * n_channels != len(arr):
        raise ValueError(
            f"Array length {len(arr)} is not divisible by number of channels {n_channels}"
        )

    # Split array into channels
    channel_data = {
        ch: arr[i * n_points : (i + 1) * n_points].copy() for i, ch in enumerate(channel_list)
    }

    # Filter channels if requested
    if channels is not None:
        if isinstance(channels, str):
            channels = [channels]
        channel_data = {k: v for k, v in channel_data.items() if k in channels}

    # Handle return format
    result: np.ndarray | dict[str, np.ndarray]
    if not split:
        # Return concatenated array
        result = np.concatenate(list(channel_data.values()))
    else:
        # Return dictionary of channels
        result = channel_data

    # Backward compatibility: return tuple for VV/VH if in legacy format.
    # The version compares numerically: the footer parser converts "1.0" to
    # the int 1, and a string compare against '1.0' would then misread a
    # format-1.0 file as "2.0-ish" and hand back a dict instead of the
    # legacy (vv, vh) tuple.
    version = metadata.get("format_version", "1.0")
    try:
        is_legacy_version = float(version) == 1.0
    except (TypeError, ValueError):
        is_legacy_version = str(version).strip() == "1.0"
    if (
        not return_metadata
        and split
        and set(channel_list) == {"VV", "VH"}
        and channels is None
        and is_legacy_version
    ):
        return channel_data["VV"], channel_data["VH"]
    if return_metadata:
        return result, metadata
    return result


def _read_vv_vh_legacy(
    filename: str | Path,
    split: bool = False,
    dtype=float,
    delimiter: str | None = None,
    comments: str = "#",
    return_footer: bool = False,
):
    """
    Original read_vv_vh implementation, now for internal use.
    """
    path = Path(filename)

    # Read raw lines
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()
    except UnicodeDecodeError:
        # Fallback without explicit encoding
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()

    # Detect the first non-comment row that contains a negative number
    sep_idx = None
    for idx, raw in enumerate(lines):
        s = raw.strip()
        if not s:
            continue  # ignore blank rows for detection
        if comments and s.startswith(comments):
            continue  # ignore comment rows for detection
        # Tokenize and try to parse numbers
        tokens = s.split(delimiter) if delimiter else s.split()
        if not tokens:
            continue
        neg_found = False
        all_numeric = True
        for tok in tokens:
            try:
                val = float(tok)
            except Exception:
                all_numeric = False
                break
            if val < 0:
                neg_found = True
        if all_numeric and neg_found:
            sep_idx = idx
            break

    # Build data and footer sections (separator line excluded from both)
    if sep_idx is None:
        data_lines = list(lines)
        footer_lines: list[str] = []
        # No numeric separator (e.g. an all-positive decay): trailing comment
        # lines are the metadata footer. Without this, a written VV/VH file
        # whose channels never go negative loses its g_factor/l1/l2 footer on
        # read, and the calibration silently falls back to the reader's.
        while data_lines:
            tail = data_lines[-1].strip()
            if not tail or (comments and tail.startswith(comments)):
                footer_lines.insert(0, data_lines.pop())
            else:
                break
    else:
        data_lines = lines[:sep_idx]
        footer_lines = lines[sep_idx + 1 :]
    footer_text = "".join(footer_lines)

    # Parse numeric data section with numpy.loadtxt using an in-memory buffer
    data_text = "".join(data_lines)
    if data_text.strip():
        try:
            arr = np.loadtxt(
                io.StringIO(data_text), dtype=dtype, delimiter=delimiter, comments=comments
            )
        except Exception:
            # If parsing fails (e.g., no numeric data), return empty array
            arr = np.array([], dtype=dtype)
    else:
        arr = np.array([], dtype=dtype)

    # Normalize to 1D array
    arr = _normalize_vv_vh_array(arr)

    if return_footer:
        return arr, footer_text
    return arr
