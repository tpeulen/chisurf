---
type: Index
title: Development
description: 'A map for a developer of ChiSurf: where the parts of the program are, how to write a plugin, how to use the server and the Python interface, how windows are tested, how the documentation is built and how a release is made.'
tags: [development, architecture, plugins, testing, release]
audience: developer
---

# Development

These pages are for a person who changes ChiSurf or writes a plugin for it.
They describe the program as it is. How to use ChiSurf is in
{doc}`Guides </guides/index>` and {doc}`Concepts </concepts/index>`.

## Start

```bash
pixi run chisurf                 # build the libraries, then open the window
pixi run -e test test            # the tests without a window
pixi run -e dev lint             # ruff
pixi run -e docs docs-html       # the documentation
```

## Where to read what

| You want to | Read |
| --- | --- |
| know where the parts of the program are and how they work together | [Architecture](architecture.md) |
| write a tool: folder, `manifest.json`, the form in `view.json`, `help.md`, `guide.json`, server methods, tests | [Plugins](plugin_architecture.md) |
| give a tool a command of `csc` | [Plugin CLI contract](plugin_cli_contract.md) |
| write or check a form (`view.json`) or a guided tour (`guide.json`) | [The UI data scheme](ui_data_scheme.md) |
| keep the rules for translated text, tooltips, the first size of a window and the residual plot | [Rules for windows](ui_contracts.md) |
| show the rates of a kinetic model in a form | [The rate matrix in a form](autoform_matrix_contract.md) |
| use ChiSurf from a script or another program: server, client, `ChiSurfAPI`, proxy objects, events, errors | [The server and the Python interface](architecture_client_server.md) |
| add something a user can do, so that it is in the history and can be called from outside | [Actions and the history](history_project_mcp.md) |
| test a window with no screen: painters, drivers, scratch settings, the test of every plugin | [Testing a window without a screen](emtk_interaction_testing.md) |
| build and check the documentation: pixi tasks, registers, review records, rule tests | [Refreshing the documentation](documentation_maintenance.md) |
| describe a fitting parameter once for all forms | [Parameter registry](parameter_registry_tools.md) |
| look up a class or a function | {doc}`API reference <api>` |
| know what a component costs and why it is written as it is | [Benchmarks](benchmarks.md) |
| know the licences of everything ChiSurf uses | [Licences](licenses.md) |
| run the Linux test job of GitHub on your own computer | [Local CI with act](ci-act.md) |
| name a version | [Versioning](VERSIONING.md) |
| make a release: order of the libraries, tags, installers | [Releases](RELEASES.md) |

## The program in five sentences

* A session (datasets, fits, models, the project) lives in a **server**. The
  window, scripts and other programs reach it by JSON-RPC.
* The **window** is drawn by emtk, a toolkit in a package of its own. A form
  is an AutoForm `view.json` that emtk draws; draw code by hand is for plots
  and images.
* A tool is a **plugin**: a folder with a `manifest.json` that names its
  window, its `csc` command and its server methods.
* What a user does is a named **action**; every action is written to the
  **history**, and the history is saved with the project.
* Every rule that can be a **test** is one: forms and tours against their
  schemes, help and tour of every plugin, the pages of this documentation.

## Tests

| Task | What runs |
| --- | --- |
| `pixi run -e test test` | all tests without the markers `slow`, `e2e`, `gui`, `widget` |
| `pixi run -e test test-gui` | tests that drive a window or a control |
| `pixi run -e test test-e2e` | every plugin opened without a screen |
| `pixi run -e test test-slow` | the slow tests |
| `pixi run -e test test-cov` | `test` with coverage |
| `pixi run -e dev lint`, `pixi run -e dev typecheck` | ruff, mypy |

On GitHub, `Pixi Tests & Quality` (`.github/workflows/test-coverage.yml`) runs
the tests on Linux, macOS and Windows for a push to `dev`, to a release
branch, for a version tag and for a pull request. `Build and Release`
(`.github/workflows/pixi-ci.yml`) builds the conda packages and the
installers and tests the installed program with `--self-test`.

## Architecture and interfaces

```{toctree}
:maxdepth: 1

architecture
plugin_architecture
plugin_cli_contract
ui_data_scheme
ui_contracts
autoform_matrix_contract
architecture_client_server
history_project_mcp
emtk_interaction_testing
parameter_registry_tools
api
benchmarks
licenses
```

## Process

```{toctree}
:maxdepth: 1

documentation_maintenance
ci-act
VERSIONING
RELEASES
```
