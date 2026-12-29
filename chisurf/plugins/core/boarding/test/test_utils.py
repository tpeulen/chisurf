"""Tests for the boarding utils module."""

from __future__ import annotations

import pathlib

from chisurf.plugins.core.boarding import utils


class TestImportCheck:
    """Tests for the import_check function."""

    def test_existing_module(self) -> None:
        """Test checking for an existing module."""
        ok, msg = utils.import_check("os")
        assert ok is True
        assert msg == "ok"

    def test_nonexistent_module(self) -> None:
        """Test checking for a nonexistent module."""
        ok, msg = utils.import_check("nonexistent_module_xyz_123")
        assert ok is False
        assert "No module named" in msg

    def test_standard_library_module(self) -> None:
        """Test checking for a standard library module."""
        ok, msg = utils.import_check("pathlib")
        assert ok is True
        assert msg == "ok"


class TestSettingsPaths:
    """Tests for the settings_paths function."""

    def test_returns_dict(self) -> None:
        """Test that settings_paths returns a dictionary."""
        result = utils.settings_paths()
        assert isinstance(result, dict)

    def test_contains_expected_keys(self) -> None:
        """Test that settings_paths contains expected keys."""
        result = utils.settings_paths()
        expected_keys = [
            "user_settings_dir",
            "settings_chisurf_yaml",
            "settings_colors_yaml",
            "anisotropy_corrections_json",
            "detector_setups_json",
            "styles_dir",
            "plugins_dir",
            "logs_dir",
        ]
        for key in expected_keys:
            assert key in result

    def test_values_are_paths(self) -> None:
        """Test that all values in settings_paths are pathlib.Path objects."""
        result = utils.settings_paths()
        for key, value in result.items():
            assert isinstance(value, pathlib.Path)
