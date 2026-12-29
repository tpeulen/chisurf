# Project Browser

MMFDB-backed project persistence plugin for browsing, saving, restoring, exporting,
importing, and versioning ChiSurf projects.

## Runtime Surface

The plugin exposes a native emtk window and backend services:

| Surface | Entry point |
| --- | --- |
| Native EMTK | `chisurf.plugins.core.project_browser.gui.app:make_app` |
| Services | `chisurf.plugins.core.project_browser.backend.services:register_services` |

## RPC Contract

Read-only or browse-oriented methods:

- `project_browser.list`
- `project_browser.list_branches`
- `project_browser.version_graph`
- `project_browser.artifacts`
- `project_browser.parameters`
- `project_browser.import_preview`

Mutating or filesystem-writing methods:

- `project_browser.save`
- `project_browser.restore`
- `project_browser.export_csp`
- `project_browser.import_csp`
- `project_browser.delete_version`
- `project_browser.create_branch`

All project data is stored through MMFDB operations, artifacts, object-store blobs,
branch heads, and provenance edges. Dataset payloads are decomposed into source-file
objects where available and processed-data JSON artifacts.

## GUI Behavior

The window (`gui/app.py`) lists
project groups with child version rows. Selecting a project restores the latest
version; selecting a child restores that exact version. It uses the same RPC client.
Database and archive I/O runs outside the render thread.

The browser works on the open project of the main window (`chisurf.emtk.shell_session.ShellProject`):
*Open / Restore* first asks about unsaved work, the restored version becomes the open project, and
*Save* is the main window's *Save Project*. Without a main window, `gui.model.OpenProject` takes
its place.

The native browser includes search, public visibility filtering, sortable and
resizable columns, a row context menu, collision previews, deletion confirmation,
artifact/parameter/branch details, tooltips, help, and saved browsing preferences.

```bash
python -m chisurf.emtk --plugin project_browser
```

## Verification

```bash
PYTHONPATH="modules/mmfdb/src:modules/imp-tricks/src:." python3 -m pytest \
  chisurf/plugins/core/project_browser/test
```

The plugin-local tests cover:

- sample-data-backed save/list/restore/export using a temporary MMFDB and object store;
- import preview rejection plus collision-remapped import from an exported `.csp`
  archive;
- branch creation, branch-scoped version counts, and version DAG roots/leaves;
- artifact and fit-parameter browsing for a version with sample data and a local fit;
- manage-permission enforcement for deleting project versions;
- in-process RPC registration through `ServiceDispatcher` and `InProcessClient`;
- native save/version ancestry, latest/exact restore, real archive export and
  collision-remapped import, inspection and deletion against a temporary MMFDB;
- native error handling, cancellation before mutation, preference restoration,
  actual right-click overlay menu, file/confirmation dialogs and help.

Native populated, save, delete and collision-preview screenshots are in
`test/renders/`.
