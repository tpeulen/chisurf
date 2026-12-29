"""Every shipped view spec and guided tour follows the declared scheme.

Why this suite exists
---------------------
Two formats are written by hand, by everyone, in every plugin: the AutoForm
**view spec** (``*.view.json``) and the **guided tour** (``gui/guide.json``).
Both loaders are forgiving, and in the same expensive way:
:func:`chisurf.core.dataspec.load_view_spec` keeps only the keys its dataclasses
declare and **silently drops the rest**, and the tour loader returns an empty
tour rather than raising. A misspelled key is therefore not an error -- it is a
control that never appears, or a step pointing at nothing, found by a user.

Writing this suite found nine real defects that had shipped:

* ``rebuild_on_change`` on three ``value`` sections -- only ``choice``
  implements it, and :class:`~chisurf.core.dataspec.ChoiceSection` says in its
  own docstring why ``value``/``toggle`` deliberately do not (a rebuild
  mid-drag on a spin box). The three specs asked for a rebuild and got nothing;
* ``kind: "combo"`` on a ``choice`` -- the key is ``style``;
* ``kind: "path"`` twice, which is not one of the implemented kinds, so both
  rendered as a plain string field with **no browse button** and nothing to say
  so;
* ``n_col`` on an ``info``, ``key`` on an ``info``, ``hide_label`` on a
  ``value`` -- all dropped;
* and in the tours, **nine steps using ``target.widget``** where the loader
  reads ``target.name``. Nine steps that resolved to nothing and rendered as a
  centred bubble pointing at no control at all -- in a *guided tour*, whose
  entire purpose is pointing at controls.

None of those raised anything, anywhere.

The scheme is generated from the loader's own dataclasses
---------------------------------------------------------
:mod:`chisurf.core.dataspec.schema` derives the view scheme from
``_SECTION_TYPES``, so it cannot drift from the code the way a transcription
would. What this suite adds is the other half: that the *files* follow it, that
the written ``schemas/*.schema.json`` still match the generator, and -- the test
that keeps the rest honest -- that the scheme actually **rejects** something.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from chisurf.core.dataspec.schema import (
    GUIDE_SCHEMA_PATH,
    VIEW_SCHEMA_PATH,
    build_guide_schema,
    build_view_schema,
    validate_guide,
    validate_view_spec,
)

_ROOT = pathlib.Path(__file__).resolve().parents[1]

#: Trees that ship user interfaces. ``build/`` is excluded deliberately: it
#: holds copies, and a failure there names a path nobody edits.
_SEARCH = ("chisurf", "modules")


def _find(pattern: str) -> list[pathlib.Path]:
    found: list[pathlib.Path] = []
    for tree in _SEARCH:
        base = _ROOT / tree
        if base.exists():
            found.extend(
                path
                for path in base.rglob(pattern)
                if "build" not in path.parts and ".pixi" not in path.parts
            )
    return sorted(found)


VIEW_SPECS = _find("*.view.json")
GUIDES = _find("guide.json")


def _label(path: pathlib.Path) -> str:
    return str(path.relative_to(_ROOT))


# --------------------------------------------------------------------- files


def test_there_are_view_specs_and_guides():
    """The premise. An empty glob would make every test below vacuous."""
    assert len(VIEW_SPECS) > 50, f"only found {len(VIEW_SPECS)} view specs"
    assert len(GUIDES) > 10, f"only found {len(GUIDES)} guides"


@pytest.mark.parametrize("path", VIEW_SPECS, ids=_label)
def test_a_view_spec_follows_the_scheme(path):
    """Every key is one the loader reads.

    A key it does not read is dropped in silence, so this is the only place the
    difference between "declared" and "honoured" is ever visible.
    """
    problems = validate_view_spec(json.loads(path.read_text(encoding="utf-8")))
    assert not problems, f"{_label(path)}:\n  " + "\n  ".join(problems)


@pytest.mark.parametrize("path", GUIDES, ids=_label)
def test_a_guide_follows_the_scheme(path):
    """Same, for tours -- where an unread key means a step points at nothing."""
    problems = validate_guide(json.loads(path.read_text(encoding="utf-8")))
    assert not problems, f"{_label(path)}:\n  " + "\n  ".join(problems)


@pytest.mark.parametrize("path", VIEW_SPECS, ids=_label)
def test_a_view_spec_still_loads(path):
    """Use the declaration's actual reader and retain its native metadata.

    Native containers and parameter-table templates are not Qt dataclass
    controls. Loading those through the Qt parser rejected valid declarations
    even though their native readers already rendered them.
    """
    import dataclasses

    from emtk.widgets.view_spec import load_view_spec as load_native
    from ndxplorer.app.parameter_table import expand

    from chisurf.core.dataspec import _SECTION_TYPES, load_view_spec

    original = json.loads(path.read_text(encoding="utf-8"))
    native = load_native(path)
    assert native == original
    sections = native.get("sections", ())
    if "section" in native:
        sections = [native["section"]]
        assert not validate_view_spec({"sections": sections})

    def needs_native(items):
        for section in items:
            cls = _SECTION_TYPES.get(section.get("type", "parameter_group"))
            if cls is None:
                return True
            fields = {field.name for field in dataclasses.fields(cls)} | {"type", "_comment"}
            if set(section) - fields:
                return True
            if needs_native(section.get("sections", ())):
                return True
        return False

    if not needs_native(sections) and "section" not in native:
        load_view_spec(path)
    if any(section.get("type") == "parameter_table" for section in _walk_sections(sections)):
        expanded = expand({"sections": list(sections)})
        assert not validate_view_spec(expanded)


def _walk_sections(sections):
    """Yield native declarations, including nested containers."""
    for section in sections:
        yield section
        yield from _walk_sections(section.get("sections", ()))


# ------------------------------------------------------------------- scheme


def test_the_written_schemas_match_the_generator():
    """The shipped ``.schema.json`` files are what editors and CI read.

    They are generated, so this fails whenever a section field is added to the
    loader without regenerating -- which would otherwise leave a schema quietly
    disagreeing with the code it came from.

    Regenerate with ``python -m chisurf.core.dataspec.schema``.
    """
    for path, generated in (
        (VIEW_SCHEMA_PATH, build_view_schema()),
        (GUIDE_SCHEMA_PATH, build_guide_schema()),
    ):
        assert path.exists(), f"{path} is missing; run the generator"
        written = json.loads(path.read_text(encoding="utf-8"))
        assert written == generated, (
            f"{path.name} is stale -- regenerate with `python -m chisurf.core.dataspec.schema`"
        )


def test_the_generated_view_schema_does_not_depend_on_the_hash_seed():
    """Regenerating must give the same bytes, or every regeneration is a reordering diff.

    Key sets were iterated unsorted, so the written file reordered itself with
    ``PYTHONHASHSEED`` and a one-key change arrived as a 400-line diff.
    """
    import os
    import subprocess
    import sys

    code = (
        "import json; from chisurf.core.dataspec.schema import build_view_schema; "
        "print(json.dumps(build_view_schema()))"
    )
    outputs = set()
    for seed in ("0", "1"):
        env = dict(os.environ, PYTHONHASHSEED=seed)
        outputs.add(
            subprocess.run(
                [sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True
            ).stdout
        )
    assert len(outputs) == 1


def test_every_section_type_is_in_the_scheme():
    """A new section type must reach the scheme, or its files cannot validate."""
    from chisurf.core.dataspec import _SECTION_TYPES

    schema = build_view_schema()
    described = set(schema["$defs"]["section"]["properties"]["type"]["enum"])
    from emtk.view_form import SECTION_KEYS

    expected = set(_SECTION_TYPES) | set(SECTION_KEYS) | {"parameter_table"}
    assert described == expected, f"scheme and readers disagree: {described ^ expected}"


def test_every_declared_field_is_in_the_scheme():
    """Property-for-field, per type. This is what makes the scheme derived."""
    import dataclasses

    from chisurf.core.dataspec import _SECTION_TYPES

    branches = {
        branch["then"]["properties"]["type"]["const"]: branch["then"]
        for branch in build_view_schema()["$defs"]["section"]["allOf"]
        if "properties" in branch["then"]
        and "type" in branch["then"]["properties"]
        and "const" in branch["then"]["properties"]["type"]
    }
    from emtk.view_form import COMMON_KEYS, SECTION_KEYS
    from ndxplorer.app.parameter_table import CURVE_SECTION_KEYS, PARAMETER_TABLE_KEYS

    from chisurf.plugins.emtk_layout import APP_SECTION_KEYS, LAYOUT_KEYS

    dialect = dict(SECTION_KEYS, parameter_table=PARAMETER_TABLE_KEYS)
    for name in set(_SECTION_TYPES) | set(dialect):
        cls = _SECTION_TYPES.get(name)
        fields = {field.name for field in dataclasses.fields(cls)} if cls else set()
        expected = (
            fields
            | {"type"}
            | COMMON_KEYS
            | dialect.get(name, frozenset())
            | LAYOUT_KEYS
            | APP_SECTION_KEYS.get(name, frozenset())
        ) - {"_comment"}
        expected |= CURVE_SECTION_KEYS
        if name == "custom":
            from emtk.view_form import TABLE_KEYS

            expected |= TABLE_KEYS | {"x_label", "y_label", "log_x"}
        if name == "panel":
            expected |= {"include"}
        described = set(branches[name]["properties"]) - {"_comment"}
        assert described == expected, f"{name}: scheme and reader differ: {described ^ expected}"


# ------------------------------------------------- the scheme must say no


@pytest.mark.parametrize(
    "spec, why",
    [
        (
            {"sections": [{"type": "value", "attr": "x", "rebuild_on_change": True}]},
            "a value section cannot rebuild the form -- only a choice can",
        ),
        (
            {"sections": [{"type": "choice", "attr": "x", "kind": "combo"}]},
            "a choice uses `style`, not `kind`",
        ),
        (
            {"sections": [{"type": "value", "attr": "x", "kind": "path"}]},
            "`path` is not an implemented kind; a file field renders as plain text",
        ),
        ({"sections": [{"type": "info", "n_col": 1}]}, "`n_col` belongs to a panel"),
        (
            {"sections": [{"type": "value", "attr": "x", "hide_label": False}]},
            "`hide_label` is not read",
        ),
        ({"sections": [{"type": "not_a_type"}]}, "an unknown section type"),
        ({"nonsense": 1}, "an unknown top-level key"),
        (
            {"sections": [{"type": "custom", "key": "help", "options": {"tite": "hello"}}]},
            "a typo in a documented custom-section option name",
        ),
        (
            {
                "sections": [
                    {"type": "custom", "key": "background_run", "options": {"start_acton": "go"}}
                ]
            },
            "a typo in a background_run option name",
        ),
    ],
)
def test_the_scheme_rejects_what_the_loader_would_drop(spec, why):
    """The control. Without this the suite could be passing vacuously.

    Every case here is a defect that had actually shipped, except the last two.
    """
    assert validate_view_spec(spec), f"the scheme accepted {why}"


@pytest.mark.parametrize(
    "guide, why",
    [
        (
            {"steps": [{"title": "a", "target": {"widget": "someButton"}}]},
            "`widget` is not read -- the key is `name`, and nine steps shipped this way",
        ),
        ({"steps": [{"title": "a", "target": {"nope": "x"}}]}, "an unknown target key"),
        ({"steps": [{"title": "a", "await": {"nope": 1}}]}, "an unknown await key"),
        ({"no_steps": []}, "a tour object with no steps"),
    ],
)
def test_the_scheme_rejects_a_tour_that_points_at_nothing(guide, why):
    """The same control for tours, where the cost is a step pointing nowhere."""
    assert validate_guide(guide), f"the scheme accepted {why}"


def test_a_valid_document_is_accepted():
    """And the other direction, so the scheme is not merely strict."""
    assert (
        validate_view_spec(
            {
                "_comment": "a note about this file",
                "$schema": "https://chisurf.org/schemas/view.schema.json",
                "sections": [
                    {
                        "type": "panel",
                        "title": "Group",
                        "sections": [
                            {
                                "type": "value",
                                "attr": "x",
                                "kind": "float",
                                "minimum": 0.0,
                                "maximum": 1.0,
                                "description": "a number",
                            },
                            {"type": "toggle", "attr": "on", "label": "On"},
                            {
                                "type": "choice",
                                "attr": "mode",
                                "options": ["a", "b"],
                                "style": "combo",
                                "rebuild_on_change": True,
                            },
                        ],
                    }
                ],
                "plots": [{"key": "line", "options": {}}],
            }
        )
        == []
    )
    assert (
        validate_guide(
            {
                "_comment": "a note",
                "$schema": "https://chisurf.org/schemas/guide.schema.json",
                "steps": [
                    {"title": "Intro", "text": "why", "target": {}},
                    {"title": "Do it", "target": {"name": "run"}, "await": {"hint": "press it"}},
                ],
            }
        )
        == []
    )


# ------------------------------------------------- starter view spec generator


class _FakeGroup:
    """Minimal duck-typed stand-in for FittingParameterGroup."""

    def __init__(self, name=""):
        self.name = name

    @property
    def parameters_all(self):
        return []


class _FakeModel:
    """A model with two parameter-group attributes and some noise."""

    def __init__(self):
        self.generic = _FakeGroup("Generic")
        self.lifetimes = _FakeGroup("Lifetimes")
        self._private = _FakeGroup("should not appear")
        self.x = 42  # not a group


def test_starter_view_spec_is_valid():
    """The generated starter spec follows the scheme it was generated for."""
    from chisurf.core.dataspec.schema import generate_starter_view_spec

    spec = generate_starter_view_spec(_FakeModel())
    assert validate_view_spec(spec) == [], "generated spec does not validate: " + "; ".join(
        validate_view_spec(spec)
    )


def test_starter_view_spec_has_one_table_per_group():
    """Each parameter-group attribute becomes exactly one table section."""
    from chisurf.core.dataspec.schema import generate_starter_view_spec

    spec = generate_starter_view_spec(_FakeModel())
    targets = [s["target"] for s in spec["sections"]]
    assert targets == ["generic", "lifetimes"]
    assert all(s["type"] == "parameter_group_table" for s in spec["sections"])


def test_native_extensions_remain_scoped_and_template_preprocessing_preserves_them():
    """Legitimate curve/table metadata is accepted while similar typos fail."""
    native = {
        "sections": [
            {"type": "parameter_table", "table": "fit_table", "height": 170, "parametric": True}
        ]
    }
    assert not validate_view_spec(native)
    for typo in ("paramter_table", "paramteric"):
        bad = (
            {"sections": [{"type": typo}]}
            if typo.endswith("table")
            else {"sections": [{"type": "value", "attr": "x", typo: True}]}
        )
        assert validate_view_spec(bad)
    assert validate_view_spec({"sections": [{"type": "info", "paramteric": True}]})
    assert validate_view_spec({"sections": [{"type": "table", "source": {"x": [1]}}]})


def test_named_native_regions_validate_their_content_without_allowing_scalar_typos():
    """Application-defined form names are dynamic, their declarations are strict."""
    assert not validate_view_spec(
        {"toolbar": {"sections": [{"type": "button_row", "buttons": []}]}}
    )
    assert not validate_view_spec(
        {"panels": {"inputs": {"sections": [{"type": "value", "attr": "x"}]}}}
    )
    for bad in (
        {"nonsense": 1},
        {"nonsense": {}},
        {"toolbar": {"sections": [{"type": "value", "attr": "x", "minumum": 0}]}},
    ):
        assert validate_view_spec(bad)


#: The windows of the plugins: `emtk.view_form` draws them.
#: `project_data` gives a button a ``tooltip_source``, which emtk reads for fields only.
PLUGIN_VIEWS = [
    path for path in VIEW_SPECS if "plugins" in path.parts and path.name != "project_data.view.json"
]


def _entries(node):
    """``(list name, entry)`` of all buttons, toggles, columns and menus in a view, at any depth."""
    from emtk.view_form import ITEM_KEYS

    for key, value in node.items() if isinstance(node, dict) else enumerate(node):
        if key in ITEM_KEYS and isinstance(value, list):
            yield from ((key, entry) for entry in value if isinstance(entry, dict))
        if isinstance(value, (dict, list)):
            yield from _entries(value)


@pytest.mark.parametrize("path", PLUGIN_VIEWS, ids=_label)
def test_every_key_of_a_button_a_column_and_a_menu_is_read(path):
    """The scheme knows the keys of a section; a misspelt key in its lists did nothing and said nothing."""
    from emtk.view_form import ITEM_KEYS

    unread = [
        f"{name}: {key!r} in {entry}"
        for name, entry in _entries(json.loads(path.read_text(encoding="utf-8")))
        for key in set(entry) - ITEM_KEYS[name] - {"advanced"}
    ]
    assert not unread, "\n".join(unread)
