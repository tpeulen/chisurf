---
type: Plugin Reference
title: AI Settings
description: AI Settings plugin for configuring API providers and backends.
resource: chisurf/plugins/ai_settings/
tags: [reference, plugins, ai-settings, tools, settings]
anchor: plugin-ai_settings
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-ai_settings)=
# AI Settings

**In ChiSurf:** [Open the tool](chisurf:tool/ai_settings) · [guided tour](chisurf:guide/ai_settings)

Choose which language model the assistant of ChiSurf uses, on your computer or from a provider in the web.

## Steps

1. Choose the [Provider](chisurf:tool/ai_settings#provider).
2. For a provider in the web, paste the [API key](chisurf:tool/ai_settings#api_key).
3. Press [Fetch models](chisurf:tool/ai_settings#fetch_models) and pick a [text model](chisurf:tool/ai_settings#text_model).
4. Press [Test connection](chisurf:tool/ai_settings#test_connection).

With a provider in the web, your questions and a summary of the open session are sent to it. ChiSurf uses these settings for the agent panel in the code editor,
for AI-assisted curve triage, and for generating plugin icons.

## Providers

The list is the provider table the rest of the application uses, so anything you
can select here works everywhere. It is ordered by where your data goes:

| Provider | Notes |
|---|---|
| **On this computer** | The default: Liquid AI's LFM3-1.7B, run by llama.cpp on your own machine. No account, no key, works offline, nothing leaves the computer. Ollama, LM Studio or anything else speaking the OpenAI API locally works too. |
| **Mistral (EU)** | Data stays in the EU. A much larger model: better on long, open-ended analyses. |
| **OpenAI** | |
| **OpenRouter** | A gateway in front of many models. |
| **Custom** | Any OpenAI-compatible endpoint; you supply the base URL. |

Each provider keeps its **own** base URL, key and models. Switching providers
does not carry your key across.

## The API key

Paste it and it is saved and tested straight away.

**Where it is stored:** a JSON file in your ChiSurf settings directory
(`ai_api_settings.json`), written so that only your user account can read it.

**You may not need to type one at all.** If the key is in your environment —
`MISTRAL_API_KEY`, `OPENAI_API_KEY` and the usual variants — ChiSurf picks it up
and the field shows it as coming from the environment. A key you type here takes
precedence over the environment.

The key is drawn as stars. **Show key** shows it
in clear text for this session only; changing the provider hides it again and the
choice is never saved. Enter, or a click elsewhere, saves the key and tests the
endpoint.

To stop using a key, clear the field and press **Save**.

## The on-device model (LFM3)

**On this computer** needs nothing set up. The first time the agent is asked
something, ChiSurf starts `llama-server` (part of the ChiSurf environment) with
[LFM3-1.7B](https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF) and waits for it;
the first start downloads the model (about 1.1 GB) into llama.cpp's cache, later
starts take a few seconds. The server listens on `127.0.0.1:8080` only, and is
stopped when ChiSurf exits. Its output goes to `llama-server.log` in the
ChiSurf settings directory.

- **A server you run yourself is used as it is.** If something already answers
  at the base URL — `llama-server`, Ollama (`http://127.0.0.1:11434/v1`, model
  `hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M`), LM Studio — ChiSurf starts nothing.
- **Another model:** put a Hugging Face GGUF reference (`repo:quant`) or the
  path of a `.gguf` file in the text model field.
- The sampling is Liquid AI's recommendation for tool use (temperature 0.1,
  top-k 50, repetition penalty 1.1). LFM3 reasons before it answers, so the
  token limit covers that reasoning as well. Turning reasoning off
  (`"reasoning": false` in the local block of `ai_api_settings.json`) makes
  each step about three times faster, but then about half of the usual analyses with several steps fail.

LFM3 is small. It drives the routine chains — load, fit, report — well; for a
long open-ended analysis a hosted model is the stronger choice.

## Models

**Fetch models** asks the provider what it offers and splits the answer into
text-capable and image-capable models, in the background, and fills the two
pick lists under the model fields (**Fetched text models**, **Fetched image
models**). Each model is a text field, so if the provider does not list a model
you know exists, type its id; a pick from the list sets the field.

- **Text model** — the agent panel and curve triage.
- **Image model** — plugin-icon generation only.

## Generation settings

Collapsed by default because the defaults are sensible.

- **Temperature** — randomness. Lower is more repeatable; 0.3 is the default.
- **Top-p** — nucleus sampling. Leave it alone unless you know why you are
  changing it.
- **Max tokens** — the ceiling on a single reply. Providers *reserve* this
  amount, so an oversized value can be refused outright (HTTP 402) even when
  the reply would have been short.

## Test connection, Save and Reset

**Test connection** asks the endpoint for its model list. It checks that the
URL is reachable and the key is accepted; it does not check that the model you
selected can actually run.

**Save** writes the current provider's settings (they are also saved as you
edit). **Reset** puts the provider's fields back to their defaults without
saving; press **Save** to keep them. The result of each action appears in the
line under the buttons.

## Problems

- *No base URL provided.*: **Base URL** is empty. The provider **Custom** has no default; enter the address of its endpoint.
- *Connection failed: …*: the line names what went wrong: a host that does not
  answer, a rejected key, or an endpoint that does not publish a model list.
- The test succeeds but the assistant gives no answer: the test does not run
  the model. Check the name in **Text model**, and lower **Max tokens**
  if the provider refuses the request (HTTP 402).

## Learn more

- Theory: [The application shell: settings, interface, account and help](/concepts/application_shell.md)
- Guide: [The Settings window: one list, every settings panel](/guides/97_settings_hub.md)
- Manual: [ChiSurf Global Settings](/reference/settings.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `ai_settings` |
| Menu path | not in the menus (opened from a hub or another tool); display name Tools → **AI Settings** |
| Categories | Tools, Settings |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### API Configuration

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Provider | `provider` | choice | choices: `available_providers` | Which AI provider to use. The list comes from the provider table in chisurf.core.settings.ai_settings, so it always matches what the rest of the app supports. Each provider keeps its own base URL, key and models. |
| Base URL | `base_url` | str |  | OpenAI-compatible API base URL for the selected provider. |
| API Key | `api_key` | password |  | Bearer token for the endpoint, drawn as stars. Pasting a key (Enter, or a click elsewhere) auto-saves it and tests the connection. Not needed for most local servers. |
| Show key | `show_key` | bool |  | Show the API key in clear text instead of stars. For this session only: a provider switch hides it again, and the setting is never saved. |
| ACP command | `command` | str |  | Executable and arguments of the stdio ACP agent; quoted paths are supported. |
| In-tree server API | `acp_backend_provider` | choice | choices: `acp_backend_options` | HTTP provider the in-tree ACP server uses; an external agent manages its own provider. |

### Models

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Text model | `text_model` | str |  | Used for chat, code editing, explanations, and other text tasks. Type any model id, or pick one of the fetched models below. |
| Image model | `image_model` | str |  | Used only for plugin icon and other image-generation tasks. Type any model id, or pick one of the fetched models below. |
| Fetched text models | `text_model_pick` | choice | choices: `text_model_choices` | The text-capable models the endpoint listed. Picking one sets the text model. |
| Fetched image models | `image_model_pick` | choice | choices: `image_model_choices` | The image-capable models the endpoint listed. Picking one sets the image model. |

### Generation Settings

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Temperature | `temperature` | float | 0.0 … 2.0 (step 0.1) | Sampling temperature (0 = deterministic, higher = more random). |
| Top-p | `top_p` | float | 0.0 … 1.0 (step 0.05) | Nucleus-sampling probability mass. |
| Max tokens | `max_tokens` | int | 1 … 1000000 | Maximum number of tokens to generate per response. |

### Agent Behavior

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| While working | `busy_mode` | choice | choices: `available_busy_modes` | What Enter does while the agent works: Interrupt stops the run and sends the new message; Queue sends it when the run ends; Steer hands it to the running agent after its next tool call. |
| Grill first | `grill` | bool |  | Before an analysis the agent asks about the choices that change the result (files, gates, models, correction factors, output), up to three rounds. Off: it asks once, and only when a request is ambiguous. |
| Use memory (Mnemosyne) | `use_memory` | bool |  | Recall what earlier sessions learned (preferences, fixes, dataset settings) and keep new lessons, in the memory your other agents share. |

## Source

- Plugin package: `chisurf/plugins/ai_settings/`
- Manifest: {src}`chisurf/plugins/ai_settings/manifest.json`
- UI spec: {src}`chisurf/plugins/ai_settings/gui/ai_settings.view.json`
