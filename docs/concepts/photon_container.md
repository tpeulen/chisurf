---
type: Concept
title: 'The photon container: one measurement, one file'
description: A measurement used to be a folder of files related to each other only by being named alike. ChiSurf writes it as one .pto instead — the recording kept verbatim, every result beside it, and every relationship stated rather than implied.
tags: [concepts, photons, file-formats]
anchor: concept-photon-container
---

(concept-photon-container)=
# The photon container: one measurement, one file

A measurement produces one photon stream and, over the following weeks, a
growing pile of things computed from it. The traditional arrangement puts each
of those in a file of its own: a burst search writes `bi4_bur/`, a lifetime fit
writes `bg4/`, `by4/` and `br4/`, a burst-wise correlation writes `td4/`, an
imaging tool writes `<name>.imaging.h5`, and settings, drift trajectories,
resolution curves and molecule tables land wherever each tool happened to put
them.

The arrangement has one property worth naming, because everything else follows
from it: **the files are related to each other only by being named alike.** A
`bg4/m001.bg4` belongs to `bi4_bur/m001.bur` because of the `m001`. Rename the
folder, copy half of it, or send a colleague "the results", and the relationship
is gone — not corrupted, just absent, with nothing to say it ever existed.

ChiSurf writes a measurement as **one file**: `<name>.pto`.

## What is in it

The recording, first and unchanged, and then everything computed from it.

**The instrument file is kept byte-for-byte.** Not converted, not normalised —
the exact bytes your microscope's software wrote. `disassemble` writes them back
out and verifies the SHA-256 {cite}`nist2015sha` while doing it, so "the original is recoverable" is
a checked claim rather than an intention. The photons are read *in place* out of
the container, so a `.pto` is the size of the raw data plus the results, not
twice the raw data.

It is also **immutable**. It is the first data object in the file — only the
plain-text preamble below precedes it — and nothing ever rewrites it, so no amount of recomputation can disturb the data everything else
depends on.

**Every result says what one of its rows is.** This is the part that a folder of
tables cannot do, and it is worth being concrete about why.

A companion file in a burst folder is merged onto the burst table *by
position*: row 7 of the lifetime file is burst 7 because it is the seventh row.
That works for exactly one shape — one row per burst — and it fails silently
for anything else, because a table with the wrong number of rows still merges
and simply attributes every value to the wrong burst.

So a result that is **finer** than a burst has nowhere to go. An H2MM dwell
subdivides a burst; a burst holding three dwells cannot be three rows in a table
that must have one. And a result that is **coarser** has nowhere to go either:
a fused burst is made of several source bursts, and there is no way to record
which. In practice both left the format — H2MM's dwells, state decays and
state-annotated photons lived in five files outside the companion system, and
burst fusion wrote its mapping back into *another analysis's* folder.

In a container each table declares its **grain** — what one row is — from a
fixed vocabulary of twenty-one terms: a photon, a burst, a dwell, a pixel, a
frame, a molecule, a track, a state, a species, a point on a curve, and so on. A dwell table says `dwell` and
carries the burst number it belongs to. The join is then a *declared key*, and a
burst the analysis skipped is simply an absent row, which says something true,
instead of a placeholder row, which destroys the information that it was
skipped.

**Every relationship is a statement.** A result records what it was computed
from, with which settings, by which version of ChiSurf, against which revision
of the vocabulary. A fused burst has several parents, and several parents is
what gets recorded — the arity is expressible, where a filename convention's was
not.

**Every column can say what it means.** A duration is milliseconds, a lifetime
is nanoseconds, a distance is ångström, and each column carries its unit rather
than relying on whoever reads it recognising the name. A column with no unit
means the unit is *unknown*, which is a different claim from *dimensionless* and
is written differently.

**The file explains itself.** The first object is plain ASCII describing the
format: that it is EBML (RFC 8794 {cite}`lhomme2020ebml`, the framing Matroska
uses {cite}`lhomme2024matroska`), how an element is framed, which element IDs
matter by number, and how to recover the instrument file. Find it with
`strings measurement.pto | head -40`. A file that needs a specific library
version to be intelligible is a file with an expiry date; this one can be taken
apart by hand.

## What ChiSurf writes, and what it only reads

ChiSurf reads a lot of formats, and should: your instrument writes one, your
collaborator's software writes another, and a reader costs nothing. What it
*writes* is short:

| what | where it goes |
|---|---|
| a measurement — photons and everything derived | `.pto` |
| a curve — decay, correlation, anisotropy, IRF | inside the `.pto`, as a curve |
| a table — bursts, pixels, molecules, tracks | inside the `.pto`, at its own grain |
| a raster | a TIFF, carried inside the `.pto` |
| a project — datasets, fits, a session | `.csp` |
| metadata for deposition | mmCIF {cite}`westbrook2000mmcif` |

Everything else — the `…4` folders, `.imaging.h5`, kristine, PyCorrFit
{cite}`mueller2014`, Photon-HDF5 {cite}`ingargiola2016photonhdf5`, CSV — is either something ChiSurf **imports** or something you
**export on purpose**. Both still work.

The case worth explaining is the curve, because it looks like it should be a
file. A decay, a correlation and an anisotropy are all five arrays — x, y, and
optionally the two uncertainties and the mask — and what actually differs
between them is what the axes *mean*. Giving each its own file format produced
five ways to write the same five arrays, none of which recorded the units, and
only one of which kept the mask.

The mask matters more than it looks: **which points a fit ignored is part of the
result**, and a two-column export silently discards it. So does the unit. An FCS
lag axis is milliseconds and a TCSPC axis is nanoseconds; nothing about the
numbers says which, and reading one for the other gives a diffusion time wrong
by a factor of a million — with no error anywhere.

```python
from chisurf.core.data import DataCurve

curve.save("measurement.pto")     # into the measurement it came from
curve.load("measurement.pto")     # or "measurement.pto/decay" to name one
```

(concept-container-address)=
## Addressing what is inside

Anything inside a container is named like a file in a folder:
`measurement.pto/m001.ptu` is a photon stream, `measurement.pto/burstwise/bursts` a run's
table, `project.cs.pto/decay_green` a dataset of a project (`project.cs.pto/@<uid>` the same
dataset by its uid, which survives a rename), and addresses nest:
`project.cs.pto/m000.pto/burstwise/bursts`. The rule: the container is the shortest leading
part of the address that is an existing file — a folder never is — and the rest is the member.
Every reader, the API and the command line take an address wherever they take a path
({py:mod}`chisurf.plugins.core.formats.address`). ptolib and tttrlib are moving to the same rule; until the
installed tttrlib has it, ChiSurf translates the address where it hands a member to tttrlib.

(concept-mmfdb-links)=
A ChiSurf project links its photon streams, images and burst containers this way by default; the Project data window (`chisurf/plugins/core/project_data/`, {doc}`../guides/114_project_data`) lists the links, finds moved originals by name and checksum, and embeds them before a project is shared.

## Links to MMFDB objects

A dataset may also link a measurement that lives in an MMFDB database instead of a local file:
`mmfdb://artifact/<id>` (optionally `?server=<host>` for a server other than the configured one).
The project records the address, the object's size and its sha256 -- never a password or a
session token. The object is fetched into a local cache (keyed by its sha256) with your MMFDB
session: on the desktop the token of **Switch User**'s sign-in, in the browser the MMFDB server's
own session cookie. Reading only uses that cache; a fetched object is checked against the
recorded size and checksum like any linked file.

In the Datasets panel such a dataset shows ⏳ while it is fetched and 🔑 when its server needs
a sign-in -- right-click it for **Sign in to MMFDB…**, then **Fetch again**. **Add from MMFDB…**
links a photon stream or an image picked from the database; nothing is downloaded into a loose
file. When a linked file is missing, **Locate missing data** also offers **Search MMFDB**: the
store is content-addressed, so an object with the file's checksum is that file.

The web release reaches an MMFDB server from the page with the server's session cookie. Serve the
page from the MMFDB server's own address, or list the page's address in the server's
`MMFDB_WEB_CORS_ORIGINS` (with `SameSite=None; Secure` cookies) -- see MMFDB's web
administration documentation. Fetched objects stay in the browser's storage across reloads.

## Where did this number come from

Every derived result records three things, and the third is the one that makes
it more than a label:

1. **what it came from** — the artifact, or several of them;
2. **how it relates to it** — `derived_from`, `calibrated_by`, and the columns
   the two tables join on when their grains differ;
3. **what was done, with the complete settings** — not a summary. A partial
   settings record is worse than none, because it looks reproducible.

So a container can be asked to reconstruct the whole path from a number back to
the photons:

```python
from chisurf.plugins.core.formats.pto import Measurement

with Measurement.open("m000.pto") as m:
    print(m.describe_lineage("gs rates"))
```

```
gs rates [parameter_table, one row per pair]
    by model_fitting (chisurf 26.dev5008)
      n_states = 2
    derived_from gs states on State = From
gs states [fit_result, one row per state]
    by model_fitting (chisurf 26.dev5008)
      n_states = 2
    derived_from bursts
bursts [burst_table, one row per burst]
    by burst_selection (chisurf 26.dev5008)
      burst_detection = {'min_photons': 60, 'photon_window': 10, ...}
      photon_filter = {...}
    derived_from m000.spc
m000.spc [tttr_photon_stream]
```

`lineage()` returns the same thing as data. A result that cannot reach the
photons it came from is a result nobody can check, so that is a property the
tests assert over a real container rather than a synthesised one.

## Looking inside one

Everything above is recorded whether or not anyone reads it. The **PTO
Inspector** (*File → Data → PTO Inspector*) is the window that does: the objects in the
file, the data as a table or a curve, the settings, and the provenance drawn
as a **graph** rather than a list.

The graph is not a presentation choice. A result with two parents — a lifetime
fit uses the bursts *and* the background — cannot be drawn as an indented tree
without either duplicating a node or dropping an edge, and the duplicated node is
usually the interesting one: a node reached by two paths is what "the background
correction was used here as well" looks like.

The inspector also closes the one gap the container cannot close by itself.
A `.pto` records the **operation** that produced a result and deliberately never
names the *program*: a term naming a ChiSurf plugin would make the file
unreadable by anything else, which is the whole point of taking every name from
the dictionaries. So the index runs the other way — each tool declares in its
manifest which `operation_types` it performs, and the inspector's **▶ Open tool**
looks the selected artifact's operation up in that index and opens the matching
window on the same file. A step no installed tool claims says so, which is the
honest answer for a container carrying a result another program computed.

See {doc}`Inspecting a container </guides/63_pto_inspector>` for the walkthrough
and the same from a script.

## Re-running

The identity of a result is the hash of the settings that produced it. Run the
same analysis again with the same settings and it **replaces** the earlier
result in place; change a setting and you get a second result beside the first.

Nothing accumulates, and parameters never have to be encoded in a directory name
— which is what `countrate_All 0.0050#60/` was for.

## Other formats in and out

Burst Selection keeps the bursts of a `.pto` inside it and makes a new `.pto` for a
vendor file. A burst folder of another program comes in through **File → Data → Formats**
and goes out through **File → Data → Burst folder export** ({doc}`burst_folder_export`).

Vendor files still open directly — nothing forces you through the container;
*File → Data → ⇄ .pto* packs one into a container (and unpacks it again).

Your original file is never moved, altered or deleted. Deleting it once it is
inside a container is a decision the container makes *safe*, not one it makes
for you.

## The vocabulary is not ours

The names in a `.pto` — what kind of thing an artifact is, what operation
produced it, what a row is, what a unit is called — are **mmCIF dictionary
items**, from the wwPDB/PDB-IHM family {cite}`fitzgerald2006mmcif,vallat2018`
plus the fluorescence extension (flrCIF) {cite}`hanke2024flrcif` and, where those lack a term, a local extension that declares it.

Nothing in ChiSurf invents a name. A writer that tries to use a term the
dictionaries do not declare fails at write time, rather than producing a file
that cannot be queried. The dictionary revision a file was written against is
recorded in the file, so a later vocabulary change is detectable instead of
silently re-interpreting old data.

## See also

- {doc}`Handling TTTR files </guides/12_handling_tttr_files>` — opening,
  importing and reading photon data in practice.
- {doc}`Burst fusion </concepts/burst_fusion>` and {doc}`H2MM </concepts/h2mm>`
  — the two analyses whose shapes the older format could not hold.
- {doc}`File tools </guides/74_intensity_traces_and_file_tools>` — the *File → Data*
  tools: packing, inspecting, editing headers, splitting and preparing burst results.
- Tools: PTO Inspector (`chisurf/plugins/core/pto_inspector/`), Photon Table
  (`chisurf/plugins/tttr/photon_table/`).
