"""PSF Determination: the point spread function from images of beads.

- :mod:`.api`      — pure PSF computation (``gaussian_3d``, ``extract_roi``,
  ``fit_3d_gaussian``, ``detect_beads``, ``fit_all_beads``) + dataclasses + contract.
- :mod:`.backend`  — ZMQ/JSON-RPC service handlers.
- :mod:`.cli`      — ``psf-determination`` command-line interface.
- :mod:`.gui`      — the window: :class:`~.gui.view_model.PsfViewModel` drawn by
  :mod:`.gui.app` from ``gui/psf.view.json``.
"""

from __future__ import annotations

import json as _json
from pathlib import Path as _Path

name = "Spectroscopy:Imaging:PSF Determination"

_manifest_path = _Path(__file__).parent / "manifest.json"
if _manifest_path.exists():
    _manifest = _json.loads(_manifest_path.read_text(encoding="utf-8"))
    name = _manifest.get("display_name", name)

cli_entrypoint = "psf-determination=chisurf.plugins.microscopy.psf_determination.cli:cli"
