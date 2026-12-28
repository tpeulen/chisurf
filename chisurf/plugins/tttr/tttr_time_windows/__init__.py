"""TTTR Time-Window Splitter.

Split TTTR files into fixed-duration time windows and store them as a
burst run (first and last photon of each window) in the measurement's
container.
"""

from __future__ import annotations

# Plugin brand icon (unified emoji set)
icon = "🪟"

from pathlib import Path

from chisurf.core.plugin import load_manifest

_manifest = load_manifest(Path(__file__).with_name("manifest.json"))
if _manifest is not None:
    name = _manifest.display_name
    cli_entrypoint = _manifest.entrypoints.cli or ""
else:
    name = "Tools:Converter:TTTR→Time-Window BIDs"
    cli_entrypoint = ""
