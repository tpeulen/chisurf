---
type: Plugin Reference
title: Zenodo deposit
description: Review a deposition record item by item -- every measurement folder, calibration folder and metadata file, with where it came from and why it is flagged -- then upload it as a Zenodo draft and check the draft against the local package. Nothing is uploaded until every item is approved at its current content; publishing needs its own approval of the exact package.
resource: chisurf/plugins/core/zenodo_deposit/
tags: [reference, plugins, zenodo-deposit, file, data]
anchor: plugin-zenodo_deposit
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-zenodo_deposit)=
# Zenodo deposit

**In ChiSurf:** [File → Data → Zenodo deposit](chisurf:tool/zenodo_deposit) · [load the example](chisurf:example/zenodo_deposit) · [guided tour](chisurf:guide/zenodo_deposit)

Prepare measurements for publication on Zenodo, check every part of them, and upload them. Nothing leaves your computer before you have approved everything, and nothing is published before you approve that too.

## What goes in

The files of the measurements and calibrations, and the description of the record: title, authors, licence. For the upload you need an access token of your Zenodo account. [Load example](chisurf:example/zenodo_deposit) makes a small record to practise with.

## Steps

1. Under *1 · Create*, make a record, add the data and fill in the metadata, or open one of the [records](chisurf:tool/zenodo_deposit#records).
2. Go to [2 · Review](chisurf:tool/zenodo_deposit#page.review), look at each [item](chisurf:tool/zenodo_deposit#items) and approve it.
3. Go to [3 · Upload](chisurf:tool/zenodo_deposit#page.upload) and press [Build package](chisurf:tool/zenodo_deposit#build_package).
4. Press [Upload draft](chisurf:tool/zenodo_deposit#upload_draft). Try the test site *sandbox* first.
5. Look at the draft on Zenodo, then approve the publication and publish.

## Create -- a record by hand

*1 · Create* holds the panels *New record*, *Add data*, *Zenodo metadata* and *Scan for review*; the banner at the top always names the one thing to do next.

- **New record** -- a name (lower case, no spaces: it becomes the folder and the archive) and a title. *Create record* makes the empty folder with `measurements/` and `calibrations/` under the data root and opens it.
- **Add data** -- choose *Measurement* or *Calibration*, name the item (one folder, e.g. `2014-08-12_0M-urea`; a calibration also names its group, the setup and day it calibrates, e.g. `2014-08-12_pq-hydraharp`), then *Add files…* or *Add folder…*. Files are hard-linked when they are on the same disk (no second copy), copied otherwise; nothing is ever overwritten. Files you put into the folder yourself (*Show in Finder*) count too.
- **Zenodo metadata** -- title, type, date, access and license, creators (one per line: `Family, Given; Affiliation; ORCID`), description, keywords, related identifiers (e.g. `isSupplementTo` and the paper's DOI). It is checked as you type; what is missing is listed under the form. *Sent to Zenodo (JSON)* shows exactly what the upload sends.
- **Scan for review** -- the record's items, ready for *2 · Review*.

The metadata is reviewed like any folder: approve the item *Zenodo metadata*. Any later edit voids that approval -- the upload carries only metadata you approved.

**Advanced · Build from a project script** is for projects whose records a script generates from a config (T4L): pick the config, *Build record*; it links the raw data, writes the burst-analysis containers, generates and validates `metadata.cif` and scans the record. A record built this way takes its Zenodo metadata from the config -- edit it there, not in the form.

## Records

A record is a folder that becomes one Zenodo entry, uploaded as one archive. Its review state lives beside it as `<record>.deposit.json`, so the review is never shipped with the data. The data root is usually an external disk: all data passes through this machine for review.

## Items

One tree of review: each `measurements/<date>_<condition>` folder, each `calibrations/<date>_<setup>/<sample>` folder, and each metadata file (README, flrCIF `metadata.cif`, `origins.json`, the checksum manifest) -- with every folder's files nested under their item (a numbered rollover series as one foldable row). Double click a file to view it; double click an item to open it in ndX. A ⚠ marks an item the builder could not decide on its own -- data added beyond the obvious, or a role inferred rather than recorded (for example a folder taken as the clean-water scatter because the burst analysis used it as such). Look at those first; hover a row to read why.

## Look before you approve

Double click a file row in the tree to open it in a modal viewer: text, `metadata.cif` (mmCIF), `origins.json` (JSON), the manifest and the README with highlighting or rendered Markdown; a numbered rollover series opens its first file; TTTR photon files open in the inspector; binary raw data shows a short info card (its parameters live in the sidecar JSON and the protocol, its checksum in the manifest). Double click an item row (or **Open in ndX** in the right-click menu) to look at the item's burst-analysis container (`.mmfdb.pto`) in ndX.

## Your decision is bound to the content

Approve an item with the button on its row; right-click a row to Reject it, Undo the decision or open it in ndX (a double click opens it too). The Note under the item is stored with your next decision. Hover a row for its content, where it came from and the review so far. An approval records the item's content digest: when anything in the item changes later, it shows as **Pending (changed)** and must be approved again. Rescan re-reads the folder after a change.

## Upload

*Before upload* names every file operation the upload would run now: what is sent, what replaces a changed file, what is identical already on the draft, and what would be deleted from it -- nothing leaves the machine until you press the upload button. Press *Check* (in *DOI & publish*) to compare the plan against the live draft.

The Zenodo metadata at the top of *3 · Upload* is what is submitted with the draft -- the version you approved in *2 · Review*.

Build package writes the archive from the record as it is now. With **Build the metadata separate** it leaves EVERY metadata file out of the archive -- the editable README.md and metadata.cif and the provenance, `origins.json` and `manifest_sha256.csv`, are uploaded beside it as sidecars (a real draft holds five files: the zip plus these four) -- so the raw archive stays byte-identical no matter how often you correct or regenerate them; the manifest hashes the editable files, so a correction carries its regenerated manifest along. Upload draft is grey until every item is approved and the package was built from exactly that content; it uploads into a Zenodo **draft** and checks the file's md5 there. **Swap metadata** updates an unpublished draft without sending the raw archive: the changed sidecars and the reviewed Zenodo metadata only -- each sidecar is compared independently, so a README correction sends the README and its regenerated manifest, and untouched provenance stays. It is grey while anything is unapproved (a metadata edit must be reviewed again), before the first upload, once the record is published (a published version is immutable; a correction is a new version), and when the draft does not hold the raw archive unchanged -- changed raw data always means: rebuild, then upload the archive. Check Zenodo reads the draft back and compares it with the local package at any later time. The sandbox switch sends everything to sandbox.zenodo.org for a trial run.

## Analysis projects must carry their data

A ChiSurf project (`.cs.pto`) in the record usually only *links* its large data files. Copied to Zenodo
those links point nowhere, so the upload stays locked while a project in the record still links data:
**Make projects self-contained** stores the linked files inside the projects (missing files must be
located first, File > Project > Locate Missing Data…), then rescans the folder -- review the changed items
again. To deposit the projects as they are, tick the box naming the consequence and press **Confirm:
deposit without the data**; the override is written into the record's log and into the deposit's notes,
which say which data files are not included, so the changed metadata is reviewed again before upload.

## Results

A draft on Zenodo with a reserved DOI, and after publishing a public record with this DOI. Give the DOI in your paper.

## Publish

Publishing is irreversible. It needs its own approval (Approve publish), bound to the md5 of the package in the draft, and a draft that matches it; a rebuilt package voids the approval.

## Problems

- **Upload draft** is grey: an item is not approved, or changed after its approval. Items marked **Pending (changed)** have to be looked at again.
- The upload is refused: the token is missing, has expired, or belongs to the other site (zenodo.org or sandbox.zenodo.org).
- A published record cannot be deleted. Corrections need a new version.

## Same path from a terminal

`python -m mmfdb.deposit new|add|metadata|scan|status|review|package|upload|check|approve-publish|publish|migrate-remote` uses the same review file and the same gate. `package --separate-metadata` builds the archive without the editable metadata; `upload --metadata-only` swaps the draft's metadata without sending the raw archive (add `--dry-run` to see the plan first). The token is read from `ZENODO_TOKEN` (zenodo.org) or `ZENODO_SANDBOX_TOKEN` (sandbox.zenodo.org).

## Learn more

- Theory: [Depositing data — a reviewed path to Zenodo](/concepts/data_deposition.md)
- Guide: [Uploading a record to Zenodo](/guides/109_zenodo_deposit.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `zenodo_deposit` |
| Menu path | File → Data → **Zenodo deposit** |
| Categories | File, Data |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### General

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Records folder | `records_folder` | str |  |  | The folder that holds your records, one subfolder for each. Type another one and press Enter. |

### New record

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Name | `new_name` | str |  |  | Folder and archive name: lower case, digits, '.', '_' or '-', e.g. t4l-unfolding-smfret-k60-n132c. |
| Title | `new_title` | str |  |  | The Zenodo title (you can change it in step 3). |

### Add data

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Add as | `add_role` | choice |  | choices: measurement, calibration | A measurement (sample data) or a calibration (IRF/scatter, buffer, dyes, DNA references). |
| Item | `add_name` | str |  |  | The item's folder name, e.g. 2014-08-12_0M-urea or h2o-scatter. |
| Group | `add_group` | str |  |  | The calibration group: the setup and day it calibrates, e.g. 2014-08-12_pq-hydraharp. |
| record_tree | `record_tree` | code_editor |  |  | What the record holds now: every item with its file count and size. |

### Sent to Zenodo (JSON)

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| metadata_json | `metadata_json` | code_editor |  |  | Exactly the deposition metadata the upload sends. |

### Build from a project script

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Configs | `configs_dir` | str |  |  | The folder of record build configs (one JSON per record: its measurements, calibrations, sources, construct, setups and Zenodo metadata). |
| Build command | `build_command` | str |  |  | The program of your project that makes a record from a config. {python}, {config} and {record} are filled in, e.g. {python} build_record.py {config}. Without it, Build record stays grey. |
| Check command | `scan_command` | str |  |  | Runs after the build, on the finished record, e.g. {python} review_record.py {record}. May stay empty. |
| config_edit | `config_edit` | code_editor |  |  | The selected build config, or the example: edit it here and Save config (keys starting with _ are notes, ignored by the build). |
| build_log | `build_log` | code_editor |  |  | What the last build printed: per container the burst tables, sidecars, encodings and checks, and VERIFY_OK or what failed. |

### 2 · Review

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Note | `note` | str |  |  | Stored with your decision, e.g. which file you looked at or why you rejected the item. |

### Before upload

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Build the metadata separate | `separate_metadata` | bool |  |  | Keep every metadata file out of the raw archive: the editable README.md and metadata.cif AND the provenance (origins.json, manifest_sha256.csv) are uploaded beside it as sidecars, so correcting or regenerating any of them later is a metadata-only swap and never re-sends the raw data. |

### Draft

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| zenodo_description | `zenodo_description` | code_editor |  |  | The record description as it will appear on Zenodo (HTML). |
| Deposit these projects without their linked data (they cannot be reopened with their data from the deposit) | `accept_linked_data` | bool |  |  | Tick to allow the override, then press Confirm. Without the data a reader of the deposit cannot reopen these projects' measurements. |

### DOI & publish

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Trial run on the Zenodo sandbox | `sandbox` | bool |  |  | Upload to sandbox.zenodo.org instead of zenodo.org. The sandbox needs its own token (Zenodo token tab). |

### Token

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Token | `token_entry` | password |  |  | Paste the token and press Save. The field is cleared once it is stored; the token goes to the system keychain, never into a file or ChiSurf's settings. |

## Source

- Plugin package: `chisurf/plugins/core/zenodo_deposit/`
- Manifest: {src}`chisurf/plugins/core/zenodo_deposit/manifest.json`
- UI spec: {src}`chisurf/plugins/core/zenodo_deposit/gui/zenodo_deposit_emtk.view.json`
