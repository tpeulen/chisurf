---
type: Index
title: Development
description: 'Engineering documentation for ChiSurf maintainers and contributors: software architecture, the client/server (ZMQ / JSON-RPC) design, the Python API reference, and the release and CI process.'
tags: [development, provenance, database, mmfdb]
audience: developer
---

# Development

Engineering documentation for ChiSurf maintainers and contributors: software
architecture, the client/server (ZMQ / JSON-RPC) design, the Python API
reference, and the release and CI process.

```{note}
These pages describe *how ChiSurf is built*, not how to use it. For usage see
{doc}`Guides </guides/index>` and {doc}`Concepts </concepts/index>`. These
documents are working notes and design records.

```

## Architecture & API

```{toctree}
:maxdepth: 1

documentation_maintenance
architecture
architecture_client_server
architecture_mvc_actions
autoform_matrix_contract
ui_data_scheme
ui_contracts
emtk_interaction_testing
chimol_widget_toolkit
plugin_architecture
plugin_cli_contract
proxy_rpc_design
history_project_mcp
api
parameter_registry_tools
benchmarks
licenses
```

## Process

```{toctree}
:maxdepth: 1

ci-act
VERSIONING
RELEASES
```
