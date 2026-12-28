"""One measurement, one file — the PTO.MFDB seam.

Analysis output used to be a directory tree whose parts were related only by
filename convention, so the relationship died the moment somebody renamed a
folder. This module writes it instead as one photon container: the instrument
file kept verbatim at the front, every result an artifact beside it, and every
name taken from the mmCIF dictionaries rather than invented here.

The normative rules are in [the PTO.MFDB profile](/specs/pto-mfdb.md). The tag
layer itself -- typed tag lookup, lineage edges, verified payloads, the
artifact/operation/edge description, the writer lock -- is tttrlib's
(``tttrlib.pto_tag``, ``pto_describe``, ``PtoWriteLock``, ...), shared with
ndXplorer, which reads containers without ChiSurf. What this module adds is the
dictionary: every term is checked against it and every write names its
version. A plugin goes through :class:`Measurement` and never touches
``tttrlib.PtoFile`` directly, so no writer has to remember the conventions.

Three things are worth knowing before using it.

**The instrument file is the truth.** It goes in byte-for-byte and is never
decoded into a second copy beside itself — ``tttrlib.TTTR`` reads it in place
out of the container, so a ``.pto`` is the size of the raw data plus the
results, not twice the raw data. :meth:`Measurement.disassemble` puts it back on
disk identical to what went in, and verifies the checksum while doing it.

**Nothing is joined by position.** Every table declares what one of its rows
*is* (:mod:`row_grain`), and a relation between two tables is a declared key,
not an alignment of row counts. This is the whole reason a dwell table and a
fused-burst table can live here at all: they are finer and coarser than the
bursts they relate to, and a format that can only carry one row per burst has
nowhere to put either.

**Re-running an analysis replaces it.** The identity of a run is the hash of its
settings, so recomputing with the same settings rewrites that artifact in place
and changing a setting produces a new one. Nothing accumulates, and parameters
never have to be encoded in a file name.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import os
import re
import threading
import time
import uuid
import warnings
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from chisurf.core.support.paths import from_relative, stamp_is_settled

logger = logging.getLogger(__name__)

__all__ = [
    "CONTAINER_FORMAT",
    "Measurement",
    "queue_writers",
    "PROFILE",
    "PROFILE_READ_VERSION",
    "PROFILE_VERSION",
    "PtoMfdbError",
    "SIDECAR_ONLY_EXTENSIONS",
    "SUFFIX",
    "is_measurement",
]

#: Name of the profile written into every file.
PROFILE = "PTO.MFDB"

#: Version of the profile this module writes.
PROFILE_VERSION = "1.1"

#: Minimum profile version required to read what this module writes. A reader
#: implementing less than this must refuse the file rather than misread it.
PROFILE_READ_VERSION = 1

#: The container underneath the profile.
CONTAINER_FORMAT = "pto"
CONTAINER_FORMAT_VERSION = "1.0"

SUFFIX = ".pto"

#: Block size for streaming digests. Large enough that the syscall overhead
#: disappears, small enough that an 8 GiB payload never lands in memory.
_BLOCK = 1 << 20

# -- mmCIF item names ---------------------------------------------------------
# Tag names ARE dictionary item names. Spelling them once here is what keeps
# thirty writers from inventing thirty dialects.

_ARTIFACT_ID = "_mmfdb_artifact.artifact_id"
_ARTIFACT_KIND = "_mmfdb_artifact.artifact_kind"
_DATA_FORMAT = "_mmfdb_artifact.data_format"
_ROW_GRAIN = "_mmfdb_artifact.row_grain"
_ROW_COUNT = "_mmfdb_artifact.row_count"
_CHECKSUM = "_mmfdb_artifact.checksum"
_CHECKSUM_ALGORITHM = "_mmfdb_artifact.checksum_algorithm"
_SIZE_BYTES = "_mmfdb_artifact.size_bytes"
_MIME_TYPE = "_mmfdb_artifact.mime_type"
_FILE_PATH = "_mmfdb_artifact.file_path"
_IS_SIDECAR = "_mmfdb_artifact.is_sidecar"

_OPERATION_TYPE = "_mmfdb_operation.operation_type"
_ALGORITHM = "_mmfdb_operation.algorithm"
_SETTINGS_JSON = "_mmfdb_operation.settings_json"
_SETTINGS_HASH = "_mmfdb_operation.settings_hash"
_SOFTWARE_PACKAGE = "_mmfdb_operation.software_package"
_SOFTWARE_VERSION = "_mmfdb_operation.software_version"
_DICTIONARY_VERSION = "_mmfdb_operation.dictionary_version"
_DICTIONARY_HASH = "_mmfdb_operation.dictionary_hash"

_RELATIONSHIP_TYPE = "_mmfdb_edge.relationship_type"
_SOURCE_NODE_ID = "_mmfdb_edge.source_node_id"
_SOURCE_ROW_COLUMN = "_mmfdb_edge.source_row_column"
_TARGET_ROW_COLUMN = "_mmfdb_edge.target_row_column"

_COLUMN_NAME = "_mmfdb_column.name"
_COLUMN_UNITS = "_mmfdb_column.units"
_COLUMN_ITEM = "_mmfdb_column.item"
_COLUMN_DESCRIPTION = "_mmfdb_column.description"

_CONTAINER_PROFILE = "_mmfdb_container.profile"
_CONTAINER_PROFILE_VERSION = "_mmfdb_container.profile_version"
_CONTAINER_PROFILE_READ_VERSION = "_mmfdb_container.profile_read_version"
_CONTAINER_FORMAT = "_mmfdb_container.format"
_CONTAINER_FORMAT_VERSION = "_mmfdb_container.format_version"
_CONTAINER_DICTIONARY_VERSION = "_mmfdb_container.dictionary_version"
_CONTAINER_DICTIONARY_HASH = "_mmfdb_container.dictionary_hash"

#: ``data_format`` for a payload written as a tttrlib columnar store.
_DSTORE = "dstore"


#: The plain-text preamble every container carries as its first object.
#:
#: A container is only useful for as long as something can read it. The library
#: that wrote this may not be installed, may not build, or may not exist; the
#: format is EBML and therefore walkable by hand, but only if the reader knows
#: that. So the file says so itself, in ASCII, before anything else in it.
#:
#: Deliberately terse and deliberately not Markdown: it is meant to be read
#: with `strings file.pto | head -40`, or in a hex editor, by someone who has
#: this file and nothing else. It is the first *object*, not the first bytes —
#: the container's two index reserves come before it, so it begins around 16 kB
#: in rather than at zero.
README = """\
PTO.MFDB CONTAINER -- one measurement, one file.
Profile {profile} v{profile_version}; container {container} v{container_version}.

WHAT THIS IS
  An EBML document (RFC 8794), DocType "pto". Same framing as Matroska, and it
  reuses Matroska element IDs where the meaning matches. Every element is
  ID + SIZE + DATA; both ID and SIZE are variable-length integers whose leading
  1-bit gives the byte count. Unknown IDs are skipped by SIZE, so a partial
  reader still walks the whole file.

HOW TO READ IT WITHOUT THIS LIBRARY
  1. EBML header (0x1A45DFA3), then one Segment (0x18538067).
  2. Inside Segment: two SeekHead (0x114D9B74) indexes. The live one is the one
     with the greater PtoGeneration (0x1E54F010) whose CRC-32 verifies. If
     neither does, walk Segment's children in order -- every element carries its
     own size, so the index is an optimisation, not the truth.
  3. Each object is an Attachments (0x1941A469) holding one AttachedFile
     (0x61A7): FileUID 0x46AE, PtoKind 0x1E54F001, PtoEncoding 0x1E54F002,
     FileName 0x466E, FileData 0x465C. The payload is FileData's bytes, verbatim.
  4. Tags (0x1254C367) carry metadata. A Tag targets an object by
     TagAttachmentUID (0x63C6); TagName (0x45A3) is an mmCIF item name and the
     value is one of TagString (0x4487) or PtoTag* (0x1E54F02x).

WHAT THE OBJECTS ARE
  PtoKind says what an object is for; PtoEncoding says how to decode it. Both
  are terms from the MMFDB mmCIF dictionary, not free text.
    readme            this text
    tttr_photon_stream  the instrument file, byte-for-byte as recorded
    sample_metadata   the measurement's mmCIF/flrCIF metadata block
    burst_table, dwell_table, pixel_map, ...  results, encoding "dstore"
  Encoding "dstore" is a columnar table: magic "TTTRSTOR", a 48-byte header
  (version, flags, directory offset+size, file size, FNV-1a of the directory),
  then blobs, then the directory. Columns are contiguous little-endian arrays.
  An instrument file's encoding names the reader for its bytes (ptu, ht3,
  spc-600_256, ...); the bytes are the vendor file unchanged -- write FileData
  to a file and any reader of that format opens it.

RECOVERING THE ORIGINAL DATA
  Find the AttachedFile whose PtoKind is tttr_photon_stream and write its
  FileData to a file. That is the instrument file as recorded, bit for bit; its
  _mmfdb_artifact.checksum tag is the SHA-256 to verify against. Nothing in this
  container is a lossy re-encoding of it.

WHAT IS NOT HERE
  No compression. No encryption. No external references: every byte a reader
  needs is in this file.

Full specification: doc/formats/pto.rst (container) and the PTO.MFDB profile
(this layer) in the ChiSurf knowledge bundle, okf/specs/pto-mfdb.md.
"""

#: The readme sections of a container whose instrument files are external sidecars.
README_SIDECAR = """\
RAW DATA: EXTERNAL FILES
  The instrument files of this measurement are NOT embedded. They lie next to
  this container (paths relative to it): each tttr_photon_stream object
  records the file's relative path (_mmfdb_artifact.file_path, is_sidecar
  'true'), size and SHA-256 (_mmfdb_artifact.checksum); verify a file against
  that checksum before reading it. Calibration folders the analysis used are
  linked the same way.

WHAT IS NOT HERE
  No compression. No encryption. The instrument files themselves (see above).

"""


def readme_text(sidecar: bool = False) -> str:
    """The plain-text preamble of a container; *sidecar*: the instrument files are external,
    and the readme says so instead of promising them inside."""
    readme = README
    if sidecar:
        head, _, rest = readme.partition("RECOVERING THE ORIGINAL DATA")
        _, _, tail = rest.partition("Full specification:")
        readme = head + README_SIDECAR + "Full specification:" + tail
    return readme.format(
        profile=PROFILE,
        profile_version=PROFILE_VERSION,
        container=CONTAINER_FORMAT,
        container_version=CONTAINER_FORMAT_VERSION,
    )


#: Instrument container suffix -> ``_mmfdb_artifact.data_format`` term. A
#: suffix this does not know is carried as ``unknown`` rather than guessed at:
#: the bytes round-trip either way, and a wrong term is worse than no term.
_FORMAT_BY_SUFFIX = {
    ".ptu": "ptu",
    ".ht3": "ht3",
    ".pt3": "pt3",
    ".spc": "spc",
    ".set": "spc",
    ".sm": "tttr",
    ".ttr": "tttr",
    ".h5": "photon_hdf5",
    ".hdf5": "photon_hdf5",
    ".bin": "bin",
    ".tif": "tiff",
    ".tiff": "tiff",
}

#: B&H setup files are companions, never photons: their encoding names no reader.
_SETUP_ENCODING = "bh"


def _format_term(raw: Path) -> str:
    """The ``_mmfdb_artifact.data_format`` term of an instrument file.

    The reader name of :func:`_encoding_for` in the dictionary's spelling
    (lower-case snake case: ``spc-600_256`` is the term ``spc_600_256``), so the
    metadata says as exactly as the encoding which record format the bytes are.
    """
    if raw.suffix.lower() == ".set":
        return _FORMAT_BY_SUFFIX[".set"]
    return _encoding_for(raw).replace("-", "_")


def _spc_container(raw: Path) -> str:
    """The record format of a Becker & Hickl ``.spc``, from the acquisition's ``.set``.

    Four formats share the ``.spc`` suffix and cannot be told apart from the
    records, so the setup file decides: an SPC-6xx/7xx module with an 8-bit ADC
    writes ``spc-600_256``, with a 12-bit ADC ``spc-600_4096``; SPC-1xx/8xx
    modules write ``spc-130``. ``"spc"`` when there is no ``.set`` or it says
    neither. Each is, compared without case, the tttrlib reader of that name;
    :func:`_format_term` spells it as the dictionary term.
    """
    setup = raw.with_suffix(".set")
    if not setup.is_file():
        # B&H writes one .set per acquisition (beside its last file, m_250.set),
        # not one per rollover file: the folder's setup file speaks for all of them.
        others = sorted(raw.parent.glob("*.set"))
        if not others:
            return "spc"
        setup = others[-1]
    head = setup.read_bytes()[:4096].decode("latin-1", "replace")
    module = re.search(r"module SPC-(\d+)", head)
    if module is None:
        return "spc"
    family = module.group(1)[0]
    if family in "67":
        return "spc-600_256" if re.search(r"\b8 bits ADC", head) else "spc-600_4096"
    if family in "18":
        return "spc-130"
    return "spc"


def _encoding_for(raw: Path) -> str:
    """The encoding to store an instrument file under.

    The name of the tttrlib reader (case-insensitively): it picks the decoder
    from the encoding, so the encoding must say exactly which record format the
    bytes are.
    """
    suffix = raw.suffix.lower()
    if suffix == ".spc":
        return _spc_container(raw)
    if suffix == ".set":
        return _SETUP_ENCODING
    return _FORMAT_BY_SUFFIX.get(suffix, "unknown")


#: Suffixes a reader must be handed together with their primary, because the
#: primary is not decodable alone. A Becker & Hickl ``.spc`` keeps half its
#: header in a ``.set`` beside it.
_SIDECAR_SUFFIXES = {".spc": (".set",)}

#: The same map, for callers outside this module that keep a primary and its companions together
#: (a workspace link records an ``.spc``'s ``.set`` beside it).
COMPANION_SUFFIXES = _SIDECAR_SUFFIXES

#: Suffixes that only ever exist *beside* a primary instrument file, never as
#: one on their own -- the flattened set of :data:`_SIDECAR_SUFFIXES`' values.
#: A dropped/selected ``.set`` is never itself something to embed as a
#: measurement: :meth:`Measurement._add_instrument` finds and embeds it
#: automatically (by looking beside its ``.spc``), so callers deciding what
#: counts as "a vendor file" should exclude these rather than double-embed or
#: try to open one as a primary in its own right.
SIDECAR_ONLY_EXTENSIONS: frozenset[str] = frozenset(
    suffix for suffixes in _SIDECAR_SUFFIXES.values() for suffix in suffixes
)


class PtoMfdbError(RuntimeError):
    """A container could not be written or read as the profile requires."""


def _tttrlib() -> Any:
    """Import ``tttrlib`` on first use.

    Kept out of module scope so importing this module does not pull in the
    compiled extension before anything asks for a container.

    Returns
    -------
    module
    """
    import tttrlib

    return tttrlib


def _vocabulary() -> Any:
    """Return the dictionary that defines every term this module writes.

    Both the bundled dictionaries and the export-only one are loaded: the
    container/profile terms describe a *serialisation* and are deliberately
    kept out of the bundled set so that schema reconciliation does not
    materialise a table for them.

    Returns
    -------
    mmfdb.schema.pdbx_metadata.MmcifDictionary
    """
    from chisurf.core.support.vocabulary import dictionary

    return dictionary()  # parsed once per process, cached on disk


_VOCABULARY: Any = None


def _terms(item: str) -> set[str]:
    """Return the enumerated values one dictionary item allows.

    Parameters
    ----------
    item : str
        Full mmCIF item name, e.g. ``"_mmfdb_artifact.artifact_kind"``.

    Returns
    -------
    set of str
    """
    global _VOCABULARY
    if _VOCABULARY is None:
        _VOCABULARY = _vocabulary()
    return set(_VOCABULARY.get_enumerations(item))


def _check_term(value: str, item: str) -> str:
    """Return *value* if the dictionary allows it for *item*, else raise.

    The profile defines no vocabulary of its own, so a term that is not in the
    dictionary is a writer inventing a word. Catching it here means the file is
    never written rather than being written unqueryable.

    Parameters
    ----------
    value : str
        The candidate term.
    item : str
        Full mmCIF item name whose enumeration constrains it.

    Returns
    -------
    str
        ``value``.

    Raises
    ------
    PtoMfdbError
        If the dictionary does not list ``value``.
    """
    allowed = _terms(item)
    if not allowed:
        raise PtoMfdbError(
            f"{item} has no enumeration in the loaded dictionaries; "
            "the vocabulary failed to load, so nothing can be validated"
        )
    if value not in allowed:
        raise PtoMfdbError(
            f"{value!r} is not a value of {item}. Add the term to the MMFDB "
            f"extension dictionary before writing it; the profile invents none."
        )
    return value


def _sha256_of_path(path: Path) -> tuple[str, int]:
    """Digest a file without holding it in memory.

    Parameters
    ----------
    path : Path
        File to read.

    Returns
    -------
    tuple of (str, int)
        Lowercase hexadecimal digest and the size in octets.
    """
    # One container write digests the same raw file more than once (instrument, sidecar record):
    # an unchanged file (same inode, size and modification time) is read once per process.
    settled = False
    try:
        stat = Path(path).stat()
        key = (str(Path(path).resolve()), stat.st_ino, stat.st_size, stat.st_mtime_ns)
        settled = stamp_is_settled(stat)
    except OSError:
        key = None
    if key is not None and key in _DIGESTS:
        return _DIGESTS[key]
    digest = hashlib.sha256()
    size = 0
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(_BLOCK), b""):
            digest.update(block)
            size += len(block)
    result = (digest.hexdigest(), size)
    if key is not None and settled:
        if len(_DIGESTS) > 256:
            _DIGESTS.clear()
        _DIGESTS[key] = result
    return result


#: :func:`_sha256_of_path` by (path, inode, size, mtime).
_DIGESTS: dict[tuple, tuple[str, int]] = {}


def is_measurement(path: str | Path) -> bool:
    """Return whether *path* is a photon container.

    Answers from the file's own header rather than its suffix, and answers
    ``False`` quietly for anything else, including a file that does not exist.

    Parameters
    ----------
    path : str or Path

    Returns
    -------
    bool
    """
    # Asked every frame by a run picker; reading the header cost 0.09 s. The answer holds while
    # the file is the same file.
    try:
        info = os.stat(path)
    except OSError:
        return False
    key = (os.fspath(path), info.st_ino, info.st_size, info.st_mtime_ns)
    answer = _IS_MEASUREMENT.get(key)
    if answer is None:
        try:
            answer = bool(_tttrlib().is_pto_file(str(path)))
        except Exception:
            answer = False
        if len(_IS_MEASUREMENT) > 1024:
            _IS_MEASUREMENT.clear()
        _IS_MEASUREMENT[key] = answer
    return answer


#: :func:`is_measurement` by (path, inode, size, mtime).
_IS_MEASUREMENT: dict[tuple, bool] = {}


def _payload_bytes(store: Any) -> int:
    """Approximate serialised size of a store, for sizing the reserve.

    Approximate on purpose: the exact size is only known after writing, and the
    reserve is a heuristic. Counts each column's buffer; a dictionary-encoded
    text column is counted by its codes, which is what dominates.
    """
    import numpy as np

    total = 0
    for i in range(store.n_columns()):
        column = store[i]
        try:
            # a text column by its codes (a view), never by decoding every label -- that walked
            # 44 k "File Name" strings one by one per burst table written (0.5 s)
            try:
                values = column.codes()
            except (AttributeError, TypeError):
                values = column.numpy()
            total += int(np.asarray(values).nbytes)
        except Exception:
            total += int(store.n_rows()) * 8
    return total


#: Kinds an object may have when it is the measurement the file is *about*.
#:
#: More than one, because not every measurement starts as photons: an ebFRET run
#: starts from binned traces, and calling those a photon stream would be false
#: in the one field a reader consults. Matching a single kind on reopen lost the
#: primary for every such container — so nothing derived from it could name a
#: parent, and its lineage stopped one step short of the data.
_PRIMARY_KINDS = ("tttr_photon_stream", "trace_data", "image_data", "raw_measurement")


def _primary_uid(handle: Any) -> int:
    """Return the UID of the object a container is *about*, or ``0``.

    The **first** object of a primary kind. Order is what makes this
    unambiguous: the profile puts the source first and never rewrites it, so the
    earliest match is the source rather than something derived that happens to
    share a kind — an `image_data` raster written by a later analysis, say.
    """
    for obj in handle.objects():
        if obj.kind in _PRIMARY_KINDS:
            return obj.uid
    return 0


def _follow_link(folder: Path, link: Path) -> Path:
    """The file a relative sidecar *link* recorded in *folder* names.

    The link was made from one spelling of the folder and may be read through another: on macOS
    ``/var`` and ``/tmp`` are symlinks into ``/private``, so ``../..`` steps counted from
    ``/var/folders/...`` land one level off when taken from ``/private/var/folders/...`` -- and
    ``Path.resolve`` follows the symlink before the ``..`` steps, landing off as well. Every
    spelling is tried, lexically and resolved; the first that exists wins.
    """
    folders = [Path(folder)]
    real = Path(os.path.realpath(folder))
    if real != folders[0]:
        folders.append(real)
    text = str(folder)
    if text.startswith("/private/"):
        folders.append(Path(text[len("/private") :]))
    candidates = []
    for base in folders:
        named = from_relative(base, str(link))
        candidates.append(Path(os.path.normpath(named)))
        candidates.append(named.resolve())
    return next((c for c in candidates if c.exists()), candidates[0])


def _holder_pid(message: str) -> int | None:
    """The pid a ``PtoLockedError`` names as the container's writer (``None``: none named)."""
    match = re.search(r"pid (\d+)", message)
    return int(match.group(1)) if match else None


def _own_pids() -> set[int]:
    """This process and its child processes (the analyses' worker pool)."""
    import multiprocessing

    return {os.getpid(), *(p.pid for p in multiprocessing.active_children() if p.pid is not None)}


#: What tttrlib says of a container that another handle has open for writing.
_BUSY = "open for writing elsewhere"

#: How long a writable open waits for a writer of this program (another thread, a worker process),
#: and how long one other program may hold the container without a break before it is reported.
OWN_WRITER_S = 120.0
FOREIGN_WRITER_S = 3.0


def _holding(path: str | Path) -> tuple[int, int] | None:
    """What tells one hold of the writer lock of *path* from the next: its lock file is a new one."""
    try:
        info = os.stat(f"{path}{_tttrlib().PtoWriteLock.SUFFIX}")
    except (OSError, AttributeError):
        return None
    return info.st_ino, info.st_mtime_ns


#: Per thread: how long a writable open waits for another writer (:func:`queue_writers`).
_WRITER_QUEUE = threading.local()


@contextlib.contextmanager
def queue_writers(timeout: float = 60.0):
    """Within this block, a writable open of this thread waits for another writer of the same
    container (thread or process) for up to *timeout* seconds instead of being refused.

    For background analyses that write into the containers of one burst run at the same time
    (Burst Analysis runs the burst variance, 2CDE and the background estimate in the background):
    refused outright, the later one lost its result.
    """
    previous = getattr(_WRITER_QUEUE, "timeout", 0.0)
    _WRITER_QUEUE.timeout = float(timeout)
    try:
        yield
    finally:
        _WRITER_QUEUE.timeout = previous


class Measurement:
    """One measurement: the instrument data, and everything computed from it.

    Use as a context manager — the container commits on a clean exit and is
    left untouched on an exception, because nothing in PTO is visible before a
    commit.

    Examples
    --------
    >>> with Measurement.create("m000.ptu") as m:            # doctest: +SKIP
    ...     photons = m.instrument_uid
    ...     m.put_table(
    ...         "bursts", bursts_frame,
    ...         artifact_kind="burst_table",
    ...         operation_type="burst_selection",
    ...         row_grain="burst",
    ...         parameters={"min_photons": 60},
    ...         derived_from=photons,
    ...     )
    """

    def __init__(self, handle: Any, path: Path, *, writable: bool = True) -> None:
        self._f = handle
        self._path = Path(path)
        self._writable = bool(writable)
        self._instrument_uid = 0
        #: Writer lock (``tttrlib.PtoWriteLock``), when this handle holds one:
        #: one writer per container across processes, failing at once with who
        #: holds it rather than waiting.
        self._lock = None
        #: The name a new container is written under until its first commit (:meth:`_start`).
        self._draft: Path | None = None

    # -- construction ---------------------------------------------------------

    @classmethod
    def create(
        cls,
        raw_path: str | Path | Sequence[str | Path],
        *,
        out_dir: str | Path | None = None,
        path: str | Path | None = None,
        title: str = "",
        artifact_kind: str = "tttr_photon_stream",
        raw_data: str = "embed",
        as_sidecar: bool = False,
        or_open: bool = False,
    ) -> Measurement:
        """Start a container from one or more instrument files.

        The container appears under its name with the first commit, complete. Until then a
        reader finds what was there before, and an exception leaves that as it was.

        Each instrument file is copied in **verbatim** (or referenced as a
        sidecar when *as_sidecar* is True or *raw_data* is ``"sidecar"``) and
        is never rewritten afterwards, so its offset is stable for the life of
        the container and no recomputation can disturb it. The originals on disk
        are left alone.

        Parameters
        ----------
        raw_path : str or Path, or a sequence of them
            The instrument file (``.ptu``, ``.spc``, ``.ht3``, ...). A
            measurement split across several vendor files — a long
            acquisition rolled over into `m000.spc`, `m001.spc`, ... — is
            given as a sequence and embedded **all into the same container**,
            in lexical order by file name; that order is what makes "one
            measurement, one file" true for a split recording instead of
            producing one container per file. Order is fixed here rather than
            left to caller iteration order, which a directory listing or a
            drag-and-drop does not guarantee. A ``.spc``'s ``.set`` sidecar
            is picked up automatically per file (see
            :meth:`_add_instrument`) and must not be passed explicitly.
        out_dir : str or Path, optional
            Directory for the container. Defaults to beside the first
            (lexically) instrument file, which is wrong for read-only source
            media and right everywhere else.
        path : str or Path, optional
            The container itself, for one that is not named after its first
            instrument file (an export, an import). Creating the default name
            and renaming it would empty the container the measurement already
            has in that folder. Used instead of *out_dir*. Whatever is there
            is written over.
        title : str, optional
            Human title. Defaults to the first instrument file's stem.
        artifact_kind : str, optional
            What each source *is*, as an ``_mmfdb_artifact.artifact_kind`` term.
            Defaults to a photon stream, which is what nearly every
            measurement here starts as — but not all of them: an ebFRET run
            starts from binned traces, and calling those a photon stream
            would be a statement about the file that is simply false, in the
            one field a reader consults to decide how to open it.
        raw_data : {"embed", "sidecar"}, optional
            ``"embed"`` (default) copies each instrument file in verbatim —
            the container stands alone. ``"sidecar"`` writes an
            container that references the external raw file(s) beside it:
            the raw bytes stay in their file beside the container, and what
            goes in is an AttachedFile of size 0 with the relative link in
            ``_mmfdb_artifact.file_path`` and ``_mmfdb_artifact.is_sidecar = 'true'``.
        as_sidecar : bool, optional
            Convenience alias for ``raw_data="sidecar"``. When True, creates an
            external raw file sidecar container.
        or_open : bool, optional
            Another thread or process may be making the same container: wait for it and open
            what it made, instead of writing over it.

        Returns
        -------
        Measurement

        Raises
        ------
        PtoMfdbError
            If no instrument file is given, one does not exist, or the
            container cannot be created.
        """
        raw_paths = (
            [Path(raw_path)]
            if isinstance(raw_path, (str, Path))
            else sorted((Path(p) for p in raw_path), key=lambda p: p.name)
        )
        if not raw_paths:
            raise PtoMfdbError("create() needs at least one instrument file")
        for raw in raw_paths:
            if not raw.exists():
                raise PtoMfdbError(f"no such instrument file: {raw}")

        first = raw_paths[0]
        if path is not None:
            target = Path(path)
        else:
            target_dir = Path(out_dir) if out_dir is not None else first.parent
            target = target_dir / (first.stem + SUFFIX)
        # The index is reserved once, at create, and never grows. Every raw
        # file becomes an object (plus its settings sidecar) and analysis
        # tables follow, so a long rolled-over acquisition with hundreds of
        # files needs room for all of them up front: an index that fills
        # fails the commit. ptolib sizes the reserve from the object count.
        max_objects = 4 * len(raw_paths) + 64
        self = cls._start(target, title or first.stem, max_objects, or_open=or_open)
        if self._draft is None:
            return self
        try:
            self._fill(raw_paths, artifact_kind, (raw_data == "sidecar") or bool(as_sidecar))
        except BaseException:
            self.close()
            raise
        return self

    def _fill(self, raw_paths: Sequence[Path], artifact_kind: str, use_sidecar: bool) -> None:
        """What a new container starts with: its readme and the instrument files."""
        self._add_readme(sidecar=use_sidecar)
        if use_sidecar:
            self._record_sidecar_raw(raw_paths, artifact_kind)
        self._instrument_uid = self._add_instrument(
            raw_paths[0], artifact_kind, as_sidecar=use_sidecar
        )
        for raw in raw_paths[1:]:
            self._add_instrument(raw, artifact_kind, as_sidecar=use_sidecar)

    @classmethod
    def _start(
        cls, target: Path, title: str, max_objects: int | None = None, *, or_open: bool = False
    ) -> Measurement:
        """A new, empty container for *target*, under another name until its first commit.

        Written under its own name, a container that was just being made was read as one without
        photons, or with a part of them, and nothing said so.
        """
        target.parent.mkdir(parents=True, exist_ok=True)
        lock, wait, _ = cls._writer_lock(target)
        # Asked under the lock: another writer may have made it since the caller looked, and be done.
        if or_open and is_measurement(target):
            return cls._open_writable(target, lock, wait)
        real = Path(os.path.realpath(target))  # beside the file itself where *target* is a link
        draft = real.with_name(f".{real.name}.new")
        handle = _tttrlib().PtoFile()
        reserve = () if max_objects is None else (max_objects,)
        if not handle.create(str(draft), title, *reserve):
            error = handle.error()
            lock.release()
            raise PtoMfdbError(f"could not create {target}: {error}")
        handle.set_writing_app(_writing_app())
        self = cls(handle, target)
        self._lock, self._draft = lock, draft
        self._stamp_versions()
        return self

    @classmethod
    def create_empty(cls, path: str | Path, *, title: str = "") -> Measurement:
        """Start a container with no instrument file in it.

        For the results that genuinely have no measurement behind them: a curve
        typed in or computed from a model, a simulated decay, a fit exported on
        its own. Everything else should go through :meth:`create`, so the
        photons the results came from are in the same file as the results.

        Parameters
        ----------
        path : str or Path
            The container to create.
        title : str, optional
            Human title. Defaults to the file's stem.

        Returns
        -------
        Measurement

        Raises
        ------
        PtoMfdbError
            If the container cannot be created.
        """
        target = Path(path)
        self = cls._start(target, title or target.stem)
        self._add_readme()
        return self

    @classmethod
    def open(cls, path: str | Path, *, writable: bool = False) -> Measurement:
        """Open an existing container.

        Parameters
        ----------
        path : str or Path
        writable : bool, optional
            Open for writing. A read-only handle refuses every mutation rather
            than failing partway through one.

        Returns
        -------
        Measurement

        Raises
        ------
        PtoMfdbError
            If the file is not a container, or cannot be opened.
        """
        if writable:
            lock, wait, _ = cls._writer_lock(path)
            return cls._open_writable(path, lock, wait)
        handle = _tttrlib().PtoFile()
        if not handle.open(str(path), False):
            # A reader takes no lock, so it can meet a writer of another thread or process half
            # way through a commit and read the file as damaged. Wait for that writer (its lock)
            # and read again; a file that still cannot be opened is what the error says it is.
            handle = cls.open_after_writer(path)
        elif handle.n_objects() and not len(handle.tags()):
            # A commit takes the old tags away before it writes the new ones. A reader that
            # opens the file in between finds the objects and nothing about them: no burst
            # table, no results beside the bursts. Read again after that commit.
            handle = cls._after_commit(path, handle)
        self = cls(handle, Path(path), writable=False)
        self._instrument_uid = _primary_uid(handle)
        return self

    @classmethod
    def _writer_lock(cls, path: str | Path) -> tuple[Any, float, bool]:
        """The writer lock of *path*, held; how long to wait for another writer; whether it had to.

        Raises
        ------
        PtoMfdbError
            If another program goes on writing the container.
        """
        lock = _tttrlib().PtoWriteLock(str(path))
        wait = float(getattr(_WRITER_QUEUE, "timeout", 0.0) or 0.0)
        try:
            lock.acquire()
            return lock, wait, False
        except _tttrlib().PtoLockedError:
            pass
        # This program is writing (another thread, or a worker process of its own): take turns.
        # Another program that keeps the container open is reported soon (a script that hung).
        foreign = None if wait > 0.0 else FOREIGN_WRITER_S
        wait = wait if wait > 0.0 else OWN_WRITER_S
        cls._acquire_waiting(lock, path, wait, foreign=foreign)
        return lock, wait, True

    @staticmethod
    def _writable_handle(path: str | Path, wait: float) -> Any:
        """tttrlib's handle of *path* for writing; its lock is held by the caller.

        The lock is a file beside the container that its holder unlocks and then removes: of three
        writers, two can hold one each for a moment. The container itself lets only one in, so the
        other one goes on waiting here, *wait* seconds.
        """
        handle = _tttrlib().PtoFile()
        deadline = time.monotonic() + wait
        while not handle.open(str(path), True):
            if _BUSY not in handle.error() or time.monotonic() >= deadline:
                raise PtoMfdbError(f"could not open {path}: {handle.error()}")
            time.sleep(0.05)
        return handle

    @classmethod
    def _open_writable(cls, path: str | Path, lock: Any, wait: float) -> Measurement:
        """*path* open for writing under its *lock*, which the measurement then holds."""
        try:
            handle = cls._writable_handle(path, wait)
        except PtoMfdbError:
            lock.release()
            raise
        self = cls(handle, Path(path))
        self._lock = lock
        self._instrument_uid = _primary_uid(handle)
        return self

    @staticmethod
    def _acquire_waiting(
        lock: Any, path: str | Path, timeout: float, *, foreign: float | None = None
    ) -> None:
        """Take the writer *lock* of *path*, waiting for the writer that holds it.

        Parameters
        ----------
        lock : tttrlib.PtoWriteLock
        path : str or Path
            The container.
        timeout : float
            Seconds after which no writer is waited for any longer.
        foreign : float, optional
            Seconds one hold of a process that is not known to be this program may last. The time
            begins again with each new hold: a program that writes many small results is not a
            program that hangs. A refusal can also name no process at all, as long as the holder
            has not written its number into the lock file yet.

        Raises
        ------
        PtoMfdbError
            If the container is still held then. The message names the holder.
        """
        tt = _tttrlib()
        start = since = time.monotonic()
        held = _holding(path)
        while True:
            try:
                lock.acquire()
                return
            except tt.PtoLockedError as exc:
                now = time.monotonic()
                if (holding := _holding(path)) != held:
                    held, since = holding, now
                if now - start > timeout or (
                    foreign is not None
                    and now - since > foreign
                    and _holder_pid(str(exc)) not in _own_pids()
                ):
                    raise PtoMfdbError(str(exc)) from None
                time.sleep(0.05)

    @staticmethod
    def open_after_writer(path: str | Path, timeout: float = 30.0):
        """A read-only handle of *path*, opened once no writer holds the container's lock.

        Raises
        ------
        PtoMfdbError
            If the file still cannot be opened, or a writer holds it past *timeout* seconds.
        """
        tt = _tttrlib()
        deadline = time.monotonic() + timeout
        while True:
            lock = tt.PtoWriteLock(str(path))
            try:
                lock.acquire()
            except tt.PtoLockedError:
                if time.monotonic() > deadline:
                    raise PtoMfdbError(
                        f"could not open {path}: a writer held it for {timeout:g} s"
                    ) from None
                time.sleep(0.05)
                continue
            try:  # opened under the lock: no writer can start a commit half way through the open
                handle = tt.PtoFile()
                if handle.open(str(path), False):
                    return handle
            finally:
                lock.release()
            raise PtoMfdbError(f"could not open {path}: {handle.error()}")

    @classmethod
    def _after_commit(cls, path: str | Path, handle: Any, timeout: float = 10.0) -> Any:
        """The container at *path* once it has tags; *handle* was opened when it had none.

        A writer can go on for minutes after the commit, so its lock alone does not say when the
        tags are back. A container that nobody writes, or that stays without tags for *timeout*
        seconds, is read as it is.
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            again = None
            with contextlib.suppress(PtoMfdbError):
                again = cls.open_after_writer(path, timeout=0.0)
            if again is None:  # the writer goes on
                between = _tttrlib().PtoFile()
                if between.open(str(path), False) and len(between.tags()):
                    again = between
            if again is not None:
                handle.close()
                return again
        return handle

    def __enter__(self) -> Measurement:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        # A read-only handle has nothing to commit, and asking it to would
        # turn an ordinary read into an error on the way out of the block.
        try:
            if exc_type is None and self._writable:
                self._commit()
                if self._draft is not None:
                    self._publish(self._draft)
            self.close()
        finally:
            self._release_lock()

    def _release_lock(self) -> None:
        """Drop the writer lock, if this handle holds one."""
        lock = getattr(self, "_lock", None)
        if lock is not None:
            self._lock = None
            lock.release()

    # -- identity -------------------------------------------------------------

    @property
    def path(self) -> Path:
        """Path of the container on disk."""
        return self._path

    @property
    def instrument_uid(self) -> int:
        """UID of the instrument object, or ``0`` if the file has none."""
        return self._instrument_uid

    @property
    def instrument_uids(self) -> list[int]:
        """UIDs of *every* instrument object, in the order they were written.

        A measurement split across ten vendor files is one container holding ten
        photon streams, and an analysis reading the container reads all of them
        — so a result derived from it has ten parents, not one.
        :attr:`instrument_uid` names only the first, which is the right answer
        for "which stream is this container about" and the wrong one for "what
        was this computed from".

        Returns
        -------
        list of int
            Empty when the container has no instrument object at all.
        """
        return [obj.uid for obj in self._f.objects() if obj.kind in _PRIMARY_KINDS]

    def photon_member_names(self) -> list[str]:
        """Names of the photon streams in this container, in write order (one address each).

        Returns
        -------
        list of str
            ``measurement.pto/<name>`` opens each (:meth:`source`).
        """
        return [str(obj.name) for obj in self._f.objects() if obj.kind == "tttr_photon_stream"]

    def source(self, member: str = "") -> str:
        """Return a spec that opens the photon data, for ``open_tttr``.

        Parameters
        ----------
        member : str, optional
            Name of a specific embedded instrument file. Omit when there is
            only one, which is the usual case.

        Returns
        -------
        str
            The container's address, ``"<path>"``, or its member's,
            ``"<path>/<member>"`` (:mod:`chisurf.plugins.core.formats.address`).
        """
        from chisurf.plugins.core.formats.address import join_address

        return join_address(self._path, member) if member else str(self._path)

    def is_sidecar(self, ref: int | str = 0) -> bool:
        """Return whether an object (by default the primary instrument) is an external sidecar.

        Parameters
        ----------
        ref : int or str, optional
            Object UID or name. Defaults to the primary instrument object.

        Returns
        -------
        bool
        """
        uid = self._resolve(ref) if ref else self._instrument_uid
        if not uid:
            return False
        tag_val = str(self.tag(uid, _IS_SIDECAR, "")).lower()
        if tag_val in ("true", "1", "yes"):
            return True
        try:
            obj = self._f.object(uid)
            if obj is not None and getattr(obj, "size", 0) == 0:
                if self.external_path(uid) is not None:
                    return True
        except Exception:
            pass
        return False

    def external_path(self, ref: int | str = 0) -> Path | None:
        """Return the resolved filesystem path for an external sidecar file, or ``None``.

        Parameters
        ----------
        ref : int or str, optional
            Object UID or name. Defaults to the primary instrument object.

        Returns
        -------
        Path or None
        """
        uid = self._resolve(ref) if ref else self._instrument_uid
        if not uid:
            return None
        tag_val = str(self.tag(uid, _IS_SIDECAR, "")).lower()
        is_sc = tag_val in ("true", "1", "yes")
        if not is_sc:
            try:
                obj = self._f.object(uid)
                is_sc = obj is not None and getattr(obj, "size", 0) == 0
            except Exception:
                pass
        if not is_sc:
            return None
        resolved = None
        try:
            ext = getattr(self._f, "external_payload_path", None)
            if callable(ext):
                p_str = ext(uid)
                if p_str:
                    resolved = Path(p_str)
        except Exception:
            pass
        if resolved is not None and resolved.exists():
            return resolved
        # tttrlib resolves a link against the container's real path, which on macOS is one
        # folder deeper than the path the link was made from (/var -> /private/var): the
        # result can miss the file (/private/private/tmp/...). The link ChiSurf recorded
        # itself is read the way it was written.
        tag_path = self.tag(uid, _FILE_PATH, "")
        if tag_path:
            p = Path(tag_path)
            if not p.is_absolute():
                p = _follow_link(self._path.parent, p)
            return p
        return resolved

    # -- writing --------------------------------------------------------------

    def add_instrument(
        self,
        raw_path: str | Path,
        artifact_kind: str = "tttr_photon_stream",
        *,
        as_sidecar: bool = False,
    ) -> int:
        """Add an instrument file verbatim or as an external sidecar.

        Parameters
        ----------
        raw_path : str or Path
            The instrument file.
        artifact_kind : str, optional
            The artifact kind, default "tttr_photon_stream".
        as_sidecar : bool, optional
            Whether to record as an external sidecar reference.

        Returns
        -------
        int
            The object UID.
        """
        self._require_writable()
        raw = Path(raw_path)
        if not raw.exists():
            raise PtoMfdbError(f"no such instrument file: {raw}")
        uid = self._add_instrument(raw, artifact_kind, as_sidecar=as_sidecar)
        if not self._instrument_uid:
            self._instrument_uid = uid
        return uid

    def put_table(
        self,
        name: str,
        table: Any,
        *,
        artifact_kind: str,
        operation_type: str,
        row_grain: str,
        algorithm: str = "",
        parameters: Mapping[str, Any] | None = None,
        derived_from: int | Sequence[int] | None = None,
        relationship_type: str = "derived_from",
        source_row_column: str = "",
        target_row_column: str = "",
        units: Mapping[str, str] | None = None,
        items: Mapping[str, str] | None = None,
        reserve: int | None = None,
    ) -> int:
        """Write a table, replacing any earlier run with the same settings.

        Runs of one analysis with *other* settings are kept beside each other under the same
        name, in the order they were written: the last one is the newest, and the one a reader
        takes when asked by name.

        Parameters
        ----------
        name : str
            Label for the object. Labels need not be unique; identity is the
            artifact id.
        table : tttrlib.DataStore, mapping of str to array-like, or sequence of row mappings
            The data. Anything that is not already a store is converted through
            :func:`chisurf.core.datastore.as_store`.
        artifact_kind : str
            A ``_mmfdb_artifact.artifact_kind`` term.
        operation_type : str
            A ``_mmfdb_operation.operation_type`` term.
        row_grain : str
            A ``_mmfdb_artifact.row_grain`` term — what one row *is*.
        algorithm : str, optional
            An ``_mmfdb_operation.algorithm`` term — *which* estimator produced
            this, where ``operation_type`` says only what kind of thing it is.
            The type is deliberately coarse because it is the join key: every
            per-burst lifetime is ``burst_lifetime_fitting``, so a reader finds
            them all without knowing how any of them worked. That is exactly
            wrong for the reader who does care — an MLE lifetime, a phasor
            lifetime and a moment-derived one have different bias and must not
            be pooled — so the estimator is recorded separately.
            Omitted means *unrecorded*, never "the usual one".
        parameters : mapping, optional
            The analysis settings. Their hash is the identity of the run.
        derived_from : int or sequence of int, optional
            Parent object UIDs. Several are allowed: a fused burst genuinely
            has more than one parent.
        source_row_column, target_row_column : str, optional
            Columns the parent and this table join on. Supply them whenever the
            grains differ, so the relation is declared rather than inferred
            from row counts.
        units : mapping, optional
            ``{column: unit}`` using ``_mmfdb_column.units`` terms — what makes
            a number in the table mean something without the reader having to
            know the naming convention it was written under.
        items : mapping, optional
            ``{column: mmCIF item name}``, so a table can be projected onto the
            dictionary rather than matched by name.
        reserve : int, optional
            Bytes of slack left after the payload so a later, slightly larger
            run can be written in place. Defaults to a quarter of the payload.

        Returns
        -------
        int
            The object UID.
        """
        self._require_writable()
        _check_term(artifact_kind, _ARTIFACT_KIND)
        _check_term(operation_type, _OPERATION_TYPE)
        _check_term(row_grain, _ROW_GRAIN)
        if algorithm:
            _check_term(algorithm, _ALGORITHM)

        store = self._as_store(table)
        self._describe_columns(store, units, items)
        run = _tttrlib().pto_settings_hash(parameters)

        existing = self._find_run(operation_type, run, artifact_kind, name)
        tttrlib = _tttrlib()
        if existing and self._is_newest(existing, name):
            if not tttrlib.pto_update_store(self._f, existing, store):
                raise PtoMfdbError(f"could not update {name}: {self._f.error()}")
            uid = existing
            if not self._is_newest(uid, name):  # it grew and went into a gap further in front
                uid = self._rewrite_as_newest(uid, artifact_kind, name, store, reserve)
        elif existing:
            # Settings A, then B, then A again: rewritten in place, A would stay before B and
            # every reader would take B for the newest result.
            uid = self._rewrite_as_newest(existing, artifact_kind, name, store, reserve)
        else:
            # A quarter of the payload, which is what the docstring has always
            # said. The code said `rows * 64` -- 64 bytes of slack per row, on
            # the assumption that a row is about that wide. A burst row is; a
            # curve row is four float64, so a 4096-point decay got 256 KiB of
            # slack around a 128 KiB payload and the container came out three
            # times the size of the numbers in it.
            #
            # A fraction of the payload is the honest rule: slack exists so a
            # slightly larger *re-run* fits where the old one was, and "slightly
            # larger" is proportional to the result, not to its row count.
            uid = self._add_store(artifact_kind, name, store, reserve)

        self._describe(
            uid,
            data_format=_DSTORE,
            row_grain=row_grain,
            operation_type=operation_type,
            algorithm=algorithm,
            parameters=parameters,
            run=run,
            derived_from=derived_from,
            relationship_type=relationship_type,
            source_row_column=source_row_column,
            target_row_column=target_row_column,
        )
        return uid

    #: The columns a curve is stored as, in order.
    #:
    #: One shape for every curve ChiSurf handles — a TCSPC decay, an FCS
    #: correlation, an anisotropy, an IRF, a residual, a model. They differ in
    #: what the axes *mean*, which is what the units and the artifact kind say;
    #: they do not differ in being a curve, and giving each its own file format
    #: is what produced five ChiSurf-authored ways to write the same five
    #: arrays.
    CURVE_COLUMNS = ("x", "y", "ex", "ey", "mask")

    def put_curve(
        self,
        name: str,
        x: Any,
        y: Any,
        *,
        artifact_kind: str,
        operation_type: str,
        ex: Any = None,
        ey: Any = None,
        mask: Any = None,
        x_units: str = "",
        y_units: str = "",
        parameters: Mapping[str, Any] | None = None,
        derived_from: int | Sequence[int] | None = None,
        reserve: int | None = None,
    ) -> int:
        """Write a curve — a decay, a correlation, an anisotropy, an IRF.

        A curve is a table at ``curve_point`` grain, so it needs no machinery of
        its own: it is stored, replaced, described and read back exactly like
        every other result, and the axes carry their units the same way every
        other column does.

        That is the point of putting it here. A curve is the second most common
        thing ChiSurf handles after photons, and it had **no canonical form** —
        `DataCurve.save` chose between CSV and YAML, `save_xy` wrote a third
        shape, `write_vv_vh` a fourth, and the FCS writers a fifth. Five ways to
        write the same five arrays, none of which could say what the x axis was
        in.

        Parameters
        ----------
        name : str
            Label for the object. Must be distinct from the other objects this
            run writes.
        x, y : array_like
            The curve.
        artifact_kind : str
            An ``_mmfdb_artifact.artifact_kind`` term — ``tcspc_decay``,
            ``fcs_correlation``, ``anisotropy_curve``, ``irf_curve``,
            ``model_curve``, ``residual``…
        operation_type : str
            An ``_mmfdb_operation.operation_type`` term.
        ex, ey : array_like, optional
            Uncertainties. Omitted rather than written as zeros: a zero
            uncertainty is a claim, and "not measured" is a different one.
        mask : array_like, optional
            Which points are used. Written when given, because *which points a
            fit ignored* is part of the result and is exactly what a bare
            two-column export loses.
        x_units, y_units : str, optional
            ``_mmfdb_column.units`` terms. An FCS lag axis is milliseconds and a
            TCSPC axis is nanoseconds; nothing about the numbers says which, and
            reading the wrong one is not an error that shows up as an error.
        parameters : mapping, optional
            Settings. Their hash is the identity of the run.
        derived_from : int or sequence of int, optional
        reserve : int, optional

        Returns
        -------
        int
            The object UID.
        """
        import numpy as np

        from chisurf.core.datastore import store_from_arrays

        columns: dict[str, Any] = {
            "x": np.asarray(x, dtype=float).ravel(),
            "y": np.asarray(y, dtype=float).ravel(),
        }
        for key, values in (("ex", ex), ("ey", ey), ("mask", mask)):
            if values is None:
                continue
            columns[key] = np.asarray(values, dtype=float).ravel()

        lengths = {len(v) for v in columns.values()}
        if len(lengths) > 1:
            raise PtoMfdbError(
                f"the curve's columns have different lengths ({sorted(lengths)}); "
                "a curve is one table, not several arrays that happen to be "
                "written together"
            )

        return self.put_table(
            name,
            store_from_arrays(columns),
            artifact_kind=artifact_kind,
            operation_type=operation_type,
            row_grain="curve_point",
            parameters=parameters,
            derived_from=derived_from,
            units={k: v for k, v in (("x", x_units), ("y", y_units)) if v},
            reserve=reserve,
        )

    def get_curve(self, ref: int | str) -> dict:
        """Read a curve back, with its axes' units.

        Parameters
        ----------
        ref : int or str
            Object UID, or a name to look up.

        Returns
        -------
        dict
            ``{"x", "y"}`` always; ``"ex"``, ``"ey"``, ``"mask"`` when they were
            written; and ``"x_units"``, ``"y_units"`` — empty when the unit is
            *unknown*, which is not the same as dimensionless.
        """
        from chisurf.core.datastore import column_names, numeric_column

        store = self.get_store(ref)
        present = set(column_names(store))
        out: dict = {
            key: numeric_column(store, key) for key in self.CURVE_COLUMNS if key in present
        }
        out["x_units"] = self.column_units(store, "x")
        out["y_units"] = self.column_units(store, "y")
        return out

    def put_metadata(
        self,
        metadata: Mapping[str, Mapping[str, Any]] | str,
        *,
        name: str = "metadata",
    ) -> int:
        """Record what the measurement *is*, beside what was done to it.

        Provenance says a burst table came from a photon stream by a burst
        search. It does not say which sample, which dyes, which buffer, which
        instrument — and a file that cannot answer those is not a record of a
        measurement, it is a record of a computation.

        The metadata is written as an mmCIF block, so it is the same vocabulary
        the rest of the container uses and the same one a deposition wants. It
        is carried whole rather than flattened into tags: a category with
        several rows — two probes, three detector channels — is a loop, and tags
        are name/value pairs.

        Nothing is invented or inferred. A caller that has no sample metadata
        passes none, and the container simply has no such object; an empty block
        would claim the measurement was described when it was not.

        Parameters
        ----------
        metadata : mapping or str
            Either ``{category: {item: value}}`` — for example
            ``{"flr_sample": {"sample_description": "Cy3B-Cy5 dsDNA"}}`` — with a
            list of such rows for a category with several (a loop), or a
            ready-made mmCIF text block, which is written as it is.
        name : str, optional
            Label for the object.

        Returns
        -------
        int
            The object UID.

        Raises
        ------
        PtoMfdbError
            If a category or item is not in the loaded dictionaries. The point
            of using mmCIF here is that the words mean something; an undeclared
            one would be prose in a field that looks structured.
        """
        self._require_writable()
        text = metadata if isinstance(metadata, str) else _metadata_to_cif(metadata)
        payload = text.encode("utf-8")
        uid = self._add_bytes("sample_metadata", "cif", name, payload)
        self._describe(
            uid,
            data_format="cif",
            checksum=hashlib.sha256(payload).hexdigest(),
            size_bytes=len(payload),
            mime_type="chemical/x-cif",
        )
        return uid

    def set_profile(self, profile: str, version: int = 1) -> None:
        """Name the container's profile (root tags ``chisurf.profile`` and
        ``chisurf.profile_version``): what the data type register sorts it by."""
        self._require_writable()
        self._text(0, "chisurf.profile", profile)
        self._text(0, "chisurf.profile_version", str(int(version)))

    def metadata_categories(self) -> dict[str, list[dict[str, str]]]:
        """The metadata block read back as ``{category: [row, ...]}``.

        Every category is a list of rows, one row for a plain category; values
        are the text as written (``.`` and ``?`` read as ``""``). Only the
        subset of mmCIF :meth:`put_metadata` writes is read.
        """
        return _cif_to_metadata(self.metadata())

    def metadata(self) -> str:
        """Return the measurement's mmCIF metadata block, or ``""``.

        Returns
        -------
        str
            The block as written, of several the one written last. Empty when
            the container carries none, which means the measurement was never
            described — not that it has no sample.
        """
        for obj in reversed(self._f.objects()):
            if obj.kind == "sample_metadata":
                return bytes(self._f.read(obj.uid)).decode("utf-8", "replace")
        return ""

    def put_blob(
        self,
        name: str,
        data: bytes,
        *,
        artifact_kind: str,
        data_format: str,
        operation_type: str = "",
        parameters: Mapping[str, Any] | None = None,
        derived_from: int | Sequence[int] | None = None,
        mime_type: str = "",
    ) -> int:
        """Write an opaque payload — an image, a document, a vendor file.

        Parameters
        ----------
        name : str
        data : bytes
        artifact_kind : str
            A ``_mmfdb_artifact.artifact_kind`` term.
        data_format : str
            A ``_mmfdb_artifact.data_format`` term.
        operation_type : str, optional
            A ``_mmfdb_operation.operation_type`` term, when the payload is a
            result rather than something carried along.
        parameters : mapping, optional
        derived_from : int or sequence of int, optional
        mime_type : str, optional

        Returns
        -------
        int
            The object UID.
        """
        self._require_writable()
        _check_term(artifact_kind, _ARTIFACT_KIND)
        _check_term(data_format, _DATA_FORMAT)
        if operation_type:
            _check_term(operation_type, _OPERATION_TYPE)

        payload = bytes(data)
        uid = self._add_bytes(artifact_kind, data_format, name, payload)

        self._describe(
            uid,
            data_format=data_format,
            checksum=hashlib.sha256(payload).hexdigest(),
            size_bytes=len(payload),
            operation_type=operation_type,
            parameters=parameters,
            run=_tttrlib().pto_settings_hash(parameters) if operation_type else "",
            derived_from=derived_from,
            mime_type=mime_type,
        )
        return uid

    # -- reading --------------------------------------------------------------

    def artifacts(
        self,
        *,
        artifact_kind: str = "",
        operation_type: str = "",
    ) -> list[Any]:
        """List the objects in the container, optionally filtered.

        Parameters
        ----------
        artifact_kind : str, optional
        operation_type : str, optional

        Returns
        -------
        list of tttrlib.PtoObject
            In the order they were written.
        """
        out = []
        for obj in self._f.objects():
            if artifact_kind and obj.kind != artifact_kind:
                continue
            if operation_type and self.tag(obj.uid, _OPERATION_TYPE) != operation_type:
                continue
            out.append(obj)
        return out

    def get_store(self, ref: int | str) -> Any:
        """Read a table back as a store, with its column descriptions intact.

        A column's unit and mmCIF item are attributes *of the column*, which is
        exactly what makes a store the right shape here — a duration can say it
        is milliseconds.

        Parameters
        ----------
        ref : int or str
            An object UID, or a name to look up.

        Returns
        -------
        tttrlib.DataStore

        Raises
        ------
        PtoMfdbError
            If there is no such object.
        """
        from chisurf.core.datastore import new_store

        uid = self._resolve(ref)
        store = new_store()
        _tttrlib().pto_read_store(self._f, uid, store)
        return store

    def tag(self, uid: int, item: str, default: Any = "") -> Any:
        """Return one tag value from an object, by mmCIF item name.

        Parameters
        ----------
        uid : int
            Object UID; ``0`` for the tags describing the file.
        item : str
            Full mmCIF item name.
        default : object, optional

        Returns
        -------
        object
            The tag's text, integer or float, or *default*.
        """
        return _tttrlib().pto_tag(self._f, uid, item, default)

    def parents(self, uid: int) -> list[int]:
        """Return the UIDs this object was derived from.

        Several is normal — fusing bursts produces a row with more than one
        parent, and the edge arity has to be able to say so.

        Parameters
        ----------
        uid : int

        Returns
        -------
        list of int
        """
        # A UID-typed `_RELATIONSHIP_TYPE` counts as well: a container written
        # before the parent and the relation were separated carries the parent
        # UID under the relation's name.
        return _tttrlib().pto_parents(self._f, uid)

    def provenance(self, uid: int) -> dict:
        """Return everything recorded about how one object came to be.

        One step of the path. :meth:`lineage` walks the whole of it.

        Parameters
        ----------
        uid : int
            Object UID.

        Returns
        -------
        dict
            ``name``, ``kind``, ``grain``, ``operation``, ``settings`` (the
            parsed settings, not the JSON text), ``settings_hash``, ``software``,
            ``dictionary``, ``relationship``, ``parents``, and the join columns.
        """
        settings_text = self.tag(uid, _SETTINGS_JSON)
        try:
            settings = json.loads(settings_text) if settings_text else {}
        except json.JSONDecodeError:
            # Recorded, unparseable: hand back the text rather than pretend
            # there were no settings. A caller checking completeness must be
            # able to tell "none recorded" from "recorded and damaged".
            settings = {"_unparsed": settings_text}

        obj = self._f.object(uid)
        return {
            "uid": uid,
            "name": obj.name,
            "kind": obj.kind,
            "grain": self.tag(uid, _ROW_GRAIN),
            "operation": self.tag(uid, _OPERATION_TYPE),
            "settings": settings,
            "settings_hash": self.tag(uid, _SETTINGS_HASH),
            "software": (
                f"{self.tag(uid, _SOFTWARE_PACKAGE)} {self.tag(uid, _SOFTWARE_VERSION)}".strip()
            ),
            "dictionary": self.tag(uid, _DICTIONARY_VERSION),
            "relationship": self.tag(uid, _RELATIONSHIP_TYPE),
            "source_row_column": self.tag(uid, _SOURCE_ROW_COLUMN),
            "target_row_column": self.tag(uid, _TARGET_ROW_COLUMN),
            "parents": self.parents(uid),
        }

    def lineage(self, ref: int | str) -> list[dict]:
        """Reconstruct the path from an object back to the primary data.

        The answer to "where did this number come from". Each step is a
        :meth:`provenance` record, ordered from the object asked about to the
        instrument file, so every operation and every setting between the two is
        in the list — which is what makes a derived result reproducible rather
        than merely labelled.

        A result with several parents branches: a fused burst genuinely has more
        than one source, and every branch is walked.

        Parameters
        ----------
        ref : int or str
            Object UID, or a name to look up.

        Returns
        -------
        list of dict
            Breadth-first from *ref* towards the primary data. Each object
            appears once however many paths reach it.
        """
        start = self._resolve(ref)
        seen = {start}
        order = [start]
        queue = [start]
        while queue:
            current = queue.pop(0)
            for parent in self.parents(current):
                if parent in seen:
                    continue
                seen.add(parent)
                order.append(parent)
                queue.append(parent)
        return [self.provenance(uid) for uid in order]

    def untraceable(self) -> list[str]:
        """Return the names of derived objects whose lineage misses the primary data.

        The completeness check behind the guarantee that every result can be
        walked back to the instrument file: an empty list means it holds.
        Objects with no operation (the primary data, the readme, sample
        metadata) are not derived and are not examined.

        Returns
        -------
        list of str
            Names of the objects that do not reach a primary object.
        """
        primary = set(self.instrument_uids)
        missing = []
        for obj in self.artifacts():
            if obj.uid in primary or not self.tag(obj.uid, _OPERATION_TYPE):
                continue
            if not primary.intersection(step["uid"] for step in self.lineage(obj.uid)):
                missing.append(obj.name)
        return missing

    def describe_lineage(self, ref: int | str) -> str:
        """Return :meth:`lineage` as readable text.

        For a person looking at a file and asking what is in it, and for a
        traceback that has to say what a number was made of.

        Parameters
        ----------
        ref : int or str

        Returns
        -------
        str
        """
        lines = []
        for step in self.lineage(ref):
            head = f"{step['name']} [{step['kind']}"
            if step["grain"]:
                head += f", one row per {step['grain']}"
            head += "]"
            lines.append(head)
            if step["operation"]:
                lines.append(f"    by {step['operation']} ({step['software']})")
            for key in sorted(step["settings"]):
                lines.append(f"      {key} = {step['settings'][key]!r}")
            if step["parents"]:
                names = ", ".join(self._f.object(p).name for p in step["parents"])
                joined = ""
                if step["source_row_column"]:
                    joined = (
                        f" on {step['source_row_column']}"
                        f" = {step['target_row_column'] or step['source_row_column']}"
                    )
                lines.append(f"    {step['relationship'] or 'derived_from'} {names}{joined}")
        return "\n".join(lines)

    # -- getting back out -----------------------------------------------------

    def verify(self) -> list[str]:
        """Check every recorded checksum against the stored bytes.

        Returns
        -------
        list of str
            Human-readable descriptions of every mismatch. Empty when the file
            is intact.
        """
        problems: list[str] = []
        for obj in self._f.objects():
            recorded = self.tag(obj.uid, _CHECKSUM)
            if not recorded:
                continue
            if self.is_sidecar(obj.uid):
                ext = self.external_path(obj.uid)
                if ext is None or not ext.exists():
                    problems.append(f"{obj.name or obj.uid}: missing external sidecar file {ext}")
                    continue
                actual, _ = _sha256_of_path(ext)
            else:
                actual = hashlib.sha256(bytes(self._f.read(obj.uid))).hexdigest()
            if actual != recorded:
                problems.append(
                    f"{obj.name or obj.uid}: recorded {recorded[:16]}…, found {actual[:16]}…"
                )
        return problems

    def get_blob(self, ref: int | str) -> bytes:
        """Read an opaque payload back into memory, verifying it.

        The read half of :meth:`put_blob`. :meth:`extract` could already put one
        on disk, which is the right thing for a multi-gigabyte photon stream and
        the wrong thing for the small documents a container carries — a `.bid`
        selection, a settings file, a rendered image — where a temporary file is
        only a temporary file to clean up.

        The checksum is checked here as it is in :meth:`extract`, because
        "recoverable" without verification is only "probably recoverable".

        Parameters
        ----------
        ref : int or str
            Object UID or name.

        Returns
        -------
        bytes

        Raises
        ------
        PtoMfdbError
            If there is no such object, the read fails, or the payload does not
            match its recorded checksum.
        """
        uid = self._resolve(ref)
        if self.is_sidecar(uid):
            ext = self.external_path(uid)
            if ext is None or not ext.exists():
                raise PtoMfdbError(f"missing external sidecar file: {ext}")
            data = ext.read_bytes()
            recorded = self.tag(uid, _CHECKSUM)
            if recorded:
                actual = hashlib.sha256(data).hexdigest()
                if actual != recorded:
                    raise PtoMfdbError(
                        f"{ext} does not match its recorded checksum "
                        f"({recorded[:16]}… expected, {actual[:16]}… found)"
                    )
            return data
        try:
            return _tttrlib().pto_read_blob(self._f, uid)
        except RuntimeError as exc:
            raise PtoMfdbError(f"{ref}: {exc}") from None

    def extract(self, ref: int | str, destination: str | Path) -> Path:
        """Write one object back out as a file of its own, verifying it.

        Parameters
        ----------
        ref : int or str
            Object UID or name.
        destination : str or Path

        Returns
        -------
        Path
            The file written.

        Raises
        ------
        PtoMfdbError
            If extraction fails, or the payload does not match its checksum —
            "restorable" without verification is only "probably restorable".
        """
        uid = self._resolve(ref)
        out = Path(destination)
        out.parent.mkdir(parents=True, exist_ok=True)
        if self.is_sidecar(uid):
            ext = self.external_path(uid)
            if ext is None or not ext.exists():
                raise PtoMfdbError(f"missing external sidecar file: {ext}")
            import shutil

            if ext.resolve() != out.resolve():
                shutil.copyfile(ext, out)
        else:
            if not self._f.extract(uid, str(out)):
                raise PtoMfdbError(f"could not extract {ref}: {self._f.error()}")

        recorded = self.tag(uid, _CHECKSUM)
        if recorded:
            actual, _ = _sha256_of_path(out)
            if actual != recorded:
                raise PtoMfdbError(
                    f"{out} does not match its recorded checksum "
                    f"({recorded[:16]}… expected, {actual[:16]}… found)"
                )
        return out

    def disassemble(self, directory: str | Path) -> list[Path]:
        """Recover the files the container was packed *from*.

        The instrument data and its sidecars, byte for byte and checksum-
        verified — a Becker & Hickl ``.spc`` needs its ``.set`` beside it or its
        reader silently reads half a header, so both come back.

        **Results are not written here.** An analysis inside the container is a
        table of binary columns, and dumping that blob next to the vendor file
        gives a file nothing can open; the text form belongs to
        :func:`chisurf.plugins.core.formats.analysis_path.export_tree`, which writes one
        folder per analysis. Unpacking a measurement means calling both, which
        is what :func:`chisurf.plugins.core.tttr_to_pto.api.extract` does.

        Parameters
        ----------
        directory : str or Path

        Returns
        -------
        list of Path
            The files written.

        Raises
        ------
        PtoMfdbError
            If the container holds no instrument file to recover.
        """
        out = Path(directory)
        out.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for obj in self._f.objects():
            # A derived result says what produced it; an instrument file does
            # not. That is the whole distinction, and it does not depend on
            # keeping a list of kinds in step with the writers.
            if self.tag(obj.uid, _OPERATION_TYPE):
                continue
            if obj.kind == "readme":
                continue
            written.append(self.extract(obj.uid, out / str(obj.name)))
        if not written:
            raise PtoMfdbError(
                f"could not disassemble into {out}: no instrument file in {self._path.name}"
            )
        return written

    # -- lifecycle ------------------------------------------------------------

    def commit(self) -> None:
        """Make everything written since the last commit visible, atomically.

        A container that gained many objects since it was created can outgrow
        its index reserve ("the index outgrew its reserved space"). That is
        not recoverable here -- see the dedicated error below -- so the
        reserve must be right at create() time.
        """
        self._commit()
        if self._draft is not None:
            self._publish(self._draft)
            self._f = self._writable_handle(self._path, 10.0)

    def _publish(self, draft: Path) -> None:
        """Give the new container *draft* its name. Closes the handle: Windows renames no open file."""
        self._f.close()
        deadline = time.monotonic() + 10.0
        while True:
            try:
                os.replace(draft, os.path.realpath(self._path))
                break
            except PermissionError as exc:  # Windows: a reader has the old one open
                if time.monotonic() > deadline:
                    raise PtoMfdbError(f"could not replace {self._path}: {exc}") from exc
                time.sleep(0.05)
        self._draft = None

    def _commit(self) -> None:
        if not self._f.commit():
            err = self._f.error()
            if "reserved space" in err:
                # deliberately NOT auto-compacted (compacting would rewrite
                # the container with an index sized for what it now holds,
                # sidecar references staying references): compacting under an
                # open handle mid-write has produced damaged files. The
                # container's
                # index must be reserved large enough at create() (see
                # Measurement.create); if this fires, that estimate was wrong
                # and the caller must recreate with a larger reserve.
                raise PtoMfdbError(
                    f"{self._path} outgrew its index reserve ({err}); "
                    "recreate it with a larger max_objects at Measurement.create"
                )
            raise PtoMfdbError(f"could not commit {self._path}: {err}")

    def close(self) -> None:
        """Release the file handle, and the writer lock with it.

        Both, and in that order: a lock outliving the handle it protects would
        block the next writer for as long as the process lives, which is a
        worse failure than the one it exists to prevent.
        """
        try:
            self._f.close()
            if self._draft is not None:  # never committed: nothing of it was ever visible
                self._draft.unlink(missing_ok=True)
                self._draft = None
        finally:
            self._release_lock()

    # -- internals ------------------------------------------------------------

    def _require_writable(self) -> None:
        if not self._f.is_open():
            raise PtoMfdbError("the container is closed")
        if not self._writable:
            raise PtoMfdbError(f"{self._path} was opened read-only; reopen with writable=True")

    def _resolve(self, ref: int | str) -> int:
        """Return the UID *ref* names, by uid or by name.

        A name may be given without its run: an analysis is stored as
        ``<run>/<table>`` (a container is addressed like a folder — see
        :mod:`chisurf.plugins.core.formats.analysis_path`), and asking for ``"bursts"``
        means "the burst table", which is what every caller that predates runs
        was already asking. The most recently written match wins, which is the
        same rule reading a container without naming a run follows.
        """
        if isinstance(ref, int):
            uid = ref
        else:
            uid = self._f.find(ref)
            if not uid:
                # A name may be given without its run, and the burst table is
                # stored under the name its file has -- `<run>/bi4_bur/m000.bur`
                # -- because the container mirrors the folder tree. Asking for
                # "bursts" means "the burst table", which is what every caller
                # written before either of those was already asking.
                suffix = f"/{ref}"
                for obj in self._f.objects():
                    name = str(obj.name)
                    if name.endswith(suffix) or (ref == "bursts" and name.endswith(".bur")):
                        uid = obj.uid
        if not uid or not self._f.has(uid):
            raise PtoMfdbError(f"no object {ref!r} in {self._path}")
        return uid

    def _as_store(self, table: Any) -> Any:
        """Return *table* as a store.

        A frame is converted here, column by column so each keeps its dtype.
        ``as_store`` deliberately refuses frames — the tree is moving off them —
        but this seam is what every analysis writes through, and several still
        hold one.
        """
        if hasattr(table, "n_rows"):
            return table
        from chisurf.core.datastore import as_store, store_from_arrays

        if hasattr(table, "columns") and hasattr(table, "iloc"):
            return store_from_arrays({str(name): table[name].to_numpy() for name in table.columns})
        return as_store(table)

    def _describe_columns(
        self, store: Any, units: Mapping[str, str] | None, items: Mapping[str, str] | None
    ) -> None:
        """Write each column's description into the column itself.

        A column carries a name and a dtype, which is enough to read it and not
        enough to understand it: a burst duration is milliseconds and a lifetime
        is nanoseconds, and until now that was recorded only in the column name,
        when whoever wrote it remembered. ``Duration (ms)`` and ``Tau`` sit in
        the same table.

        The description travels with the column rather than with the file, so a
        column-subset read gets it too.

        Parameters
        ----------
        store : tttrlib.DataStore
        units : mapping, optional
            ``{column: unit}``. Each unit must be a ``_mmfdb_column.units``
            term; a column not named here is left without one, which means the
            unit is *unknown* rather than absent.
        items : mapping, optional
            ``{column: mmCIF item name}``, so a table can be projected onto the
            dictionary instead of matched by name.
        """
        if not units and not items:
            return
        for i in range(store.n_columns()):
            column = store[i]
            name = column.name()
            unit = (units or {}).get(name, "")
            item = (items or {}).get(name, "")
            if unit:
                _check_term(unit, _COLUMN_UNITS)
                column.set_attribute("units", unit)
            if item:
                column.set_attribute("item", item)
            if unit or item:
                column.set_attribute("name", name)

    @staticmethod
    def column_units(table: Any, name: str) -> str:
        """Return the unit a column was written with, or ``""``.

        The read half of :meth:`_describe_columns`. A unit that can be written
        and not read is a unit that only the writer believes in — and every
        consumer would otherwise be back to inferring millisecondsness from a
        column name, which is what recording it was meant to end.

        The empty string means the unit is **unknown**, not dimensionless.
        Those are different claims and a caller must be able to tell them
        apart, so a genuinely dimensionless column carries the
        ``dimensionless`` term rather than nothing.

        Parameters
        ----------
        table : tttrlib.DataStore
            A table read back from a container.
        name : str
            Column name.

        Returns
        -------
        str
            A ``_mmfdb_column.units`` term, or ``""``.
        """
        for i in range(table.n_columns()):
            column = table[i]
            if column.name() == name:
                return str(column.attribute("units") or "")
        return ""

    @staticmethod
    def column_item(table: Any, name: str) -> str:
        """Return the mmCIF item name a column was projected onto, or ``""``.

        Parameters
        ----------
        table : tttrlib.DataStore
        name : str

        Returns
        -------
        str
        """
        for i in range(table.n_columns()):
            column = table[i]
            if column.name() == name:
                return str(column.attribute("item") or "")
        return ""

    def _add_store(self, artifact_kind: str, name: str, store: Any, reserve: int | None) -> int:
        """Add *store* as the last object; its UID."""
        slack = reserve if reserve is not None else max(8192, _payload_bytes(store) // 4)
        uid = _tttrlib().pto_add_store(self._f, artifact_kind, name, store, slack)
        if not uid:
            raise PtoMfdbError(f"could not write {name}: {self._f.error()}")
        return uid

    def _is_newest(self, uid: int, name: str) -> bool:
        """Whether no other object called *name* lies behind *uid* in the file.

        A reopened container lists its objects by their place in the file, so the place decides
        which of several results of one name a reader takes for the newest.
        """
        place = self._f.object(uid).offset
        return all(o.offset <= place for o in self._f.objects() if o.name == name)

    def _add_bytes(self, artifact_kind: str, data_format: str, name: str, payload: bytes) -> int:
        """Add *payload* behind every earlier object called *name*; its UID."""
        uid = self._f.add(artifact_kind, data_format, name, payload)
        if uid and not self._is_newest(uid, name):
            # It went into a gap in front of an earlier one. With more room than any gap has it
            # goes to the end of the file.
            self._f.remove(uid)
            room = max(gap.bytes for gap in self._f.free_extents())
            uid = self._f.add(artifact_kind, data_format, name, payload, room)
        if not uid:
            raise PtoMfdbError(f"could not write {name}: {self._f.error()}")
        return uid

    def _rewrite_as_newest(
        self, existing: int, artifact_kind: str, name: str, store: Any, reserve: int | None
    ) -> int:
        """Replace object *existing* by *store*, written last; its new UID.

        The artifact id stays, and what was derived from the object names the new one as parent.
        """
        tttrlib = _tttrlib()
        artifact_id = str(self.tag(existing, _ARTIFACT_ID) or "")
        children = [obj.uid for obj in self._f.objects() if existing in self.parents(obj.uid)]
        self._f.remove(existing)
        uid = self._add_store(artifact_kind, name, store, reserve)
        self._text(uid, _ARTIFACT_ID, artifact_id)
        if children:
            tags = tttrlib.PtoTagVector()
            for tag in self._f.tags():
                if tag.target in children and tag.type == tttrlib.PtoType_UID and tag.u == existing:
                    tag.u = uid
                tags.append(tag)
            self._f.set_tags(tags)
        return uid

    def _find_run(self, operation_type: str, run: str, artifact_kind: str, name: str) -> int:
        """Return the UID of the same output of an earlier identical run, or 0.

        This is what makes a recomputation replace rather than accumulate — and
        the *name* is part of the identity, not decoration. One run routinely
        emits several artifacts of the same kind: an MLE fit writes one table
        per detector, all of them ``fit_result`` from one
        ``burst_lifetime_fitting`` with one settings hash. Keyed on the
        settings alone they are all "the same run", so each write replaces the
        last and a two-detector analysis ends with one table — silently, because
        replacing is the intended behaviour and nothing distinguishes it from
        the collision.
        """
        for obj in self._f.objects():
            if obj.kind != artifact_kind or obj.name != name:
                continue
            if self.tag(obj.uid, _OPERATION_TYPE) != operation_type:
                continue
            if self.tag(obj.uid, _SETTINGS_HASH) == run:
                return obj.uid
        return 0

    def _text(self, uid: int, item: str, value: str) -> None:
        if not value:
            return
        tttrlib = _tttrlib()
        tag = tttrlib.PtoTag()
        tag.name, tag.type, tag.target, tag.text = item, tttrlib.PtoType_Text, uid, str(value)
        self._f.add_tag(tag)

    def _uint(self, uid: int, item: str, value: int) -> None:
        tttrlib = _tttrlib()
        tag = tttrlib.PtoTag()
        tag.name, tag.type, tag.target, tag.u = item, tttrlib.PtoType_UInt, uid, int(value)
        self._f.add_tag(tag)

    def _stamp_versions(self) -> None:
        """Record what a later reader needs in order to diagnose a disagreement.

        Four things drift independently — the container format, the profile,
        the dictionary and the writing application — so a file recording only
        one of them cannot be diagnosed when it disagrees with a reader.
        """
        from mmfdb.schema.pdbx_metadata import (
            extension_dictionary_hash,
            extension_dictionary_version,
        )

        self._text(0, _CONTAINER_PROFILE, PROFILE)
        self._text(0, _CONTAINER_PROFILE_VERSION, PROFILE_VERSION)
        self._uint(0, _CONTAINER_PROFILE_READ_VERSION, PROFILE_READ_VERSION)
        self._text(0, _CONTAINER_FORMAT, CONTAINER_FORMAT)
        self._text(0, _CONTAINER_FORMAT_VERSION, CONTAINER_FORMAT_VERSION)
        self._text(0, _CONTAINER_DICTIONARY_VERSION, extension_dictionary_version())
        self._text(0, _CONTAINER_DICTIONARY_HASH, extension_dictionary_hash())

    def _add_readme(self, sidecar: bool = False) -> int:
        """Write the plain-text preamble, before anything else.

        First on purpose. A container outlives the software that wrote it, and
        the thing a person needs when the library will not install is not a
        specification somewhere else — it is a paragraph at the start of the
        file saying what the bytes are. ASCII, so ``strings`` finds it.

        First *object*, which is not the first byte: PTO reserves space for its
        two indexes at the head of the Segment, so this begins some kilobytes
        in. Nothing can precede it without changing the container format, which
        is not ours to change.

        Returns
        -------
        int
            The object UID.
        """
        text = readme_text(sidecar).encode("ascii", "replace")
        uid = self._f.add("readme", "text", "README", text)
        if not uid:
            raise PtoMfdbError(f"could not write the preamble: {self._f.error()}")
        self._describe(
            uid,
            data_format="text",
            checksum=hashlib.sha256(text).hexdigest(),
            size_bytes=len(text),
            mime_type="text/plain; charset=us-ascii",
        )
        return uid

    def _add_instrument(
        self,
        raw: Path,
        artifact_kind: str = "tttr_photon_stream",
        *,
        as_sidecar: bool = False,
    ) -> int:
        """Embed the instrument file verbatim as the first object."""
        _check_term(artifact_kind, _ARTIFACT_KIND)
        checksum, size = _sha256_of_path(raw)
        data_format = _format_term(raw)

        tttrlib = _tttrlib()
        if as_sidecar:
            uid = self._f.add_sidecar_file(artifact_kind, _encoding_for(raw), raw.name, str(raw))
            if not uid:
                raise PtoMfdbError(f"could not record sidecar {raw}: {self._f.error()}")
        else:
            uid = self._add_payload_from_path(artifact_kind, _encoding_for(raw), raw.name, raw)
        self._describe(
            uid,
            data_format=data_format,
            checksum=checksum,
            size_bytes=size,
            # A sidecar's file_path IS its link (the reader resolves it), so it
            # must not be overwritten with the writer's absolute path.
            file_path=self._sidecar_link(raw) if as_sidecar else str(raw),
        )

        for suffix in _SIDECAR_SUFFIXES.get(raw.suffix.lower(), ()):
            companion = raw.with_suffix(suffix)
            if not companion.exists():
                continue
            side_sum, side_size = _sha256_of_path(companion)
            if as_sidecar:
                side = self._f.add_sidecar_file(
                    "raw_data",
                    _encoding_for(companion),
                    companion.name,
                    str(companion),
                )
                if not side:
                    raise PtoMfdbError(f"could not record sidecar {companion}: {self._f.error()}")
            else:
                side = self._add_payload_from_path(
                    "raw_data",
                    _encoding_for(companion),
                    companion.name,
                    companion,
                )
            tttrlib.pto_mark_sidecar(self._f, side, uid)
            self._describe(
                side,
                data_format=_format_term(companion),
                checksum=side_sum,
                size_bytes=side_size,
                file_path=self._sidecar_link(companion) if as_sidecar else str(companion),
            )
        return uid

    def _record_sidecar_raw(self, raw_paths: Sequence[Path], artifact_kind: str) -> None:
        """Record the raw files' identity without their bytes.

        The analysis-only container's half of the sidecar contract: the raw
        file stays where it is, beside the container, and this writes what a
        reader needs to find and verify it — one numbered tag set per file,
        so a split acquisition (`m000.spc`, `m001.spc`, ...) keeps its parts
        addressable instead of collapsing into one blob.
        """
        _check_term(artifact_kind, _ARTIFACT_KIND)
        for index, raw in enumerate(raw_paths):
            checksum, size = _sha256_of_path(raw)
            data_format = _format_term(raw)
            prefix = f"_mmfdb_sidecar.{index}."
            self._text(0, prefix + "name", raw.name)
            self._text(0, prefix + "kind", artifact_kind)
            self._text(0, prefix + "data_format", data_format)
            self._text(0, prefix + "checksum_algorithm", "sha256")
            self._text(0, prefix + "checksum", checksum)
            self._uint(0, prefix + "size_bytes", size)
            self._text(0, prefix + "path", self._sidecar_link(raw))

    def link_calibration(
        self, folder: str | Path, root: str | Path, *, name: str = "", content: str = ""
    ) -> int:
        """Record that the calibration in *folder* belongs to this measurement.

        A calibration (a scatter, a buffer, a dye or DNA standard) is measured
        once per set-up and day and serves every measurement of that day: two
        urea series share one IRF. Copying it beside each measurement would
        store it twice; here it stays where it is and the container records
        which calibration it uses and the identity of each of its files -- one
        dataset, used by several containers, stored once.

        Links are relative to this container (``../../calibrations/...``), so
        the record can move as a whole; a calibration outside *root* (the
        record) is refused, because the link would not travel with it.

        Parameters
        ----------
        folder : str or Path
            The calibration's folder. Its files are hashed; its own
            ``.mmfdb.pto``, if it has one, is named as its container.
        root : str or Path
            The record both live in.
        name : str, optional
            How the calibration is called; the folder's name by default.
        content : str, optional
            What it is (``clean H2O: scatter and instrument response``).

        Returns
        -------
        int
            The calibration's index in this container's ``_mmfdb_calibration``.
        """
        import os

        self._require_writable()
        folder, root = Path(folder).resolve(), Path(root).resolve()
        try:
            folder.relative_to(root)
        except ValueError:
            raise PtoMfdbError(f"{folder} is not in the record {root}") from None
        here = self._path.parent.resolve()

        def link(path: Path) -> str:
            return Path(os.path.relpath(path, here)).as_posix()

        index = len(self.calibrations())
        prefix = f"_mmfdb_calibration.{index}."
        files = sorted(
            f
            for f in folder.rglob("*")
            if f.is_file() and not f.name.startswith(".") and not f.name.endswith(".mmfdb.pto")
        )
        if not files:
            raise PtoMfdbError(f"{folder} holds no calibration files")
        own = sorted(folder.glob("*.mmfdb.pto"))
        self._text(0, prefix + "name", name or folder.name)
        self._text(0, prefix + "content", content)
        self._text(0, prefix + "path", link(folder))
        if own:
            self._text(0, prefix + "container", link(own[0]))
        self._uint(0, prefix + "files", len(files))
        start = sum(c["files"] for c in self.calibrations()[:index]) if index else 0
        for j, raw in enumerate(files, start):
            checksum, size = _sha256_of_path(raw)
            fp = f"_mmfdb_calibration_file.{j}."
            self._uint(0, fp + "calibration", index)
            self._text(0, fp + "name", raw.relative_to(folder).as_posix())
            self._text(0, fp + "path", link(raw))
            self._text(0, fp + "data_format", _format_term(raw))
            self._text(0, fp + "checksum_algorithm", "sha256")
            self._text(0, fp + "checksum", checksum)
            self._uint(0, fp + "size_bytes", size)
        return index

    def calibrations(self) -> list[dict]:
        """The calibrations this measurement uses (:meth:`link_calibration`), in order.

        Each is ``{"name", "content", "path", "container", "files", "file_list"}``;
        ``path``, ``container`` and every file's ``path`` are relative to this
        container, ``resolved`` beside each gives the absolute path here.
        """
        out: list[dict[str, Any]] = []
        here = self._path.parent
        while True:
            prefix = f"_mmfdb_calibration.{len(out)}."
            name = self.tag(0, prefix + "name")
            if not name:
                break
            path = str(self.tag(0, prefix + "path"))
            container = str(self.tag(0, prefix + "container") or "")
            out.append(
                {
                    "name": str(name),
                    "content": str(self.tag(0, prefix + "content") or ""),
                    "path": path,
                    "resolved": (here / path).resolve(),
                    "container": container,
                    "files": int(self.tag(0, prefix + "files", 0) or 0),
                    "file_list": [],
                }
            )
        j = 0
        while True:
            fp = f"_mmfdb_calibration_file.{j}."
            name = self.tag(0, fp + "name")
            if not name:
                break
            k = int(self.tag(0, fp + "calibration", 0) or 0)
            if 0 <= k < len(out):
                path = str(self.tag(0, fp + "path"))
                out[k]["file_list"].append(
                    {
                        "name": str(name),
                        "path": path,
                        "resolved": (here / path).resolve(),
                        "data_format": str(self.tag(0, fp + "data_format") or ""),
                        "checksum": str(self.tag(0, fp + "checksum") or ""),
                        "size_bytes": int(self.tag(0, fp + "size_bytes", 0) or 0),
                    }
                )
            j += 1
        return out

    def _sidecar_link(self, raw: Path) -> str:
        """Where a sidecar raw file is, as the container should record it.

        Relative to the container's folder whenever the raw is under it: the
        container and its raws travel together (a deposited record, a copied
        folder), and an absolute path would point into the machine that
        wrote it -- unresolvable anywhere else and a leak of a local path.
        Absolute only when the raw is genuinely elsewhere.

        Parameters
        ----------
        raw : Path
            The raw file.

        Returns
        -------
        str
            The link to store in the container.
        """
        try:
            return raw.resolve().relative_to(self._path.parent.resolve()).as_posix()
        except ValueError:
            return str(raw)

    def _add_payload_from_path(self, kind: str, data_format: str, name: str, path: Path) -> int:
        """Add a file's bytes as an object.

        Prefers a streaming add when the library offers one. The fallback reads
        the whole file into memory, which is fine for a megabyte and wrong for
        a multi-gigabyte photon stream, so it warns rather than failing
        quietly — see the known-issues note on the streaming ``add_file``.

        Parameters
        ----------
        kind, data_format, name : str
        path : Path

        Returns
        -------
        int
            The object UID.
        """
        add_file = getattr(self._f, "add_file", None)
        if callable(add_file):
            uid = add_file(kind, data_format, name, str(path))
        else:
            size = path.stat().st_size
            if size > (256 << 20):
                warnings.warn(
                    f"{path.name} is {size / (1 << 30):.1f} GiB and tttrlib has no "
                    "streaming add_file, so it must be read into memory. See "
                    "okf/references/known-issues.md.",
                    ResourceWarning,
                    stacklevel=2,
                )
            uid = self._f.add(kind, data_format, name, path.read_bytes())
        if not uid:
            raise PtoMfdbError(f"could not embed {path}: {self._f.error()}")
        return uid

    def _describe(
        self,
        uid: int,
        *,
        data_format: str = "",
        row_grain: str = "",
        checksum: str = "",
        size_bytes: int = 0,
        mime_type: str = "",
        file_path: str = "",
        operation_type: str = "",
        algorithm: str = "",
        parameters: Mapping[str, Any] | None = None,
        run: str = "",
        derived_from: int | Sequence[int] | None = None,
        relationship_type: str = "derived_from",
        source_row_column: str = "",
        target_row_column: str = "",
    ) -> None:
        """Attach the artifact, operation and edge rows an object stands for.

        tttrlib writes them (``pto_describe``, shared with every other reader
        and writer of the profile); what is ChiSurf's is the writing
        application and the dictionary version it validated the terms against.
        """
        from mmfdb.schema.pdbx_metadata import (
            extension_dictionary_hash,
            extension_dictionary_version,
        )

        # A result that names no parent is not a root: when the container holds
        # primary data, that is what it was computed from. Leaving the parent
        # out would produce a result whose lineage ends nowhere, which is the
        # one thing the profile promises never to contain.
        if operation_type and not list(_as_uids(derived_from)):
            derived_from = [u for u in self.instrument_uids if u != uid]

        _tttrlib().pto_describe(
            self._f,
            uid,
            data_format=data_format,
            row_grain=row_grain,
            checksum=checksum,
            size_bytes=size_bytes,
            mime_type=mime_type,
            file_path=file_path,
            operation_type=operation_type,
            algorithm=algorithm,
            parameters=parameters,
            run=run,
            derived_from=list(_as_uids(derived_from)),
            relationship_type=relationship_type,
            source_row_column=source_row_column,
            target_row_column=target_row_column,
            software=_writing_app(),
            dictionary_version=extension_dictionary_version(),
            dictionary_hash=extension_dictionary_hash(),
        )


def _metadata_to_cif(metadata: Mapping[str, Mapping[str, Any]]) -> str:
    """Render ``{category: {item: value}}`` as an mmCIF block.

    Every name is checked against the loaded dictionaries first. Writing an
    undeclared one would put prose in a field that looks structured, which is
    worse than leaving it out — a later reader cannot tell the two apart.

    Parameters
    ----------
    metadata : mapping
        ``{category: {item: value}}``, categories without the leading
        underscore.

    Returns
    -------
    str
        An mmCIF data block.

    Raises
    ------
    PtoMfdbError
        On an undeclared category or item.
    """
    global _VOCABULARY
    if _VOCABULARY is None:
        _VOCABULARY = _vocabulary()

    lines = ["data_measurement", "#"]
    for category, items in metadata.items():
        cat = category.lstrip("_")
        if _VOCABULARY.get_category(cat) is None:
            raise PtoMfdbError(
                f"{cat!r} is not a category in the loaded dictionaries; add it "
                "to the MMFDB extension before writing it"
            )
        rows = [items] if isinstance(items, Mapping) else list(items)
        names = list(dict.fromkeys(k for row in rows for k in row))
        for item in names:
            if _VOCABULARY.get_item(f"_{cat}.{item}") is None:
                raise PtoMfdbError(f"'_{cat}.{item}' is not a declared item")
        if isinstance(items, Mapping):
            lines += [f"_{cat}.{item}   {_cif_value(items[item])}" for item in names]
        else:
            lines += ["loop_"] + [f"_{cat}.{item}" for item in names]
            lines += [" ".join(_cif_value(row.get(item)) for item in names) for row in rows]
        lines.append("#")
    return "\n".join(lines) + "\n"


def _cif_to_metadata(text: str) -> dict[str, list[dict[str, str]]]:
    """Read the mmCIF subset :func:`_metadata_to_cif` writes: plain items and loops whose rows
    are one line each."""
    out: dict[str, list[dict[str, str]]] = {}
    value = lambda v: "" if v in (".", "?") else v  # noqa: E731
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith(("#", "data_"))]
    i = 0
    while i < len(lines):
        if lines[i].strip() == "loop_":
            i += 1
            names = []
            while i < len(lines) and lines[i].startswith("_") and len(lines[i].split()) == 1:
                names.append(lines[i].strip())
                i += 1
            cat = names[0][1:].split(".", 1)[0]
            rows = out.setdefault(cat, [])
            while i < len(lines) and not lines[i].startswith("_") and lines[i].strip() != "loop_":
                tokens = _cif_tokens(lines[i])
                rows.append({n.split(".", 1)[1]: value(t) for n, t in zip(names, tokens)})
                i += 1
            continue
        key, rest = lines[i].split(None, 1) if " " in lines[i].strip() else (lines[i].strip(), "")
        cat, item = key[1:].split(".", 1)
        tokens = _cif_tokens(rest)
        rows = out.setdefault(cat, [{}])
        rows[0][item] = value(tokens[0] if tokens else "")
        i += 1
    return out


def _cif_tokens(line: str) -> list[str]:
    """Split one mmCIF line into values; a quote closes only where whitespace or the line end
    follows it, so ``'it's'`` is one value."""
    out, i, n = [], 0, len(line)
    while i < n:
        if line[i].isspace():
            i += 1
            continue
        q = line[i]
        if q in "'\"":
            j = i + 1
            while j < n and not (line[j] == q and (j + 1 == n or line[j + 1].isspace())):
                j += 1
            out.append(line[i + 1 : j])
            i = j + 1
        else:
            j = i
            while j < n and not line[j].isspace():
                j += 1
            out.append(line[i:j])
            i = j
    return out


def _cif_value(value: Any) -> str:
    """Quote a value the way mmCIF needs it.

    ``None`` becomes ``.`` — mmCIF's "not applicable" — rather than an empty
    string, which would read as a value that happens to be blank.
    """
    if value is None:
        return "."
    text = str(value)
    if not text:
        return "."
    if any(c in text for c in " \t'\"") or text.startswith(("_", "#", ";", "[", "$")):
        if "\n" in text:
            return "\n;" + text + "\n;"
        quote = "'" if '"' not in text else '"'
        return f"{quote}{text}{quote}"
    return text


def _as_uids(value: int | Sequence[int] | None) -> Iterator[int]:
    """Yield parent UIDs from a scalar, a sequence, or nothing."""
    if value is None:
        return
    if isinstance(value, int):
        if value:
            yield value
        return
    for item in value:
        if item:
            yield int(item)


def _writing_app() -> str:
    """Return ``"<package> <version>"`` for the application writing the file."""
    try:
        import chisurf

        return f"chisurf {getattr(chisurf, '__version__', 'unknown')}"
    except Exception:  # pragma: no cover - chisurf is always importable here
        return "chisurf unknown"
