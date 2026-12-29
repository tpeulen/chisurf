"""F-test / χ²-max calculator plugin.

Compare two nested model fits (confidence ↔ χ² threshold) and compute the
χ²-max upper limit of a single fit at a confidence level. The GUI is a
emtk app over its AutoForm spec (:mod:`chisurf.plugins.core.f_test.gui.app`,
``gui/ftest.view.json``).
"""

from __future__ import annotations

if __name__ == "__main__":
    from chisurf.emtk.__main__ import main as _launch

    _launch(["--plugin", "f_test"])
