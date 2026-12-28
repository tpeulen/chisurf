---
type: Guide
title: 'The AI assistant: operating ChiSurf in plain language'
description: ChiSurf ships an assistant that operates the program for you.
tags: [guides, assistant]
anchor: guide-ai-assistant
---

(guide-ai-assistant)=
# The AI assistant: operating ChiSurf in plain language

ChiSurf ships an assistant that operates the program for you. You describe
what you want in ordinary words — *"fit the decay in this folder and tell me
the lifetime"* — and it loads the data, sets up the fit, runs it, judges the
result and reports the numbers.

It is not a chatbot bolted onto the side: it drives the same session you are
looking at, so anything it creates appears in your windows and is saved in
your project. How it decides, what it may touch and what it reports:
{doc}`../concepts/workflow_agent`. The panel is the **Agent** plugin
(`chisurf/plugins/core/agent/`), opened with **Help → AI Agent**.

:::{note}
If your question is *"what does this mean?"* rather than *"do this for me"*,
the smaller assistant in the help browser is the one you want:
{ref}`Asking the documentation <guide-ask-the-documentation>`. It is the same
model with the analysis tools taken away — it reads the documentation and
cites the pages, and cannot change anything.
:::

## Setting it up

**Out of the box there is nothing to set up.** The assistant runs Liquid AI's
[LFM3-1.7B](https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF) on your own computer
through the llama.cpp server that ships with the ChiSurf environment.
The first question starts the server and downloads the model (about 1.1 GB,
once, into llama.cpp's cache); after that a start takes seconds. It needs no
account, no key and no network, runs on Linux, macOS and Windows without a
GPU, and nothing you analyse leaves the machine.

The assistant talks to every provider over the same OpenAI-compatible API. To
use another one, open **File → Setup → Settings**, panel **AI Settings**, and
choose a provider, a model and, for a hosted one, an API key.

| Provider | Base URL | Processing location | Key from |
| --- | --- | --- | --- |
| On this computer (default: LFM3 via llama.cpp; Ollama, LM Studio) | `http://127.0.0.1:8080/v1` | your machine | no key needed |
| Mistral | `https://api.mistral.ai/v1` | EU (France) | console.mistral.ai |
| OpenAI | `https://api.openai.com/v1` | US (unless zero-retention/EU terms) | platform.openai.com/api-keys |
| OpenRouter | `https://openrouter.ai/api/v1` | routes to many, varies per model | openrouter.ai/keys |
| Z.ai (GLM) | `https://api.z.ai/api/paas/v4` | outside the EEA (Zhipu AI) | z.ai/manage-apikey/apikey-list |

The key is stored in the AI settings (`ai_api_settings.json` in the ChiSurf
settings folder), never in a project or a script. It can also come from the
environment; ChiSurf accepts the usual spellings, so `MISTRAL_API_KEY`,
`MISTRAL_KEY`, `MISTRAL_API_TOKEN` and `MISTRAL_TOKEN` all work (likewise
`ZAI_API_KEY` and the others). The settings store wins when both are set.

Any model with tool-calling support works; models without it fall back to a
text protocol and are noticeably less reliable. The defaults are
`LiquidAI/LFM3-1.7B-GGUF:Q4_K_M` on this computer, `mistral-large-latest`,
`gpt-6-luna` (OpenAI, and through OpenRouter) and `glm-5.3-flash` (Z.ai). OpenAI switches the
earlier defaults `gpt-4o` and `gpt-4o-mini` off on 14 January 2027
([deprecations](https://developers.openai.com/api/docs/deprecations)). A model you saved in
**AI Settings** stays as it is: if it is one of these two, enter a current one there.

**Running the local model yourself.** If something already answers at the
base URL, ChiSurf uses it and starts nothing — so a server you run yourself
works as it is:

```text
llama-server -hf LiquidAI/LFM3-1.7B-GGUF:Q4_K_M --jinja --port 8080 \
    --temp 0.1 --top-k 50 --repeat-penalty 1.1
# or Ollama: base URL http://127.0.0.1:11434/v1, model hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M
```

`--jinja` matters: without it LFM3's tool calls arrive as text instead of as
tool calls. On this computer the assistant is shown only the tools a request
needs, about half of them — it reads its whole instructions again at every
step, so a shorter list makes each step faster and its choices better. It can
ask for more itself (`find_tools`) when a job needs them. Another GGUF works too — put its Hugging Face reference
(`repo:quant`) or the path of a `.gguf` file in the model field.

## Things to ask it

Every prompt below is shipped with ChiSurf with the data it runs on and the
tools it must call, and is run as a test — offline on every build (the data
scenario is built and checked), against a real model when
`CHISURF_AGENT_TEST_LIVE=1` is set. See
`python -m chisurf.core.agent --list-examples`, and `--example <id>` to run one.

| Ask it | What it does |
| --- | --- |
| *“do a burstwise analysis of the data located in xy. select the fret active species and do a fluorescence decay analysis using gaussians to get the distance distribution.”* | Asks first — which file, R0, the donor-only lifetime, how many Gaussians, which gate — then finds the bursts, gates the FRET-active species, pools their photons into a sub-ensemble decay and fits the Gaussian distance distribution, stating the assumptions. Walked step by step below. |
| *“What is in this folder?”* | Lists the files, says what kind of measurement each one is, and points out which are instrument-response references rather than samples — without loading or changing anything. |
| *“What do I have open at the moment?”* | Summarises the datasets and fits in the session, with their indices and reduced chi-squares. |
| *“I measured a fluorescence decay here. Fit it properly and tell me the lifetimes.”* | Loads the decay and its instrument response, attaches the IRF, adds lifetime components until the reduced chi-square stops improving, and reports the lifetimes with uncertainties. Reaches chi2r ~1.03 on the sample data. |
| *“Fit the decay in this folder and make a plot I can look at.”* | As above, and writes a PNG of the data, the fitted curve and the weighted residuals — the picture a reader judges a fit by. |
| *“These are donor-only and donor-acceptor measurements of a labelled sample, each with its own IRF. Work out the FRET efficiency and the distance.”* | Fits the donor-only reference, builds a FRET model on the quenched sample, ties the donor photophysics to the reference, and reports the efficiency, the inter-dye distance and the donor-only fraction with the assumed Foerster radius. Reaches E ~ 0.32 for the whole sample (R ~ 52 Å at R0 = 52 Å, about a third donor-only) on the sample data. |
| *“Fit every decay in this folder with the same model and give me a csv of the results.”* | Creates one fit per measurement, runs them all, checks each one, and exports a table with every parameter and reduced chi-square. Reference measurements are not fitted as samples. |
| *“Is this fit any good? What would you check?”* | Reports the reduced chi-square, the Durbin-Watson statistic and the parameter uncertainties, and names the most likely cause when something is off — a missing instrument response, too few components, a fit range that includes scattered light. |
| *“Fit this FCS curve and tell me the diffusion time and how many molecules are in the volume.”* | Loads the correlation curve, fits a diffusion model, and reports the particle number and diffusion time — saying which parameters it fixed, because a correlation result is meaningless without that. |
| *“Fit the two decays in this folder and link the long lifetime between them so they share one value. Tell me what that shared value is.”* | Fits each measurement, then links the named lifetime so a single value is determined by both datasets at once, and reruns. Reports what was linked and what the shared value came out as. |
| *“My measurement is in the zip file here. Unpack it somewhere sensible, fit the decay, and leave me a plot.”* | Runs the unpacking outside ChiSurf, then does the analysis inside it — writing into a new directory and leaving the original archive alone. |
| *“Using python, tell me the total number of photons in each loaded measurement.”* | Runs a short script inside the live session — the escape hatch for anything the built-in tools do not do. |
| *“Save all of this so I can carry on tomorrow.”* | Writes the whole session — data, fits and parameters — to a project file that reopens in ChiSurf. |

## Using it in the GUI

Open **AI Agent** from the Help menu. The same panel is docked in the code
editor (*Tools → System → Code Editor*, then **🤖 Agent**). The provider
selector picks the backend; the green dot says it is configured (hover for
why not). The mode selector decides how much it may touch:

| Mode | What it can do |
| --- | --- |
| Chat only | Answers and writes code into the editor. Touches nothing. |
| ChiSurf tools | Loads data, creates and runs fits, edits parameters, exports results. Stays inside ChiSurf. |
| Full control | Also runs Python inside the session, writes files, and **runs programs on your computer** — asking you before each. |

**Full control means what it says.** In that mode the assistant can run any
program you can: unpack an archive, call a vendor converter, drive another
analysis tool, move results into place. It runs as you, with your
permissions, and is not sandboxed — a sandbox would block the converter you
asked it to run. What protects you is that **you see each command before it
runs and can refuse it**. A handful of indiscriminately destructive commands
(`rm -rf /`, `mkfs`, `shutdown`, fork bombs) are refused outright rather than
offered for confirmation.

Use *ChiSurf tools* for ordinary analysis; switch to *Full control* when the
job genuinely reaches outside the program.

**It works in the window you are looking at.** In the ChiSurf window the
assistant drives the application, not a copy of it:

* a fit it creates or runs opens in its own fit window and comes to the front,
  so a global fit it links is the one on your screen;
* asked for a tool ("open the burst browser", "I want to do FCS"), it finds the
  tool and opens it (`list_windows`, `open_window`);
* asked to write code, it writes the script and opens it in the code editor;
  asked to run it, it runs it in the session (*Full control*);
* asked to show a particular fit, it brings that window forward (`show_fit`).

This needs the assistant to run inside ChiSurf, which is what every provider
except *ACP Agent* does; an ACP agent runs in its own process and cannot reach
the window.

The transcript shows every tool call, the skill it is following, and the
reduced chi-square as fits complete, so you can see what it did rather than
having to trust it.

**The input box.** Enter sends, Shift+Enter starts a new line; a long request
wraps and the box grows to six lines before it scrolls. ↑ on the first line
brings back the request sent before (again for older ones), ↓ on the last line
goes forward and, past the newest, returns what you were typing. The last 200
requests are kept with the panel's settings.

**While it works** the input stays open. The setting **While working** (*File →
Setup → Settings → AI Settings*, box *Agent Behavior*; or
typing `/busy interrupt`, `/busy queue`, `/busy steer`) decides what Enter does
then: **Interrupt** (default) stops the run and sends the new message once it
has stopped; **Queue** shows the message as *queued* and sends it when the run
ends; **Steer** hands it to the running agent, which reads it after its next
tool call without stopping. **Stop** always interrupts and drops the queue. An
ACP agent cannot be steered; there the message is queued.

**Grill first** (same box, on by default) makes the agent interview you before an
analysis — see the walkthrough below. **Use memory (Mnemosyne)** (on by default)
gives it the long-term memory your other agents share; see
[What it remembers about you](#what-it-remembers-about-you).

```{figure} figures/40_agent_busy.png
:width: 60%

A run in progress with **While working: Steer**: the message sent during the
run is marked *steering the run*, the next one is being typed, and the buttons
are **Stop** and **Steer**. Drawn without a display from the real panel with a
scripted model.
```

```{figure} figures/ai_assistant.png
:name: fig-ai-assistant
:width: 95%

The assistant in **ChiSurf tools** mode, having been asked for lifetimes in
ordinary words. The `[System]` lines between the question and the answer are the
actual tool calls — `load_data`, `create_fit`, `run_fit` — with what each returned,
so the reduced chi-squares are visible *before* the prose that interprets them.
The two selectors above the conversation choose the provider and the mode; the
provider's address, model and key are in *File → Setup → Settings → AI Settings*.

The conversation shown was placed rather than generated: a live answer depends
on which model the machine has configured, so the figure could not otherwise be
re-taken. The layout, the tool-call rendering and the mode selector are ChiSurf's.
```

## Walkthrough: from bursts to a distance distribution

The shipped example `burstwise-distance-distribution`, in **ChiSurf tools**
mode, on a measurement with one FRET population.

**1. Ask.** Type the request as you would say it — here the verbatim example
prompt. The assistant loads the matching skills (`burst-search`,
`fit-decay`, `fret-from-decays`) and the interview procedure
(`grill-the-user`), and, because the request leaves choices open that change
the result, calls `ask_user` instead of guessing. Nothing has run yet. With
**Grill first** on it may ask up to three rounds — a later one only about what
an answer opened up; a plain question ("what is loaded?") is never grilled.

```{figure} figures/40_agent_clarify.png
:width: 80%

The clarification round: one `ask_user` call (its badge `[ok]`), then its five
questions as the assistant's message — the file, R0, τ_D0, the number of
Gaussians and the gate — each with options and a default. The run waits for
the reply; the input box is free. The model's turns are scripted (`docs/guides/screenshots/agent_shot.py`)
so the figure is reproducible without a provider; the tools and the data are
real.
```

**2. Answer.** Type the reply in the input box and send it; it resumes the same
conversation, so the questions and their answers stay together. One message
answers all of them: *"The file is smfret.ht3.
R0 = 52 A, donor-only lifetime 4.0 ns, one Gaussian component, gate on E in
[0.5, 1.0], fit the width."* There is no second round — if something is still
open the assistant takes the best-supported choice and says so.

**3. The chain runs.** Each step is a tool call in the transcript; open a badge
to see its arguments and result.

| Step | Tool | What to read in its result |
| --- | --- | --- |
| Detect the experiment | `detect_smfret` | cw / PIE / µs-ALEX, the detectors (`G\|G`, `R\|G`, `R\|R`) and their routing channels, warnings to confirm |
| Find the bursts | `run_burst_analysis` | number of bursts, E/S distributions, `factors_used`, the `.pto` the burst table was written to |
| Look at them | `inspect_bursts` | the summary the gate will be chosen from |
| Gate the species | `select_species` | how many bursts the gate keeps |
| Sub-ensemble decay | `extract_subensemble_decay` | photons and bursts pooled, the dataset it registered |
| Fit | `fit_distance_distribution` | mean distance, width, efficiency, donor-only fraction, χ²ᵣ, `stated_assumptions` |

```{figure} figures/40_agent_chain.png
:width: 80%

After the answers: six tool calls from detection to the distance fit, each
badge `[ok]`, then the report with the numbers of the fit that ran (simulation truth E = 0.75,
R = 43.3 Å at R0 = 52 Å) and the assumptions used. Scripted model, real tools
and data, as above.
```

**4. Check it.** The burst table and the decay sit in the measurement's `.pto`,
the fit in the session's fit list — open them as you would your own. The
correction factors default to no correction unless you give them or ask for
auto-calibration; on PIE data the fitted distance runs ~6 % short (the donor
window truncates the decay). Both are in
{doc}`../concepts/workflow_agent`.

## From another chat client (MCP)

If you already work in a chat client that speaks the Model Context Protocol —
Claude Desktop, Cursor, Hermes, … — point it at ChiSurf instead of using the
panel. Add this block to the client's MCP config (Claude Desktop:
`claude_desktop_config.json`, key `mcpServers`):

```json
{
  "mcpServers": {
    "chisurf": {
      "command": "python",
      "args": ["-m", "chisurf.core.agent.mcp_server"]
    }
  }
}
```

Use the python of the environment where ChiSurf is installed (pixi/conda), so
no `PYTHONPATH` is needed; from a source checkout add
`"env": {"PYTHONPATH": "<repo>"}`.
In Hermes: `hermes mcp add chisurf --command <env-python> --args -m
chisurf.core.agent.mcp_server`. Then ask the client in plain words, e.g.
*"use the chisurf tools: list the files in ./measurements, load the decay and
its IRF, fit it, and tell me the lifetimes and chi-square."*

```bash
python -m chisurf.core.agent.mcp_server
```

The client launches this command and talks to it over stdio. Every `read` and
`write` tool — the burst chain, the fits, `record_finding` — appears as a
tool of the client's own model; code execution and other dangerous tools are
not served. Editors that speak the Agent Client Protocol use
`python -m chisurf.core.agent --acp` instead.

Besides tools, the server serves two **resources** the client's model can read:
`chisurf://agent-md` (the repo-root `AGENT.md` — the agent's front door: entry
points, the config above, safety tiers, the file→reader table) and
`chisurf://examples` (the tested example prompts below). The `initialize`
answer carries `instructions` that tell a foreign model to start with
`list_files`/`describe_session` and to route the spectroscopic choices
(R0, donor-only lifetime, component count, gates, correction factors)
through `ask_user` instead of guessing.

## Using it from a terminal

```bash
csc agent "fit every decay in ./data and export a csv"   # same as below
python -m chisurf.core.agent "fit every decay in ./data and export a csv"
python -m chisurf.core.agent --interactive -C ~/measurements
python -m chisurf.core.agent --list-tools
python -m chisurf.core.agent --list-skills
python -m chisurf.core.agent --list-examples
python -m chisurf.core.agent --list-providers
python -m chisurf.core.agent --example fit-one-decay -C ./data
```

Useful flags: `-C/--directory` sets what relative paths mean, `--safety
read|write|dangerous` caps what it may do (default `write` — the agent loads
data, fits and exports without asking; `dangerous` adds `run_python`/shell
and confirms each such call on the terminal), `-y/--yes` approves dangerous
actions without prompting, `--provider`/`--model` override the configured
ones, and
`--json` prints a machine-readable result.

## Skills: how it knows *how*

The assistant carries **skills** — written procedures for particular kinds of
work. Skills matching your request are loaded automatically before the model
even sees it, so the right method is in play from the first turn.

| Skill | Loaded when you ask about |
| --- | --- |
| `fit-decay` | decays, lifetimes, TCSPC, IRFs |
| `fret-from-decays` | FRET, donor-only/DA pairs, efficiencies, distances |
| `burst-search` | a photon stream, a `.bur` analysis, how many molecules |
| `burst-selection` | proximity ratio, PR histogram, picking a population |
| `sub-ensemble-decay` | a decay built from selected bursts, seTCSPC |
| `fret-from-bursts` | a distance or efficiency from single-molecule bursts |
| `kappa2-from-anisotropy` | κ², orientation factor, residual anisotropy, how reliable a distance is |
| `use-a-plugin` | "is there a tool for…", calculators, simulators, converters |
| `global-fitting` | global or simultaneous analysis, linking parameters |
| `fit-correlation` | FCS, correlation curves, diffusion |
| `batch-fitting` | a whole folder, a series, comparing samples |
| `diagnose-fit` | a bad chi-square, structured residuals, a stuck parameter |
| `explore-data` | what is in a folder, what is loaded |
| `report-results` | exporting, saving, plotting, writing up |
| `write-analysis-script` | custom calculations and scripts |
| `use-the-computer` | unpacking, converting, running other software |
| `fit-series` | a power series, titration, time course or repeats fitted together |
| `estimate-uncertainty` | confidence intervals, error bars, whether a component is justified |
| `program-chisurf` | writing plugins, models or patches to ChiSurf itself |
| `answer-from-docs` | "what is", "how do I", "which tool" — answered from the documentation, with the page cited |
| `noob-first-analysis` | a new user's first result: list → ask → load → fit → report |
| `connect-from-chat-client` | registering the MCP server in Claude Desktop or another agent |
| `alex-burst-analysis` | ALEX or PIE bursts, accurate FRET factors, E–S plots in ndX |
| `pda-analysis`, `pda-burstwise` | photon distribution analysis, shot noise against real width, exchange |
| `tcspc-pol-resolved`, `time-resolved-anisotropy` | VV/VH decays, G factor, rotation times |
| `phasor-analysis` | phasor plots of decays or FLIM images |
| `flcs-analysis` | lifetime filters, species-resolved correlation |
| `fcs-power-series` | FCS at several laser powers, saturation |
| `simulate-and-fit-fcs` | simulated photon streams and their correlation |
| `accessible-volume-simulation` | dye clouds on a structure, labelling sites |
| `deer-analysis` | DEER/PELDOR traces, spin-label distances |
| `acq-measure-points` | recording point scans or a power series on the microscope |
| `grill-the-user` | the questions the assistant asks before an analysis, when that is switched on |

`python -m chisurf.core.agent --list-skills` prints them with the phrases that
trigger each one.

**It can reach the plugins.** `list_plugins` reports every plugin with the ways
it can be driven without its window: the RPC methods it registers, its command
line, and its Python packages. Searching for `kappa` finds the orientation
factor calculator through its method name `kappa2_dist.compute`, which the
assistant can then call directly — the same route a script or the server would
take.

**Skills compose.** A skill can declare the smaller ones it is built out of,
and they are loaded with it. Asking for a distance from single-molecule bursts
loads `fret-from-bursts`, which is only the four paragraphs about how the
pieces fit together — and with it come `burst-search`, `burst-selection`,
`sub-ensemble-decay` and `fret-from-decays`, which do the actual work. Each of
those is equally useful on its own: ask only for a PR histogram and you get
only the selection procedure and the burst search it needs.

That is why a multi-step analysis does not need a giant skill. It also means
your own skill can build on the shipped ones instead of copying them:

```yaml
---
name: our-fret-protocol
description: The lab protocol for smFRET distances.
uses: [burst-selection, sub-ensemble-decay]
triggers: [our protocol, lab protocol]
---
```

Behind the skills sits the assistant's own **knowledge base** — a small set of
concepts about fluorescence analysis and about what ChiSurf's objects mean
(`chisurf/core/agent/knowledge_base/`). It is searched alongside the project
documentation, so a skill can stay a short procedure and point at the
background rather than repeat it. It is deliberately separate from the `okf/`
bundle in the repository, which describes how ChiSurf is *built* rather than
what the measurements *mean*.

### What it remembers about you

The assistant keeps its own notes in an OKF bundle in your home folder,
`~/.chisurf/okf/`: a dated `log.md` of finished tasks and one page per topic
under `concepts/`. It writes there with `record_finding` (a conclusion worth
keeping — chosen parameters, a quirk of your setup) and turns a procedure you
want repeated into your own skill with `save_skill`, so later sessions load it
when a request matches. Both are plain markdown you can read, edit or delete.

With **Use memory (Mnemosyne)** on, it also shares the long-term memory of your
other agents (the Mnemosyne store, `~/.hermes/mnemosyne/data` unless
`MNEMOSYNE_DATA_DIR` says otherwise). Before each request it recalls the few
memories that bear on it; it keeps a new one — one fact with why it matters,
such as a preference, a fix that worked or a setting a dataset needed — with
`memory_remember`, and after a request in which it recovered from a failing
tool it notes that one lesson by itself. Secrets, stack traces and session
noise are refused. Without Mnemosyne installed nothing changes.

### Writing your own

A skill is a `SKILL.md` file with frontmatter, placed in the settings folder
under `agent_skills/<name>/SKILL.md` (`~/.chisurf/agent_skills/` by default):

```markdown
---
name: fit-my-assay
description: Fit the standard plate assay. Use when the user mentions the assay.
triggers: [assay, plate, standard measurement]
experiments: [TCSPC]
tools: [load_data, create_fit, set_irf, run_fit]
---

# The lab's standard assay

1. Load the decay and the IRF measured the same day.
2. Fit with two lifetimes; the short one is fixed to 0.35 ns.
3. Report the amplitude ratio, not the lifetimes.
```

Give it the same `name` as a built-in skill and yours replaces it. A plugin
can ship skills the same way, in an `agent_skills/` directory next to its
`manifest.json`.

## Asking it to write ChiSurf code

The assistant can also work *on* ChiSurf — a plugin, a fitting model, a
script that uses the API. It does not know the codebase from memory, so it
looks things up instead of guessing: `search_api` gives it the real
signatures and docstrings straight from the source tree, `read_api_source`
the implementation, `search_documentation` the architecture concepts and guides, and
`list_plugins` the nearest existing example to follow. `check_python` runs a
syntax and lint check before anything is written to disk.

Asked for *"a standalone script that loads a TCSPC file, fits it with its
IRF, and prints the lifetimes"*, it produces a script that runs and reports
chi2r 1.03 with three lifetimes and their uncertainties.

Code it writes still needs review — it is a competent stranger to your
codebase, not a maintainer of it — but it will be written against the API
that exists.

## What it is good at, and what to check

It is reliable at the mechanical parts: finding files, pairing a decay with
its IRF, applying the same model to twenty measurements, exporting a table,
and following the standard fitting protocol. On a sample donor decay it
reaches a reduced chi-square of 1.03 with three lifetime components,
unassisted.

It also handles the multi-step analyses ChiSurf exists for. Asked only *"these
are donor-only and donor-acceptor measurements, work out the FRET efficiency
and the distance"*, it fits the donor reference, builds a Gaussian-distance
FRET model on the acceptor sample, **links the donor lifetimes across the two
fits**, and reports E = 0.32 ± 0.01 for the whole sample and R = 52 Å, with the assumed Förster
radius (52 Å) stated — reduced chi-square 1.09. The two numbers fit together because about a third of the
molecules carry no acceptor: the others have E = 0.5.

Check its work as you would a student's:

* **The pairing.** If several IRFs are present it says which one it used —
  make sure that is the one you meant.
* **The number of components.** More components always fit better. Ask whether
  the extra one is physically justified.
* **The fit range.** Narrowing the range hides disagreement.
* **Anything it says it assumed.** It is instructed to state assumptions; read
  them.

It will tell you when a fit is poor rather than dressing it up — but it cannot
know that your IRF was measured with the wrong filter, or that one sample was
mislabelled. Those remain yours.

## What leaves your machine, and where it goes

The assistant sends your request, the system prompt, the loaded skill, and
every tool result to the provider you configured. Tool results are summaries,
not raw data — file names and paths, dataset and model names, fitted
parameters, reduced chi-squares — but `get_curve` sends down-sampled data
points and `run_python` sends whatever your script prints. Measurement files
themselves are never uploaded.

That is still personal or confidential data in many settings, and under the
GDPR the choice of provider is a processing decision you are accountable for:

* **A local model keeps everything on the machine** — and it is the default:
  LFM3 on this computer. Nothing leaves at all, so no transfer, no processor
  agreement, no residency question. This is the right choice for unpublished
  or human-subject data.
* **Mistral processes in the EU**, which keeps the data inside the EEA and
  avoids a third-country transfer. It is the straightforward choice for an
  EU-based lab that wants a hosted model.
* **US-hosted providers** mean a third-country transfer. That is workable
  under the EU–US Data Privacy Framework or standard contractual clauses, but
  it is a decision to make deliberately — and check whether your institution
  already has a position on it.
* **OpenRouter routes to whichever provider serves the model**, so the
  processing location depends on the model and can change. Prefer a named
  provider when residency matters.

Whatever you choose, check your provider's retention and training terms: a
default consumer plan may retain prompts and use them for training, while
business terms typically do not. None of this is legal advice — if your data
is sensitive, the local model removes the question entirely.

### How the request is sent

ChiSurf talks to providers over its own small HTTP client
(`chisurf.core.support.http`, a wrapper around Python's `urllib.request`), so there is
no third-party networking stack in the picture. Two consequences are worth
knowing:

* **Proxies come from the environment.** `HTTP_PROXY`, `HTTPS_PROXY` and
  `NO_PROXY` are honoured, which is usually what an institutional network
  needs. There is no proxy setting in the GUI.
* **Certificates come from your Python environment.** If your site
  intercepts TLS, install its root certificate where that environment looks
  for it; the client does not skip verification, and there is no switch to
  make it.

A request that never reaches the provider (no route, blocked port, wrong proxy)
is reported as a connection error rather than a model error — worth checking
before you blame the model or the key.
