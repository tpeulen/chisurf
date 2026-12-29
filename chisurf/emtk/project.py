"""The project browser's way to the session: capture it as a project, replace it by one."""

from __future__ import annotations

from typing import Any

from chisurf.core.project import Project


def get_project_payload(project_name: str = "chisurf_project") -> Project:
    """Capture the current ChiSurf session in the canonical project format."""
    from chisurf.macros.core_fit import get_project_payload as capture

    return capture(project_name)


def load_project_payload(payload: Project | dict[str, Any], project_path: str | None = None) -> Any:
    """Replace the session by a project (or its ``to_dict`` form)."""
    from chisurf.macros.core_fit import load_project_payload as restore

    project = payload if isinstance(payload, Project) else Project.from_dict(payload)
    return restore(project, project_path=project_path)
