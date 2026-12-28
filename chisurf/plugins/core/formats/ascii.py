from __future__ import annotations

import ast
import os
import re

import numpy as np

import chisurf as cs
import chisurf.plugins.core.formats as io
from chisurf import logging, typing

# ----------------------------- Utilities ---------------------------------


def _verbose_default() -> bool:
    """Resolve the ``verbose`` flag from settings at call time.

    Reading the setting inside the function body (rather than binding it as a
    module-level default argument) avoids touching :mod:`chisurf.core.settings`
    while this module is being imported — settings is lazily bound, so an
    eager module-level access raised ``AttributeError`` when ``ascii`` was
    imported before settings had been materialized.
    """
    try:
        return bool(cs.core.settings.cs_settings.get("verbose", False))
    except Exception:
        return False


def _open_maybe_zipped(filename: str, mode: str = "r"):
    """
    Compatibility wrapper for zipped/plain I/O across cs versions.
    """
    try:
        opener = io.open_maybe_zipped
        used = "io.open_maybe_zipped"
    except AttributeError:
        opener = io.zipped.open_maybe_zipped
        used = "io.zipped.open_maybe_zipped"
    logging.debug(f"_open_maybe_zipped: using {used} with mode={mode} for filename={filename}")
    return opener(filename=filename, mode=mode)


#: Encoding for reading the numbers of a table: every byte is a character in it, so a header or a
#: remark in whatever encoding cannot stop the reading, on no system.
_NUMBERS = "latin-1"


def _decode(line) -> str:
    """Decode bytes to string using multiple encoding attempts.

    Parameters
    ----------
    line : bytes or str
        Input data to decode.

    Returns
    -------
    str
        Decoded string.
    """
    if isinstance(line, bytes):
        for enc in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                return line.decode(enc, errors="ignore")
            except Exception:
                pass
        return line.decode("utf-8", errors="ignore")
    return str(line)


def _windows_extended_path(filename: str) -> str:
    """Return a Windows long-path compatible path when needed.

    On Windows, deep project/data folder structures can exceed the traditional
    MAX_PATH limit and trigger ``FileNotFoundError`` even when parent folders
    exist. Prefixing absolute paths with ``\\?\\`` opts into extended-length
    path handling.
    """
    if os.name != "nt":
        return filename

    try:
        path = os.path.abspath(str(filename))
    except Exception:
        return filename

    if path.startswith("\\\\?\\"):
        return path

    # UNC path (\\server\share\...) must use \\?\UNC\server\share\...
    if path.startswith("\\\\"):
        return "\\\\?\\UNC\\" + path.lstrip("\\")

    # Keep a small safety margin below 260 for file API internals.
    if len(path) >= 240:
        return "\\\\?\\" + path

    return filename


def _tokenize(line: str, delimiter_hint: str | None) -> list[str]:
    """Split a line into tokens by delimiter or whitespace.

    Parameters
    ----------
    line : str
        Input line.
    delimiter_hint : str or None
        Delimiter character, or None for whitespace splitting.

    Returns
    -------
    list[str]
        List of tokens.
    """
    if delimiter_hint is None:
        return line.strip().split()
    return [t for t in line.strip().split(delimiter_hint)]


### NEW: helper to test numeric tokens (supports decimal comma if requested)
def _is_number_token(tok: str, decimal_comma: bool = False) -> bool:
    """Check whether a token can be parsed as a number.

    Parameters
    ----------
    tok : str
        Token to test.
    decimal_comma : bool
        If True, treat comma as decimal separator.

    Returns
    -------
    bool
        True if token is numeric.
    """
    s = _decode(tok).strip()
    if not s:
        return False
    if decimal_comma:
        s = s.replace(",", ".")
    try:
        float(s)
        return True
    except Exception:
        return False


class _TableRegion(typing.TypedDict):
    """Best delimiter candidate found so far by :func:`_find_table_region`."""

    score: float
    delim: str | None
    complete_cols: int
    first_idx: int
    header_idx: int | None
    dec_comma: bool


def _find_table_region(
    fp, max_scan_lines: int = 5000
) -> tuple[int, int | None, str | None, int, bool, list[str]]:
    """
    Pure column-count based detection (no block markers, no numeric heuristics), with a
    small addition: if the first complete-width row contains non-numeric tokens,
    it is treated as a header row and will be skipped.

    Returns:
      skiprows (index of first *data* row),
      header_idx (index of header line or None),
      delimiter (str|None),
      ncols (complete width),
      dec_comma (bool),
      sniff_sample (list[str]) preview.
    """
    # Read lines
    lines: list[str] = []
    for _ in range(max_scan_lines):
        ln = fp.readline()
        if not ln:
            break
        lines.append(_decode(ln))

    N = len(lines)
    candidates = [",", "\t", ";", "|", None]  # None => whitespace
    has_comma_digits = any(re.search(r"\d,\d", ln) for ln in lines[: min(N, 2000)])

    best: _TableRegion = {
        "score": -1.0,
        "delim": None,
        "complete_cols": 0,
        "first_idx": 0,
        "header_idx": None,
        "dec_comma": False,
    }

    for delim in candidates:
        # Build ncols per line (0 for empty / single token -> not a table row)
        ncols = []
        for i in range(N):
            s = lines[i].rstrip("\n")
            if not s.strip():
                ncols.append(0)
                continue
            toks = _tokenize(s, delim)
            ncols.append(len(toks) if len(toks) >= 2 else 0)

        # Frequency of column counts ≥ 2
        counts: dict[int, int] = {}
        for c in ncols:
            if c >= 2:
                counts[c] = counts.get(c, 0) + 1
        if not counts:
            continue

        # Complete width: most frequent; tie -> larger width
        complete_cols = max(sorted(counts.keys()), key=lambda c: (counts[c], c))

        # First complete row index
        try:
            first_complete = next(i for i, c in enumerate(ncols) if c == complete_cols)
        except StopIteration:
            continue

        # Decimal-comma possibility for this delimiter
        dec_flag = bool(has_comma_digits and (delim in (";", "\t", "|", None)))

        ### NEW: decide whether the first complete-width row is a header row
        toks_first = _tokenize(lines[first_complete], delim)
        non_numeric_in_first = any(
            not _is_number_token(t, decimal_comma=dec_flag) for t in toks_first
        )
        # By default, assume header is the line *before* the first complete row (legacy behavior)
        header_idx = None
        if first_complete > 0:
            prev = first_complete - 1
            prev_cols = ncols[prev]
            enough_cols_threshold = max(2, complete_cols // 2)
            if prev_cols == 0:
                header_idx = prev  # unsplittable -> header/preamble
            elif 2 <= prev_cols < complete_cols and prev_cols >= enough_cols_threshold:
                header_idx = prev  # splits but fewer cols -> header
            # If blank just before, allow stepping back one more if that line splits "enough"
            if (
                header_idx is None
                and prev_cols == 0
                and prev - 1 >= 0
                and ncols[prev - 1] >= enough_cols_threshold
            ):
                header_idx = prev - 1

        # If the first complete-width row looks like a header (contains non-numeric tokens),
        # promote it to the header and advance the first data row by one.
        first_idx_use = first_complete
        if non_numeric_in_first:
            header_idx = first_complete
            first_idx_use = first_complete + 1  # skip header row in data

        # Score this delimiter: length of consecutive complete-width block from first_complete + richness
        run_len = 0
        j = first_complete
        while j < N and ncols[j] == complete_cols:
            run_len += 1
            j += 1
        richness = float(np.log(max(complete_cols, 2)))
        score = run_len * richness

        if score > best["score"]:
            best = {
                "score": score,
                "delim": delim,
                "complete_cols": complete_cols,
                "first_idx": first_idx_use,  # NOTE: uses possibly +1 if header promoted
                "header_idx": header_idx,
                "dec_comma": dec_flag,
            }

    # Fallback if nothing usable was found
    if best["score"] < 0:
        sniff_sample = lines[: min(15, N)]
        logging.debug("_find_table_region: no usable table detected; returning defaults")
        return 0, None, None, 0, False, sniff_sample

    # Build small preview around the detected start
    sample_start = max(0, best["first_idx"] - 3)
    sample_end = min(N, best["first_idx"] + 12)
    sniff_sample = [ln for ln in lines[sample_start:sample_end] if ln.strip()]

    logging.debug(
        f"_find_table_region: best delim={repr(best['delim'])} complete_cols={best['complete_cols']} "
        f"first_idx={best['first_idx']} header_idx={best['header_idx']} decimal_comma={best['dec_comma']}"
    )
    return (
        best["first_idx"],
        best["header_idx"],
        best["delim"],
        best["complete_cols"],
        best["dec_comma"],
        sniff_sample,
    )


def _decimal_comma_converters(ncols: int):
    """Build converters dict for genfromtxt to interpret decimal commas.

    Parameters
    ----------
    ncols : int
        Number of columns to create converters for.

    Returns
    -------
    dict
        Mapping from column index to converter function.
    """
    """
    Build converters dict for genfromtxt to interpret decimal commas (e.g., 1,23) as floats.
    """

    def conv_factory():
        """Create a converter function for decimal-comma strings."""
        return lambda s: float(_decode(s).strip().replace(",", "."))

    convs = {i: conv_factory() for i in range(ncols)}
    logging.debug(f"_decimal_comma_converters: created converters for ncols={ncols}")
    return convs


# ----------------------------- Public API ---------------------------------


def save_xy(
    filename: str,
    x: np.ndarray,
    y: np.ndarray,
    verbose: bool | None = None,
    fmt: str = "%.3f\t%.3f",
    header_string: str | None = None,
) -> None:
    """
    Saves data x, y to file in format (csv/tsv). x and y should have the same length.
    """
    if verbose is None:
        verbose = _verbose_default()
    if verbose:
        logging.info(f"Writing histogram to file: {filename}")
        try:
            logging.debug(
                f"save_xy: n_points={min(len(x), len(y))} fmt={fmt!r} header_present={header_string is not None}"
            )
        except Exception:
            pass
    with _open_maybe_zipped(filename=filename, mode="w") as fp:
        if header_string is not None:
            fp.write(header_string)
            if not header_string.endswith("\n"):
                fp.write("\n")
        for a, b in zip(x, y):
            fp.write(fmt % (a, b))
            fp.write("\n")


def load_xy(
    filename: str,
    verbose: bool | None = None,
    usecols: typing.Tuple[int, int] | None = None,
    skiprows: int = 0,
    delimiter: str = "\t",
) -> typing.Tuple[np.ndarray, np.ndarray]:
    """Load x,y data from a text file.

    Parameters
    ----------
    filename : str
        Path to the file.
    verbose : bool
        If True, log progress.
    usecols : tuple of int, optional
        Columns to use for x and y. Defaults to (0, 1).
    skiprows : int
        Number of rows to skip.
    delimiter : str
        Column delimiter.

    Returns
    -------
    tuple of np.array
        x and y arrays.
    """
    if usecols is None:
        usecols = (0, 1)
    if verbose is None:
        verbose = _verbose_default()
    if verbose:
        logging.info(f"Loading file: {filename}")
        logging.debug(
            f"load_xy params: usecols={usecols}, skiprows={skiprows}, delimiter={repr(delimiter)}"
        )
    data = np.loadtxt(
        filename, skiprows=skiprows, usecols=usecols, delimiter=delimiter, encoding=_NUMBERS
    )
    logging.debug(
        f"load_xy loaded array shape={getattr(data, 'shape', None)} dtype={getattr(data, 'dtype', None)}"
    )
    return data.T[0], data.T[1]


class Csv:
    """
    Csv is a class to handle delimited text files (CSV/TSV/whitespace) with robust, marker-free
    detection of header and data regions based purely on column counts.

    Examples
    --------
    Two-column in-memory data

    >>> import numpy as np
    >>> from cs.core.fio.ascii import Csv
    >>> arr = np.column_stack(([0.0, 1.0, 2.0], [10.0, 11.0, 12.0]))
    >>> csv = Csv(data=arr)
    >>> csv.n_rows, csv.n_cols
    (3, 2)
    >>> csv.data.shape
    (2, 3)

    One-column in-memory data

    >>> arr = np.array([[1.0], [2.0], [3.0]])
    >>> csv = Csv(data=arr)
    >>> csv.n_rows, csv.n_cols
    (3, 1)
    >>> csv.data.shape
    (1, 3)
    """

    def __init__(
        self,
        *args,
        filename: str | None = None,
        colspecs: typing.Sequence[int] | str | None = None,
        use_header: bool = False,
        x_on: bool = True,
        y_on: bool = True,
        col_x: int = 0,
        col_y: int = 1,
        col_ex: int = 2,
        col_ey: int = 3,
        reverse: bool = False,
        error_x_on: bool = False,
        directory: str = ".",
        skiprows: int = 9,
        verbose: bool | None = None,
        file_type: str = "csv",
        **kwargs,
    ):
        """Initialize Csv object, optionally loading a file.

        Parameters
        ----------
        filename : str, optional
            Path to file to load.
        colspecs : list of int, optional
            Fixed-width column specifications.
        use_header : bool
            Whether to use header row for column names.
        x_on, y_on : bool
            Whether x/y data is present.
        col_x, col_y, col_ex, col_ey : int
            Indices for x, y, x-error, y-error columns.
        reverse : bool
            If True, reverse data order.
        error_x_on : bool
            Whether x-error is present.
        directory : str
            Working directory.
        skiprows : int
            Number of rows to skip by default.
        verbose : bool
            If True, log progress.
        file_type : str
            File type ('csv' or fixed-width).
        """
        if verbose is None:
            verbose = _verbose_default()
        self._filename = filename
        self.use_header = use_header
        self.x_on = x_on
        self.error_y_on = y_on
        self.col_x = col_x
        self.col_y = col_y
        self.col_ex = col_ex
        self.col_ey = col_ey
        self.reverse = reverse
        self.error_x_on = error_x_on
        self.directory = directory
        # keep attribute for compatibility; not automatically applied anymore
        self.skiprows = skiprows
        self.file_type = file_type
        self.verbose = verbose

        self._header: list[str] | None = None
        self._data = kwargs.get("data", None)

        if colspecs is None:
            colspecs = (15, 17, 17)
        self.colspecs = colspecs

        if self.verbose:
            try:
                logging.debug(
                    "Csv.__init__: "
                    f"use_header={self.use_header} x_on={self.x_on} y_on={self.error_y_on} "
                    f"col_x={self.col_x} col_y={self.col_y} reverse={self.reverse} "
                    f"file_type={self.file_type} skiprows={self.skiprows} directory={self.directory!r} "
                    f"colspecs={self.colspecs}"
                )
            except Exception:
                pass

        if isinstance(filename, str):
            self.load(filename)

    @property
    def filename(self) -> str | None:
        """The currently open filename (``None`` before one is loaded)."""
        return self._filename

    def load(
        self,
        filename: str,
        skiprows: int | None = None,
        use_header: bool | None = None,
        verbose: bool | None = None,
        delimiter: str | None = None,
        file_type: str | None = None,
        infer_delimiter: bool = True,
        usecols: typing.List[int] | None = None,
        **kwargs,
    ) -> None:
        """
        Load a file into the Csv object.

        Heuristics:
          - Reads a chunk of the file and determines the *complete* column width (most frequent width ≥ 2).
          - The first row with this width is treated as the first data row (skiprows).
          - If that first complete-width row contains non-numeric tokens (e.g., "Chan\tData"),
            it is treated as a header row and skipped by default.
          - The line immediately before it is treated as header if it splits and has "enough" columns,
            or if it doesn't split at all (considered a header/preamble line).
          - Delimiter is inferred among {',', '\\t', ';', '|', whitespace}.
          - Decimal commas are handled by providing converters to np.genfromtxt.
        """
        if filename is None:
            return None
        if verbose is None:
            verbose = _verbose_default()
        if file_type is None:
            file_type = self.file_type
        if use_header is None:
            use_header = self.use_header

        if os.path.isfile(filename) and file_type != "csv":
            # Fixed-width fields have no CSV delimiter or complete-width row
            # for the delimiter sniffer to discover. Honor their explicit layout.
            self.directory = os.path.dirname(filename)
            self._filename = filename
            raw_specs = (
                ast.literal_eval(self.colspecs) if isinstance(self.colspecs, str) else self.colspecs
            )
            if isinstance(raw_specs, int):
                raw_specs = (raw_specs,)
            specs = tuple(raw_specs or ())
            if not specs:
                raise ValueError("fixed-width input requires column widths or start/stop ranges")
            widths, positions, bounds = [], [], []
            if all(isinstance(value, int) and not isinstance(value, bool) for value in specs):
                if any(value <= 0 for value in specs):
                    raise ValueError("fixed-width column widths must be positive")
                widths = list(specs)
                positions = list(range(len(widths)))
                start = 0
                for width in widths:
                    bounds.append((start, start + width))
                    start += width
            else:
                stop = 0
                for item in specs:
                    if not isinstance(item, (tuple, list)) or len(item) != 2:
                        raise ValueError("fixed-width ranges require start/stop pairs")
                    start, end = item
                    if not all(isinstance(v, int) and not isinstance(v, bool) for v in item):
                        raise ValueError("fixed-width ranges require integer offsets")
                    if start < stop or end <= start:
                        raise ValueError("fixed-width ranges must be ordered and nonoverlapping")
                    if start > stop:
                        widths.append(start - stop)
                    positions.append(len(widths))
                    widths.append(end - start)
                    bounds.append((start, end))
                    stop = end
            columns = positions if usecols is None else [positions[int(index)] for index in usecols]
            skipped = int(self.skiprows if skiprows is None else skiprows)
            self._header = None
            if use_header:
                with _open_maybe_zipped(filename=filename, mode="r") as stream:
                    for _ in range(skipped):
                        stream.readline()
                    line = _decode(stream.readline())
                self._header = [line[start:stop].strip() for start, stop in bounds]
                skipped += 1
            self._data = np.atleast_2d(
                np.genfromtxt(
                    fname=filename,
                    delimiter=tuple(widths),
                    skip_header=skipped,
                    usecols=columns,
                    autostrip=True,
                    invalid_raise=True,
                    encoding=_NUMBERS,
                    **kwargs,
                )
            )
            return

        if os.path.isfile(filename):
            self.directory = os.path.dirname(filename)
            self._filename = filename

            # ---- Auto-detect table region (column-count logic + header-on-first-row handling) ----
            try:
                with _open_maybe_zipped(filename=filename, mode="r") as fp:
                    auto_skip, header_idx, auto_delim, ncols_auto, dec_comma, sniff_sample = (
                        _find_table_region(fp)
                    )
            except Exception:
                auto_skip, header_idx, auto_delim, ncols_auto, dec_comma, sniff_sample = (
                    0,
                    None,
                    None,
                    0,
                    False,
                    [],
                )

            # Decide skiprows
            if skiprows is None:
                skiprows_eff = (
                    auto_skip  # already advanced past header row if it was detected there
                )
            else:
                # If user provided a value, respect it (but don't undercut auto_skip if they passed too small).
                skiprows_eff = max(skiprows, auto_skip)

            # Decide delimiter
            if delimiter is None and infer_delimiter:
                delimiter = auto_delim  # may be None -> whitespace

            # Capture header tokens if we detected a header (for Csv.header)
            self._header = None
            if header_idx is not None:
                try:
                    with _open_maybe_zipped(filename=filename, mode="r") as fp:
                        for _ in range(header_idx):
                            fp.readline()
                        hdr_line = _decode(fp.readline())
                    toks = _tokenize(hdr_line, delimiter)
                    toks = [t.strip() for t in toks if t.strip() != ""]
                    if toks:
                        self._header = toks
                        if self.verbose:
                            logging.debug(
                                f"Csv.load: header tokens detected n={len(toks)} sample={toks[: min(5, len(toks))]}"
                            )
                except Exception:
                    self._header = None

            if self.verbose:
                logging.info(f"Reading: {filename}")
                logging.info(f"Auto-detected skiprows: {auto_skip} → Using: {skiprows_eff}")
                logging.info(f"Detected delimiter: {repr(delimiter)}")
                logging.info(f"Decimal comma detected: {bool(dec_comma)}")
                logging.info(f"Detected header: {bool(self._header)}")
                try:
                    preview = "".join(sniff_sample)[:512]
                    logging.info(preview)
                except Exception:
                    pass

            # ---- Load data ----
            if file_type == "csv":
                load_kwargs: dict[str, typing.Any] = dict(
                    fname=filename,
                    delimiter=delimiter,  # None → any whitespace
                    skip_header=skiprows_eff if skiprows_eff is not None else 0,
                    usecols=usecols,
                    autostrip=True,
                    comments=None,
                    invalid_raise=False,
                    filling_values=np.nan,
                    encoding=_NUMBERS,
                )
                if dec_comma and delimiter != ",":
                    max_cols = ncols_auto if ncols_auto > 0 else 256
                    load_kwargs["converters"] = _decimal_comma_converters(max_cols)

                if self.verbose:
                    # Log a compact view of kwargs without dumping converters functions
                    kw_preview = {
                        k: ("<converters>" if k == "converters" else v)
                        for k, v in load_kwargs.items()
                    }
                    logging.debug(f"Csv.load: np.genfromtxt kwargs: {kw_preview}")
                d = np.genfromtxt(**load_kwargs)
            # A fixed-width file never gets here: it is read by the explicit
            # colspecs branch above, which returns.

            # Normalize shape for downstream code
            if d is None or (isinstance(d, float) or isinstance(d, np.floating)):
                d = np.array([[d]])
            elif d.ndim == 1:
                d = d.reshape(-1, 1)

            if self.verbose:
                try:
                    logging.info(
                        f"Csv.load: loaded shape={d.shape} dtype={getattr(d, 'dtype', None)}"
                    )
                except Exception:
                    pass

            self._data = d
        else:
            cs.logging.warning(f"File {filename} not found")

    def save(
        self,
        data: np.ndarray,
        filename: str,
        delimiter: str = "\t",
        file_type: str = "txt",
        header: str = "",
    ):
        """Save data to a file.

        Parameters
        ----------
        data : np.ndarray
            Data array to save.
        filename : str
            Output file path.
        delimiter : str
            Column delimiter.
        file_type : str
            'txt' for text or 'npy' for numpy binary.
        header : str
            Header string for text output.
        """
        self._data = data
        filename = _windows_extended_path(filename)
        if self.verbose:
            shape = getattr(data, "shape", None)
            s = f"""Saving
            ------
            filename: {filename}
            reading_routine: {file_type}
            delimiter: {delimiter}
            object_type: {type(data)}
            shape: {shape}
            """
            logging.info(s)
            try:
                hdr_len = len(header.splitlines()) if isinstance(header, str) and header else 0
                logging.debug(f"Csv.save: header lines={hdr_len}")
            except Exception:
                pass
        if file_type == "txt":
            np.savetxt(filename, data.T, delimiter=delimiter, header=header, encoding="utf-8")
        if file_type == "npy":
            np.save(filename, data.T)

    @property
    def n_cols(self) -> int:
        """The number of columns (0 before anything is loaded)."""
        return 0 if self._data is None else self._data.shape[1]

    @property
    def n_rows(self) -> int:
        """The number of rows (0 before anything is loaded)."""
        return 0 if self._data is None else self._data.shape[0]

    @property
    def data(self) -> np.ndarray:
        """Numpy array of the data (transposed to match historical behavior)."""
        arr = np.array(self._data, dtype=np.float64).T
        return arr[::-1] if self.reverse else arr

    @property
    def header(self) -> typing.List[str]:
        """
        A list of the column headers; if none detected, return index strings.
        """
        if self._header is not None:
            return [str(i) for i in self._header]
        # fall back to indices based on actual data width
        return [str(i) for i in range(self.data.shape[1])]

    @property
    def n_points(self) -> int:
        """
        The number of data points corresponds to the number of rows.
        """
        return self.n_rows
