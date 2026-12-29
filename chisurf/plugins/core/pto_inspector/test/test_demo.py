"""The demo container the inspector tour opens is a real, readable .pto."""

from chisurf.plugins.core.pto_inspector.core import PtoInspection
from chisurf.plugins.core.pto_inspector.demo import make_demo


def test_demo_container_opens_with_its_two_tables(tmp_path):
    path = make_demo(tmp_path)
    assert path.suffix == ".pto" and path.is_file()
    with PtoInspection(path) as inspection:
        names = {item.name for item in inspection.infos()}
    assert {"bursts", "lifetimes G|G"} <= names


def test_demo_container_exports_as_a_burst_folder(tmp_path):
    """The export accepts the container the inspector ships as its demo."""
    from chisurf.plugins.core.formats.fluorescence.burst_folder_export import export_burst_folder

    path = make_demo(tmp_path / "demo")
    written = export_burst_folder(path, tmp_path / "out")
    assert any(p.parent.name == "bg4" for p in written)  # the G|G lifetime companion
