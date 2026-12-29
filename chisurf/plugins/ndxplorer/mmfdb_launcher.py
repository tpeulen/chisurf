"""Open a registered burst selection from MMFDB in ndX.

The chisurf side of the ndX ↔ MMFDB round trip. ``mmfdb.datasets.open`` resolves
an artifact to a local path (:func:`resolve_dataset_path`), which is then opened
in ChiSurf's ndX window (:func:`chisurf.plugins.ndxplorer.gui.app.open_in_ndx`);
the picking itself is the window's File > Import > From MMFDB, the emtk dataset
picker (:class:`chisurf.emtk.dataset_picker.DatasetPicker`), filtered by
:data:`BURST_KINDS` and :data:`BURST_FORMATS`.
``modules/ndxplorer`` stays chisurf-free; this module is the only glue.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

#: Artifact kinds that can be opened in ndX: the container a burst selection wrote its bursts
#: into, and a burst folder on disk that was registered by its path.
BURST_KINDS = ["processed_data", "external_reference"]
#: Data formats to show: containers and burst folders.
BURST_FORMATS = ["pto", "directory"]


def resolve_dataset_path(client: Any, artifact_id: str) -> str | None:
    """Resolve an MMFDB artifact to a local readable path via ``mmfdb.datasets.open``."""
    if not artifact_id:
        return None
    result = client.call("mmfdb.datasets.open", {"artifact_id": artifact_id}) or {}
    return result.get("local_path") or result.get("path")


def open_path_in_ndxplorer(path: str) -> Any:
    """Open ``path`` in ndX: the open ndX window, else a new one in the ChiSurf window.

    Through :func:`chisurf.plugins.ndxplorer.gui.app.open_in_ndx`. Returns the ndX app (with
    the emtk shell open: the shell's record of the ndX dock, which opens the path once it is
    built), or ``None`` if ndX could not be opened.
    """
    from chisurf.plugins.ndxplorer.gui.app import open_in_ndx

    try:
        return open_in_ndx(path)
    except Exception as exc:  # noqa: BLE001 - the caller says "could not be opened"
        logger.error("ndX could not be opened: %s", exc)
        return None


def send_path_to_ndxplorer(path: str, parent: Any = None) -> Any:
    """Open a burst-selection output path (e.g. just produced) in ndX."""
    if not path:
        return None
    return open_path_in_ndxplorer(path)
