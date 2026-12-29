"""ChiSurf opens ndX only as the emtk app.

Every route goes through :func:`chisurf.plugins.ndxplorer.gui.app.make_app` (the
manifest's ``entrypoints.emtk``) or reaches the open app through ``open_in_ndx`` /
``show_table_in_ndx``. An import of a module ndXplorer does not have fails at run
time, usually inside a ``try`` that turns it into a silently dead button, so it
fails here instead.
"""

from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[4]
PACKAGE = ROOT / "chisurf"

#: Modules and classes of ndXplorer that do not exist, however spelled.
MISSING = re.compile(
    r"ndxplorer\.core\.plot_main"
    r"|from\s+ndxplorer(?:\.core)?\s+import\s+[^\n]*\bNDXplorer\b"
    r"|\bndxplorer\.NDXplorer\b"
    r"|\bmake_ndxplorer\b"
    r"|\bndxplorer\.(?:ui|widgets|report_tool|settings_helpers|deps_installer"
    r"|phasor_integration|plugins)\b"
    r"|\bndxplorer\.analysis\.(?:send_menu|clustering|clustering_helpers|gaussian_fit"
    r"|umap_helpers|umap_progress)\b"
    r"|\bndxplorer\.plotting\.(?:curve_overlay|pg_image_widget|plot_control|plot_helpers"
    r"|plot_umap|image_items|colormaps|histograms|plot_update_helpers|api|scatter)\b"
    r"|\bndxplorer\.io\.(?:file_operations|file_open_helpers|async_loader)\b"
    r"|\bchisurf\.plugins\.ndxplorer\.window\b"
)


def test_no_chisurf_module_names_a_missing_ndx_module():
    offenders = []
    for path in sorted(PACKAGE.rglob("*.py")):
        if path == pathlib.Path(__file__).resolve():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), 1):
            if MISSING.search(line):
                offenders.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    assert not offenders, "ndXplorer has no such module or class:\n" + "\n".join(offenders)
