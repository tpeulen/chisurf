---
type: Guide
title: Uploading a record to Zenodo
description: Review a deposition record item by item in the Zenodo deposit tool, then upload it as a draft and publish it.
tags: [guides, zenodo, deposit]
---

# Uploading a record to Zenodo

**File → Data → Zenodo deposit** ({src}`chisurf/plugins/core/zenodo_deposit/gui/app.py`). Theory:
{doc}`../concepts/data_deposition`.

The banner at the top always names the **one next step**; follow it and
nothing can be skipped.

**Records folder** is the folder that holds the records; the table below it has
one row per record, with the state of its review, its package and its upload.
**Load example** writes a small record of two made-up files with a made-up
creator into the settings folder and shows it; the figures of this page use it.
**My records** shows your own records folder again.

## 1. Make the record

```{figure} figures/109_zenodo_deposit_create.png
:width: 100%

The tab *1 · Create* with the example record open. *Add data* lists the two
items of the record (one measurement, one calibration); *Zenodo metadata* shows
the form, the stored entries below it, and the line that says the metadata is
complete.
```

The tab **1 · Create** has four panels:

1. **New record.** A name (lower case, no spaces; it becomes the folder and the
   archive name) and a title; *Create record* makes the empty record in the
   records folder and opens it.
2. **Add data.** *Measurement* or *Calibration*, the item's folder name (a
   calibration also its group: setup and day, e.g. `2014-08-12_pq-hydraharp`),
   then *Add files…* or *Add folder…*. Files are hard-linked on the same disk,
   copied otherwise, never overwritten; where they came from is kept in the
   review file and shown as the item's origin. *From mmfdb* lists the
   experiments of the local mmfdb (*Load experiments*) and adds the data files
   of the picked one (*Add experiment*).
3. **Zenodo metadata.** Title, upload type, publication date, description,
   creators (one per line: `Family, Given; Affiliation; ORCID`), keywords,
   license, access right, embargo date, version, related identifiers
   (`isSupplementTo 10.xxxx/...` for the paper); *Further entries* takes
   anything else as key and value. **Apply** stores the form in the record. A
   value that fails its check is named in red and **Apply** stays grey until it
   is corrected. The line under the form lists what is still missing for
   Zenodo, or says *Complete*. *Sent to Zenodo (JSON)* shows exactly what is
   sent.
4. **Scan for review** reads the record's folder and makes the list of items
   for the next tab.

The metadata is the item *Zenodo metadata* in the review: it must be complete
(an incomplete one blocks the upload whatever the review says) and approved,
and any later edit voids the approval -- only approved metadata is sent.

**Build from a project script.** A project whose records are
generated from a build config (one JSON per record) picks the config and
presses *Build record*: raw data linked, containers written, `metadata.cif`
generated and validated against the mmCIF, IHM, IHM-FLR and mmfdb dictionaries
(a non-conforming one fails the build and blocks the upload), record scanned.
Such a record takes its Zenodo metadata from the config.

## 2. Pick a record and review it

```{figure} figures/109_zenodo_deposit_review.png
:width: 100%

The tab *2 · Review* of the example record: one row per item with its state,
role and content, the files of a folder nested under their item, **Approve** in
the column *Decide*. The item *Zenodo metadata* is selected; the line under the
table says what it holds.
```

Click a record in the table at the top (a folder never scanned is scanned when
opened), then go through the items in the tab **2 · Review**. Start with the
flagged ones, which carry a ⚠ in the column *Check*: hover a row for why it is
flagged, where it came from, and the review so far. Double click a file row to
read it in a viewer (mmCIF highlighting for `metadata.cif`, JSON for
`origins.json`, the inspector for a TTTR file); double click an item row to
look at its bursts (`.mmfdb.pto`) in ndXplorer.

**Approve** on the row approves the item. A right click on the row offers
*Reject*, *Undo decision* and *Open in ndX*. Text typed into **Note** is stored
with the next decision. **Approve all** approves every open item at once, the
flagged ones included; the status line then says how many of them were flagged.
Changing a folder after approving it puts it back to *Pending (changed)* —
press *Rescan folder* in the tab *3 · Upload* after any change.

## 3. Build and upload

```{figure} figures/109_zenodo_deposit_upload.png
:width: 100%

The tab *3 · Upload* of the example record before anything is approved. *Draft*
shows the Zenodo metadata that is submitted (title, creators, license,
keywords, description) and the four things that still block the upload;
*Upload draft* stays grey until that list is empty. *DOI & publish* holds the
switch for the Zenodo sandbox and the buttons for the DOI and the publication.
```

*Build package* writes the archive (stored ZIP, every member CRC-checked); the
table under *Before upload* then lists every file and what the upload would do
with it.
With **Build the metadata separate** every metadata file stays out of the
archive: the editable `README.md` and `metadata.cif` and the provenance
(`origins.json`, `manifest_sha256.csv`) are uploaded beside the zip as
sidecars, so correcting or regenerating them later is a **Swap metadata** on
the unpublished draft -- the changed sidecars and the reviewed Zenodo metadata
only, never the raw archive. *Upload draft* sends the package into a Zenodo
**draft** and compares its MD5; nothing is published. *Check Zenodo* compares
the draft with the local package at any time. *Reserve DOI* gets the record's
final DOI before publishing; it is registered when the record is published.

A ChiSurf project in the record that only links its data files blocks the
upload: *Make projects self-contained* stores the linked files in the
projects; *Confirm: deposit without the data*, after ticking the box that names
the consequence, deposits them as they are.

Tick *Trial run on the Zenodo sandbox* for a test against sandbox.zenodo.org.
The sandbox is a separate site: register there and make a second token, because
the token of zenodo.org does not work on it. The tab *Token* stores the two
separately.

Several records go in one run: tick them in the first column of the table of
records and press **Upload / update checked**. Each record that is cleared and
has changed since its last upload is sent, one after another; nothing is
published.

## 4. Token

In the tab **Token**, paste a personal access token (scopes `deposit:write`,
`deposit:actions`) and press *Save to keychain*; *Test token* asks Zenodo
whether it works, *Remove token* deletes it from the keychain.
The tool does not read the keychain just to open: until a press needs the
token (*Test token*, upload, *Check Zenodo*, *Publish*) the tab says it has not
been looked up yet, so opening the window never triggers a keychain prompt.

## 5. Publish

Look at the draft on Zenodo. When it is right, *Approve publish* (bound to
this package's MD5) and *Publish (irreversible)*. The tool then asks three
times; only the third yes publishes. A published record cannot be deleted;
a correction needs a new version.

## Terminal

```bash
python -m mmfdb.deposit new      /path/to/records <record> --title "..."
python -m mmfdb.deposit add      /path/to/records/<record> raw/run1 --as measurement --name 2014-08-12_0M-urea
python -m mmfdb.deposit add      /path/to/records/<record> raw/irf.ht3 --as calibration --name irf --group 2014-08-12_hydraharp
python -m mmfdb.deposit metadata /path/to/records/<record> --set zenodo.json   # prints what is missing
python -m mmfdb.deposit scan     /path/to/records/<record>
python -m mmfdb.deposit status   /path/to/records/<record>
python -m mmfdb.deposit review   /path/to/records/<record> <item-id> --note "checked"
python -m mmfdb.deposit package  /path/to/records/<record> /path/to/zips
python -m mmfdb.deposit upload   /path/to/records/<record>
```

## Python

```python
from mmfdb.deposit import scan, blockers, build_package, upload, ZenodoClient
from mmfdb.deposit.compose import new_record, add_data, zenodo_problems

rec = new_record("records", "my-record", title="...")
add_data(rec, ["raw/run1"], "measurement", "2014-08-12_7.5M-urea")
rec.metadata.update(creators=[{"name": "Family, Given"}], description="...")
print(zenodo_problems(rec.metadata))  # [] when complete
rec = scan(rec.folder, metadata=rec.metadata)
rec.approve("measurements/2014-08-12_7.5M-urea", note="checked")
build_package(rec, "zips")
print(blockers(rec))                  # [] when cleared
upload(rec, ZenodoClient())           # draft only
rec.save()
```
