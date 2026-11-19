# ChiSurf — agent front door

ChiSurf is a desktop program for time-resolved and single-molecule fluorescence
analysis: TCSPC decays, FCS correlation curves, smFRET burst data (ALEX / µs-ALEX /
PIE), PDA, DEER, and imaging. It ships with its own AI assistant and exposes its
whole analysis surface to any AI agent over three interchangeable doors. Pick one:

| Door | Start it with | Use it when |
| --- | --- | --- |
| **In-app assistant** | Tools menu → **🤖 Agent** (plugin `agent`) | You work inside the ChiSurf window; the agent drives the live session you see. |
| **Command line** | `csc agent "fit the decay in ./data"` or `python -m chisurf.core.agent "..."` | Scripts, batch runs, CI, or an agent that shells out. |
| **MCP server** (recommended for Claude Desktop and friends) | `python -m chisurf.core.agent.mcp_server` | You want a chat client's own model to operate ChiSurf through its tool list. |

All three doors run the **same tool registry** (`chisurf/core/agent/tools/`), so
anything the assistant can do in the app, `csc agent` and the MCP server can do
headlessly.

## Connect Claude Desktop (or any MCP client) in five lines

Add this to the client's MCP config (Claude Desktop: `claude_desktop_config.json`,
key `mcpServers`):

```json
{
  "mcpServers": {
    "chisurf": {
      "command": "python",
      "args": ["-m", "chisurf.core.agent.mcp_server"],
      "env": { "PYTHONPATH": "/path/to/chisurf/modules/mmfdb/src:/path/to/chisurf/modules/imp-tricks/src:/path/to/chisurf" }
    }
  }
}
```

In a pixi/conda environment where `chisurf` is installed, drop the `env` block and
use the environment's python. Then ask the client, in plain words:

> "Use the chisurf tools: list the files in ./measurements, load the decay and its
> IRF, fit it with the lifetime model, and tell me the lifetimes and chi-square."

The server speaks newline-delimited JSON-RPC over stdio (stdlib only). It serves
the `read` and `write` tool tiers — the burst chain, the fits, `ask_user`,
`record_finding` — and never the dangerous tier (`run_python`, shell commands) by
default. Tool results are JSON; tool errors come back as `isError: true`, never as
a crashed server. Long-running plugin backends declared in a plugin manifest's
`rpc_methods` appear as `rpc_<method>` tools when allowlisted with
`CHISURF_MCP_RPC_SERVED="method1,method2"` (or `*`).

Resources served alongside the tools:

- `chisurf://agent-md` — this file.
- `chisurf://examples` — the example-prompt catalogue (`--list-examples`), each one
  a tested, runnable request with the data it needs.

## Command line

```bash
csc agent "fit every decay in ./data with the lifetime model and export a csv"
csc agent --interactive -C ~/measurements        # hold a conversation
csc agent --list-tools                            # the full tool catalogue
csc agent --list-skills                           # procedures the agent loads on demand
csc agent --list-examples                         # tested starter prompts
csc agent --list-providers                        # configured AI providers
csc agent --example fit-one-decay -C ./data       # run one documented example
csc agent --json "what is loaded?"                # machine-readable result
```

Flags: `-C/--directory` sets what relative paths mean; `--safety read|write|dangerous`
caps the tool tier (**default `write`** — the agent loads data, fits and exports
without asking; `dangerous` adds `run_python`/shell and confirms each call on the
terminal unless `-y`); `--provider`/`--model` override the configured AI provider.

The same entry point exists as `python -m chisurf.core.agent` and as the installed
console script `chisurf-agent`.

## How an agent learns to do an analysis *correctly*

- **Tools** say what can be done (`list_files`, `load_data`, `create_fit`,
  `run_fit`, `fit_report`, `detect_smfret`, `run_burst_analysis`, `select_species`,
  `extract_subensemble_decay`, `fit_distance_distribution`, …). Every tool carries
  a JSON Schema for its arguments and a one-paragraph description; state-changing
  workflow tools end their result with a `next` hint naming the natural next call.
- **Skills** say how a job is done properly and are loaded automatically from the
  request's wording (`fit-decay`, `fret-from-bursts`, `fit-correlation`,
  `batch-fitting`, `diagnose-fit`, `noob-first-analysis`, …). Each is a `SKILL.md`
  with triggers; list them with `--list-skills`. Users can add their own under
  `~/.chisurf/agent_skills/<name>/SKILL.md`.
- **Example prompts** (`chisurf/core/agent/examples/prompts.yaml`) are
  documentation, one-click starters, and live end-to-end tests in one.
- **Clarification**: analyses that leave spectroscopic choices open (which file,
  Förster radius R0, donor-only lifetime, number of components, correction factors,
  species gate) go through `ask_user` — the run stops with structured questions and
  resumes on the answer. The agent never guesses those silently; it states the
  assumptions it used in every fit result (`stated_assumptions`).

## What the data looks like (file → reader)

| Files | Experiment | Entry tool |
| --- | --- | --- |
| `.dat` `.txt` `.csv` `.ibh` `.pqres` `.thd` `.sdt` | TCSPC decay / IRF | `load_data` (reader guessed; IRF names detected) |
| `.ptu` `.ht3` `.pt3` `.spc` `.sm` | TTTR photon stream | `detect_smfret` for smFRET bursts; `load_data` for TCSPC |
| `.cor` `.sin` `.asc` `.fcs` | FCS correlator curves | `load_data` → `create_fit(model_name='fcs')` |
| `.dta` `.dsc` | DEER / PELDOR traces | `load_data` → DEER experiment |
| `.pdb` `.cif` | structures | `load_data` → Modelling |
| `*_alex*.csv`, `*_apbs*.csv`, `*.bur`, burst folders | burst tables | `open_in_ndxplorer` (NDXplorer), not `load_data` |

All workflows read and write `.pto` containers (photon data + analysis runs +
provenance in one file); legacy formats enter through the importer and leave
through the one export plugin.

## Safety tiers

`read` — list/describe only. `write` — load data, create/run fits, edit parameters,
export, save projects (served over MCP, CLI default). `dangerous` — `run_python`,
file writes outside the session, running programs on the machine; needs explicit
consent (terminal prompt, GUI confirm dialog, or `-y`).

## Python API for scripts

`chisurf.core.api.ChiSurfAPI` is the stable facade (modes `local` / `hybrid` /
`server` over ZMQ JSON-RPC to the Qt-free server in `chisurf/server/`). In a
headless process, register results without a GUI session by appending to
`chisurf.imported_datasets` / `chisurf.fits` (see
`chisurf/plugins/burst/burst_selection/api/io.py::_register_decay` for the
pattern). Agent tools are thin wrappers over the same entry functions the GUI
buttons drive.

## Documentation for agents and humans

- User guide: `docs/guides/40_ai_assistant.md` (the assistant in plain language).
- Concepts: `docs/concepts/workflow_agent.md` (what the agent may touch, what it
  reports), `docs/architecture.md` (implementation source of truth).
- In-repo knowledge bundle for agents: `okf/` (`okf/subsystems/llm-agent.md` owns
  this area).
- The assistant's own knowledge base lives in
  `chisurf/core/agent/knowledge_base/`; the user's findings go to
  `~/.chisurf/okf/` via `record_finding`.
