"""Plugins take their input from the Datasets workspace (chisurf.core.plugin.workspace_input)."""

from __future__ import annotations

import pytest

from chisurf.core.plugin.manifest import _validate_accepts
from chisurf.core.plugin.workspace_input import (
    WorkspaceInput,
    address_of,
    build_payload,
    input_section,
    matches,
    parse,
    plugins_accepting,
    validate,
    with_workspace_input,
    workspace_rows,
)

PHOTONS = {
    "uid": "p1",
    "name": "m000.spc",
    "kind": "photons",
    "experiment": "Single photon counting",
    "filename": "/data/m000.pto/m000.spc",
    "link_status": "ok",
}
BURSTS = {
    "uid": "b1",
    "name": "burstwise",
    "kind": "bursts",
    "experiment": "Single photon counting",
    "filename": "/data/m000.pto/burstwise",
    "link_status": "ok",
    "result_of": "p1",
}
DECAY = {
    "uid": "d1",
    "name": "decay",
    "kind": "decay",
    "experiment": "TCSPC",
    "filename": "/x/d.dat",
}
SETUP = {
    "uid": "s1",
    "name": "setup.json",
    "kind": "setup",
    "experiment": "Instrument setup",
    "filename": "/x/setup.json",
    "link_status": "ok",
}
PHOTON_IMAGE = {
    "uid": "i1",
    "name": "beads.ptu",
    "kind": "image",
    "experiment": "Imaging",
    "filename": "/x/beads.ptu",
    "link_status": "ok",
    "representation": "photons",
}


def test_a_declaration_is_validated_and_parsed():
    raw = {"kinds": ["photons"], "many": True, "key": "files", "with_setup": True}
    assert validate(raw) == []
    spec = parse(raw)
    assert spec == WorkspaceInput(kinds=["photons"], many=True, key="files", with_setup=True)
    assert validate({"kinds": ["nonsense"]})  # an unknown kind is an error
    assert validate({"many": True})  # names no kind and no experiment
    assert validate({"kinds": ["image"], "representations": ["colour"]})


def test_required_keys_the_workspace_cannot_give_are_refused_in_the_manifest():
    accepts = [
        {
            "name": "tttr_trace",
            "receive": "m:f",
            "required": ["file", "window_ms"],
            "from_workspace": {"kinds": ["photons"], "key": "file"},
        }
    ]
    errors = _validate_accepts({"accepts": accepts})
    assert any("window_ms" in e for e in errors)
    accepts[0]["from_workspace"]["defaults"] = {"window_ms": 1.0}
    assert _validate_accepts({"accepts": accepts}) == []


def test_a_linked_row_is_its_address_and_a_session_row_is_its_uid():
    assert address_of(PHOTONS) == "/data/m000.pto/m000.spc"
    assert address_of(DECAY) == "@d1"  # read from a text file, lives in the session


def test_matching_by_kind_experiment_and_image_representation():
    assert matches(WorkspaceInput(kinds=["photons"]), PHOTONS)
    assert not matches(WorkspaceInput(kinds=["photons"]), BURSTS)
    assert matches(WorkspaceInput(experiments=["TCSPC"]), DECAY)
    assert matches(WorkspaceInput(kinds=["image"], representations=["photons"]), PHOTON_IMAGE)
    assert not matches(WorkspaceInput(kinds=["image"], representations=["intensity"]), PHOTON_IMAGE)


def test_the_payload_carries_addresses_uids_a_setup_and_the_defaults():
    one = WorkspaceInput(kinds=["photons"], key="file", defaults={"window_ms": 1.0})
    assert build_payload(one, [PHOTONS]) == {
        "file": "/data/m000.pto/m000.spc",
        "datasets": ["p1"],
        "window_ms": 1.0,
    }
    with pytest.raises(ValueError):
        build_payload(one, [PHOTONS, PHOTONS])  # one at a time
    many = WorkspaceInput(kinds=["photons"], many=True, key="files", with_setup=True)
    payload = build_payload(many, [PHOTONS, SETUP])
    assert payload["files"] == ["/data/m000.pto/m000.spc"]
    assert payload["setup"] == "/x/setup.json"


def test_the_source_of_a_row_tells_more_than_its_name():
    spec = WorkspaceInput(kinds=["photons", "bursts"])
    file = {**PHOTONS, "name": "trace_1.spc", "filename": "/data/monday/trace_1.spc"}
    run = {**BURSTS, "name": "runBursts#1"}
    rows = workspace_rows(spec, [PHOTONS, file, run])
    assert [row["source"] for row in rows] == ["m000.pto", "monday", "burstwise"]


def test_the_rows_a_tool_takes_and_the_tools_a_row_goes_to():
    rows = workspace_rows(WorkspaceInput(kinds=["bursts"]), [PHOTONS, BURSTS, DECAY])
    assert [r["uid"] for r in rows] == ["b1"]
    assert rows[0]["result_of"] == "p1" and rows[0]["source"] == "m000.pto"
    catalog = {
        "tool_a": {
            "accepts": [
                {
                    "name": "x",
                    "receive": "m:f",
                    "from_workspace": {"kinds": ["photons"], "many": True},
                }
            ]
        },
        "tool_b": {
            "accepts": [{"name": "y", "receive": "m:f", "from_workspace": {"kinds": ["decay"]}}]
        },
        "tool_c": {"accepts": [{"name": "z", "receive": "m:f"}]},  # not fed from the workspace
    }
    assert [p for p, _ in plugins_accepting(catalog, [PHOTONS])] == ["tool_a"]
    assert [p for p, _ in plugins_accepting(catalog, [DECAY])] == ["tool_b"]
    assert plugins_accepting(catalog, [DECAY, DECAY]) == []  # tool_b takes one at a time


def test_duplicate_input_names_show_enough_parent_folders_without_changing_addresses():
    from chisurf.core.plugin.workspace_input import _unique_display_names

    rows = [
        {"name": "H2O.ptu", "address": "/one/day/H2O.ptu", "uid": "1"},
        {"name": "H2O.ptu", "address": "/two/day/H2O.ptu", "uid": "2"},
        {"name": "H2O.ptu", "address": "/three/other/H2O.ptu", "uid": "3"},
        {"name": "H2O.ptu", "address": "/three/other/H2O.ptu", "uid": "4"},
        {"name": "sample.ptu", "address": "/one/sample.ptu", "uid": "5"},
    ]
    result = _unique_display_names(rows)
    assert [r["name"] for r in result] == [
        "one/day/H2O.ptu",
        "two/day/H2O.ptu",
        "three/other/H2O.ptu",
        "three/other/H2O.ptu (2)",
        "sample.ptu",
    ]
    assert [r["address"] for r in result] == [r["address"] for r in rows]
    assert all(r["name"] == "H2O.ptu" for r in rows[:4])


def test_the_generated_input_section_goes_first_once():
    one = input_section(WorkspaceInput(kinds=["photons"]))
    table = one["sections"][0]["options"]
    assert (
        table["source"] == "workspace_input_rows"
        and table["selected_call"] == "workspace_input_selected"
    )
    assert table["tooltip_key"] == "address"
    many = input_section(WorkspaceInput(kinds=["photons"], many=True))
    assert many["sections"][0]["options"]["selection_attr"] == "workspace_input_selection"
    row = many["sections"][-1]["sections"]  # the button and what to do, side by side
    # the example's button stands in that row too, and is there when the list is hidden
    shown = input_section(WorkspaceInput(kinds=["setup"], example="chisurf.a:b"))["sections"][-1]
    assert [b["label"] for b in shown["sections"][0]["buttons"]] == ["Load example"]
    assert "hidden_when" not in shown["sections"][0]
    assert row[0]["buttons"][0]["action"] == "workspace_input_use"
    assert row[1]["source"] == "workspace_input_hint"
    view = {"sections": [{"type": "panel", "title": "Settings", "sections": []}]}
    once = with_workspace_input(view, WorkspaceInput(kinds=["photons"]))
    twice = with_workspace_input(once, WorkspaceInput(kinds=["photons"]))
    assert [s["title"] for s in twice["sections"]] == ["Input", "Settings"]
    assert view["sections"][0]["title"] == "Settings"  # the original is not modified


class _Taker:
    """The Input section's model half, recording what it hands over."""

    def __init__(self):
        from chisurf.core.plugin.workspace_input import WorkspaceInputMixin

        class Model(WorkspaceInputMixin):
            pass

        self.model = Model()
        self.handed: list = []
        self.model._workspace_input_deliver = lambda rows: self.handed.append(
            [r["uid"] for r in rows]
        )


def test_rows_are_added_from_the_context_menu_or_dragged_down_into_the_tool():
    section = input_section(WorkspaceInput(kinds=["photons"], many=True))
    options = section["sections"][0]["options"]
    assert options["drag_call"] == "workspace_input_drag"
    assert [i["call"] for i in options["context_menu"]] == ["workspace_input_add"]
    taker = _Taker()
    other = dict(PHOTONS, uid="p2", name="m001.spc")
    taker.model.workspace_input_add(PHOTONS)  # right-click, Add to this tool
    taker.model.workspace_input_selection = [PHOTONS, other]
    taker.model.workspace_input_add(other)  # on a selected row: the whole selection
    taker.model.workspace_input_drag(PHOTONS, 10.0, 400.0, False)  # still moving
    taker.model.workspace_input_drag(PHOTONS, 10.0, 60.0, True, on_table=True)  # back on the table
    taker.model.workspace_input_drag(dict(PHOTONS, uid="p3"), 10.0, 400.0, True)  # into the tool
    assert taker.handed == [["p1"], ["p1", "p2"], ["p3"]]


def test_a_group_is_one_folded_row_and_hands_over_its_members(monkeypatch):
    """Files dropped together are a workspace group: the Input table shows it as one row (folded,
    its files as children) and Use selected / Add to this tool / a drag on it hand over its files."""
    import chisurf.core.plugin.workspace_input as wi

    members = [dict(PHOTONS, uid=f"p{i}", name=f"m00{i}.spc") for i in range(3)]
    group = {"uid": "g1", "name": "sm_dna (3)", "kind": "", "members": members}
    spec = WorkspaceInput(kinds=["photons"], many=True)
    assert [r["uid"] for r in workspace_rows(spec, [group, DECAY])] == ["p0", "p1", "p2"]  # flat
    rows = workspace_rows(spec, [group, DECAY], tree=True)
    assert [(r["uid"], r.get("parent")) for r in rows] == [
        ("g1", ""),
        ("p0", "g1"),
        ("p1", "g1"),
        ("p2", "g1"),
    ]
    assert rows[0]["group"] == 3 and "3 × Photons" in rows[0]["kind_label"]
    options = input_section(spec)["sections"][0]["options"]
    assert (
        options["tree_key"] == "parent" and options["expanded_attr"] == "workspace_input_expanded"
    )

    taker = _Taker()
    taker.model.workspace_input_plugin = "x"
    monkeypatch.setattr(taker.model.__class__, "_workspace_input", lambda self: (None, spec))
    monkeypatch.setattr(wi, "_api_rows", lambda: [group, DECAY])
    shown = taker.model.workspace_input_rows()
    assert taker.model.workspace_input_expanded == set()  # folded at first
    taker.model.workspace_input_add(shown[0])
    taker.model.workspace_input_selection = [shown[0], shown[2]]  # the group and one of its files
    taker.model.workspace_input_use()
    taker.model.workspace_input_drag(shown[0], 10.0, 400.0, True)
    assert taker.handed == [["p0", "p1", "p2"]] * 3


def test_a_same_named_file_in_another_folder_is_not_the_dataset(tmp_path, monkeypatch):
    """resolve_dataset matches m.ptu to its m.pto beside it, never a same-named file elsewhere."""
    from types import SimpleNamespace

    from chisurf.core.plugin import workspace_input as wi

    old = SimpleNamespace(address=str(tmp_path / "demos" / "fcs_demo.spc"), filename="")
    beside = SimpleNamespace(address=str(tmp_path / "data" / "m.pto"), filename="")
    monkeypatch.setattr("chisurf.core.api.dataset_objects", lambda: [old, beside])
    assert wi.resolve_dataset(str(tmp_path / "data" / "fcs_demo.spc")) is None
    assert wi.resolve_dataset(str(tmp_path / "data" / "m.ptu")) is beside


@pytest.mark.parametrize("many", [False, True])
def test_the_hint_says_the_whole_sentence_in_a_narrow_column(many):
    """It was cut to "... drop files on the ChiSurf win…", the one line that says how data gets in."""
    from emtk import im
    from emtk.app import ImApp
    from emtk.testing import Driver
    from emtk.view_form import FormState, draw_sections

    section = input_section(WorkspaceInput(kinds=["decay"], many=many))
    model, form = _Taker().model, FormState()
    model.workspace_input_rows = lambda: []

    def render():
        im.begin("Tool")
        im.set_window_pos((0, 0))
        im.set_window_size((240, 400))
        draw_sections([section], model, form)
        im.end()

    driver = Driver(ImApp(render), (240, 400))
    driver.frame(3)
    text = " ".join(driver.painter.strings)
    assert "drop the files on the ChiSurf window, or use File, Add data…" in " ".join(text.split())


def test_use_selected_is_grey_until_a_row_is_selected_and_keeps_the_tools_own_rule():
    from chisurf.core.plugin.workspace_input import WorkspaceInputMixin

    class Plain(WorkspaceInputMixin):
        pass

    class Tool(WorkspaceInputMixin):
        def enabled(self, name):
            return name == "run"

    class Derived(Tool):
        def enabled(self, name):
            return name == "stop" or super().enabled(name)

    for model in (Plain(), Tool(), Derived()):
        assert not model.enabled("workspace_input_use")
        model.workspace_input_selection = [{"uid": "a"}]
        assert model.enabled("workspace_input_use")
    assert Plain().enabled("anything")
    assert Tool().enabled("run") and not Tool().enabled("stop")
    assert Derived().enabled("run") and Derived().enabled("stop") and not Derived().enabled("x")


def test_the_hint_says_what_to_add_and_how_to_pick(monkeypatch):
    from chisurf.core.plugin import workspace_input as wi

    rows: list = []
    monkeypatch.setattr(wi, "_api_rows", lambda: rows)

    class Model(wi.WorkspaceInputMixin):
        many = False

        def _workspace_input(self):
            return None, wi.WorkspaceInput(kinds=["photons"], many=self.many)

    model = Model()
    hint = model.workspace_input_hint()
    assert hint.startswith("The workspace has no photons yet") and "Add data…" in hint
    rows.append({"uid": "a", "name": "m.ptu", "kind": "photons", "address": "m.ptu"})
    assert model.workspace_input_hint() == "Click a row to work on it."
    model.many = True
    assert "Use selected" in model.workspace_input_hint()


def test_the_hint_names_the_example_while_the_tool_works_on_it(monkeypatch):
    from chisurf.core.plugin import workspace_input as wi

    rows: list = []
    monkeypatch.setattr(wi, "_api_rows", lambda: rows)

    class Model(wi.WorkspaceInputMixin):
        def _workspace_input(self):
            return None, wi.WorkspaceInput(kinds=["photons"])

    model = Model()
    model.workspace_input_example_used = True
    hint = model.workspace_input_hint()
    assert hint.startswith("The example is in use, the workspace has no photons.")
    assert "Add data…" in hint
    rows.append({"uid": "a", "name": "m.ptu", "kind": "photons", "address": "m.ptu"})
    assert model.workspace_input_hint() == "The example is in use. Click a row to work on it."
    model.workspace_input_status = "Using m.ptu"
    assert model.workspace_input_hint() == "Using m.ptu"


@pytest.mark.parametrize("many", [False, True])
def test_without_saved_settings_one_line_stands_for_the_empty_list(many, monkeypatch):
    """Settings are an extra: three empty tables above the first control hid what to do first."""
    from emtk import im
    from emtk.app import ImApp
    from emtk.testing import Driver
    from emtk.view_form import FormState, draw_sections

    from chisurf.core.plugin import workspace_input as wi

    rows: list = []
    monkeypatch.setattr(wi, "_api_rows", lambda: rows)
    declared = WorkspaceInput(kinds=["setup"], many=many)

    class Model(wi.WorkspaceInputMixin):
        def _workspace_input(self):
            return None, declared

    model, form = Model(), FormState()

    def render():
        im.begin("Tool")
        im.set_window_pos((0, 0))
        im.set_window_size((500, 400))
        form.rects.clear()
        draw_sections([input_section(declared)], model, form)
        im.end()

    driver = Driver(ImApp(render), (500, 400))
    driver.frame(3)
    shown = " ".join(driver.painter.strings)
    assert "None saved." in shown and "Data name" not in shown and "Use selected" not in shown
    rows.append({"uid": "s", "name": "a.json", "kind": "setup", "filename": "/d/a.json"})
    driver.frame(3)
    shown = " ".join(driver.painter.strings)
    assert "Data name" in shown and "None saved." not in shown
    assert ("Use selected" in shown) == many
    assert form.rects["workspace_input_rows"][3] >= 3 * 16  # the filter, the titles and its row
