# ChiSurf Help Plugin

Documentation browser and help resource viewer for ChiSurf.

## Architecture

This plugin follows the **new standard architecture** with clean separation:

```
help/
  manifest.json         Plugin manifest (source of truth)
  __init__.py           Package init, loads manifest
  api/                  Pure Python layer (no GUI toolkit)
    contract.py         Workflow contract & JSON schemas
    models.py           Dataclass models
    markdown.py         Markdown rendering (with/without `markdown` package)
    io.py               Document discovery, reading, saving, search
  backend/              ZMQ RPC handlers
    services.py         RPC method registration
    state.py            Plugin state dataclass
  gui/                  The window (emtk)
    help_app.py         Contents, reader, search, source editor, Ask Assistant
    reader.py           Text width, figures and their viewer
    ask_text.py         Text of the Ask Assistant
    client.py           HelpClient wrapping PluginClient
  cli/                  Click-based CLI
    main.py             CLI commands (list, read, render, search)
  test/                 Pytest tests
```

## Features

- **Contents** of the user manual, the reference and the documentation of each plugin
- **Search** across all documents
- **Editing** of a page's source in the window
- **Ask Assistant**: answers from the pages it read, with links to them
- **Context-sensitive help** from experiments and settings panels

## CLI Usage

```bash
csc help list         # List all docs
csc help read <path>  # Read a doc file
csc help render <path> # Render doc to HTML
csc help search <q>   # Search docs
```

## RPC Methods

| Method | Description |
|--------|-------------|
| `help.docs.list` | List all documentation files |
| `help.docs.read` | Read and render a document |
| `help.docs.save` | Save edited document content |
| `help.docs.search` | Search across documents |
| `help.docs.contract` | Return workflow contract |

## License

Part of the ChiSurf package. Distributed under the same license.
