"""GUI-free project browsing and the existing MMFDB version/archive contract."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chisurf.core.project.storage import ProjectStorageError
from chisurf.core.support.messages import error_line


class OpenProject:
    """The open project where no main window runs: its document, and the session of this process.

    :class:`chisurf.emtk.shell_session.ShellProject` is the same for the main window: it also asks
    about unsaved work, and *Save Project* there goes to the project that the browser opened.
    """

    #: The main window saves with its own dialogs (``save(then=...)``); here the browser asks itself.
    save = None

    def __init__(self, document=None):
        from chisurf.core.project.lifecycle import ProjectDocument

        self.document = document if document is not None else ProjectDocument()

    def guard(self, then) -> bool:
        """Run *then* once the open project may be replaced."""
        then()
        return True

    def capture(self, name):
        """The session as a :class:`~chisurf.core.project.Project` with this *name*."""
        from chisurf.macros.core_fit import get_project_payload

        return get_project_payload(name)

    def replace(self, project, identity, done) -> None:
        """Make *project* the session and *identity* its document; ``done(whether it is open)``."""
        from chisurf.core.project.transition import replace_project

        restored = replace_project(project, document=self.document, target_identity=identity)
        done(restored.get("ok") is True)


def open_project():
    """The main window's open project, or one of the browser's own where no window runs."""
    from chisurf.emtk import active_shell

    shell = active_shell()
    return shell.project if shell is not None else OpenProject()


class NoProjectDatabase(ProjectStorageError):
    """No project database is connected: a normal state, said in the status line without *Error*."""


def status_of(exc: BaseException) -> str:
    """The status line after *exc*."""
    return str(exc) if isinstance(exc, NoProjectDatabase) else error_line(exc)


class ProjectBrowserModel:
    def __init__(self, client=None, session=None):
        self._client = client
        #: The open project (:class:`OpenProject`): what is saved, and what a version replaces.
        self.session = session if session is not None else open_project()
        self.projects = []
        self.selected_id = ""
        self.search = ""
        self.show_public = True
        self.status = "Refresh to browse the project database."
        self.artifacts = []
        self.parameters = []
        self.branches = []
        self.graph = {}
        self.last_directory = ""

    @property
    def client(self):
        if self._client is None:
            from chisurf.core.project.storage import _real_client, _settings

            self.require_database()
            self._client = _real_client(_settings(None))
        return self._client

    @staticmethod
    def require_database():
        """Say so when projects are files here."""
        from chisurf.core.project.storage import select_backend

        if select_backend() != "mmfdb":
            raise NoProjectDatabase(
                "No project database is connected. File, Save project writes a .cs.pto file."
            )

    @staticmethod
    def checked(result):
        if not isinstance(result, dict):
            raise ValueError("The project service returned an invalid response.")
        if result.get("ok") is not True:
            raise RuntimeError(result.get("error") or "The project operation failed.")
        return result

    @property
    def selected(self):
        for project in self.projects:
            if project.get("project_id") == self.selected_id:
                return project
            for version in project.get("versions", []):
                if version.get("version_id") == self.selected_id:
                    return version
        return None

    def selected_version(self, latest=False):
        selected = self.selected
        if selected and selected.get("version_id"):
            return selected
        if latest and selected:
            versions = selected.get("versions", [])
            return next(
                (v for v in versions if v.get("version_id") == selected.get("latest_version_id")),
                versions[0] if versions else None,
            )
        return None

    def require_version(self, latest=False):
        version = self.selected_version(latest)
        if version is None:
            raise ValueError(
                "Select a project or version to restore."
                if latest
                else "Select a version for this action."
            )
        return version

    def refresh(self):
        projects = self.client.list_projects(
            show_public=self.show_public, search=self.search.strip() or None
        )
        if not isinstance(projects, list):
            raise ValueError("The project list is invalid.")
        self.projects = projects
        if self.selected is None:
            self.selected_id = ""
        self.status = f"{len(projects)} projects loaded."
        return projects

    def fetch_restore(self, version):
        result = self.checked(self.client.restore_project(version_id=version["version_id"]))
        self._check_restore_identity(result, version["version_id"], version.get("project_id"))
        if not result.get("project_payload"):
            raise ValueError("This version has no project payload.")
        return result

    def _check_restore_identity(self, result, version_id, project_id=None):
        """Require the exact selected database identity before using its payload."""
        self.checked(result)
        if project_id is None:
            for project in self.projects:
                for version in project.get("versions", []):
                    if version.get("version_id") == version_id:
                        project_id = version.get("project_id") or project.get("project_id")
                        break
        if result.get("version_id") != version_id:
            raise ValueError("The project service returned a different version identity.")
        if not result.get("project_id") or (
            project_id is not None and result["project_id"] != project_id
        ):
            raise ValueError("The project service returned a different project identity.")

    def apply_restore(self, result, version_id):
        """Replace the session by the fetched version, which becomes the open project."""
        self._check_restore_identity(result, version_id)
        project, identity = self._staged(result)
        name = identity.name

        def done(opened):
            self.status = (
                f"Restored {name}."
                if opened
                else "Restore cancelled; the current project is still open."
            )

        self.session.replace(project, identity, done)

    def _staged(self, result):
        """The project in *result* and the document that names it, before anything is replaced."""
        from chisurf.core.project import Project

        payload = result.get("project_payload")
        if not isinstance(payload, dict):
            raise ValueError("The project service response has no project payload.")
        project = Project.from_dict(payload)
        project.name = result.get("project_name") or project.name
        return project, self.session.document.stage_database_save(project, result)

    def save_snapshot(self, name):
        """The session as a project with this *name*."""
        if not name.strip():
            raise ValueError("A project name is required.")
        return self.session.capture(name.strip())

    def save_remote(self, project, visibility, notes):
        """Store *project* as the next version of the open one, or as a new project."""
        if visibility not in ("private", "public"):
            raise ValueError("Visibility must be private or public.")
        from chisurf.core.project import storage

        self.require_database()
        document = self.session.document
        return self.checked(
            storage.save_database(
                project,
                project_id=document.project_id,
                parent_version_id=document.version_id,
                visibility=visibility,
                notes=notes.strip(),
            )
        )

    def export(self, version, path):
        path = Path(path)
        if not path.name.endswith(".cs.pto"):
            path = path.with_name(path.name + ".cs.pto")
        result = self.checked(self.client.export_csp(version_id=version["version_id"]))
        if result.get("version_id") != version["version_id"]:
            raise ValueError("The service returned a different export version.")
        if version.get("project_id") and result.get("project_id") != version["project_id"]:
            raise ValueError("The service returned a different export project.")
        import base64

        encoded = result.get("archive_bytes")
        if not encoded:
            raise OSError("The service did not return exported project content.")
        data = base64.b64decode(encoded, validate=True)
        from chisurf.core.project.pto import publish_project_bytes

        publish_project_bytes(path, data)
        self.last_directory = str(path.parent)
        return path

    def preview_import(self, path):
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(path)
        return self.checked(self.client.import_preview(file_path=str(path)))

    def import_archive(self, path, preview):
        collisions = preview.get("collisions", {})
        result = self.checked(
            self.client.import_csp(
                file_path=str(path),
                resolve_collisions=any(bool(values) for values in collisions.values()),
            )
        )
        self.last_directory = str(Path(path).parent)
        return result

    def delete(self, version):
        return self.checked(self.client.delete_version(version_id=version["version_id"]))

    def details(self, version):
        return {
            "artifacts": self.client.list_artifacts(version["version_id"]),
            "parameters": self.client.list_parameters(version["version_id"]),
            "branches": self.client.list_project_branches(version["project_id"]),
            "graph": self.client.version_graph(version["project_id"]),
        }

    def export_preferences(self):
        return {
            "search": self.search,
            "show_public": self.show_public,
            "last_directory": self.last_directory,
        }

    def restore_preferences(self, settings):
        self.search = str(settings.get("search", ""))
        self.show_public = bool(settings.get("show_public", True))
        self.last_directory = str(settings.get("last_directory", ""))
