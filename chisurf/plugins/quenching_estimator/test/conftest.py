"""Markers the QuEst engine tests use.

``needs_av`` marks a test that computes an accessible volume through IMP.bff. In
ChiSurf IMP.bff is a hard dependency, so the marker only documents the need; it
skips nothing.

The engine's pinned numbers were recorded with the link search of the FPS program. IMP.bff's
default is the faster one since 2026-12-01 (``IMP_BFF_AV_LINK_SEARCH``; its volumes are about
8 % smaller), so the tests ask for ``fps``, as IMP.bff's own suite does.
"""

import pytest


@pytest.fixture(autouse=True)
def _fps_link_search(monkeypatch):
    monkeypatch.setenv("IMP_BFF_AV_LINK_SEARCH", "fps")


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "needs_av: computes an accessible volume through IMP.bff (a hard dependency)"
    )
