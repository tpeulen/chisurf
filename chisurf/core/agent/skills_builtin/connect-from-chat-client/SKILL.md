---
name: connect-from-chat-client
description: >-
  Register ChiSurf's MCP server in an external chat client (Claude Desktop,
  Cursor, Hermes, ...) so the client's own model can drive ChiSurf's tools.
  Use when the user asks to use ChiSurf from another agent, "connect Claude
  Desktop", "expose chisurf over MCP", or runs the assistant outside the app.
triggers:
  - claude desktop
  - mcp
  - model context protocol
  - connect from
  - use chisurf from
  - expose tools
  - mcp server
  - another agent
  - external client
tools:
  - list_skills
  - load_skill
  - read_documentation
experiments: []
---

# Driving ChiSurf from another chat client (MCP)

ChiSurf serves its whole analysis tool surface as an MCP server over stdio,
newline-delimited JSON-RPC, stdlib only:

```bash
python -m chisurf.core.agent.mcp_server      # or: chisurf-agent-mcp (this module)
```

## The client config

Claude Desktop (`claude_desktop_config.json`) and every MCP-capable client
take the same block under `mcpServers`:

```json
{
  "mcpServers": {
    "chisurf": {
      "command": "python",
      "args": ["-m", "chisurf.core.agent.mcp_server"],
      "env": {
        "PYTHONPATH": "/path/to/chisurf/modules/mmfdb/src:/path/to/chisurf/modules/imp-tricks/src:/path/to/chisurf"
      }
    }
  }
}
```

In an environment where chisurf is installed (pixi/conda/pip -e), use that
environment's python and drop the `env` block. Hermes:
`hermes mcp add chisurf --command <env-python> --args -m chisurf.core.agent.mcp_server`.

## What the client gets

* `tools/list` — every read/write tool with a JSON Schema (`load_data`,
  `create_fit`, `run_fit`, `fit_report`, the smFRET burst chain,
  `ask_user`, `record_finding`, ...). The dangerous tier (`run_python`, shell)
  is never served.
* `resources/list` + `resources/read` — `chisurf://agent-md` (the agent guide,
  repo-root AGENT.md) and `chisurf://examples` (the tested example prompts).
* `initialize` returns `instructions` telling the model to start with
  `list_files`/`describe_session` and to route spectroscopic choices through
  `ask_user`.
* Plugin backends that declare `rpc_methods` in their manifest appear as
  `rpc_<method>` tools when allowlisted via `CHISURF_MCP_RPC_SERVED`.

## Verify the connection

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  '{"jsonrpc":"2.0","id":3,"method":"resources/list"}' \
  | python -m chisurf.core.agent.mcp_server
```

Three JSON lines come back; fd 1 carries protocol only (all chatter goes to
stderr), so the stream stays clean. Then ask the client in plain words:
"list the files in ./measurements and fit the decay".

## Notes

* smFRET/TTTR photon data enters through `detect_smfret`, not `load_data`.
* The server is stateful per process: the burst chain, fits and selections live
  in that one process, so keep one server per conversation.
* ACP-speaking editors use `python -m chisurf.core.agent --acp` instead.
