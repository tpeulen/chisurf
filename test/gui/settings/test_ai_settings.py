"""Settings-module and plugin-entrypoint tests for AI/LLM configuration.

The page itself is covered by ``chisurf/plugins/ai_settings/test``.
"""

import json
import pathlib
import tempfile
from unittest.mock import patch

import pytest

from chisurf.core.settings import ai_settings


class TestAISettingsModule:
    """Tests for the ai_settings module."""

    def test_default_settings_structure(self):
        """Test that default settings have the correct structure."""
        defaults = ai_settings.DEFAULT_SETTINGS
        assert "provider" in defaults
        assert "base_url" in defaults
        assert "model" in defaults
        assert "api_key" in defaults

    def test_get_provider_returns_a_known_provider(self):
        """``get_provider`` returns one of the canonical provider keys."""
        known = {key for key, *_ in ai_settings.PROVIDERS.values()}
        assert ai_settings.get_provider() in known

    def test_an_unknown_stored_provider_gives_the_default_one(self, tmp_path):
        """A settings file naming a provider ChiSurf does not know opens with the default."""
        path = tmp_path / "ai_api_settings.json"
        path.write_text(json.dumps({"selected_provider": "no_such", "no_such": {"api_key": "k"}}))
        with patch.object(ai_settings, "_get_settings_path", return_value=path):
            settings = ai_settings.get_api_settings()
        assert settings["provider"] == ai_settings.DEFAULT_PROVIDER
        assert settings["base_url"]

    def test_get_model_returns_string(self):
        """Test that get_model returns a string."""
        assert isinstance(ai_settings.get_model(), str)

    def test_get_api_settings_returns_dict(self):
        """Test that get_api_settings returns a dictionary."""
        settings = ai_settings.get_api_settings()
        assert isinstance(settings, dict)
        for key in ("provider", "base_url", "model", "api_key"):
            assert key in settings


class TestAISettingsSaveLoad:
    """Tests for save/load functionality with temp directory."""

    def test_save_settings_creates_file(self):
        """Test that save_settings creates a JSON file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = pathlib.Path(tmpdir)

            with patch.object(
                ai_settings, "_get_settings_path", return_value=tmp_path / "ai_api_settings.json"
            ):
                test_settings = {
                    "provider": "mistral",
                    "base_url": "https://api.mistral.ai/v1",
                    "model": "mistral-large-latest",
                    "api_key": "test-key-123",
                }
                assert ai_settings.save_api_settings(test_settings) is True
                assert (tmp_path / "ai_api_settings.json").exists()

    def test_load_settings_reads_file(self):
        """Test that load_settings reads from JSON file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = pathlib.Path(tmpdir) / "ai_api_settings.json"

            test_settings = {
                "base_url": "https://api.mistral.ai/v1",
                "model": "mistral-small-latest",
                "api_key": "test-mistral-key",
            }
            test_file.write_text(
                json.dumps({"selected_provider": "mistral", "mistral": test_settings})
            )

            with patch.object(ai_settings, "_get_settings_path", return_value=test_file):
                loaded = ai_settings.get_api_settings()
                assert loaded["provider"] == "mistral"
                assert loaded["base_url"] == "https://api.mistral.ai/v1"
                assert loaded["model"] == "mistral-small-latest"
                assert loaded["api_key"] == "test-mistral-key"


class TestAISettingsIntegration:
    """Integration tests for AI settings plugin (the window is the native emtk app)."""

    def test_plugin_name_defined(self):
        """Test that plugin name is defined."""
        from chisurf.plugins import ai_settings as plugin

        assert plugin.name == "Tools:AI Settings"

    def test_plugin_icon_defined(self):
        """Test that plugin icon is defined."""
        from chisurf.plugins import ai_settings as plugin

        assert plugin.icon == "🤖"
