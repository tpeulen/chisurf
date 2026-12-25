"""Tests for Agent Skills management and Code Editor integration."""

import pathlib

import pytest

from chisurf.core.agent.skills import (
    Skill,
    SkillLibrary,
    builtin_skill_directory,
    copy_skill_to_user,
    create_user_skill,
    user_skill_directory,
)
from chisurf.plugins.core.code_editor.gui.editor_app import CodeEditorApp, EditorModel


def test_builtin_skills_exist_and_group():
    lib = SkillLibrary.discover()
    assert len(lib.skills) >= 20

    # Key spectroscopy skills
    expected_skills = [
        "fit-decay",
        "simulate-and-fit-fcs",
        "pda-analysis",
        "flcs-analysis",
        "deer-analysis",
        "time-resolved-anisotropy",
        "accessible-volume-simulation",
        "phasor-analysis",
    ]
    for name in expected_skills:
        assert name in lib.skills, f"Missing expected skill: {name}"
        skill = lib.get(name)
        assert skill is not None
        assert skill.path is not None
        assert skill.path.exists()
        assert skill.source_kind == "builtin"

    groups = lib.grouped_skills()
    assert "Built-in" in groups
    assert "User" in groups
    assert "Plugins" in groups
    assert len(groups["Built-in"]) >= 20


def test_create_and_copy_user_skill(tmp_path, monkeypatch):
    user_dir = tmp_path / "user_skills"
    monkeypatch.setattr("chisurf.core.agent.skills.user_skill_directory", lambda: user_dir)

    # 1. Create a brand new skill
    skill_path = create_user_skill("my-custom-protocol", description="Custom protocol for testing.")
    assert skill_path.exists()
    assert skill_path.name == "SKILL.md"
    assert "my-custom-protocol" in skill_path.read_text()

    # Re-discover
    lib = SkillLibrary.discover()
    user_skill = lib.get("my-custom-protocol")
    assert user_skill is not None
    assert user_skill.source_kind == "user"

    groups = lib.grouped_skills()
    assert any(s.name == "my-custom-protocol" for s in groups["User"])

    # 2. Copy/customize a built-in skill
    builtin_skill = lib.get("time-resolved-anisotropy")
    assert builtin_skill is not None
    cloned_path = copy_skill_to_user(builtin_skill)
    assert cloned_path.exists()
    assert cloned_path.parent.name == "time-resolved-anisotropy"
    assert "time-resolved-anisotropy" in cloned_path.read_text()


def test_code_editor_open_skill(tmp_path):
    model = EditorModel(project_root=tmp_path)
    lib = SkillLibrary.discover()
    fcs_skill = lib.get("simulate-and-fit-fcs")
    assert fcs_skill is not None and fcs_skill.path is not None

    doc = model.open_file(fcs_skill.path)
    assert doc is not None
    assert doc.name == "SKILL.md"
    assert "simulate-and-fit-fcs" in doc.text
    assert model.active_doc == doc


def test_code_editor_app_has_skills_window():
    app = CodeEditorApp()
    assert hasattr(app.editor_gui, "skills_window")
    assert app.editor_gui.skills_window.title == "Agent Skills"
    assert hasattr(app.editor_gui, "skills_search_query")
