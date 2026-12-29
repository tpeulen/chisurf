---
type: Development Note
title: Plugin CLI discovery and invocation contract
description: Metadata-authoritative command discovery, import identity, invocation and failure contracts for plugin authors.
tags: [development, plugins, cli, headless]
audience: developer
---

# Plugin CLI discovery and invocation contract

`csc` discovers commands from metadata and imports a plugin only when its command is invoked. Top-level `csc --help` does not import `chisurf.plugins`, plugin initializers, window code, or `jsonschema`.

## Declare the command in its manifest

```json
{
  "id": "example_tool",
  "version": "1.0",
  "display_name": "Tools:Example",
  "entrypoints": {
    "cli": "example=chisurf.plugins.example_tool.cli:command"
  }
}
```

The public name is `example`, regardless of the Click object's implementation name. Without an explicit `alias=`, the public name is the manifest ID with underscores changed to hyphens. A target without `:attribute` uses the `cli` attribute of the module.

The shared manifest loader validates the complete consumed metadata, not just the CLI string. A **valid manifest is authoritative**: an absent or null `entrypoints.cli` means no command, even when `__init__.py` contains an older `cli_entrypoint` assignment. A package with a missing or invalid manifest is read from the literal `name` and `cli_entrypoint` assignments of its `__init__.py`; malformed metadata is diagnosed with its source path. This fallback does not accept the invalid manifest's unchecked CLI string or ID.

## Import identity and collisions

The built-in root is searched before `~/.chisurf/plugins`, with stable lexicographic package order within each root. A shared `PackageResolver` checks Python's filesystem import precedence without executing loaders:

- A regular package can shadow a later package or an entire later subtree.
- Namespace parents can merge across roots; a later regular parent takes precedence over namespace portions.
- A package without a manifest owns its Python import identity too.
- The first valid manifest ID owns that identity; a later package with the same ID is ignored even if it declares another alias.
- A command alias is owned by the first command registered under it.

Shadowed paths and duplicate IDs are reported with the selected and ignored sources. Hidden/cache/template descendants are excluded relative to the root; the hidden `.chisurf` ancestor does not hide legitimate user plugins. Fresh discovery invalidates Python finder caches so a newly installed package is visible even when filesystem timestamps are unchanged.

## Invocation semantics

Real Click commands and groups are invoked in a context replacing the lazy proxy, under its original parent. The root context object and nested `default_map` are available, help/errors use the full public path, and Click context resources close after successful context creation, on return or invocation error.

Explicit plugin exit statuses are preserved: `ctx.exit(7)` produces status 7; option parsing errors produce status 2 without a second generic wrapper error. Returning an integer from a Click callback is not interpreted as an exit status. A command called with no arguments shows the plugin's help.

Plain callable and argparse entrypoints are supported: their arguments are placed in `sys.argv`, whose values are restored in `finally`, including on exceptions. An object with `.main(args=..., prog_name=..., standalone_mode=True)` is called through it and keeps its explicit `SystemExit` status. Missing imports and non-callable targets produce actionable CLI errors.

## Limits

A limit of Click's parsing applies: an eager option callback can register `call_on_close` before a later argument fails parsing, and that callback is not guaranteed to run when `make_context` raises. Avoid acquiring persistent resources in eager parsing callbacks; acquire them during invocation instead.

Metadata-only discovery is not a sandbox: invoked plugin code is trusted code. Discovery does not reload already imported modules or refresh commands in an already registered `csc` group. A fresh CLI process sees installation/removal changes. The dependency order of the registry and the order in which `csc` reads metadata are separate; two different IDs that ask for the same alias are not merged.

This contract is tested by `test/core/test_plugin_cli_robustness.py`, the tests of the shipped CLI declarations, of the metadata readers and of the registry.
