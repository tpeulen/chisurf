---
type: Plugin Reference
title: AI Agent
description: 'Drive ChiSurf in plain words: the agent runs the analysis tools of the loaded session, asks when a request is ambiguous, and scripts pipelines over the plugin and core APIs.'
resource: chisurf/plugins/core/agent/
tags: [reference, plugins, agent, help, system, ai]
anchor: plugin-agent
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-agent)=
# AI Agent

**In ChiSurf:** [Help → AI Agent](chisurf:tool/agent) · [guided tour](chisurf:guide/agent)

Ask ChiSurf in your own words to do an analysis, or to explain what is loaded. The agent reads the loaded session, runs ChiSurf's analysis tools on it — burst
search, species selection, sub-ensemble decays, fits — and writes small pipelines over the plugin and core APIs
when no ready-made tool fits. Before an analysis it interviews you about the choices that change the result
(which files, which gate, which model and how many components, which correction factors and background, what
output you want) and waits for your answers — up to three rounds, each question with options and its
recommended default. A question that only asks for information ("what is loaded?") is answered directly.

## Steps

1. Pick a **provider**. The dot turns green when it is configured; hover it to see what is missing. The address,
   the model and the key are set in *File → Setup → Settings → AI Settings*. The key stays in your settings, never
   in a project or a file the agent writes.
2. Pick a **mode**: it decides which tools the agent may use (read-only, analysis, or code execution).
3. Type a request in the input box and press **Enter** (or **Send**).
   A long request wraps; the box grows to six lines and then scrolls. **Shift+Enter** starts a new line.
   **↑** on the first line brings back the request you sent before (again for older ones), **↓** on the last
   line goes forward, and past the newest you get back what you were typing. The last 200 requests are kept.
4. Each tool the agent runs shows as a badge in the transcript (`[ok]` done, `[x]` failed; click to expand).
   If it needs answers it lists its questions as a message; reply in the input box and it continues.

## Typing while it works

The input stays open while the agent works. **While working** (*AI Settings → Agent Behavior*) decides what Enter
does then:
- **Interrupt** (the default) stops the run and sends your new message once it has stopped;
- **Queue** holds the message (shown as *queued*) and sends it when the run ends;
- **Steer** hands it to the running agent, which reads it after its next tool call, without stopping.
  With an ACP agent steering is not possible and the message is queued instead.

**Stop** always interrupts, and drops the queued messages. Typing `/busy interrupt`, `/busy queue` or
`/busy steer` switches the mode too; `/busy` alone says which one is in force.

## Grill first and memory

Both switches are in *AI Settings → Agent Behavior*. **Grill first** (on by default) is the interview described above. Switched off, the agent asks at most one
round, and only when a request is ambiguous.

**Use memory (Mnemosyne)** (on by default) gives the agent the long-term memory your other agents share:
before each request it recalls the few memories that bear on it (a preference, a fix that worked, a setting a
dataset needed), and it keeps new lessons — one fact each, with why it matters; never secrets or session
noise. Without Mnemosyne installed, the agent works without this memory. Your saved **skills** are different: a skill is
a whole procedure, loaded when a request's words match it.

## Results

The agent reports the numbers its tools computed and the assumptions it made (correction factors, held or fitted
widths); read them. A fit is only as good as the R₀, the donor lifetime and the gate it was given — those are
your choices, which is why it asks. The request and the session summary go to the provider you picked; local
providers keep everything on this machine.

## Problems

- The dot beside the provider is not green: address, model or key is missing. Open [AI Settings](chisurf:settings/ai).
- The agent used a wrong assumption: tell it, or press **Undo**; every change of a fit is one step.
- Do not send confidential data to a provider in the web.

## Learn more

- Theory: [The workflow agent — driving ChiSurf in plain words](/concepts/workflow_agent.md)
- Guide: [The AI assistant: operating ChiSurf in plain language](/guides/40_ai_assistant.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `agent` |
| Menu path | Help → **AI Agent** |
| Categories | Help, System, AI |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `agent` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/core/agent/`
- Manifest: {src}`chisurf/plugins/core/agent/manifest.json`
