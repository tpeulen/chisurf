"""Guard: the actions every window shares are drawn through the one vocabulary.

**The rule.** Help, Guide, Sound, Restart, Run, Save, Open, Browse, Export, Copy,
Reset, Cancel, Close and Load example look the same in every ChiSurf emtk app:
one icon, one English source label, one tooltip and one widget kind each,
declared in :data:`chisurf.plugins.emtk_layout.ACTIONS`. The user's report that
started this — "in the game where you guess numbers the sound button looks
different" — was five games drawing Sound as a button, a checkbox and a
light-theme box, and ~90 Help/Guide buttons spelled ``Help``, ``❓ Help``,
``❓  Help``, ``📖 Guide`` and ``🧭 Guide``. Each one looked fine on its own.

So this file fails when

* Python code draws a shared action by hand: an ``im.button`` /
  ``small_button`` / ``checkbox`` / ``selectable`` / ``toggle_button`` whose
  caption (through ``tr()``, concatenation or ``icon_label``) is one of the
  shared actions, a ``button_row`` dict carrying such a ``label``, or a
  ``(caption, self.callback, …)`` row a window loops over. Draw it
  with :func:`~chisurf.plugins.emtk_layout.action_button` /
  :func:`~chisurf.plugins.emtk_layout.sound_toggle` instead;
* a declared ``button_row`` entry in a ``*.view.json`` names a shared action
  with another spelling, without the canonical ``icon``, or — for the actions
  whose tooltip is the same everywhere — with another ``description``.

Compound captions (``Save JSON``, ``Export CSV``, ``Browse IRF…``) are distinct
actions and are not matched. The check is static — no Qt, no plugin imports.

:data:`HELD` names files another work lane owns at the moment, each with the
reason; it may only shrink, and an entry whose file is already clean fails.
The vocabulary and its rationale: ``okf/subsystems/ui-vocabulary.md``.
"""

from __future__ import annotations

import ast
import json
import pathlib
import re

import pytest

from chisurf.plugins.emtk_layout import ACTIONS

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_SOURCE = _ROOT / "chisurf"
#: The helper itself is where the vocabulary is drawn.
_HELPER = _SOURCE / "plugins" / "emtk_layout.py"

#: Caption (normalised: no icon, no ``##id``, no trailing ellipsis, case-folded) -> action key.
SYNONYMS = {
    "help": "help",
    "tool help": "help",
    "open help": "help",
    "guide": "guide",
    "tour": "guide",
    "sound": "sound",
    "mute": "sound",
    "restart": "restart",
    "run": "run",
    "cancel": "cancel",
    "reset": "reset",
    "save": "save",
    "open": "open",
    "browse": "browse",
    "export": "export",
    "copy": "copy",
    "close": "close",
    "load example": "example",
    "example": "example",
    "demo": "example",
    "load demo": "example",
}

#: Files held by another lane while this vocabulary landed: path -> why it still differs.
HELD: dict[str, str] = {}

_QT_ONLY = re.compile(r"^\s*(from|import) (qtpy|PyQt5|PySide)", re.M)
_KEY = re.compile(r"^[a-z_][a-z0-9_]*$")
_WIDGETS = {"button", "small_button", "checkbox", "selectable", "toggle_button"}
_TR = {"tr", "_tr", "_"}


def normalise(caption: str) -> str:
    """The caption with its icon, ``##id``, trailing ellipsis and case removed."""
    text = caption.split("##", 1)[0].strip()
    text = re.sub(r"^[^\w]+", "", text)
    text = re.sub(r"(\.\.\.|…)$", "", text).strip()
    return text.casefold()


def _literal(node: ast.AST) -> str | None:
    """The visible text of a caption expression, through ``tr()``, ``+``, f-strings and ``icon_label``."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Call):
        name = getattr(node.func, "id", getattr(node.func, "attr", None))
        if name in _TR and node.args:
            return _literal(node.args[0])
        if name == "icon_label" and len(node.args) == 2:
            text = _literal(node.args[1])
            return None if text is None else f"{_literal(node.args[0]) or ''} {text}"
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _literal(node.left), _literal(node.right)
        if left is not None or right is not None:
            return (left or "") + (right or "")
    if isinstance(node, ast.JoinedStr):
        parts = [v.value for v in node.values if isinstance(v, ast.Constant)]
        return "".join(parts) if parts else None
    return None


def _rel(path: pathlib.Path) -> str:
    try:
        return str(path.relative_to(_ROOT))
    except ValueError:
        return path.name


def python_findings(path: pathlib.Path) -> list[str]:
    """Hand-drawn shared actions in one Python file."""
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
    except (SyntaxError, UnicodeDecodeError):
        return []
    if _QT_ONLY.search(source) and "emtk" not in source:
        return []  # a legacy Qt surface: not drawn by emtk (see gui-action-vocabulary for its toolbar)
    found = []
    for node in ast.walk(tree):
        caption = None
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in _WIDGETS
            and node.args
        ):
            caption = _literal(node.args[0])
        elif (
            isinstance(node, ast.Tuple)
            and len(node.elts) >= 2
            and isinstance(node.elts[1], (ast.Attribute, ast.Lambda))
        ):
            # (caption, self.callback, tip, key) rows a window loops over to draw its buttons.
            # A row that leads with a key instead is not recognised (the key is often also a
            # tour target, so its spelling must not be forced): such rows are migrated by hand.
            caption = _literal(node.elts[0])
            if caption is not None and _KEY.match(caption):
                caption = None
        elif isinstance(node, ast.Dict):
            keys = {k.value for k in node.keys if isinstance(k, ast.Constant)}
            if "label" in keys and keys & {"tip", "key", "action", "enabled"}:
                caption = _literal(
                    node.values[[getattr(k, "value", None) for k in node.keys].index("label")]
                )
        if caption is not None and normalise(caption) in SYNONYMS:
            action = SYNONYMS[normalise(caption)]
            found.append(
                f"{_rel(path)}:{node.lineno}: {caption!r} drawn by hand; "
                f"use action_button({action!r})"
                if action != "sound"
                else f"{_rel(path)}:{node.lineno}: {caption!r} drawn by hand; use sound_toggle()"
            )
    return found


def _buttons(node, where=""):
    """Every declared button-row entry of a view spec, with its JSON pointer."""
    if isinstance(node, dict):
        for item_index, item in enumerate(node.get("buttons") or []):
            if isinstance(item, dict):
                yield f"{where}/buttons/{item_index}", item
        for key, value in node.items():
            yield from _buttons(value, f"{where}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _buttons(value, f"{where}/{index}")


def json_findings(path: pathlib.Path) -> list[str]:
    """Declared shared actions with a non-canonical label, icon or fixed tooltip."""
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        return []
    found = []
    for pointer, item in _buttons(spec):
        label = item.get("label")
        if not isinstance(label, str) or normalise(label) not in SYNONYMS:
            continue
        if item.get("label_source"):
            continue  # the drawn caption is the model's (a dialog's "No"/"Cancel"), not this action
        action = ACTIONS[SYNONYMS[normalise(label)]]
        where = f"{_rel(path)}#{pointer}"
        if label != action.label:
            found.append(f"{where}: label {label!r}, canonical {action.label!r}")
        if item.get("icon") != action.icon:
            found.append(f"{where}: icon {item.get('icon')!r}, canonical {action.icon!r}")
        description = item.get("description")
        if action.fixed_tooltip and description != action.tooltip:
            found.append(f"{where}: description {description!r}, canonical {action.tooltip!r}")
        elif not description:
            found.append(f"{where}: no description")
    return found


def _shipped(pattern: str):
    for path in sorted(_SOURCE.rglob(pattern)):
        parts = path.relative_to(_ROOT).parts
        if "__pycache__" in parts or any(p in ("test", "tests") for p in parts) or path == _HELPER:
            continue
        if "cookiecutter" in str(path):
            continue
        yield path


def all_findings() -> dict[str, list[str]]:
    """Findings per repository-relative file."""
    result: dict[str, list[str]] = {}
    for path in _shipped("*.py"):
        hits = python_findings(path)
        if hits:
            result[str(path.relative_to(_ROOT))] = hits
    for path in _shipped("*.json"):
        hits = json_findings(path)
        if hits:
            result[str(path.relative_to(_ROOT))] = hits
    return result


def test_shared_actions_are_drawn_through_the_vocabulary():
    """No file outside :data:`HELD` draws a shared action with its own spelling, icon or widget."""
    drift = {path: hits for path, hits in all_findings().items() if path not in HELD}
    assert not drift, "\n".join(hit for hits in drift.values() for hit in hits)


def test_held_files_still_need_their_edit():
    """A held file that has been migrated must leave :data:`HELD` (the list only shrinks)."""
    findings = all_findings()
    stale = [path for path in HELD if path not in findings]
    assert not stale, f"migrated, remove from HELD: {stale}"


@pytest.mark.parametrize(
    "source, expected",
    [
        ('im.button(tr("❓  Help"))', 1),
        ('im.button("📖 Guide##g")', 1),
        ('im.checkbox(tr("Sound") + "##sound", on)', 1),
        ('im.small_button(icon_label("💾", tr("Save")))', 1),
        ('button_row([{"label": tr("Browse..."), "key": "browse"}])', 1),
        ('im.button(tr("Save JSON")); im.button(tr("Export CSV")); im.text(tr("Help"))', 0),
        ('action_button("help"); sound_toggle(on)', 0),
        ('rows = [("Guide", self.start_guide, tip, "guide")]', 1),
        ('pairs = [("Help", "help"), ("Save", 3)]', 0),
        ('rows = [("Save", lambda: save(), tip)]', 1),
        ('rows = [("guide", self.start_guide)]', 0),
        ('from qtpy import QtWidgets\nQtWidgets.QPushButton("Help"); im.button("Help")', 0),
    ],
)
def test_python_scan_sees_hand_drawn_variants(tmp_path, source, expected):
    """The scan catches each variant that shipped, and leaves compound captions and helpers alone."""
    probe = tmp_path / "probe.py"
    probe.write_text(source, encoding="utf-8")
    assert len(python_findings(probe)) == expected


def test_json_scan_checks_label_icon_and_fixed_tooltip(tmp_path):
    """A declared Help must use the canonical label, icon and tooltip; a Save may explain itself."""
    spec = {
        "sections": [
            {
                "type": "button_row",
                "buttons": [
                    {"action": "help", "label": "❓ Help", "description": "Explain this."},
                    {
                        "action": "save",
                        "label": "Save",
                        "icon": ACTIONS["save"].icon,
                        "description": "Save the fit.",
                    },
                    {"action": "export_csv", "label": "Export CSV", "description": "CSV."},
                ],
            }
        ]
    }
    probe = tmp_path / "probe.view.json"
    probe.write_text(json.dumps(spec), encoding="utf-8")
    hits = json_findings(probe)
    assert len(hits) == 3 and all("buttons/0" in hit for hit in hits)


def test_every_action_is_complete_and_translatable():
    """Each action has an icon, a label, a tooltip and a known kind, and its text is in the shared catalogue."""
    from chisurf.emtk.shared_i18n import _ROWS

    sources = {row[0] for row in _ROWS}
    for key, action in ACTIONS.items():
        assert action.icon and action.label and action.tooltip, key
        assert action.kind in ("button", "toggle"), key
        assert {action.label, action.tooltip} <= sources, key


def test_icons_are_the_canonical_glyphs():
    """The vocabulary's icons are the registry's glyphs (spelled out only to keep emtk apps Qt-free)."""
    from chisurf.core.glyphs import Glyphs

    expected = {
        "help": Glyphs.HELP,
        "agent": Glyphs.ROBOT,
        "guide": Glyphs.BOOK,
        "step_help": Glyphs.HELP,
        "step_guide": Glyphs.BOOK,
        "sound": Glyphs.SOUND,
        "restart": Glyphs.RESTART,
        "close": Glyphs.CLOSE,
        "cancel": Glyphs.CLOSE,
        "run": Glyphs.RUN,
        "reset": Glyphs.RESET,
        "save": Glyphs.SAVE,
        "open": Glyphs.OPEN,
        "browse": Glyphs.OPEN,
        "export": Glyphs.EXPORT,
        "copy": Glyphs.COPY,
        "example": Glyphs.TEST,
    }
    assert {key: action.icon for key, action in ACTIONS.items()} == expected
    from chisurf.plugins.emtk_layout import SOUND_OFF_ICON

    assert SOUND_OFF_ICON == Glyphs.MUTE


def test_vocabulary_module_stays_qt_free():
    """Drawing the vocabulary in an emtk app must not load Qt."""
    import subprocess
    import sys

    code = "import sys, chisurf.plugins.emtk_layout; print('qtpy' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=_ROOT)
    assert out.stdout.strip() == "False", out.stderr


# --------------------------------------------------------------------------------------------
# Button roles: the main action of a panel is primary, a destructive one danger
# --------------------------------------------------------------------------------------------
def _containers(node, where=""):
    """Every container of a spec with the button-row entries drawn directly in it."""
    if isinstance(node, dict):
        if isinstance(node.get("sections"), list):
            entries = [
                (f"{where}/sections/{i}/buttons/{j}", item)
                for i, section in enumerate(node["sections"])
                if isinstance(section, dict) and section.get("type") == "button_row"
                for j, item in enumerate(section.get("buttons") or [])
                if isinstance(item, dict)
            ]
            yield where or "/", entries
        for key, value in node.items():
            yield from _containers(value, f"{where}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _containers(value, f"{where}/{index}")


def role_findings(path: pathlib.Path) -> list[str]:
    """Declared button roles that are unknown, missing where the vocabulary asks, or doubled."""
    from emtk.style import BUTTON_ROLES

    from chisurf.plugins.emtk_layout import verb_role

    known = {"default", *BUTTON_ROLES}
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        return []
    found = []
    for container, entries in _containers(spec):
        primaries = [pointer for pointer, item in entries if item.get("role") == "primary"]
        if len(primaries) > 1:
            found.append(f"{_rel(path)}#{container}: {len(primaries)} primary buttons, one at most")
        for pointer, item in entries:
            where = f"{_rel(path)}#{pointer}"
            role, label = item.get("role"), str(item.get("label", ""))
            if role is not None and role not in known:
                found.append(f"{where}: role {role!r} is not one of {sorted(known)}")
            wanted = verb_role(label)
            if wanted == "danger" and role is None:
                found.append(f'{where}: {label!r} is destructive; declare "role": "danger"')
            if wanted == "primary" and role is None and not primaries:
                found.append(
                    f'{where}: {label!r} is the panel\'s main action; declare "role": "primary"'
                )
    return found


def test_the_fit_button_is_primary_and_remove_fit_danger():
    """The owner's report: the fit controller's Fit button had no colour."""
    spec = json.loads(
        (_SOURCE / "emtk" / "views" / "analysis.view.json").read_text(encoding="utf-8")
    )
    roles = {item.get("action"): item.get("role") for _pointer, item in _buttons(spec)}
    assert roles["run_fit"] == "primary"
    assert roles["remove_fit"] == "danger"
    assert sum(role == "primary" for role in roles.values()) == 1


def test_declared_button_roles_follow_the_vocabulary():
    """Every shipped spec: known roles, one primary per panel, main and destructive actions declared."""
    drift = [hit for path in _shipped("*.json") for hit in role_findings(path)]
    assert not drift, "\n".join(drift)


def test_role_scan_sees_missing_unknown_and_doubled_roles(tmp_path):
    spec = {
        "sections": [
            {
                "type": "button_row",
                "buttons": [
                    {"label": "Run", "action": "run"},
                    {"label": "Compute", "action": "compute", "role": "primary"},
                    {"label": "▶ Fit", "action": "fit", "role": "primary"},
                    {"label": "Clear", "action": "clear"},
                    {"label": "Save", "action": "save", "role": "shiny"},
                    {"label": "Fit view", "action": "frame"},
                ],
            }
        ]
    }
    probe = tmp_path / "probe.view.json"
    probe.write_text(json.dumps(spec), encoding="utf-8")
    hits = role_findings(probe)
    assert any("2 primary" in hit for hit in hits)
    assert any("'Clear' is destructive" in hit for hit in hits)
    assert any("'shiny'" in hit for hit in hits)
    assert not any("Fit view" in hit for hit in hits), "framing a view is not the main action"
    assert len(hits) == 3


def test_the_vocabulary_decides_roles():
    from chisurf.plugins.emtk_layout import action_item, row_roles, verb_role

    assert ACTIONS["run"].role == "primary"
    assert action_item("run", "go")["role"] == "primary"
    assert "role" not in action_item("save", "save")
    assert verb_role("▶  Fit") == verb_role("Compute PCH") == verb_role("Run##x") == "primary"
    assert verb_role("🗑 Clear") == verb_role("⏹ Stop") == verb_role("Delete row") == "danger"
    assert verb_role("Save") is verb_role("Fit view") is verb_role("Clear selection") is None
    rows = [
        {"label": "Run"},
        {"label": "Fit"},
        {"label": "Stop"},
        {"label": "Simulate", "role": "default"},
    ]
    assert row_roles(rows) == ["primary", None, "danger", None]
    assert row_roles([{"label": "Run"}, {"label": "Go", "role": "primary"}]) == [None, "primary"]


def test_hand_drawn_rows_take_no_private_colours():
    """The per-app green accent buttons are gone: the role is the declaration."""
    drift = [
        _rel(path)
        for path in _shipped("*.py")
        if "ACCENT_GREEN" in path.read_text(encoding="utf-8")
        and "push_style_color(Col.BUTTON" in path.read_text(encoding="utf-8")
    ]
    assert not drift, drift


def test_the_example_takes_the_used_line_from_every_input():
    """The Input section said "Using m000.ptu" while the tool showed its example."""
    from types import SimpleNamespace

    from chisurf.plugins.emtk_layout import example_in_use, forget_workspace_input

    def section():
        return SimpleNamespace(
            workspace_input_plugin="probe",
            workspace_input_status="Using m000.ptu",
            workspace_input_selection=[{"uid": 1}],
        )

    alone, named, with_form, of_model = section(), section(), section(), section()
    app = SimpleNamespace(
        input=alone,
        inputs={"image": named, "bursts": (with_form, {}, None)},
        model=SimpleNamespace(files=of_model),
        item_rects={},
    )
    forget_workspace_input(app)
    for used in (alone, named, with_form, of_model):
        assert (used.workspace_input_status, used.workspace_input_selection) == ("", [])
    example_in_use(app)
    assert all(used.workspace_input_example_used for used in (alone, named, with_form, of_model))


def _spec_texts(node):
    """``(key, text)`` of every text of a view spec that the window shows."""
    shown = {"label", "title", "description", "text", "caption", "x_label", "y_label", "empty"}
    if isinstance(node, dict):
        for key, value in node.items():
            if key in shown and isinstance(value, str):
                yield key, value
            yield from _spec_texts(value)
    elif isinstance(node, list):
        for value in node:
            yield from _spec_texts(value)


def test_units_of_the_specs_stand_in_round_brackets_with_their_own_sign():
    """An axis said "shift / px", its neighbour "Time (s)", a field "PSF r step (um)"."""
    unit = r"(?:ns|ps|µs|ms|s|kHz|Hz|nm|µm|Å|px|pixels|slices|nM|µM|mW|K|%)"
    ascii_unit = re.compile(r"(?:\d |\(|\[|1/)(?:us|um)\b|\bum(?:\^2|2)/")
    elsewhere = re.compile(rf" / {unit}$|\[{unit}\]$")
    wrong = [
        f"{path.relative_to(_ROOT)}: {key}: {text[:80]}"
        for path in sorted(_SOURCE.rglob("*.view.json"))
        for key, text in _spec_texts(json.loads(path.read_text(encoding="utf-8")))
        if ascii_unit.search(text)
        or (key not in ("description", "text") and elsewhere.search(text))
    ]
    assert not wrong, "\n".join(wrong)


def test_a_number_in_a_form_takes_its_width_from_the_theme():
    """Forty specs gave their number fields 40 different widths; the form sets them in even columns.

    A bar (several fields in one row, ``n_col``) may still fix one.
    """

    def widths(node, columns=1):
        if isinstance(node, dict):
            if node.get("type") == "value" and node.get("kind") in ("int", "float"):
                if node.get("width") and columns == 1:
                    yield node.get("attr")
            columns = node.get("n_col", 1) if "sections" in node else columns
            for value in node.values():
                yield from widths(value, columns)
        elif isinstance(node, list):
            for value in node:
                yield from widths(value, columns)

    wrong = [
        f"{path.relative_to(_ROOT)}: {attr}"
        for path in sorted(_SOURCE.rglob("*.view.json"))
        for attr in widths(json.loads(path.read_text(encoding="utf-8")))
    ]
    assert not wrong, "\n".join(wrong)
