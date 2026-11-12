"""Burst-shaped names for the general container-path scheme.

The scheme itself — a `.pto` addressed like a folder, one run per subtree — is
not about bursts and lives in :mod:`chisurf.plugins.core.formats.analysis_path`. This module
is the two burst-specific facts on top of it: what the burst table is called,
and that "the runs" a burst tool wants listed are the burst searches rather than
every analysis in the file.

Everything else is re-exported so the burst callers read naturally.
"""

from __future__ import annotations

from chisurf.plugins.core.formats.analysis_path import (
    SEPARATOR,
    SUFFIX,
    artifact_name,
    is_container_path,
    read_tables,
    split_artifact_name,
    split_container_path,
)
from chisurf.plugins.core.formats.analysis_path import list_runs as _list_runs

__all__ = [
    "SEPARATOR",
    "SUFFIX",
    "TABLE",
    "OPERATION",
    "RUN_COLUMN",
    "is_container_path",
    "split_container_path",
    "split_artifact_name",
    "run_artifact_name",
    "read_tables",
    "read_burst_table",
    "list_runs",
]

#: What the burst table is called inside a run.
TABLE = "bursts"

#: The operation that produces it, as opposed to the per-burst results computed
#: from it (a BVA, a 2CDE), which are also at burst grain.
OPERATION = "burst_selection"

#: The column a burst row read from a container carries to name the run it
#: belongs to, as a path (``m000.pto/<run>``). One container holds several
#: searches, and a result computed from a row -- a batch over many files, many
#: runs -- has no other way to say which of them is its parent. Writers group by
#: it and drop it; it is never stored as a result column.
RUN_COLUMN = "Burst Run"


def run_artifact_name(run: str, table: str = TABLE) -> str:
    """Return the artifact name a run's burst table is stored under.

    Parameters
    ----------
    run : str
        The run's name — the same string the folder layout uses for its
        directory.
    table : str
        Which table of the run; defaults to the burst table itself.

    Returns
    -------
    str

    Examples
    --------
    >>> run_artifact_name("countrate_All 0.2000#60")
    'countrate_All 0.2000#60/bursts'
    """
    return artifact_name(run, table)


def list_runs(container) -> list[str]:
    """Return the *burst searches* in a container, oldest first.

    Parameters
    ----------
    container : str or pathlib.Path
        A container, or a run inside one (the run is ignored).

    Returns
    -------
    list of str
    """
    return _list_runs(container, operation=OPERATION)


def read_burst_table(path):
    """Return the burst table at *path*, de-interleaved, or ``None``.

    The burst-shaped view of :func:`chisurf.plugins.core.formats.analysis_path.read_tables`:
    the container stores the `.bur` under the name that file has, so a caller
    wanting "the bursts" should not have to know that, nor that the file's zero
    rows come off on the way out.

    Parameters
    ----------
    path : str or pathlib.Path
        A container, or one analysis inside it.

    Returns
    -------
    tttrlib.DataStore or None
    """
    from chisurf.plugins.core.formats.fluorescence.burst_container import deinterleave_bursts

    tables = read_tables(path, operation=OPERATION)
    for name, table in tables.items():
        if name.endswith(".bur") or name == TABLE:
            return deinterleave_bursts(table)
    return None
