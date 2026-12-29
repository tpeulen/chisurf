from __future__ import annotations

import chisurf as cs
from chisurf.core.actions._decorator import action


@action("project.save", schema={"project_name": str})
def save_project(target_path: str, project_name: str):
    """Save the session as a project file."""
    from pathlib import Path

    from chisurf.macros import core_fit

    saved_path = Path(core_fit.save_project(target_path=target_path, project_name=project_name))
    return {"ok": True, "backend": "file", "file_path": str(saved_path)}


@action("project.load", schema={"project_path": str})
def load_project(project_path: str):
    """Replace the session by a project file."""
    from chisurf.macros.core_fit import load_project

    result = load_project(project_path)
    if result.get("ok") is not True:
        return result
    return {**result, "backend": "file", "file_path": str(project_path)}


@action(
    "project.archive",
    schema={
        "project_id": str,
        "project_name": str,
        "experiment_id": None,
        "input_processed_data_ids": (list, type(None)),
        "notes": (str, type(None)),
    },
)
def archive_project(
    project_id: str,
    project_name: str,
    experiment_id: str | None = None,
    input_processed_data_ids: list[str] | None = None,
    notes: str | None = None,
):
    """Persist to the configured database, or a portable file when absent."""
    from chisurf.core.project import storage
    from chisurf.macros.core_fit import get_project_payload

    project = get_project_payload(project_name)
    if storage.select_backend() == "file":
        import pathlib

        path = pathlib.Path(cs.working_path) / f"{project_name}.cs.pto"
        saved_path = storage.save_file(project, path)
        return {"ok": True, "backend": "file", "file_path": str(saved_path)}
    return storage.save_database(project, project_id=project_id or None, notes=notes or "")


@action("project.restore", schema={"project_id": str})
def restore_project(project_id: str):
    """Restore an exact version (or current project head) from a real store."""
    from chisurf.core.project import storage
    from chisurf.core.project.transition import replace_project

    if storage.select_backend() != "mmfdb":
        raise storage.ProjectStorageError(
            "No real MMFDB is configured; open a .cs.pto file instead"
        )
    client = storage._real_client(storage._settings(None))
    version_id = project_id
    if not project_id.startswith("ver_"):
        for project in client.list_projects(show_public=True):
            if project.get("project_id") == project_id:
                versions = project.get("versions") or []
                if not versions:
                    raise storage.ProjectStorageError(
                        f"Project has no saved versions: {project_id}"
                    )
                version_id = versions[0]["version_id"]
                break
    project, result = storage.load_database(version_id, client=client)
    result = {**result, "ok": True}
    transition = replace_project(project)
    return result if transition.get("ok") is True else transition


@action("project.close")
def close_project():
    """Replace the active project with an empty session through its runtime owner."""
    from chisurf.core.project import capture_session
    from chisurf.core.project.transition import replace_project

    return replace_project(capture_session([], [], name="untitled"))


@action("action.catalog.export")
def export_action_catalog(target_path: str, file_type: str = "yaml"):
    """Export the list of available actions to a file."""
    from chisurf.macros import core_fit

    path = core_fit.export_action_catalog(target_path=target_path, file_type=file_type)
    return {"ok": True, "target_path": str(path)}


@action("run_command", replayable=False, side_effect_class="diagnostic")
def run_command(command: str):
    """Run a shell or macro command."""
    return cs.run(command)
