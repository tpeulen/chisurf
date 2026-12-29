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


def write_vv_vh(
    filename: str | Path,
    vv: ArrayLike | None = None,
    vh: ArrayLike | None = None,
    vm: ArrayLike | None = None,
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
        The decay of each channel, at least one.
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

    if not channels:
        raise ValueError("At least one channel (vv, vh, vm) must be provided")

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
) -> dict[str, np.ndarray]:
    """Overload: a channel dict."""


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

    arr, footer_text = _read_column(path, **kwargs)

    # Parse metadata from footer
    metadata = _parse_footer_metadata(footer_text)

    # Get channel list from metadata or infer from array length
    channel_list = metadata.get("channels", None)
    if channel_list is None:
        # A file without a footer: VV stacked on VH, one channel if the length is odd.
        channel_list = ["VV", "VH"] if len(arr) % 2 == 0 else ["VM"]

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

    if return_metadata:
        return result, metadata
    return result


def read_vv_vh_pair(filename: str | Path) -> tuple[np.ndarray, np.ndarray]:
    """The VV and the VH decay of a file; ``ValueError`` if it holds no such pair."""
    channels = read_vv_vh(filename, split=True)
    if not {"VV", "VH"} <= set(channels):
        raise ValueError(f"{Path(filename).name} holds no VV and VH decay.")
    return channels["VV"], channels["VH"]


def _footer_start(lines: list[str], delimiter: str | None, comments: str) -> tuple[int, int] | None:
    """Where the numbers end and the text begins, or ``None`` when no text follows the numbers.

    Some programs write a row with a negative number between the counts and the text of the
    footer. A negative number alone ends nothing: the counts of a decay go below zero when the
    background is subtracted.
    """
    negative: list[int] = []
    last = -1  # the last row of numbers
    for idx, raw in enumerate(lines):
        row = raw.strip()
        if not row or (comments and row.startswith(comments)):
            continue
        try:
            values = [
                float(token) for token in (row.split(delimiter) if delimiter else row.split())
            ]
        except ValueError:
            if last < 0:
                return None  # text before the first number: a header, not a footer
            # The separator is the row before the text, or the only negative row there is.
            if last in negative:
                return last, last + 1
            if len(negative) == 1:
                return negative[0], negative[0] + 1
            return idx, idx
        last = idx
        if min(values) < 0:
            negative.append(idx)
    return None


def _read_column(
    path: Path, dtype=float, delimiter: str | None = None, comments: str = "#"
) -> tuple[np.ndarray, str]:
    """The numbers of a stacked file and the text of its footer."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    parts = _footer_start(lines, delimiter, comments)
    if parts is not None:
        data_lines, footer_lines = lines[: parts[0]], lines[parts[1] :]
    else:
        # The footer is the comment lines at the end (what `write_vv_vh` writes).
        data_lines, footer_lines = list(lines), []
        while data_lines:
            tail = data_lines[-1].strip()
            if not tail or (comments and tail.startswith(comments)):
                footer_lines.insert(0, data_lines.pop())
            else:
                break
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

    return arr.reshape(-1), footer_text
