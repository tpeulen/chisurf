---
type: Plugin Reference
title: Spectra Downloader
description: Download, browse and push optical-component spectra (fluorophores, filters, dichroics, detectors, light sources)
resource: chisurf/plugins/spectra_downloader/
tags: [reference, plugins, spectra-downloader, tools, calculators, spectra]
anchor: plugin-spectra_downloader
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-spectra_downloader)=
# Spectra Downloader

**In ChiSurf:** [Tools → Calculators → Spectra Downloader](chisurf:tool/spectra_downloader) · [guided tour](chisurf:guide/spectra_downloader)

Get spectra of dyes, filters, detectors and light sources from public collections, look at them, and add them to the database of ChiSurf, where the computation of the Förster radius and the [Light Path Simulator](chisurf:tool/lightpath_simulator) use them.

## Steps

1. [Download](chisurf:tool/spectra_downloader#Download): choose a source and press **Run selected script**. The spectra go to a store of their own first.
2. [Browse](chisurf:tool/spectra_downloader#Browse): look at the spectrum and the properties of a component.
3. [Add to MMFDB](chisurf:tool/spectra_downloader#Add%20to%20MMFDB): sign in and add all of them, or press **Push selected** under **Browse** for some.

This tool computes nothing. R₀ from a donor–acceptor pair is computed by the
**calc R0** button of the TCSPC FRET models, from the spectra in the MMFDB.

## Panels

| Panel | What it does |
|---|---|
| **Overview** | number of components, by category and by source |
| **Browse** | filter by name, source, category; properties and spectra of one component; **Push selected** / **Push all** |
| **Download** | get the data of one source and follow the log |
| **Add to MMFDB** | choose the database or server, sign in, add the spectra |

## Sources, and what their data may be used for

| Source | Content | Terms |
|---|---|---|
| FPbase | fluorescent proteins, some dyes, detectors | data free of copyright; attribute the original authors |
| Chroma | filters, dichroics, dye excitation/emission | no data licence published; vendor data |
| Thorlabs | filters, one APD (via the `thor2` R package) | the package is GPL-2; no data licence from the vendor |
| PhotochemCAD | 331 compounds with ε and quantum yield | © Lindsey, Taniguchi, Du; no licence declared |
| ATTO-TEC | ATTO dyes, recovered from the Internet Archive | vendor data |

Only FPbase states an open data policy. Use the others for your own analysis and do not pass the collection on.

## Problems

- Spectra are **peak-normalised**. R₀ needs the acceptor's ε_max and the
  donor's quantum yield as well; the calculator fills them from the database
  when the component carries them (ATTO, PhotochemCAD, FPbase) and leaves the
  previous value otherwise (Chroma).
- The calculator offers only acceptors with an **absorption** spectrum. Chroma
  dyes (Alexa Fluor, Cy3, Cy5, …) carry excitation spectra only, so they are
  not offered as acceptors.
- Everything downloaded is marked `unverified` until somebody approves it in [MMFDB Admin](chisurf:tool/mmfdb_admin).

## Learn more

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [Förster resonance energy transfer (FRET)](/concepts/fret.md)
- Theory: [Resonance energy transfer](/fundamentals/energy_transfer.md)
- Guide: [Spectra, overlap integrals and R₀](/guides/83_spectra_and_r0.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `spectra_downloader` |
| Menu path | Tools → Calculators → **Spectra Downloader** |
| Categories | Tools, Calculators, Spectra |
| Version | 0.2.0 |
| Surfaces | cli, emtk, gui |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### General

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Endpoint | `mode` | choice |  | choices: local, server | Where to add the staging components: a local MMFDB file, or a running MMFDB server. |
| Local MMFDB | `db_path` | str |  |  | Target MMFDB SQLite path (local mode). Blank = the resolved live MMFDB. |
| Replace existing reference set | `replace` | bool |  |  | Purge the existing reference probes before importing (a backup is made for local files). |
| Mark imported as approved | `mark_verified` | bool |  |  | Stamp imported components as approved instead of unverified. |
| Total components | `total` | str |  |  | Number of components in the staging database. |
| With spectra | `with_spectra` | str |  |  | Components that carry at least one spectrum. |
| Fluorophores | `fluorophores` | str |  |  | Proteins + organic dyes + other fluorophores. |
| Filters | `filters` | str |  |  | Optical filters. |
| Dichroics | `dichroics` | str |  |  | Dichroic beamsplitters / mirrors. |
| Detectors | `detectors` | str |  |  | Cameras / SPADs / PMTs (quantum-efficiency curves). |
| Light sources | `light_sources` | str |  |  | Lamps / LEDs / lasers. |
| Filter | `search` | str |  |  | Keep the components whose name contains this text. |
| Source | `source_filter` | choice |  | choices: `source_options` | Keep the components from one source (All shows every source). |
| Category | `category_filter` | choice |  | choices: `category_options` | Keep one category of component (All shows every category). |
| metadata_json | `metadata_json` | code_editor |  |  | The probe row, its properties and a spectrum summary as JSON. |
| Available sources | `scraper_label` | choice |  | choices: `scraper_labels` | The scraper to run into the staging database. |
| log | `log` | code_editor |  |  | The scraper's output. |
| mmfdb_log | `mmfdb_log` | code_editor |  |  | What the import did. |

### Advanced — connection & authentication

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Host | `host` | str |  |  | MMFDB server host (server mode). |
| Command port | `cmd_port` | int |  | 1 … 65535 | ZMQ command port (server mode). |
| Publish port | `pub_port` | int |  | 1 … 65535 | ZMQ publish port (server mode). |
| User | `user` | str |  |  | Authenticate as this user. Defaults to the current session user. |
| Password | `password` | password |  |  | MMFDB password. Not needed when the session user is already an administrator. |

## Source

- Plugin package: `chisurf/plugins/spectra_downloader/`
- Manifest: {src}`chisurf/plugins/spectra_downloader/manifest.json`
- UI spec: {src}`chisurf/plugins/spectra_downloader/gui/endpoint_auth.view.json`
- UI spec: {src}`chisurf/plugins/spectra_downloader/gui/overview.view.json`
- UI spec: {src}`chisurf/plugins/spectra_downloader/gui/spectra_emtk.view.json`
