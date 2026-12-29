---
type: Plugin Reference
title: FCS Definitions
description: Define which detector channels are correlated with which, per detector setup.
resource: chisurf/plugins/fcs/fcs_channel_preset/
tags: [reference, plugins, fcs-channel-preset, setup]
anchor: plugin-fcs_channel_preset
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-fcs_channel_preset)=
# FCS Definitions

**In ChiSurf:** [Open the tool](chisurf:tool/fcs_channel_preset) · [guided tour](chisurf:guide/fcs_channel_preset)

Define which pairs of detector channels are correlated, so that every correlation tool offers the same named curves.

## What goes in

A detector setup saved in [Channel Definition](chisurf:tool/setup_channel_definition). Its detectors and excitation windows give the channels that can be paired.

## Steps

1. Choose the **Detector setup**.
2. Choose **Channel A** and **Channel B** and press **Add**. The same channel twice gives an autocorrelation, two channels give a cross-correlation.
3. Give the pair a **Name**, or keep the one it gets. Every name may occur once, because the correlation curves are stored under it.
4. If a pair needs its own settings, select it in the table and enter **Bins** (per cascade) and **Cascades**; **Fine** says whether the micro times are used. *Default* takes the general setting of the correlator.
5. Press **Save**. **Apply** also makes this setup the active one, so an open correlator uses it at once.

## Results

The pairs appear as rows in the [FCS](chisurf:tool/fcs_correlator) workflow. **Export JSON** writes the list to a file for another computer. There, drop the file on the ChiSurf window and choose it under **Import a library**.

## Problems

- **Delete preset** removes the pairs only. The detector setup stays.
- **Reload** reads the saved pairs again and drops everything you have not saved.
- Only the owner of a list can change whether others see it (**Public**).

## Learn more

- Introduction: [Introduction to fluorescence correlation spectroscopy](/getting_started/intro_fcs.md)
- Theory: [FCS: the correlation curve and its models](/concepts/fcs_correlation.md)
- Guide: [FCS toolbox: from photon stream to a curve worth fitting](/guides/75_fcs_toolbox.md)
- Guide: [The Settings window: one list, every settings panel](/guides/97_settings_hub.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `fcs_channel_preset` |
| Menu path | not in the menus (opened from a hub or another tool); display name Setup → **FCS Definitions** |
| Categories | Setup |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Detector setup | `current_setup` | choice | choices: `setup_names` | Detector setup whose logical channels are paired for correlation. Detector setups are managed in the channel-definition wizard. |
| Public | `is_public` | bool |  | When checked, this setup is visible to all users in the MMFDB. Only the owner can change this setting. |

## Source

- Plugin package: `chisurf/plugins/fcs/fcs_channel_preset/`
- Manifest: {src}`chisurf/plugins/fcs/fcs_channel_preset/manifest.json`
- UI spec: {src}`chisurf/plugins/fcs/fcs_channel_preset/gui/fcs_channel_preset.view.json`
