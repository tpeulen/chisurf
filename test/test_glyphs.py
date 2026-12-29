"""Tests for the canonical glyph registry (:mod:`chisurf.core.glyphs`).

The registry holds the pictographic icons used in ChiSurf's windows.
"""

from chisurf.core import glyphs

Glyphs = glyphs.Glyphs


def test_delete_and_settings_are_colour_emoji():
    # Text-default symbols carry an explicit variation selector.
    assert Glyphs.SETTINGS.endswith(glyphs.VS16)
    assert Glyphs.DELETE.endswith(glyphs.VS16)
