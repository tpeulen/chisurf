import json

import pytest

from chisurf.emtk.plugins import manifests, native_factory


def test_a_plugin_without_a_window_has_no_factory(tmp_path):
    for key, entrypoints in [
        ("native", {"emtk": "demo:make_app"}),
        ("command", {"cli": "demo:cli"}),
    ]:
        directory = tmp_path / key
        directory.mkdir()
        (directory / "manifest.json").write_text(
            json.dumps({"id": key, "version": "1", "entrypoints": entrypoints})
        )
    assert set(manifests(tmp_path)) == {"native", "command"}
    assert native_factory("native", tmp_path) == "demo:make_app"
    with pytest.raises(ValueError, match="has no window"):
        native_factory("command", tmp_path)
    with pytest.raises(KeyError, match="Unknown plugin"):
        native_factory("missing", tmp_path)


def test_factory_initialization_does_not_override_selected_language():
    from emtk import i18n as toolkit_i18n

    from chisurf.emtk import i18n

    try:
        i18n.install("de")
        i18n.install()
        assert toolkit_i18n.get_locale() == "de"
        assert toolkit_i18n.tr("💾 Export CSV") == "💾 CSV exportieren"
    finally:
        i18n.set_locale("en")


def test_a_plugin_the_user_installed_is_in_the_menus_and_opens(tmp_path, monkeypatch):
    """The Plugin Manager installs into the settings folder; the window listed the shipped plugins only."""
    import chisurf.plugins
    from chisurf.emtk.main_app import menu_entries
    from chisurf.emtk.plugins import load_plugin, manifest

    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path))
    folder = tmp_path / "plugins"
    monkeypatch.setattr(chisurf.plugins, "__path__", [*chisurf.plugins.__path__, str(folder)])
    before = set(manifests())

    def install(package, text):
        (folder / package).mkdir(parents=True)
        (folder / package / "manifest.json").write_text(text)

    name = "my_tool_of_a_user"
    entry = f"chisurf.plugins.{name}.app:make_app"
    data = {
        "id": name,
        "version": "1",
        "display_name": "Tools:Mine",
        "entrypoints": {"emtk": entry},
    }
    install(name, json.dumps(data))
    (folder / name / "__init__.py").write_text("")
    (folder / name / "app.py").write_text("def make_app():\n    return 'the tool'\n")
    # none of these keeps the program from starting, and none takes the place of a shipped plugin
    install("broken", "{not json")
    install("nameless", "[]")
    install("impostor", json.dumps({**data, "id": "about"}))

    assert manifest(name) == data
    assert set(manifests()) == before | {name}
    assert manifests()["about"] != {**data, "id": "about"}
    assert "Mine" in [e.path[-1] for e in menu_entries()]
    assert load_plugin(name, persist=False) == "the tool"
