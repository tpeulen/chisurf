---
type: Workflow
title: Windows, macOS and Linux
description: What differs between the systems for ChiSurf's code and tests, how a defect of one system is found, and how an installer is checked.
tags: [ci, windows, macos, installers, testing]
timestamp: 2026-12-28T00:00:00Z
---

# Windows, macOS and Linux

The complete tests run on all three systems (`test-coverage.yml`, input `systems`), and the
installers are built and started by `pixi-ci.yml`. A green build does not say that the program
inside works; two defects of the packages were found only by opening them.

## An installer is checked with its own Python

`python -m chisurf --self-test` (`chisurf/startup/self_test.py`) imports the packages, reads the
dye references with their checksum, runs `make_demo` of every tool, saves and reads a project and
makes a correlation and a lifetime fit with known answers (about 45 s). The three installer jobs
run it with the packed program, outside of the checkout: in the checkout `-m chisurf` starts the
checkout. A new tool with a `demo.py` is included by itself.

What it is there for:

- `build_installer.py` removed every folder named `examples`. Ten tools and the assistant's prompts
  read theirs at run time.
- Git for Windows rewrote line ends at checkout, so files with a checksum did not match.
  `.gitattributes` (`* -text`) keeps them in ChiSurf, mmfdb, chimol and ndxplorer.

## What is different on Windows

| Subject | Rule |
|---|---|
| Text files | Name the encoding, always: `encoding="utf-8"`. The CI sets `PYTHONUTF8=1`, which hides a missing one; `test/test_text_files_name_their_encoding.py` looks at the calls. |
| Paths in files | `relative_text(path, base)` writes `/`; `from_relative` reads both spellings (`chisurf/core/support/paths.py`). `test/test_relative_paths_in_files.py` looks at every module. |
| Names of files | `valid_file_name`: `|`, `:`, `?` and others are not allowed. The detector `G|G` is a name in a table, never in a file. |
| Command lines | `split_command`; `shlex.split` takes `\` for an escape. |
| Open files | Cannot be removed or replaced. Close first, also the handle of `tempfile.mkstemp`. |
| Is a process alive | `os.kill(pid, 0)` sends Ctrl+C there. |
| Clock | Advances in steps of about 16 ms: two files written one after another can have the same time. |
| `select` | Sockets only, no pipes. |
| Home folder | `USERPROFILE`, not `HOME`. |
| Locks | No `fcntl`; tttrlib's `PtoWriteLock` locks a byte with `msvcrt`. A file that another process is just removing cannot be opened for a moment (`PermissionError`): try again, do not go on without it. |
| Addresses | `m.pto/<run>` is an address, not a path. Make it with `join_address` or `run_path`; `str(Path(...) / run)` gives `m.pto\<run>`, a second name of the same run. What may have gone through a `Path` (an argument, an old file) goes through `canonical_address` where it is taken in, not where it is compared. A table keyed by addresses gives no error for the other spelling: burst FCS correlated every burst instead of the selected ones. `test/core/test_address_spelling.py` |
| Solvers of conda-forge | In `Library\bin`. |

## Numbers

Processors of the CI differ in the width of their vectors, so sums differ in the last bits, also
between two Linux runners. A test compares to a few last bits, or to what the method itself can
give, not with `==`. The random numbers of one seed differ on Windows where NumPy draws C longs.

## Try a change on one system

A temporary branch with a workflow that takes the names of test files is enough to look at one
system in 20 to 30 minutes; the whole matrix is for the end. Most of the time on Windows is spent
on the libraries that vcpkg builds and on the test environment.
