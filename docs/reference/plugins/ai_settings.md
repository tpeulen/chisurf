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

AI Settings plugin for configuring API providers and backends.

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

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Provider | `provider` | choice |  | choices: `available_providers` | Which AI provider to use. The list comes from the provider table in chisurf.core.settings.ai_settings, so it always matches what the rest of the app supports. |
| Base URL | `base_url` | str |  |  | OpenAI-compatible API base URL for the selected provider. |
| API Key | `api_key` | secret |  |  | Bearer token for the endpoint. Pasting a key auto-saves it and tests the connection. Not needed for most local servers. |
| Show key | `show_key` | bool |  |  | Show the API key in clear text instead of stars. For this session only: a provider switch hides it again, and the setting is never saved. |
| ACP command | `command` | str |  |  | Executable and arguments of the stdio ACP agent; quoted paths are supported. |
| In-tree server API | `acp_backend_provider` | choice |  | choices: `acp_backend_options` | HTTP provider the in-tree ACP server uses; an external agent manages its own provider. |

### Models

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Text model | `text_model` | choice |  | choices: `available_text_models` | Used for chat, code editing, explanations, and other text tasks. Type a model id or pick from fetched models. |
| Image model | `image_model` | choice |  | choices: `available_image_models` | Used only for plugin icon and other image-generation tasks. |
| Fetched text models | `text_model_pick` | choice |  | choices: `text_model_choices` | The text-capable models the endpoint listed. Picking one sets the text model. |
| Fetched image models | `image_model_pick` | choice |  | choices: `image_model_choices` | The image-capable models the endpoint listed. Picking one sets the image model. |

### Generation Settings

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Temperature | `temperature` | float |  | 0.0 … 2.0 (step 0.1) | Sampling temperature (0 = deterministic, higher = more random). |
| Top-p | `top_p` | float |  | 0.0 … 1.0 (step 0.05) | Nucleus-sampling probability mass. |
| Max tokens | `max_tokens` | int |  | 1 … 1000000 | Maximum number of tokens to generate per response. |

### Agent Behavior

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| While working | `busy_mode` | choice |  | choices: `available_busy_modes` | What Enter does while the agent works: Interrupt stops the run and sends the new message; Queue sends it when the run ends; Steer hands it to the running agent after its next tool call. |
| Grill first | `grill` | bool |  |  | Before an analysis the agent asks about the choices that change the result (files, gates, models, correction factors, output), up to three rounds. Off: it asks once, and only when a request is ambiguous. |
| Use memory (Mnemosyne) | `use_memory` | bool |  |  | Recall what earlier sessions learned (preferences, fixes, dataset settings) and keep new lessons, in the memory your other agents share. |

## Theory and workflow

- **Theory** — [The application shell: settings, interface, account and help](/concepts/application_shell.md)
- **Workflow** — [The Settings window: one list, every settings panel](/guides/97_settings_hub.md)

## Source

- Plugin package: `chisurf/plugins/ai_settings/`
- Manifest: {src}`chisurf/plugins/ai_settings/manifest.json`
- UI spec: {src}`chisurf/plugins/ai_settings/gui/ai_settings.view.json`
- UI spec: {src}`chisurf/plugins/ai_settings/gui/ai_settings_emtk.view.json`
