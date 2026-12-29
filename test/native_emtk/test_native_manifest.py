from chisurf.core.plugin.manifest import PluginManifest, validate_manifest_schema


def test_factory_entrypoint_roundtrips():
    data = {
        "id": "example",
        "version": "1.0",
        "entrypoints": {"emtk": "example.native:make_app"},
    }
    manifest = PluginManifest.from_dict(data)
    assert manifest.entrypoints.emtk == "example.native:make_app"
    assert manifest.to_dict()["entrypoints"]["emtk"] == "example.native:make_app"
    assert not validate_manifest_schema(data)
