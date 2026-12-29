"""In the look the program opens with, a number field is as wide as a number, not as its window."""

import pytest

pytest.importorskip("emtk")

from emtk import theme  # noqa: E402

from chisurf.emtk.plugins import load_plugin  # noqa: E402
from chisurf.plugins.emtk_test_input import Driver  # noqa: E402

SIZE = (1200, 800)

#: The number fields of tools whose forms take the whole width of their window.
TOOLS = {
    "traj_convert": ("first_frame", "last_frame", "stride"),
    "traj_join": ("chunk_size",),
    "traj_align": ("stride",),
    "traj_remove_clashes": ("stride", "min_distance"),
    "traj_rotate_translate": ("stride",),
    "traj_energy_calculator": ("cutoff_ca", "cutoff_hbond", "potential_weight", "stride"),
    "traj_fret": ("stride", "forster_radius", "tau0", "t_step"),
}


@pytest.fixture
def look():
    before = theme.current_theme()
    theme.apply_theme("dark")
    yield
    theme.apply_theme(before)


@pytest.mark.parametrize("tool", sorted(TOOLS))
def test_a_number_field_does_not_fill_the_line(look, tool):
    ui = Driver(load_plugin(tool, persist=False), size=SIZE)
    try:
        ui.draw(3)
        wide = {name: ui.app.item_rects[name][2] for name in TOOLS[tool]}
        assert max(wide.values()) <= SIZE[0] / 2, wide
    finally:
        ui.app.close()
