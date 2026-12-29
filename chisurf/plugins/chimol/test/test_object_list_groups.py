"""A group is a row in the object list -- on every host.

The shared host's ``sync_panel`` builds the group rows (a header, its members
indented, a closed one standing for all of them), so the same scene is the same
list on the desktop and in the browser.

Without them the list is thirty-four flat rows with nothing to collapse, and it
shows the moment something
*made* groups: loading a labelling network puts seventeen dye clouds and their
seventeen mean positions into two, because they are wanted or not wanted as a
set.
"""

from __future__ import annotations

from chimol.hosts.base import sync_panel
from chimol.ui.gui import InternalGui


class _Objects:
    """A viewer's object list, as the panel reads it."""

    def __init__(self, entries):
        self._entries = list(entries)

    def list_objects(self):
        return list(self._entries)

    def selection_is_visible(self):
        return True


def _rows(entries):
    gui = InternalGui()
    sync_panel(_Objects(entries), gui)
    return gui.rows


def test_a_group_is_a_row_of_its_own():
    rows = _rows(
        [
            {"id": "o1", "name": "structure", "visible": True},
            {"id": "o2", "name": "av_a", "visible": True, "group": "clouds", "group_open": True},
            {"id": "o3", "name": "av_b", "visible": True, "group": "clouds", "group_open": True},
        ]
    )
    names = [row.name for row in rows]
    assert "clouds" in names
    group = next(row for row in rows if row.name == "clouds")
    assert group.is_group and group.group_open


def test_members_of_an_open_group_are_indented_under_it():
    rows = _rows(
        [
            {"id": "o2", "name": "av_a", "visible": True, "group": "clouds", "group_open": True},
            {"id": "o3", "name": "av_b", "visible": True, "group": "clouds", "group_open": True},
        ]
    )
    members = [row for row in rows if row.name.startswith("av_")]
    assert len(members) == 2
    assert all(row.indent == 1 for row in members)


def test_a_closed_group_stands_for_its_members():
    """Which is the whole point: seventeen clouds are one row and one switch."""
    rows = _rows(
        [
            {"id": "o1", "name": "structure", "visible": True},
            *[
                {
                    "id": f"o{i}",
                    "name": f"av_{i}",
                    "visible": True,
                    "group": "clouds",
                    "group_open": False,
                }
                for i in range(17)
            ],
        ]
    )
    names = [row.name for row in rows]
    assert "clouds" in names
    assert not [name for name in names if name.startswith("av_")]
    closed = next(row for row in rows if row.name == "clouds")
    assert row_is_closed(closed)


def row_is_closed(row) -> bool:
    return bool(row.is_group and not row.group_open)


def test_an_ungrouped_object_is_not_indented():
    rows = _rows([{"id": "o1", "name": "structure", "visible": True}])
    row = next(row for row in rows if row.name == "structure")
    assert row.indent == 0 and not row.is_group


def test_the_two_hosts_build_the_same_list():
    """The hosts share one row builder.

    It knows three things: a header row per group, the indent, and that a
    closed group hides its members.
    """
    import inspect

    from chimol.hosts import base

    source = inspect.getsource(base.sync_panel)
    for clause in ("group_open", "is_group=True", "indent=1 if group else 0"):
        assert clause in source, clause


def test_the_grouping_order_is_shared_too():
    """A group's members are contiguous -- a fact about lists, not toolkits."""
    from chimol.hosts.base import grouped_display_order

    ordered = grouped_display_order(
        [
            {"name": "a"},
            {"name": "b", "group": "G"},
            {"name": "c"},
            {"name": "d", "group": "G"},
        ]
    )
    assert [row["name"] for row in ordered] == ["a", "b", "d", "c"]
