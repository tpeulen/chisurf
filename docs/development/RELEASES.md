---
type: Development Note
title: Releases
description: ChiSurf is maintained with one major release line per year and optional minor releases.
tags: [development, releases]
audience: developer
---

# Releases

ChiSurf is maintained with **one major release line per year** and optional minor releases.

See [VERSIONING.md](VERSIONING.md) for version format details (YY.X scheme, pre-release suffixes, dev versions, tag naming).

## Branch Model

- `dev` (the default branch): next-major development (features + fixes)
- `25`, `26`, `27`, ...: per-major maintenance branches
  - after first stable tag on a major branch: **bugfix-only**
- `master` (optional): pointer to latest stable major (fast-forward to the newest maintenance branch)

## Release Policy

- At most **one new major line per year** (e.g. open `26` once per year)
- Minor releases on an existing major line are allowed (bugfix + improvements)
- No point releases; fixes go into the next release (`26.2`)

## What Is Released First

ChiSurf is built from several libraries of the same authors. An installer contains the states named
in `pixi.lock`; a release therefore goes in this order, and each step starts when the checks of the
one before are green:

1. **ptolib** (the `.pto` container; its source is copied into tttrlib and IMP.bff)
2. **emtk** (the windows)
3. **tttrlib**
4. **IMP.bff** (links tttrlib)
5. **ndXplorer**, **ChiMOL**, **MMFDB**
6. **ChiSurf**, after its pins name the released states: `pixi.toml` and `pixi.lock`,
   `pyproject.toml`, `chisurf/emtk/requirement.py`

A trial that publishes nothing is started by hand on the release branch: `test-coverage.yml` with
`systems=all` for the tests, `pixi-ci.yml` for the installers, which test the installed program with
`--self-test`. The installers of such a run are built, tested and started but not kept, because
everyone can download the artifacts of a public repository; `upload_installers=true` keeps them.
A version tag always keeps them, since the GitHub Release is made from them.

## Pre-Release Stages

See [VERSIONING.md](VERSIONING.md) for pre-release format (`aN`, `bN`, `rcN`) and tag naming convention.

1. **Dev** (`26.devXXX`): every commit on `dev`, auto-versioned from git
2. **Alpha** (`26.1a1`): internal testing, core workflows functional
3. **Beta** (`26.1b1`): feature-complete, external beta testers
4. **Release Candidate** (`26.1rc1`): no known critical bugs, final polish
5. **Stable** (`26.1`): production-ready

## Cutting a New Major Line

See [VERSIONING.md](VERSIONING.md) for tag format details.

1. Create branch `26` from `dev` (feature-freeze point).
2. Stabilize on `26` (bugfixes/docs only).
3. Tag alpha: `v26.1a1`. Iterate as needed (`v26.1a2`, ...).
4. Tag beta: `v26.1b1`. Iterate as needed.
5. Tag RC: `v26.1rc1`. Iterate as needed.
6. Tag stable release: `v26.1`.
7. Publish artifacts (pip/conda/installer).
8. Merge/fast-forward `master` to `26` (if `master` is used).

## Backporting Fixes to Older Majors

1. Implement the fix on `dev` first.
2. Cherry-pick the minimal fix commit(s) onto the old major branch (e.g. `25`).
3. Tag a minor release on that branch (e.g. `v25.1`).

## Automated Release Workflow

ChiSurf uses GitHub Actions (`pixi-ci.yml`) to automate the build and release process.

### Triggering a Release via Tags

1.  **Make a tag** with a name as in [VERSIONING.md](VERSIONING.md).
    - Example: `git tag -a v26.1 -m "Stable release 26.1"`
    - Example: `git tag -a v26.1a1 -m "Alpha 1 release"`
2.  **Push the Tag**: `git push origin v26.1`
3.  **Automated Build**: GitHub Actions will trigger on the tag. It will:
    - Build conda packages for Linux, macOS, and Windows.
    - Build platform-specific installers (DMG, AppImage, EXE).
    - Create a GitHub Release.
    - Upload all artifacts to the release.
    - **Mark as pre-release**: a tag with `a`, `b` or `rc` in its name gives a GitHub Release that is marked as a pre-release.

### Triggering a Manual Release

You can manually trigger a release build using the `workflow_dispatch` trigger in the GitHub Actions UI:

1.  Go to **Actions** -> **Build and Release** workflow.
2.  Click **Run workflow**.
3.  Choose the branch (e.g., `dev` or `26`).
4.  Leave **Release type** as it is. The version of the build comes from git (the tag, or `YY.devN` without one, see [VERSIONING.md](VERSIONING.md)); the build does not read this field.
5.  Tick **Keep the installers for download** only if they may be public; without it, only the conda packages can be downloaded from the run.

## Build/Publish Notes

- **Version**: {src}`rattler-recipe/generate_version.py` computes the version from the git tags; `build_tools/build_installer.py` asks it for the version of an installer.
- **Installer Naming**: Installers are versioned (e.g., `ChiSurf-Windows-Setup-26.1.exe`).
- **Release notes**: GitHub makes the notes of a release from the commits between this tag and the one before. The changes for users are in `CHANGELOG.md`.
