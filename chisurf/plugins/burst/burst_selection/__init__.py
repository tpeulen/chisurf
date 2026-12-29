"""Single Molecule Burst Selection Plugin.

The tool is the emtk app ``gui.native:create_app`` over the toolkit-free model ``gui.model``; the search, the CLI and the
backend services import no GUI toolkit either.
"""

from __future__ import annotations

from pathlib import Path

from chisurf.core.plugin import load_manifest

name = load_manifest(Path(__file__).with_name("manifest.json")).display_name
