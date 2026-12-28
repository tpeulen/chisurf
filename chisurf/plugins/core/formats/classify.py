"""What a dropped path is: the one place the workspace decides how a file enters it.

The shell has one way in — a file drop (``okf/specs/data-workspace.md``) — and every dropped path is
sorted here by what it holds, not by which reader happens to be selected:

* ``"project"`` — a ChiSurf project (``.cs.pto``): opened, not imported;
* ``"container"`` — a measurement container (``.pto``): its photon streams and its burst runs
  become workspace datasets (:func:`container_entries`);
* ``"photons"`` — a vendor photon file (PTU, HT3, SPC, …): one photon dataset;
* ``"image"`` also for a vendor photon file whose header describes an image (a scanning confocal
  recording, ``ImgHdr_*`` tags): a photon image (:func:`is_photon_image`);
* ``"structure"`` — a molecular structure (PDB, mmCIF);
* ``"image"`` — an intensity image stack (TIFF);
* ``"setup"`` — what a tool reads besides the measurement: a look-up table, or a JSON file that is a
  detector/channel setup, a kinetic scheme or an IRF/background pattern (:data:`SETUP_JSON_KEYS`);
* ``"companion"`` — a file that only exists beside a primary one (an SPC's ``.set``): taken with
  its primary, never on its own;
* ``"burst_folder"`` — a legacy burstwise analysis folder (``bi4_bur/*.bur``): handed to
  burstwise import, which brings its runs into the project's analysis containers.
* ``"trace"`` — a single-molecule FRET time-series file of the trace tools (a MATLAB ``.mat``
  session or SMD file, an SF-Tracer ``.tsv``, an SMD ``.json``/``.json.gz``): linked into the
  workspace, read by the tool that takes it (a raw ``.dat`` series cannot be told from a curve and
  is read as one);
* ``"trajectory"`` — a molecular-dynamics trajectory (:data:`TRAJECTORY_EXTENSIONS`): linked, read
  by the trajectory tools with a structure as its topology;
* ``"table"`` — a table of named columns a tool reads (a burst table, an analysis's result
  table): a delimited text file whose first line names five or more columns, or an ``.npz`` of
  as many equal-length 1-D arrays (:func:`is_table`); linked, read by the tool;
* ``"curve"`` — anything else: read by the selected reader, as before.
"""

from __future__ import annotations

import struct
from pathlib import Path

__all__ = [
    "IMAGE_EXTENSIONS",
    "SETUP_EXTENSIONS",
    "TRACE_EXTENSIONS",
    "TRAJECTORY_EXTENSIONS",
    "SETUP_JSON_KEYS",
    "TOOL_SCHEMA_PREFIX",
    "LEGACY_TOOL_SETTINGS_KEYS",
    "STRUCTURE_EXTENSIONS",
    "BURST_RUN_OPERATIONS",
    "classify",
    "container_entries",
    "is_burst_folder",
    "curve_reader",
    "is_photon_image",
    "is_table",
]

#: Molecular structures a workspace drop reads as a structure.
STRUCTURE_EXTENSIONS: tuple[str, ...] = (".pdb", ".ent", ".cif", ".mmcif", ".pdb.gz", ".cif.gz")

#: Molecular-dynamics trajectories a workspace drop links as a trajectory.
TRAJECTORY_EXTENSIONS: tuple[str, ...] = (".dcd", ".xtc", ".trr", ".nc", ".netcdf")
#: Image stacks a workspace drop links as an image.
IMAGE_EXTENSIONS: tuple[str, ...] = (".tif", ".tiff")

#: Look-up tables and patterns a workspace drop links as a setup.
SETUP_EXTENSIONS: tuple[str, ...] = (".lut", ".npz", ".npy")

#: Top-level keys that make a JSON file a setup a tool reads (a detector/channel setup, a kinetic
#: scheme, an IRF or background pattern) rather than something else (a project, a curve export).
SETUP_JSON_KEYS: frozenset[str] = frozenset(
    {
        "detectors",
        "channels",
        "routing",
        "windows",
        "setups",
        "rate_matrix",
        "scheme",
        "states",
        "transitions",
        "irf",
        "background",
        "patterns",
        "lut",
        "luts",
        "shifts",
        # a photophysical scheme of the FCS saturation calculator
        "dark_rates",
        "exc_rates",
    }
)

#: The ``schema`` prefix of an acquisition settings file (the Record tool's settings document).
ACQUISITION_SCHEMA_PREFIX = "chisurf.acquisition/"

#: The ``schema`` prefix a tool writes into its own settings or project file
#: (``chisurf.tool/<plugin id>/<version>``): such a file is a setup the tool reads back.
TOOL_SCHEMA_PREFIX = "chisurf.tool/"

#: Settings files tools wrote before they carried :data:`TOOL_SCHEMA_PREFIX`, recognised by keys
#: only that tool writes together (all of a set must be present).
LEGACY_TOOL_SETTINGS_KEYS: tuple[frozenset[str], ...] = (
    frozenset({"fix_mode", "shape_type"}),  # FCS calculator settings
    frozenset({"species_patterns", "total_path"}),  # FCS filter calculator project
    frozenset({"fret_docking_project_version", "pdb_paths"}),  # FRET docking project
    frozenset({"Positions", "Distances"}),  # FPS labelling plan (fps.json)
    frozenset({"amino_acid_interactions", "av_parameter"}),  # QuEst project
)


#: Operations whose burst-grain ``<run>/bursts`` table is a burst run of the workspace: the
#: search itself (a fusion of a search is stored as one), and an imported burst selection (BID).
BURST_RUN_OPERATIONS: frozenset[str] = frozenset({"burst_selection", "import"})

#: Photon formats whose header can name an image: PicoQuant's tagged files.
PHOTON_IMAGE_EXTENSIONS: tuple[str, ...] = (".ptu", ".phu")

#: How much of a tagged file's start is searched for its image tags (its header is far smaller).
_HEADER_PROBE_BYTES = 1 << 20


def is_photon_image(path: str | Path) -> bool:
    """Whether the photon file at *path* records an image (a scanning confocal recording).

    Probe the PicoQuant header without reading photon records. A point measurement can carry
    ``ImgHdr_*`` position metadata, so those tag names alone do not establish image geometry.
    """
    path = Path(path)
    if _suffix(path) not in PHOTON_IMAGE_EXTENSIONS:
        return False
    try:
        with open(path, "rb") as fh:
            head = fh.read(_HEADER_PROBE_BYTES)
    except OSError:
        return False
    if head[:6] not in (b"PQTTTR", b"PQHIST"):
        return False
    offset, geometry = 16, {}
    variable_types = {0x2001FFFF, 0x4001FFFF, 0x4002FFFF, 0xFFFFFFFF}
    while offset + 48 <= len(head):
        name, _index, kind, value = struct.unpack_from("<32siIq", head, offset)
        offset += 48
        name = name.split(b"\0", 1)[0].decode("ascii", errors="replace")
        if name == "Header_End":
            break
        if kind == 0x10000008 and name in ("ImgHdr_Dimensions", "ImgHdr_PixX", "ImgHdr_PixY"):
            geometry[name] = value
        if kind in variable_types:
            if value < 0 or offset + value > len(head):
                return False
            offset += value
    return geometry.get("ImgHdr_Dimensions", 0) >= 2 or (
        geometry.get("ImgHdr_PixX", 0) > 1 and geometry.get("ImgHdr_PixY", 0) > 1
    )


def _is_setup_json(path: Path) -> bool:
    """Whether the JSON file at *path* is a setup (its top level names one of :data:`SETUP_JSON_KEYS`)."""
    import json

    try:
        if path.stat().st_size > 16 * 2**20:
            return False
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return False
    if not isinstance(data, dict):
        return False
    # An acquisition settings file (device, laser, experiment, run) is read by the Record tool; a
    # tool's own settings or project file is read back by that tool.
    keys = set(data)
    schema = str(data.get("schema", ""))
    return (
        bool(SETUP_JSON_KEYS & keys)
        or schema.startswith((ACQUISITION_SCHEMA_PREFIX, TOOL_SCHEMA_PREFIX))
        or any(signature <= keys for signature in LEGACY_TOOL_SETTINGS_KEYS)
    )


#: Extensions of single-molecule time-series files (the trace tools read them).
TRACE_EXTENSIONS: tuple[str, ...] = (".mat", ".tsv")


def _is_smd_json(path: Path) -> bool:
    """Whether *path* (``.json`` or ``.json.gz``) is an SMD time-series file: a ``data`` list of
    traces with ``values``, and the ``columns`` they hold."""
    import gzip
    import json

    try:
        if path.stat().st_size > 256 * 2**20:
            return False
        opener = gzip.open if path.name.lower().endswith(".gz") else open
        with opener(path, "rt", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError, UnicodeDecodeError, EOFError):
        return False
    traces = data.get("data") if isinstance(data, dict) else None
    return (
        isinstance(traces, list)
        and "columns" in data
        and all(isinstance(t, dict) and "values" in t for t in traces[:3])
    )


def _suffix(path: Path) -> str:
    name = path.name.lower()
    for compound in (".cs.pto", ".pdb.gz", ".cif.gz", ".json.gz"):
        if name.endswith(compound):
            return compound
    return path.suffix.lower()


def is_burst_folder(path: str | Path) -> bool:
    """Whether *path* is a legacy burstwise analysis folder: one holding ``.bur`` burst tables
    (in ``bi4_bur/``, ``bur/``, itself, or a nested ``burstwise_*`` folder),
    or ALEX/smFRET burst CSV files (*_alex.csv, *_apbs*.csv)."""
    folder = Path(path)
    if not folder.is_dir():
        return False

    def _has_burst_files(d: Path) -> bool:
        if not d.is_dir():
            return False
        try:
            return any(
                (
                    p.suffix.lower() == ".bur"
                    or "_alex" in p.name.lower()
                    or "_apbs" in p.name.lower()
                )
                and not p.name.startswith(".")
                for p in d.iterdir()
                if p.is_file()
            )
        except OSError:
            return False

    if any(
        _has_burst_files(candidate) for candidate in (folder / "bi4_bur", folder / "bur", folder)
    ):
        return True

    try:
        for child in folder.iterdir():
            if child.is_dir() and not child.name.startswith("."):
                if child.name.lower().startswith("burstwise") and any(
                    _has_burst_files(cand) for cand in (child / "bi4_bur", child / "bur", child)
                ):
                    return True
    except OSError:
        pass
    return False


def classify(path: str | Path) -> str:
    """Return what *path* holds — one of the kinds in the module docstring."""
    from chisurf.core.project.pto import PROJECT_SUFFIX
    from chisurf.plugins.core.formats.pto import SIDECAR_ONLY_EXTENSIONS
    from chisurf.plugins.core.formats.staging import VENDOR_EXTENSIONS

    if is_burst_folder(path):
        return "burst_folder"
    # A registered data type decides first (chisurf.core.registry.data_types): a plugin's file
    # format, or a .pto naming a registered profile. ChiSurf's own types there agree with the
    # chain below (test/core/test_data_types.py), which still sorts everything else.
    from chisurf.core.registry.data_types import data_type

    registered = data_type(path)
    if registered is not None:
        return registered.classify
    suffix = _suffix(Path(path))
    if suffix == PROJECT_SUFFIX:
        return "project"
    if suffix == ".pto":
        return "container"
    if suffix == ".bcif":
        return "table" if is_burst_bcif(path) else "structure"
    if suffix in SIDECAR_ONLY_EXTENSIONS:
        return "companion"
    if suffix in VENDOR_EXTENSIONS:
        return "image" if is_photon_image(path) else "photons"
    if suffix in STRUCTURE_EXTENSIONS:
        return "structure"
    if suffix in TRAJECTORY_EXTENSIONS:
        return "trajectory"
    if suffix in IMAGE_EXTENSIONS:
        return "image"
    if suffix in TRACE_EXTENSIONS or (suffix in (".json", ".json.gz") and _is_smd_json(Path(path))):
        return "trace"
    if is_table(path):
        return "table"
    if suffix in SETUP_EXTENSIONS or (suffix == ".json" and _is_setup_json(Path(path))):
        return "setup"
    return "curve"


#: The fewest named columns a table has (burst and result tables have 7-14; a curve has 2-4).
TABLE_MIN_COLUMNS = 5
#: Text files a table of named columns can be (a burst table, a result table).
TABLE_TEXT_EXTENSIONS: tuple[str, ...] = (".csv", ".tsv", ".txt", ".bur", ".dat")


def is_burst_bcif(path: str | Path) -> bool:
    """Check BinaryCIF category names without reading burst arrays into Python."""
    import msgpack

    try:
        with Path(path).open("rb") as stream:
            unpacker = msgpack.Unpacker(stream, raw=False)
            for _ in range(unpacker.read_map_header()):
                key = unpacker.unpack()
                if key != "dataBlocks":
                    unpacker.skip()
                    continue
                for _ in range(unpacker.read_array_header()):
                    for _ in range(unpacker.read_map_header()):
                        key = unpacker.unpack()
                        if key != "categories":
                            unpacker.skip()
                            continue
                        for _ in range(unpacker.read_array_header()):
                            for _ in range(unpacker.read_map_header()):
                                key = unpacker.unpack()
                                if key == "name":
                                    if unpacker.unpack() == "_mmfdb_burst":
                                        return True
                                else:
                                    unpacker.skip()
    except (OSError, ValueError, TypeError, StopIteration, msgpack.UnpackException):
        return False
    return False


def is_table(path: str | Path) -> bool:
    """Whether *path* is a table of named columns rather than a curve: a delimited text file whose
    first non-comment line is a header naming :data:`TABLE_MIN_COLUMNS` or more columns (not all
    numbers) over numeric rows, or an ``.npz`` of as many equal-length 1-D arrays. A curve has two
    to four columns (x, y, error, weight) even with a header, and an ``.npz`` LUT or pattern has
    fewer arrays or other shapes: both stay what they were."""
    p = Path(path)
    suffix = _suffix(p)
    if not p.is_file():
        return False
    if suffix == ".npz":
        try:
            import numpy as np

            with np.load(p, allow_pickle=False) as data:
                arrays = [data[name] for name in data.files]
        except Exception:  # noqa: BLE001 - not a readable archive: not a table
            return False
        if len(arrays) < TABLE_MIN_COLUMNS or any(a.ndim != 1 for a in arrays):
            return False
        return len({a.shape[0] for a in arrays}) == 1 and not SETUP_JSON_KEYS & set(data.files)
    if suffix not in TABLE_TEXT_EXTENSIONS:
        return False
    try:
        with open(p, "rb") as fh:
            head = fh.read(_CURVE_PROBE_BYTES).decode("utf-8", errors="replace").splitlines()
    except OSError:
        return False
    lines = [
        line for line in head if line.strip() and not line.lstrip().startswith(("#", "%", "!"))
    ]
    if len(lines) < 2:
        return False

    # Check for APBS / ALEX CSV format which starts with a METADATA block followed by DATA
    for i, line in enumerate(lines[:35]):
        if line.strip() == "DATA" and i + 1 < len(lines):
            data_header_line = lines[i + 1]
            sep_data = (
                "," if "," in data_header_line else ("\t" if "\t" in data_header_line else None)
            )
            d_header = [
                f.strip()
                for f in (
                    data_header_line.split(sep_data) if sep_data else data_header_line.split()
                )
            ]
            if len(d_header) >= TABLE_MIN_COLUMNS:
                return True

    sep = (
        "\t"
        if "\t" in lines[0]
        else ("," if "," in lines[0] else (";" if ";" in lines[0] else None))
    )
    header = [f.strip() for f in (lines[0].split(sep) if sep else lines[0].split())]
    if len(header) < TABLE_MIN_COLUMNS:
        return False

    def number(field: str) -> bool:
        try:
            float(field)
        except ValueError:
            return False
        return True

    if all(number(f) for f in header if f):
        return False  # numbers in the first line: data, a curve
    row = [f.strip() for f in (lines[1].split(sep) if sep else lines[1].split())]
    return len(row) >= TABLE_MIN_COLUMNS and sum(number(f) for f in row) >= max(1, len(row) // 2)


#: Curve files a correlator writes, by extension: ``(experiment, reader)``.
CURVE_READERS_BY_EXTENSION: dict[str, tuple[str, str]] = {
    ".asc": ("FCS", "ALV-Correlator"),
    ".sin": ("FCS", "Correlator.com SIN"),
    ".fcs": ("FCS", "Zeiss Confocor3"),
    ".cor": ("FCS", "Seidel Kristine"),
    ".sdt": ("TCSPC", "Becker-SDT"),
}
_CURVE_PROBE_BYTES = 1 << 16


def _text_head(path: Path) -> tuple[list[list[float]], int, dict[str, float]]:
    """A text curve's head: its numeric rows, the lines before the first one, and ``# #key: v``
    footer/header values (``dt``, ``l1``, ``l2``, ...)."""
    with open(path, "rb") as fh:
        head = fh.read(_CURVE_PROBE_BYTES)
    with open(path, "rb") as fh:  # the footer (an lltf/VV-VH file keeps dt, l1, l2 there)
        fh.seek(max(0, path.stat().st_size - 4096))
        tail = fh.read()
    lines = head.decode("utf-8", errors="replace").splitlines()
    if len(head) == _CURVE_PROBE_BYTES:
        lines = lines[:-1]  # the last line may be cut
    rows: list[list[float]] = []
    leading = 0
    for line in lines:
        fields = line.replace(",", " ").replace(";", " ").split()
        try:
            row = [float(f) for f in fields] if fields else []
        except ValueError:
            row = []
        if not row or line.lstrip().startswith(("#", "%", "!")):
            if not rows:
                leading += 1
            continue
        rows.append(row)
    meta: dict[str, float] = {}
    for line in (*lines[:leading], *tail.decode("utf-8", errors="replace").splitlines()[-20:]):
        text = line.lstrip("#% !").strip()
        if ":" in text:
            key, _, value = text.partition(":")
            try:
                meta[key.strip().lstrip("#").strip().lower()] = float(value)
            except ValueError:
                pass
    return rows, leading, meta


def _written_by_pycorrfit(path: Path) -> bool:
    """Whether a text curve is a PyCorrFit export: its first lines say so."""
    with open(path, "rb") as fh:
        return b"created using PyCorrFit" in fh.read(400)


def curve_reader(path: str | Path) -> tuple[str, str, dict] | None:
    """The experiment, file type and reader settings that read the curve file *path*.

    By the extension a correlator writes, else by the text: a first column of lag times spread
    geometrically over decades is a correlation (FCS); a linear time axis, or a single column of
    counts, is a decay (TCSPC). For a TCSPC text the settings say what the file shows: the lines
    before the data (``skiprows``), whether a time column is there (``x_on``), a ``dt`` and a
    stacked VV/VH channel pair (``is_vv_vh``) its ``# #dt`` / ``# #l1`` lines name. Reads the
    first 64 KiB and the last 4 KiB, never raises; ``None`` when the file says nothing.
    """
    path = Path(path)
    if _suffix(path) == ".pqres":
        try:
            from chisurf.plugins.core.formats.fluorescence.pqres import (
                PQResReader,
                _is_correlation_curve,
            )

            curves = PQResReader(str(path)).get_curves()
            if any(_is_correlation_curve(name, curves) for name in curves):
                return "FCS", "PicoQuant PQRES", {}
            if curves:
                return "TCSPC", "TXT/CSV", {}
        except (OSError, ValueError, struct.error):
            return None
        return None
    known = CURVE_READERS_BY_EXTENSION.get(_suffix(path))
    if known:
        return (*known, {})
    try:
        rows, leading, meta = _text_head(path)
    except OSError:
        return None
    if len(rows) < 8:
        return None
    if _written_by_pycorrfit(path):
        return "FCS", "PyCorrFit", {}  # its lag times are in seconds, those of FCS-CSV in ms
    x = [r[0] for r in rows]
    steps = [b - a for a, b in zip(x, x[1:])]
    if all(v > 0 for v in x) and all(d > 0 for d in steps) and x[-1] / x[0] > 100.0:
        ratios = [b / a for a, b in zip(x, x[1:])]
        if max(steps) > 20.0 * min(steps) and max(ratios) < 3.0:
            return "FCS", "FCS-CSV", {}  # lag times: steps grow with the lag (multi-tau)
    if not all(v >= 0 for v in x):
        return None
    columns = min(len(r) for r in rows)
    settings: dict = {
        "skiprows": leading,
        "x_on": columns >= 2,
        "is_vv_vh": columns == 1 and ("l1" in meta or "l2" in meta),
    }
    if meta.get("dt", 0) > 0:
        settings["dt"] = meta["dt"]
    return "TCSPC", "TXT/CSV", settings  # a time axis, or the counts of a one-column decay


def container_entries(path: str | Path) -> list[tuple[str, str]]:
    """The datasets a measurement container contributes: ``[(kind, address), ...]``.

    One ``("photons", "<path>/<stream>")`` per photon stream, then one ``("bursts",
    "<path>/<run>")`` per burst run, oldest first: the runs a burst search (or a fusion of one)
    wrote, then the burst tables an import wrote (:data:`BURST_RUN_OPERATIONS`).
    """
    from chisurf.plugins.core.formats.address import join_address
    from chisurf.plugins.core.formats.analysis_path import list_runs, split_artifact_name
    from chisurf.plugins.core.formats.fluorescence.burst_tree import TABLE
    from chisurf.plugins.core.formats.pto import Measurement

    path = Path(path)
    entries: list[tuple[str, str]] = []
    with Measurement.open(path, writable=False) as measurement:
        for name in measurement.photon_member_names():
            entries.append(("photons", join_address(path, name)))
        runs = list_runs(path, operation="burst_selection")
        # A burst table an import wrote (a BID selection) is a run too: the burst grain under the
        # burst table's name (``<run>/bursts``).
        for obj in measurement.artifacts():
            operation = measurement.tag(obj.uid, "_mmfdb_operation.operation_type")
            if operation not in BURST_RUN_OPERATIONS or operation == "burst_selection":
                continue
            if measurement.tag(obj.uid, "_mmfdb_artifact.row_grain") != "burst":
                continue
            run, table = split_artifact_name(str(obj.name))
            if table == TABLE and run not in runs:
                runs.append(run)
    for run in runs:
        entries.append(("bursts", join_address(path, run) if run else str(path)))
    return entries
