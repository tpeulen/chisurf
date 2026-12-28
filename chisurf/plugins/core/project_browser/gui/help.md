# Open Project

Save the whole session (datasets, fits, parameters and their links) as a version in the project database, find it again and restore it.

## Steps

1. Press [Refresh](chisurf:tool/project_browser#refresh) to list the projects you may see. **Show public** adds those that others have shared.
2. Find a project: the [search](chisurf:tool/project_browser#search) compares names, IDs, owners and notes.
3. Open a project row to see its [versions](chisurf:tool/project_browser#versions). The project row itself stands for the newest one.
4. [Inspect Stored Version](chisurf:tool/project_browser#inspect) lists datasets, fits, parameter values and the version it was made from, without touching your session.
5. [Open / Restore](chisurf:tool/project_browser#open) replaces the current session by this version.
6. [Save Current Project](chisurf:tool/project_browser#save) stores the session as a new version. A new project needs a name.

**Export .cs.pto** writes one version to a file; **Import Project** reads such a file into the database, shows its contents first and gives new IDs to records that are already there.

## Results

Every save adds a version; older ones are never changed. The notes you write with a version are what tells them apart later: say what changed.

## Problems

- Restoring replaces the session. Save it first.
- **Delete Version** hides one version after a question. The other versions stay.
- A grey button: you may read the project but not change it. Only its owner and administrators can.

## Learn more

- Theory: [The measurement database: records, provenance and who may change them](docs/concepts/measurement_database.md)
- Guide: [Saving and reopening projects](docs/guides/saving_projects.md)
- Manual: [Saving & exporting the results](docs/manual/saving__exporting_the_results.md)
