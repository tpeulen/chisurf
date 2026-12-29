"""GUI-free conversion between a vendor photon file and its `.pto` container.

Two directions, both already implemented by
:class:`chisurf.plugins.core.formats.pto.Measurement` and both verified by checksum before
anything is ever deleted:

- :func:`convert` -- pack one or more vendor files (``.ptu``, ``.spc``,
  ``.ht3``, ...) into a single `.pto` container, e.g. a measurement split
  across several vendor files.
- :func:`extract` -- the reverse: recover the embedded vendor file(s) from an
  existing `.pto`.

This module is the thin, single call a GUI (the drop guard, the bare
drop-only tool) or a script uses to reach either one, so the conversion logic
exists exactly once.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from chisurf.plugins.core.formats.pto import Measurement, PtoMfdbError

__all__ = ["convert", "extract"]


def _keep_analyses(raw_paths: list[Path], out_dir, *, embedded: bool) -> Path | None:
    """The container of *raw_paths* that is there already, if it can stay; else room is made.

    ``Measurement.create`` starts an empty file. Converting a recording a second time would
    empty the container of the first time, with every analysis in it.
    """
    from chisurf.plugins.core.formats.analysis_path import list_runs
    from chisurf.plugins.core.formats.fluorescence.burst_container import move_aside
    from chisurf.plugins.core.formats.pto import _CHECKSUM, _sha256_of_path, is_measurement

    first = min(raw_paths, key=lambda p: p.name)
    target = (Path(out_dir) if out_dir is not None else first.parent) / (first.stem + ".pto")
    if not is_measurement(target) or not list_runs(target):
        return None
    if embedded:
        with Measurement.open(target, writable=False) as there:
            held = {there.tag(uid, _CHECKSUM) for uid in there.instrument_uids}
        if held == {_sha256_of_path(p)[0] for p in raw_paths}:
            return target
    move_aside(target, f"{target.name} holds analyses of other photons")
    return None


def convert(
    path: str | Path | Sequence[str | Path],
    *,
    keep_original: bool = True,
    out_dir=None,
    raw_data: str = "embed",
    as_sidecar: bool = False,
) -> Path:
    """Import one or more vendor files into a single `.pto` container.

    Parameters
    ----------
    path : str or pathlib.Path, or a sequence of them
        The vendor photon file (``.ptu``, ``.spc``, ``.ht3``, ...), or several
        belonging to the same split measurement -- all embedded (or referenced
        as sidecars) into the **same** container, in lexical order by file name
        (:meth:`chisurf.plugins.core.formats.pto.Measurement.create`).
    keep_original : bool
        When ``False``, every vendor file passed in is deleted -- but only
        once the freshly written container's own checksum verifies clean, so
        a corrupted write never costs a source.
        Cannot be False when *as_sidecar* is True or *raw_data* is ``"sidecar"``.
    out_dir : str or pathlib.Path, optional
        Directory for the container. Defaults to beside the first
        (lexically) vendor file.
    raw_data : {"embed", "sidecar"}, optional
        ``"embed"`` (default) copies each file in verbatim; ``"sidecar"`` keeps
        the raw bytes in the external file beside the container.
    as_sidecar : bool, optional
        Convenience alias for ``raw_data="sidecar"``.

    Returns
    -------
    pathlib.Path
        The container. One that is there already and holds analyses is never written over:
        with the same photons it is kept as it is, with others it is moved aside
        (``<stem>.stale-<time>.pto``) and a new one written.

    Raises
    ------
    PtoMfdbError
        If the container fails its own checksum verification, or if
        *keep_original* is False when sidecar mode is selected.
    """
    use_sidecar = (raw_data == "sidecar") or bool(as_sidecar)
    if use_sidecar and not keep_original:
        raise PtoMfdbError("cannot delete original raw files when raw_data='sidecar'")

    raw_paths = [Path(path)] if isinstance(path, (str, Path)) else [Path(p) for p in path]
    kept = _keep_analyses(raw_paths, out_dir, embedded=not use_sidecar)
    if kept is not None:
        target = kept
    else:
        with Measurement.create(
            raw_paths,
            out_dir=out_dir,
            raw_data=raw_data,
            as_sidecar=as_sidecar,
        ) as measurement:
            target = measurement.path

    if not keep_original:
        with Measurement.open(target, writable=False) as check:
            problems = check.verify()
        if problems:
            sources = ", ".join(str(p) for p in raw_paths)
            raise PtoMfdbError(
                f"{target} failed verification, keeping {sources}: " + "; ".join(problems)
            )
        for raw in raw_paths:
            raw.unlink()
    return target


def extract(path: str | Path, *, out_dir=None, results: bool = True) -> list[Path]:
    """Unpack a `.pto` back into the files it was packed from, plus its results.

    The read half of :func:`convert`, and the whole of it: a container holds the
    instrument data *and* every analysis run against it, so unpacking one that
    returned only the vendor files would leave the results locked in the format
    they were meant to be recoverable from. What comes out is what a session
    working in folders would have on disk —

    ::

        m000.spc                                     the original, byte for byte
        countrate_All 0.2000#60/bi4_bur/m000.bur     one folder per analysis
        sliding_window_All 0.0101#60/bi4_bur/m000.bur

    — tab-separated text, the format the external tools read. Inside the
    container the same tables are stored as binary columns, which is what makes
    them cheap to open; text is for leaving.

    The vendor half delegates to :meth:`Measurement.disassemble`, which writes
    the instrument bytes back out exactly and verifies the checksum while doing
    it, so "the original is recoverable" stays a checked claim.

    Parameters
    ----------
    path : str or pathlib.Path
        A `.pto` container.
    out_dir : str or pathlib.Path, optional
        Directory to unpack into. Defaults to beside *path*.
    results : bool
        Write the analysis folders as well. ``False`` recovers only the
        instrument files -- for a caller that wants the original and nothing
        else, e.g. to hand it to an instrument's own software.

    Returns
    -------
    list of pathlib.Path
        Everything written: the instrument file(s) first -- normally one, but a
        container stacking several measurements writes each of them back out --
        then one `.bur` per analysis found.
    """
    from chisurf.plugins.core.formats.analysis_path import export_tree

    target_dir = Path(out_dir) if out_dir is not None else Path(path).parent
    with Measurement.open(path, writable=False) as measurement:
        written = list(measurement.disassemble(target_dir))
    if results:
        # One call, and it knows nothing about bursts: a container's analyses
        # are addressed and unpacked by one scheme, so an analysis that has
        # never heard of `.pto` is unpacked by it too.
        written.extend(export_tree(path, target_dir))
    return written
