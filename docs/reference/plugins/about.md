---
type: Plugin Reference
title: About ChiSurf
description: ChiSurf's logo, version, developer and contact details.
resource: chisurf/plugins/core/about/
tags: [reference, plugins, about, help]
anchor: plugin-about
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-about)=
# About ChiSurf

**In ChiSurf:** [Help → About ChiSurf](chisurf:tool/about) · [guided tour](chisurf:guide/about)

See which version of ChiSurf you are running, where the project is found and under which licences it is published.

## Steps

1. Press [Copy details](chisurf:tool/about#copy_details) and paste the text into your report when you ask for help.
2. Add what you did, what you expected and what happened.

## Results

The text holds name, version, contact, project address and licence. It holds no data, file names, results or settings of yours. The window sends nothing.

## Licences

ChiSurf is published under the MIT licence and its documentation under CC BY-SA 4.0. Two libraries have their own licences: tttrlib (BSD-3-Clause) and IMP.bff (LGPL-2.1-or-later). IMP.bff is a separate package that you may replace by your own build. See [Licensing](/licensing.md).

## Problems

- *The clipboard is not available*: select the text in the window and copy it by hand.

## Learn more

- Introduction: [Getting started](/getting_started/index.md)
- Theory: [Application identity and support details](/concepts/application_identity.md)
- Guide: [Application details for a support request](/guides/103_application_identity.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `about` |
| Menu path | Help → **About ChiSurf** |
| Categories | Help |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/core/about/`
- Manifest: {src}`chisurf/plugins/core/about/manifest.json`
- UI spec: {src}`chisurf/plugins/core/about/gui/about.view.json`
