---
type: Guide
title: 'Detector setup: channels, PIE windows, timing and LUTs'
description: 'Tool: File → Setup → Settings → Channel Definition (setup_channel_definition); the same editor is embedded in the image browser, the burst tools, the count-rate and trace tools and the onboarding wizard.'
tags: [guides, settings, imaging, bursts]
---

# Detector setup: channels, PIE windows, timing and LUTs

**Tool:** *File → Setup → Settings → Channel Definition* (`setup_channel_definition`); the same editor is embedded in the
[image browser](86_image_browser.md), the burst tools, the count-rate and trace tools and the onboarding wizard.

Every analysis of photon streams has to know which **routing channel** is which **detector**, which part of the
micro-time axis is the **excitation window** (PIE window), how a file is **read** (container format, macro- and
micro-time tick) and whether a **TAC linearization table (LUT)** has to be applied. A **setup** stores all of it under one
name, so a tool only has to be told which setup to use. Micro-time ranges are in **raw micro-time channels** of the file
(not divided by the binning): a range `0:256` on data that spans `0:4095` selects almost no photons.

The [detector-setup concept](../concepts/detector_setup.md) explains the routing,
raw-channel gates, timing units and calibration assumptions. Every tool that
embeds the editor shows this same page.

## 1. The page

```{figure} figures/channel_definition_page.png
:name: fig-channel-definition-page
:width: 100%

The page after **Read** on a BH SPC-132 measurement (timing 13.5 ns and
3.2958984375 ps from the file header), with a test definition: `G|G` on routing
channels 0/1, `R|G` on 8/9, two PIE windows, an identity LUT on channel 0 and a
shift of +2 on channel 1.
```

One page, four folding sections (click a header to fold it; which are open is remembered):

| Where | Control | What it does |
|---|---|---|
| Setup row | **Setup**, **Save**, **Rename**, **Delete** | Choose a saved setup (the one used last opens at start); Save, Rename and Delete ask in a small prompt. |
| | **Public** | Make the saved setup visible to all users of the MMFDB with the next Save; only its owner can. |
| | **Calibration** | Apply a stored G/l1/l2 snapshot of the selected setup to the detectors; *Latest* leaves them. |
| | **Setup help** | Explains the page. |
| TTTR Reading routine | **File Type** | *Auto* or a container (PTU, HT3, SPC-130, SPC-600, PHOTON-HDF5, CZ-RAW, SM, PHOTONS, SPC-QC, BRIGHTEYES-TTR, FLIMLABS, PTO). |
| | **Read** | Take the macro and micro-time from a measurement and the decay of every routing channel. |
| | **Macrotime res. (ns)**, **Microtime res. (ps)**, **Microtime binning**, **Eff. microtime (ps)** | Type numbers; the effective tick is read-only. |
| | **Plot** | The decay of each routing channel with the PIE windows and detector gates; drag a line to move a range. |
| PIE Windows | table, **Add**, **Auto-detect** | Window name, start, end; **Delete** removes a row. **Auto-detect** finds the windows in a measurement ({doc}`115_excitation_windows`). |
| Detectors | table, **Add detector ...**, **Polarization resolved** | **Add detector ...** is a list: pick an unused default name (`G\|G`, `R\|G`, `R\|R`, ...) or **Custom name** (see [Detector names](#detector-names)). Table: name, routing channels, micro-time ranges, G-factor, l1, l2, G-factor channels; **Calc G** opens calibration from an independent TTTR reference, **Delete** removes the detector. |
| bottom actions | **Preview G** | Estimate G from the already loaded preview for the selected detector (the first detector if none is selected). This updates the working G without archival and clears its old calibration identifiers. |
| LUT handling | **Apply TAC linearization (LUT) when reading** | Switch the linearization on for every read (adding a LUT switches it on). |
| | table, **Assign LUT...**, **Configure LUTs...**, **Adjust shifts...** | A LUT file and a micro-time shift per routing channel. |
| bottom right | **Optical Setup...** | The light-path editor: lasers, filters, fluorophores, detectors. |

### Detector names

A detector is named `E|X`: the colour it detects (**e**mission), a bar, and the colour of the
excitation that produced it. The colours, in wavelength order, are blue `B`, green `G`, yellow
`Y` and red `R`. The default names are every emission no bluer than its excitation:
`B|B`, `G|B`, `Y|B`, `R|B`, `G|G`, `Y|G`, `R|G`, `Y|Y`, `R|Y`, `R|R` -- enough for
three-colour FRET (`B|B`, `G|B`, `R|B`, `G|G`, `R|G`, `R|R`).

In a two-colour PIE / ALEX setup the analyses find their roles by these names:

| Detector | Role | Historic name |
|---|---|---|
| `G\|G` | donor emission under green-laser (donor) excitation | green |
| `R\|G` | acceptor emission under donor excitation: the FRET-sensitised acceptor | red |
| `R\|R` | acceptor emission under red-laser (acceptor) excitation: the directly excited acceptor | yellow |

The burst-table columns carry the same names (`Number of Photons (G|G)`, `Tau (G|G)`,
`S prompt R|G (kHz)`, `S delayed R|R (kHz)`, ...). **Add detector ...** offers the default
names the setup does not use yet and, last, **Custom name** for any other detector; a custom
name gets a FRET role only if it contains *donor* or *acceptor*. Where a detector
names a file, `|` becomes `-` (`G-G`), because `|` is not allowed in Windows file names. A saved
setup that still uses the historic names (green, red, yellow, blue) is converted once when it
is read; burst tables written with the old names are not translated.

## 2. Typing into a table

Double-click a cell, type, and press **Enter** (or click elsewhere) to commit it; Escape cancels. Ranges are `start:end`
(`0:4095`), several separated by `,` or `;` (`0:10;20:30`); a reversed range (`20:10`) is swapped and a single number
`5` is the range `5:5`. Channels are integers separated by commas. An empty G-factor is 1.0; text that is not a number
keeps the old value and says so in the status line.

```{figure} figures/channel_definition_plot.png
:name: fig-channel-definition-plot
:width: 100%

**Plot** opens the micro-time decay of the routing channels; the vertical lines are the PIE windows and detector gates and can be dragged.
```

## 3. Steps

1. Press **Read** and choose a measurement of your instrument; the timing and the decays appear.
2. Edit the **Detectors** (and, if the setup uses them, the **PIE Windows**) until **Plot** shows the gates on the
   intended part of the decay.
3. For SPC data with differential non-linearity, assign or compute a **LUT** per channel
   ([guide 37](37_tttr_microtime_lut.md)) and tick **Apply TAC linearization (LUT) when reading**.
4. **Save**, give the setup a name. Every tool that offers a **Setup** choice lists it.

From the Datasets workspace: a photon stream picked for the tool is read, a setups
library (a *setup* row) becomes the library.

### Save a setup, export a definition or export a library

The Setup row's **Save** stores the working definition under a setup name.
**Save definition...** exports one complete working definition as JSON,
including its additional metadata; it does not save a named setup.
**Import setups library...** and **Export setups library...** read or write
the library of named setups and its last-used selection.

## 4. From Python

```python
from chisurf.core.setup_channel_definition import ChannelDefinition

setup = ChannelDefinition(file_path="my_setups.json")
setup.refresh_setups()
setup.select_setup("ALEX Suite (auto)")
settings = setup.get_settings()          # detectors, windows, tttr_reading, LUTs, optical setup
```

`ChannelDefinition.export_definition(path, update_named=False)` writes a
complete definition (`update_named=True` also updates the selected named
setup); `save_setup(name, public=False)` stores a named setup under the
ownership rules of the MMFDB. Both keep metadata they do not know.

`effective_micro_time_resolution` is in **picoseconds** and includes the
micro-time binning; `excitation_period` is in **nanoseconds**. Multiply the
former by 0.001 once for ns. See the
[micro-time histogram guide](89_microtime_histogram.md) and
[Burst MLE](21_lifetime_from_bursts.md) for tools that use them.


## 5. Edit the complete working definition

**Edit JSON...** opens the complete detector definition in an editor.
The draft includes windows, detectors, timing, LUTs, optical settings and
additional metadata. **Apply** validates it before replacing the working
definition and refreshing the page. An invalid draft shows its error and
keeps the previous definition. **Cancel** discards the draft; read-only
definitions cannot be edited.

Apply does not save a named setup or write a calibration to MMFDB. Use
**Save** separately when you want to persist the valid working definition.
Metadata and calibration identifiers remain unless you explicitly change
or remove them in the complete draft.

```{figure} figures/channel_definition_json_editor.png
:name: fig-channel-definition-json
:width: 100%

The editor of the complete definition after reading the BH SPC-132 test file.
Apply and Cancel act on the draft; saving the named setup is a separate step.
```


## 6. Independent reference calibration

Press **Calc G** in the detector's row (**G** in a compact pane) and choose a
TTTR measurement of a fast-rotating reference. A timing-only `.set` header
is rejected because it contains no reference photons. This reference is read
on a private copy of the setup: the working definition's loaded measurement,
preview and timing stay in place. The setup's routing-channel order alternates
VV and VH channels; the reference combines entries 1, 3, …
into VV and entries 2, 4, … into VH, with the configured LUTs, shifts and
micro-time binning. The [VV/VH calculator](91_vv_vh_g_factor.md) then
provides tail, background, fractional VH shift, channel flip, manual G,
slow-reference mixing and uncertainty controls.

If **G-Factor Channels** contains a valid saved tail, the prompt offers
**Run headlessly**, **Open calculator** and **Cancel**. Run headlessly uses the
prepared reference and saved tail, archives the result and applies it without
opening the calculator. Without a saved tail, the calculator opens for you to
choose and inspect one. **Apply calibration and close** queues closure even
while a field edit is committing and recomputation is pending; it publishes
the completed result after that computation finishes. Closing a nested Help
window or file chooser with Escape leaves the calculator open. Closing a
completed, valid calculator also publishes it. Use
**Discard calibration** to close without applying it. A cancelled read, busy
closure, invalid result, error or read-only definition leaves the working
detector calibration unchanged.

Changing the selected setup or reloading the fast input inside the calculator
invalidates the captured detector handoff. Start a new **Calc G** TTTR workflow
to establish its timing and raw-channel provenance. The calculator's own
file/export/archive controls remain available for its standalone decay workflow.

```{figure} figures/channel_definition_reference_calibration.png
:name: fig-channel-definition-reference
:width: 100%

The calculator inside the detector editor, with the measured BH SPC-132 test
file, binning 2 and the shift of 2 of its channel 0. The tail 425:925 shown
corresponds to the raw channels 850:1850. G = 1.58988 and SD = 0.4567 are the
results for these inputs, not the calibration of an instrument.
The active setup's timing remains separate from the independent reference clock.
```

```{figure} figures/channel_definition_reference_mixing.png
:name: fig-channel-definition-reference-mixing
:width: 100%

The mixing controls and results. The fixed values of 0.12 for $l_1$ and $l_2$ are an
example typed in by hand; no slow reference is loaded, so the automatic mixing result
correctly remains unavailable. It is not a measured mixing estimate.
```

The detector page stores tail endpoints in **raw TAC channels**. The calculator
plots and edits **binned histogram bins**: with binning B, raw endpoints are
divided by B on entry and the final calculator endpoints are multiplied by B
and stored as raw integer endpoints on application. For example, raw channels
850:1850 become calculator bins 425:925 when B = 2. Its slow-reference
**dt** is initialized from the reference's effective micro-time tick:
raw tick in ps × B × 0.001 gives ns per calculator bin.

Application archives the reference, corrected traces and calibration
parameters under the configured MMFDB calibration actor. The archive records
G, its calculated SD, background, shift, flip, mixing and source/provenance
information; the detector receives G, l1/l2, the raw tail,
`g_factor_decay_uuid` and `g_factor_calibration_id`. Missing or nonphysical
automatic mixing retains its prior l1/l2; an explicit manual zero replaces
them. Existing unrelated detector metadata is retained.

Archival must return both reference and calibration identifiers before the
working detector is updated. An already saved setup owned by the configured
actor is persisted as part of that handoff; otherwise use **Save** separately
to store the working definition. If a later named-setup save fails, the
working detector is restored, but the successful archive may already contain
the reference/calibration records. **Preview G** remains a separate, quick
loaded-decay estimate: it does not perform this reference archival.

Tool: Channel Definition (`chisurf/plugins/core/setup_channel_definition/`).
