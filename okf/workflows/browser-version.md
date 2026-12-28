---
type: Workflow
title: Browser version - build, test, find a defect
description: How the web page of ChiSurf is built from its wheels, tested in a browser and inside Pyodide, what a page cannot do and how the code deals with it, and the traps that cost time.
tags: [web, pyodide, webgpu, testing, release, wheels]
timestamp: 2026-12-28T00:00:00Z
---

# Browser version

What a user can and cannot do in the page is in `docs/getting_started/browser_version.md`. This page is
for whoever builds it or looks for a defect in it.

## What the page is

A folder of static files, about 83 MB, for any web server:

| Part | Size | From |
|---|---|---|
| `app.zip`: ChiSurf, emtk, ndXplorer, parts of mmfdb and chimol, the documentation | 39 MB | `chisurf/web/__init__.py`, `bundle()` |
| `wheels/`: tttrlib and IMP.bff for WebAssembly | 11 MB | each repository's `tools/pyodide/build_wheel.sh` |
| `pyodide/`: Python, NumPy, SciPy and others | 33 MB | `python -m chisurf.web.pyodide_files` |
| `index.html`, `boot.js` | 0.04 MB | `emtk.web` |

Pyodide 0.28.0 (Python 3.13) is fixed by the wheels: their file names carry its version. The page
serves its own copy of Pyodide, so no request leaves it.

## Build and test

```bash
python -m chisurf.web.pyodide_files pyodide-files          # once: Pyodide and its packages
export CHISURF_WEB_TTTRLIB_WHEEL=.../tttrlib-*.whl CHISURF_WEB_IMPBFF_WHEEL=.../imp_bff-*.whl  # one file each
python -m chisurf.web --build-only --out site --pyodide pyodide-files      # 10 to 15 s
CHISURF_WEB_SITE=site pytest test/native_emtk/test_web_page_in_chrome.py   # 1 to 2 min
```

| Test | Needs | Shows |
|---|---|---|
| `test_web_release.py`, `test_web_persistence.py`, `test_web_pyodide_files.py` | the wheels | what is packed, what is kept between visits |
| `test_web_page_in_chrome.py` | a built page, Chrome | start, fit, project as a download, bursts, lifetimes of single bursts against the same fits outside, no foreign request |
| `build_tools/web/pytest_in_pyodide.mjs` | Node, a Pyodide folder with `pyodide.mjs` | any test of the repository inside Pyodide |

The first two run in `deploy-web.yml` before the page is deposited; a failure ends the job before that.

A wheel for the page takes long to build: about 15 min for tttrlib with three processes, 30 min for IMP.bff.
The workflow does not build them. It takes them from the release named by `WHEELS_TAG` and compares them
with `.github/workflows/web-wheels.sha256`: **new wheels need a new tag and new lines in that file.**

## Chrome without a graphics card

`FLAGS` in `test_web_page_in_chrome.py` draw in software (SwiftShader). The page is then ready after 20 to
45 s; with a graphics card in a few seconds. On a computer whose card must not be touched, hide it as well:
`bwrap --dev-bind / / --proc /proc --tmpfs /dev/dri google-chrome "$@"`, named by `CHISURF_CHROME`.

In the page's console `emtkPyodide.runPython("...")` runs Python; `js.emtkPage.app` is the shell.

## What a page does not have, and what the code does

| Missing | Consequence | Where |
|---|---|---|
| threads in Python | work runs on the page's thread after the frame that started it | `chisurf/core/runtime/foreground.py`: a module whose thread **ends** is listed in `FOREGROUND` |
| threads in C++ | `std::thread` throws "Resource temporarily unavailable" | tttrlib: `usable_threads()` in `modules/util/include/Threads.h` |
| sockets, processes | services are called in the process | `start_web_session()` |
| the measurement database | `database_ships()` is false; its buttons are grey | `chisurf/core/mmfdb_services.py`, `no_database()` in `chisurf/emtk/dataset_picker.py` |
| shared memory | photons are handed over as they are | `chisurf/plugins/burst/burst_mle_analysis/_mp_worker.py` |
| file locks | they succeed and do nothing | [known issue](../references/known-issues.md) |
| 64-bit `size_t` and `np.intp` | indices are cast to `np.intp` | `platform_numpy()` |

A tool that cannot work is not offered: `PLUGIN_EXCLUDE` (not packed) or `PLUGIN_NOT_OFFERED` (packed,
because other code imports it, but without its manifest).

## Traps

- **`runPythonAsync` has a small stack.** The burst search ends there with "Maximum call stack size
  exceeded" and Pyodide is dead. `runPython` and the page's own events are not affected.
- **A dead Pyodide answers nothing.** Read the browser's console for "fatal error" while waiting.
- **"Passed" is not "computed".** A burst analysis went through all steps with 0 lifetimes, because the
  thread of the fit had failed. Compare numbers with the desktop.
- **The two fits of a burst are different functions of tttrlib.** The example of Burst MLE uses PhotonMLE,
  which starts no thread; `fit23` does. A test has to run both.
- **A failure without threads can be had on Linux.** `resource.setrlimit(RLIMIT_NPROC, (0, 0))` in a
  process makes every new thread fail, as in the page. tttrlib's `test_without_threads.py` does this.
- **Tests in Pyodide:** what expects threads, processes or the database fails there and may. Give
  `--path` the reduced mmfdb of the page (from `app.zip`), or missing parts are not noticed.
