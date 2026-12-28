---
type: Plugin Reference
title: Acquisition
description: 'Record single-molecule measurements with pulsed interleaved excitation and watch the E–S histogram build up live: bursts are searched, counted into DD/DA/AA and placed in E and S while the photons arrive, written to a PTU, and the run lands in the project (photons dataset with its burst run). Sources: the built-in tttrlib photon simulator (PIE smFRET with known E/S), replay of a workspace photon stream, and TCSPC hardware through the phacq library (native drivers for PicoQuant MultiHarp/PicoHarp 330/HydraHarp 500, Becker & Hickl SPC cards and the PicoQuant Sepia II laser; no vendor libraries).'
resource: chisurf/plugins/core/acq/
tags: [reference, plugins, acq, tools, views, acquisition]
anchor: plugin-acq
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-acq)=
# Acquisition

**In ChiSurf:** [Tools → Views → Acquisition](chisurf:tool/acq) · [load the example](chisurf:example/acq) · [guided tour](chisurf:guide/acq)

Measures single molecules and analyses every burst while the measurement runs: the histograms of
the measurement type build up as you measure (E–S for PIE), a quality panel says whether to go on,
and the run lands in the project with exactly the bursts you saw.

## What goes in

A TCSPC device that ChiSurf supports, a simulated instrument, or a stored photon file that is played back (see **Sources**), and a detector setup. No device is needed to learn the tool: choose the simulated sample.

## Steps

1. Choose the source and the detector setup.
2. Switch the **Laser** on, or skip this with a simulation.
3. Choose the measurement type, for example PIE, and check the excitation windows.
4. Use the test mode to adjust the instrument until the count rates are right.
5. Start the run. Watch the **Quality** panel: green means go on, red names what to correct.
6. Stop. The run is in the project, with the bursts and histograms you saw.

## Problems

- No counts: a shutter is closed, the laser is off, or the detectors have no supply voltage.
- The histogram stays empty although there are photons: the burst rule finds nothing. Compare its threshold with the running trace.
- *Calibration is needed*: the live lifetime of the bursts needs a measured IRF and background in the setup, see [Live lifetimes](#live-lifetimes).
- The count rate is above about 5 % of the laser repetition rate: the lifetimes get too short (pile-up). Lower the laser power.

## Windows

The tool is a set of windows you arrange: **Acquisition** (settings files, source, simulated sample and
instrument, TCSPC device, scan, run), **Laser**, **Analysis** (setup, measurement type, burst rule,
running trace), **Quality** (traffic lights) and one window per plot -- **Histogram** (Point),
**Image** (Image), **Points** (Image), **Trace** and **Decays**. Drag a title to float or dock a window, drop it on another
to make tabs, resize from any edge, double-click a title to fold it. The bar on top always holds
**Start**, **Stop**, the run's state, **Laser off**, the count rates and **❓** (Help, the guided tour, Reset layout); **🔧 MAINTAIN** beside the state when a reference is out of spec. A laser's **On** stops or starts that head and keeps its power. The
arrangement is kept between sessions.
Dock accents group **acquisition** (blue), **illumination** (amber), **analysis**
(violet), and **monitoring** (teal). These are task labels, not safety verdicts.

Next to **Load**, **…** opens a file chooser for acquisition settings in **JSON**,
**PTU**, or **PTO** files. Browsing/Cancel changes nothing. **Open** validates the
document, then applies it using the normal settings-loading rules; a profile may
connect the devices it names, with laser emission kept off. Loading is blocked
during acquisition, another load and an active power adjustment.
An explicit file selection replaces the workspace reload target rather than
leaving a different profile selected behind it.

Double-click a detector or mean row in **Count rates** for a **large floating
alignment display**. Its digits grow with the window and update from the same
rate source. **Mean recorded** uses full-run photon/time counters when available,
not the displayed trace ring. Closing the readout never stops acquisition.

**Operator and Project** (Session panel) are lists of the names the instrument has seen, most
recent first; a new name typed in is kept (`session_names.json` in the acquisition folder).
Standard mode measures nothing on a real instrument -- no run, no reference -- until an operator
is chosen.

**Standard** mode (the routine one) holds real measurements until the day's **References**
are measured and in spec, in this order: **Green dye** (Rh110), **Red dye** (Alexa 647) and
**IRF** (clean water). Each button opens a popup that leads through it: what to put on the stage and
**Start**; then a progress bar, the quality criteria, the live values (count rate, IRF width,
molecules in focus, diffusion time, brightness, the **G factor** of the colour's polarisation
pair) and four plots, 2 x 2: decays, trace, the dye colour's own **cross-correlation**
(parallel x perpendicular: no afterpulsing) and the bursts. A dye step's first page lists the
reference dyes (`reference_dyes.json`) as chips with their absorption/emission maxima, coloured by
the emission -- green and red name the FRET channels, not the dye's colour; the chosen dye's
lifetime (+-10 %) is its limit. It stops
by itself when the quality is good. Lights (green, yellow, red) say what is wrong with the sample
-- bursts in the water, too bright, no dye signal, an empty coverslip, too concentrated
(*dilute 13x*) or too dilute -- and never stop the run; a red light keeps the step from passing.
The IRF is judged per used detector and PIE window, with the dark-count offset subtracted, by
its shape: width, tail (width at 10 %), side peaks, and against the reference IRF its shift and
shape difference. All in spec: **All OK**; out of spec: **call service**. **Override** measures
without them and is logged in `calibration/reference_history.jsonl`, beside every reference
result; the reference recordings are kept with the others. Limits and texts are
`calibration_steps.json`.
**Help** opens this reference window; **Escape** closes it.

Two kinds of dye references: **Setup** (standard power) -- the green and red dye at the
setup's standard power (`power_uw` of the step; **Set** asks the power calibration for it,
Start waits until it is within 10 %) and the IRF: the instrument's calibration, tracked in the
process control as brightness per µW (brightness scales with power, so only that compares
across days, below saturation); **At your power** -- the same dyes at the power you measure your
samples with, kept with that power for the day's analysis, due again when the power changes.

**Maintenance** mode (formerly Calibration) measures the instrument's reference samples, IRF,
dark counts, buffer, uncorrelated light (the LUT of a Becker & Hickl card), dyes, crosstalk;
each run keeps all its numbers. The process control follows every one of them: each IRF per
detector and PIE window (GG, GR, RG, RR), each detector's dark rate, the LUT deviation,
crosstalk, G factors, lifetimes -- one table, the worst first; hover a row for its series,
select it for its control chart. Out of spec: **OUT OF SPEC** top right, beside the state badge.

**Alignment** (Instrument setup and Maintenance: **🎯 Align** in the run bar) shows only the
count rates, 30 times a second, for turning screws: one big row per detector with the rate
now, its running mean (1 s) and how far above or below a pinned mean it is (green / red); the
rates of the last 30 s as a trace. **Space** pins the means (the rate to beat), **C** clears,
**L** switches the trace between log and lin, **S** switches a tone whose pitch follows the
selected detector's rate (click a detector), **Esc** closes. The device's rate counters are
read every 50 ms while it is open; no acquisition is needed.

**Correlation** (Settings): the live correlator -- the setup's curves (every detector, their
cross, each polarisation pair's cross) or every combination of inputs; the longest lag as a
fraction of the run (default a tenth: near the run's length G(tau) turns up for lack of photon
pairs); cascades and lags per cascade. An integrated run keeps its correlation functions beside
the recording (`<recording>.correlations.json`).

**Process control** (Setup quality tab): every tracked quantity -- a dye's brightness, diffusion
time and focus radius from the Setup quality references; the G factors, dye brightness and IRF
width from the daily references -- is a Shewhart individuals control chart: centre line and
sigma (moving range / 1.128) from the earlier references, limits at 3 sigma, the Western
Electric rules (beyond 3σ, 2 of 3 beyond 2σ, 4 of 5 beyond 1σ, 8 on one side, 6 rising or
falling) and Cpk against the spec limits. A table gives each chart's centre, σ, latest value, z,
Cpk and a light (red: beyond 3σ, out of spec or Cpk < 1; yellow: another rule or Cpk < 1.33).
The quantities, limits and baseline are `gui/quality_control.json`.

Every connected laser has its own visible name, power control, **On**, **Pulsed**
and **Calibrate** block. Heads are not hidden behind a color selector. Committing a
calibrated target performs the power request; there is no second Set button.
Changes after recordings require a confirmation and warn about pulse-shape and
timing/IRF validity. Routine controls cannot alter a running measurement's power.
Without a valid diode-to-power calibration, the control displays **drive (%)**,
not an invented optical-power value. Changing drive alone does not enable light.
When the other heads are emitting and their diode contributions are verified for
this session (verified alone points over one shared dark level, re-checked against
live readback), their net contribution is subtracted and those heads, the sequencer
and the shutters stay untouched. An unknown or changed mixture is never guessed:
the request asks first, and confirming zeroes every other head.

## Point and Image

Standard mode keeps only yellow/red quality warnings; missing data is not a passing
verdict. Advanced shows the full compact quality table, stretched to fill its dock.
Plot range controls are absent in Standard mode. In Advanced they are folded away
by default: **Histogram range**, **Trace range**
and **Decay range** each occupy one header line. Click the relevant header to show
its compact three-column controls; the other plots stay folded. Zero retains automatic
scaling. Fold the header again when finished to return the space to the plot.
Idle histogram, trace and decay docks retain full-size empty axes; waiting for
photons does not collapse or replace the plotting area with fabricated curves.

In **Decays**, **Burst photons only** switches between two live accumulators:
off shows the **total decay** from all recorded photons; on shows the decay from
photons in **all accepted bursts**. Both come from tttrlib. This is a cumulative
burst-selected decay, not the last individual burst. Switching the view never
changes the recorded PTU, the burst-search settings or the accumulated data.

**Point** measures single molecules at one spot: bursts are searched live, their histograms (E–S for
PIE) and the quality lights of the FRET checker build up, and the **running trace** shows the last
seconds in bins you choose (**Analysis › Running trace**: span, default 1 s; bin, default 1 ms).
With donor and acceptor streams, donor-excitation donor counts are cyan and donor-excitation
acceptor counts are magenta. Their common counts in the same time bin are white; directly
excited acceptor (AA) is an orange line. **White indicates temporal coincidence, not proof
of a FRET molecule:** background, leakage and independent molecules can also coincide. The
vertical range follows the run's mean, not the largest burst; extreme bursts can be clipped.

**Image** scans: the scanner's line markers arrive in the photon stream, and the image builds up
line by line (intensity, mean arrival time as fast FLIM, each detector, each micro-time window of a
PIE setup). The **Scan** section sets pixels, area, the image's corner on the stage (**X start**,
**Y start**), dwell time, frames, bidirectional scanning and z planes. Sources:

- **Simulator (scan)** -- a simulated sample (beads of two lifetimes on a cell outline, or single
  molecules on a coverslip of which a few spots hold two) scanned by tttrlib's simulator through a
  simulated MultiHarp.
- **Replay an image** of the workspace -- its scan is read from the file's header, nothing is
  recorded, and the image equals the one the imaging tools build from the file.
- **TCSPC device and scanner** -- the real instrument: the TCSPC device records while the sample
  scanner rasters. On the MT200 the scanner is the PI E-725 piezo stage, driven through libphacq's
  `pi` driver as SymPhoTime drives it (learning, then the image); its line triggers mark
  each line's start and stop on HydraHarp marker inputs, which Start switches on. Which inputs and
  which edge is the instrument's cabling, so the settings file's **scanner.line_markers** declares it
  (the MT200 profiles: start 3, stop 4, falling edge, as SymPhoTime records them); without it an image
  does not start. So the image is built from the photon stream alone. The E-725 sends no frame marker: frames are counted
  in lines, each frame is one raster. A settings file's **scanner** section names it and loading
  the file connects it (`{"driver": "pi", "address": ""}`: the first E-725 -- on Windows through PI's own USB driver; `tcp:<host>` over
  the network; `sim:` libphacq's simulator); **Scan › Scanner** shows it, its stage position and, in
  Advanced, its learning time and line turnaround. Opening the scanner moves nothing, and a scan
  opens no shutter and switches no laser beyond what every run's start does.

The imaging quality lights: pile-up (the brightest pixel against the laser rate), lines per frame and
paired line markers (the markers are consistent), and the signal in the bright pixels. A recorded
scan enters **Datasets** as an image (photons) that the imaging tools take from the workspace.

## Points: pick molecules and measure them one by one

On the image (live or finished) a **click** adds a point -- a click, not a drag, which pans the
image -- at the stage position under the pointer. **Auto-pick** runs the spot finder's
**single-molecule workflow** (Gaussian smoothing, Otsu threshold, watershed, spots touching the edge
dropped; [Spot finder](/guides/84_spot_finder.md)) on the intensity image and adds the molecules it found,
brightest first: **Max molecules** caps the count, **Min photons** and **Max photons** bound a spot's
summed intensity (aggregates and beads are brighter). Each point is a numbered ring on the image and
a row of the **Points** table; ✕ or Delete removes one, **Clear** all.

**Measure points** parks the focus on each point in turn -- a settled move of the scanner (no wave
generator, no line markers), as SymPhoTime's point measurement -- and records it: for **Time per
point**, or less with **Until bleached**, which ends a point once its count rate has stayed down
near the background (between the background and the starting level, 30 % of the way up, for half a
second). Every point is a recording of its own (`<name>_p000.ptu`, ...; SymPhoTime's point header:
`ImgHdr_Dimensions` 1, `ImgHdr_Ident` 6, the stage position) and enters Datasets. **Stop** ends the
sequence after the current point.

While a point records, **Trace** shows its count rate per detector and in total, the bleach rule's
threshold and the moment it called the molecule bleached, and under it the FRET efficiency (proximity
ratio) and the mean arrival time per bin. After each point its recording is analysed with ChiSurf's
shared tools -- the [intensity-trace](/guides/74_intensity_traces_and_file_tools.md) tool's binning (20 ms) and the shared
Gaussian **HMM** with the state count the BIC prefers -- and the row fills in:

| Column | What it is |
|---|---|
| Photons | photons recorded at the point (thousands) |
| Bleach | when the path reached its final, dimmest level |
| Steps | bleaching steps: each drop to a level dimmer than every level before (one molecule, one step) |
| E | FRET efficiency of the first level, acceptor over the sum, the final level subtracted as background |
| S | stoichiometry -- needs alternating excitation, which a point of one colour does not have |
| τ | fast lifetime: the mean arrival time of the photons before the bleach, after the decay's peak |

Select a row: its trace and HMM path appear in **Trace** and its ring is highlighted on the image.
When the sequence ends the table of every molecule is stored with the image (in the image dataset's
container, beside its other imaging results).

## Survey: a larger area, automatically

**Points › Survey** runs the Points workflow by itself, tile after tile: image a tile (the Scan
panel's raster; a tile is its **Width × Height**), **Auto-pick** it (with its *Max molecules* and
*Min/Max photons*), **Measure points**, move on -- until **Stop**, a stop condition, or the whole
area is done. A tile with fewer than **Min molecules** is logged as empty and passed; a tile that
fails is logged and passed, never the end of the survey.

- **Area:** *Whole piezo range* (default: the scanner's travel as its driver states it, 0–100 µm on
  the E-725) or a *Custom area*; every tile and every move is kept inside the range.
- **Order** (Advanced): an **outward spiral** from where you focused -- the centre of the
  last image (the scanner parks at the stage centre after every image, so its position is not the
  focus; *Spiral centre*: or the area's centre), then ring after ring. A coverslip is rarely
  flat, so the tiles nearest the focused spot, the best focused, are measured first. *Serpentine*
  rows on request.
- **Tile overlap** and the **Edge guard** (Advanced, pixels): a spot nearer a tile's edge than the
  guard is left to the neighbouring tile, which sees it whole; with an overlap of at least twice
  the guard no molecule falls between tiles, and a molecule measured already is never measured
  again.
- **Stop after** tiles, molecules or minutes (0: no limit), and (Advanced) after a number of
  **empty tiles in a row** -- far out, a ring of empty tiles usually means the sample left the
  focus.
- **Re-image after measuring** (Advanced): image each tile again after its molecules were measured,
  to see what bleached.
- **Scanner learning**: the scanner learns its pattern (linearization, line triggers) before an
  image -- 5 s on the MT200 -- and every tile has the same raster. *First tile, re-check line
  triggers* (default) learns once and re-measures only the line triggers per tile (one recorded
  period, well under a second); *First tile only* reuses everything; *Every tile* learns each
  time, as a single image does. Change it if the line edges of later tiles look shifted.

The shutters open once when the survey starts and close once when it ends or is stopped; the laser
is never switched. Every tile image and every molecule's recording enters Datasets as in a single
run, and **one table of all molecules** (with their tile and stage position) is stored with the
first tile's image and rewritten after every tile, so a stopped survey keeps its results. The
**map** under *Start survey* shows the tiles in visiting order (orange now, green measured, dark
empty, red failed) and the measured molecules; the line above it the tile, the molecules, the time
so far and the time left; the log is the tooltip of the line under the map.

## Provenance: every measurement traces back

Every image, tile image and point recording is a dataset of the project, and each can be followed
both ways -- in its own file and in the project:

- **A point's file** names the image it was picked on (file name and dataset uid), the pixel and
  the image's raster (corner and pixel size, so pixel ↔ stage is reproducible), how it was picked
  (*auto*: the spot finder workflow and a hash of its settings; or *click*) and the spot's
  brightness, the stage position aimed at and the one reached, and, in a survey, the survey and
  tile (`ChiSurf_Point_*`, `ChiSurf_Survey_*` header tags; SymPhoTime's point tags are kept).
- **A tile image's file** names its survey, the tile, the number of tiles, the tile's corner and
  the scanner's learning.
- **In the project** each dataset's container records how it came to be: a point's *point*
  record (picked and measured, the image as an external reference) and its *molecule* row, an
  image's *points* list naming every point recording, a tile's membership of its survey, and the
  survey's list of tiles with their images. The molecule tables name each molecule's point
  recording and image.

From Python, `chisurf.plugins.core.acq.live.provenance.backtrace(ptu)` returns a point's image,
pixel, pick, survey and settings; `points_of(image)` an image's points; `survey_of(image)` a tile's
survey.

## Sources

| Source | What it is |
|---|---|
| **Simulator (smFRET)** | tttrlib's photon simulator: molecules diffusing through a confocal focus, each carrying donor and acceptor — with **PIE** excited by a green and a red pulse per period, with **two colour** by the green laser only. Populations are set by E and S, so the answer is known. |
| **Replay a photon stream** | A photons dataset of the Datasets workspace played back at measurement speed (*Speed* 1) or faster. |
| **TCSPC device** | A PicoQuant MultiHarp 150/160, PicoHarp 330 or HydraHarp 500 (USB) or a Becker & Hickl SPC card (PCI), driven natively by libphacq — no vendor library. **Connect**, check the count rates, set the device up, then Start. |

**TCSPC device settings.** Once connected, the panel lists **every setting the device has**, as its
driver describes it: the sync (divider, trigger level and edge or CFD, offset, dead time), each input
on its own fold (level, edge, offset, dead time, enabled), timing (binning, histogram offset,
overflow), markers and outputs — for a B&H card its CFD, sync, TAC, timers and FIFO mode. An edit
reaches the device at once (between runs); a value the device refuses is named in the status line
and the panel shows the device's values again. The values are part of the settings file.

**Sample & instrument realism** (simulator only, folded) sets how real the simulated measurement
looks. *Realistic* (the default) adds what a confocal smFRET measurement shows: donor-only and
acceptor-only molecules, aggregates, bleaching and blinking, γ ≠ 1, leakage α and direct excitation
δ, background, scatter, afterpulses, an instrument response with timing jitter, per-state lifetimes,
detector dead time, brightness spread and slow drift. *Ideal* switches all of it off. Runs with the
same *Seed* are identical.

## Laser

**Connect** opens the laser driver — a PicoQuant Sepia II through libphacq when one is connected,
else a simulated laser (the status line's tooltip says why Sepia II is not available). Connecting
switches every output off (the Sepia's **Soft lock**).

A **Sepia II** shows its own controls, which act at once: **Soft lock** (on: every output is off),
and per laser head **Pulsed** (off: continuous wave), **Repetition rate** (80 MHz / 2ⁿ from the
head's own oscillator, or an external trigger edge) and **Intensity** (per mille). An oscillator
module (SOM 828 sequencer) is not driven yet.

The **simulated laser** has a **Program** instead (head on/off, intensity, pulsed; the oscillator
*Divider*; the *Sequencer*'s pulses, outputs and sync per output) that reaches it only with
**Apply**; light needs **Emission on** after that, and any edit switches the outputs off until the
next Apply. One laser button: red **Laser off** while the laser emits (always there, never fails), green **Laser on** otherwise (once a program is applied). **Laser off** stops only the laser heads: the oscillator outputs that trigger them are disabled, so a driver's pass-through sync (which may trigger another laser) stops with its head while the oscillator's sync to the TCSPC unit keeps running; **Laser on** restarts exactly those heads (*Settings → Lasers*, on by default; off, or a laser without a drivable oscillator, uses the soft lock, which also stops the sync). PhAcq's own safety stops always use the soft lock. **Start** switches the laser on (its program applied first) in every mode; the end of a run closes the excitation shutter and, in Standard, switches the laser off -- the other modes leave it on (Maintenance aligns with it between runs). Closing the window closes the laser.

**Windows from laser** turns the applied program into the Experiment setup's micro-time windows: one
window per enabled excitation, shifted by the sync offset (two give *prompt* and *delayed*: PIE).

## Settings files

One JSON document holds the device, the laser program, the experiment and the run. Settings files
enter ChiSurf through the drop like every input. **Load** reads a settings row of the workspace,
fills the form and sends it to the connected device and laser (emission stays off). **Use settings
of this measurement** recovers them from a photons row's file header; what the header did not
record is listed in the status line's tooltip, and **Use its windows** takes the windows its laser
program implies. **Save as…** writes what is set now. Every recording carries its settings document
in its header (the `ChiSurf_AcquisitionSettings` tag), so a measurement can be repeated from the file.

On start the settings for the attached hardware are loaded: the ones used last when their TCSPC
unit is attached, else the shipped profile written for the unit that is. A settings file for
another unit (another serial or model) loads without its device section -- the note says which
unit it was for -- so its thresholds never silence the unit that is attached.

## Test mode: adjust the instrument

**User mode: Instrument setup** -- beside Standard, Advanced and Calibration -- is for setting the
instrument up, as SymPhoTime's *Test*: every control Advanced shows, and a run analyses the
photons as they come and writes nothing. The decays show the last **Integration time** (Run
section; 0 = the whole test run), and in FCS the correlation is computed per integration time,
the last completed one shown while the next builds. A device setting edited during a test run --
a threshold, an edge, a channel offset, the binning -- restarts the run with it at once, so the
decays and the count rates show the new setting from a clean slate. A recording never takes an
edit while it runs; it is sent at the next Start. Standard and Advanced switch at any time, also
during a run; Instrument setup and Calibration change what a run is, so a run must end before
entering or leaving them.

The **Decays** dock draws the time after the sync in ns. **Every detector input** (on by default)
shows each input as it is, named from the setup: a polarisation-resolved setup gives GVV, GVH,
RVV, RVH (VV and VH of each colour); off, one decay per detector.
The PIE windows (GG, GR, RG, RR are detector x window) are the vertical lines.

**Settings** (Advanced) gathers the connected unit's own settings, generated from its driver:
*Sync & Inputs*, *Timing & Delays* (the binning, each step with the resolution it gives),
*Scanner & Markers*, or all of them under *TCSPC Hardware*. A SymPhoTime configuration (`.pus`)
loads through **…** like a settings file: its TCSPC set-up for the unit.

## Detector setup

**Detector setup…** (next to **Save as…**, and under **Experiment setup**) opens the detector-setup
editor on the setup the run reads: which routing channels are which detector (G, R; a
polarisation pair is two channels of one detector), and the PIE windows. With two detectors and
the prompt and delayed windows, PIE gives the four channels GG, GR, RG and RR. An edit applies to
the next run and goes into **Save as…**; the editor's own **Save** keeps the setup in the
library, where **Experiment setup** lists it as *Setup: name* and Burst Analysis finds it.

## Measurement types

The **Experiment setup** reads the Instrument setup as one measurement type (by default the one the
setup describes):

| Type | Quantities | Histograms |
|---|---|---|
| Single colour | burst size and duration | photons, duration |
| Two colour | proximity ratio | proximity ratio |
| PIE / µs-ALEX | proximity ratio, stoichiometry (with γ, β, α, δ also FRET efficiency and corrected S) | proximity ratio vs stoichiometry |
| MFD | anisotropy per colour, proximity ratio | anisotropy; proximity ratio vs donor anisotropy |
| Three-colour PIE | proximity ratios BG, BR, GR; stoichiometries BG, GR | PR(GR) vs S(GR); PR(BG) vs PR(BR) |

**Histogram** above the plots picks which one is shown; a 2-D histogram comes with both marginals.
The 2-D colour scale defaults to `log10(1 + counts)` so a bright donor-only peak does not hide
smaller populations; choose linear or logarithmic intensity and a colormap, or enter a maximum
count to cap the display (0 uses the full range). This changes only the display, not the data
or the linear marginal distributions.

## Excitation windows: checked against the data

The setup's windows are micro-time channels of the resolution the setup declares (*Microtime res.*
in the setup editor); a setup made on another TCSPC or binning has them **converted** to this
device's channels when the run starts (the setup summary says so).

During a run Record finds the excitation pulses in the live decays (after 5000 photons, and again
whenever the count has doubled) and holds the windows against them. When they do not match -- a
window outside the range, a pulse in no window, a boundary inside a pulse, two pulses in one
window -- a warning appears under **Experiment setup** with **Update windows** (the next run uses
the detected ones; this run is recorded whole and can be re-analysed) and **Keep** (asked again
only when the decays show another pulse pattern). Nothing changes silently and the run goes on.
One pulse only is an info line: a donor-only sample or not PIE, windows not checked. The detectors'
micro-time gates are converted and checked with the windows (a gate that hides a pulse is
offered opened to the whole range). A **µs-ALEX** run is checked on its first photons' macro
times: the alternation period and the laser windows; *Update windows* takes both. Where the
source cannot provide macro times the line reads *ALEX windows not checked live; checked when the
run is analysed*.

**From a measurement…** takes the windows of an earlier FRET measurement of the workspace: its
pulses are detected and shown against the current windows, and taken (converted to this device's
channels) when you press *Use detected windows*. Method:
[Excitation windows](/concepts/excitation_windows.md); workflow:
[Detecting and checking excitation windows](/guides/115_excitation_windows.md).

## What is computed, live

1. Every photon is counted in its streams: each detector, and each detector in each excitation window
   (PIE: prompt green = DD, prompt red = DA, delayed red = AA).
2. Bursts are found by the search chosen under **Burst search** (Settings, *Burst search & analysis*):
   **Max-tree** (default; each burst at its own level above the local background, at least *minimum
   photons* and *minimum significance*), **Bayesian blocks**, **CUSUM**, or the **Sliding window** —
   *window photons* within *window time*, at least *minimum photons*. They are the searches of
   [Burst Selection](/guides/index.md). Re-analysing the recording with the sliding window gives the
   same bursts; the others see the stream in blocks of 0.5 s (a burst shows about 0.75 s after it was
   measured), and a search of the whole file gives nearly, not exactly, the same bursts.
3. The quantities of the type, as the batch analysis computes them — e.g. proximity ratio
   DA / (DD + DA) and stoichiometry (DD + DA) / (DD + DA + AA); with γ, β, α, δ in the setup also the
   accurate-FRET efficiency and stoichiometry ([Hellenkamp et al. 2018](https://doi.org/10.1038/s41592-018-0085-0)).
   Background per stream is the rate of its photons outside bursts.

## Quality lights

The Quality dock has a short overall status and one compact table:
**Metric · Value · Limit · Status**. Hover a row for its explanation and
recommended action; those instructions are not repeated as paragraphs or a
Guidance column. Missing values remain **no verdict**, never a pass. The wizard's
quality-check table uses the same hover-only guidance convention.

The Count rates dock uses aligned **Channel · Rate · Unit** columns for sync,
every detector and the recorded mean when available. Hz/kHz/MHz scale automatically.
Its default height is compact rather than half of the right-hand plot region.

Every two seconds the FRET quality checker judges the bursts so far: green continue, amber read the
note, red act now (the note says what to do). Checks that do not apply to the type are grey —
stoichiometry without alternation is *not applicable*, the 2CDE filters are *not computed live* (run
the FRET checker on the recording). The verdict at stop is stored with the run.

## Where the run goes

The photons are written to `<name>.ptu` in a `<project> recordings` folder beside the project file
while measuring, so a crash leaves them on disk. On stop the run enters the Datasets workspace as a
photons dataset with its bursts as a run below it, readable by ndXplorer and every burst tool.
**Store photons** decides how: *Embed in the project* (the default) puts the photons inside the
`.cs.pto` at the next save, which the autosave makes at once; *Link* keeps only the path. The status
line says what happened; *Saved* names the file (the full path is its tooltip) and **Show file**
opens its folder.

## Video

The **Camera** dock previews a selected camera or capture card, video file, or
supported stream URL, next to the plots and in every mode -- including the
simulator, because it watches the sample, not the photons. The dock comes
forward when a connected source delivers its first frame. Enter a camera index
such as `0`, a Matrix Vision SDK device such as `mv:0`, or the path or URL, and
choose Connect. The Matrix Vision source uses the installed mvIMPACT Acquire
driver and supports monochrome frames; other capture cards can be added the
same way (one adapter, registered by address prefix). Camera indices, files and
streams go through the optional OpenCV Python package. Discover lists
operating-system video devices without opening them; the list does not
establish the OpenCV camera index. Devices are opened only when selected and
connected.

Enter a new recording path, then choose Record. A name ending in `.tif` or
`.tiff` records a multi-page TIFF: every captured frame becomes one page,
written as it arrives, needing no OpenCV anywhere. Any other name records a
video file through OpenCV at the playback frame rate, dropping or repeating
frames as needed for constant-rate playback. Stop recording finishes the file
while leaving the preview open. Each frame's host monotonic capture time is
written to an adjacent `.timestamps.csv` file, with wall-clock and monotonic
anchors. Video runs independently of photon acquisition and is not
automatically embedded in the project. The sidecar records the active photon PTU
path and changes of photon run during video recording. Neither an existing
recording nor an existing sidecar is overwritten. If a device driver blocks
indefinitely while reading, stopping the recording still finalizes the output,
but the source cannot reconnect until that read returns. A capture gap longer
than 30 seconds stops recording with an error instead of an unbounded number of
repeated frames. Closing Record waits up to two seconds for video finalization;
if it is still pending the output may be incomplete.

## Live lifetimes

PhotonMLE is the live burst lifetime method when the instrument setup contains
measured calibration patterns. Until those patterns are supplied, the status
shows that calibration is needed and no fitted lifetime is reported. In a
setup JSON, `photon_mle` maps detector names to PhotonMLE configurations; each
configuration supplies the measured `irf` and `background` arrays in VV/VH
order and the laser `period` in ns. The detector's G, l1 and l2 and the
device's micro-time resolution are used unless explicitly provided in that
configuration. The setup editor's JSON tool can store this mapping with the
detector setup. The IRF bin width must match the device's micro-time resolution
times the configured binning; mismatches are rejected. A zero-background assumption must be supplied explicitly as a
zero array. PhotonMLE fits run in the bounded analysis worker; if analysis
cannot keep up, recording continues and the analysis gap is reported.

The optional duration likelihood additionally needs an independently measured
`background_rate_khz`. Its fixed-count Poisson assumption has not been
validated for real burst-search selection; online detector gates are currently
unsupported for this option. It is off unless explicitly configured.

## Learn more

- Theory: [Streaming analysis: computing on photons that have not arrived yet](/concepts/live_streaming_analysis.md)
- Guide: [Live acquisition: watching a measurement while it happens](/guides/65_live_acquisition.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `acq` |
| Menu path | Tools → Views → **Acquisition** |
| Categories | Tools, Views, Acquisition |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `acq` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Decay

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Curve 0 | `decay_show0` | bool |  |  | Draw decay window 0. |
| Curve 1 | `decay_show1` | bool |  |  | Draw decay window 1. |
| Curve 2 | `decay_show2` | bool |  |  | Draw decay window 2. |
| Curve 3 | `decay_show3` | bool |  |  | Draw decay window 3. |
| Log Y scale | `decay_log_y` | bool |  |  | Logarithmic counts axis; empty bins are not drawn. |
| Update every (snapshots) | `decay_every` | int |  | 1 … 1000 (step 1) | Redraw this plot only on every N-th published snapshot (a snapshot is one data chunk batch); raise it to spare the CPU on fast streams. |

### Correlation

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Curve 0 channel A | `corr_a0` | int |  | -1 … 4095 (step 1) | Routing channel of the first side; -1 means every photon. Applied when the acquisition starts. |
| channel B | `corr_b0` | int |  | -1 … 4095 (step 1) | Routing channel of the second side; equal to A gives the autocorrelation, -1 means every photon. |
| Curve 0 | `corr_show0` | bool |  |  | Compute and draw this correlation curve. |
| Curve 1 channel A | `corr_a1` | int |  | -1 … 4095 (step 1) | Routing channel of the first side; -1 means every photon. Applied when the acquisition starts. |
| channel B | `corr_b1` | int |  | -1 … 4095 (step 1) | Routing channel of the second side; equal to A gives the autocorrelation, -1 means every photon. |
| Curve 1 | `corr_show1` | bool |  |  | Compute and draw this correlation curve. |
| Curve 2 channel A | `corr_a2` | int |  | -1 … 4095 (step 1) | Routing channel of the first side; -1 means every photon. Applied when the acquisition starts. |
| channel B | `corr_b2` | int |  | -1 … 4095 (step 1) | Routing channel of the second side; equal to A gives the autocorrelation, -1 means every photon. |
| Curve 2 | `corr_show2` | bool |  |  | Compute and draw this correlation curve. |
| Curve 3 channel A | `corr_a3` | int |  | -1 … 4095 (step 1) | Routing channel of the first side; -1 means every photon. Applied when the acquisition starts. |
| channel B | `corr_b3` | int |  | -1 … 4095 (step 1) | Routing channel of the second side; equal to A gives the autocorrelation, -1 means every photon. |
| Curve 3 | `corr_show3` | bool |  |  | Compute and draw this correlation curve. |
| Log lag axis | `corr_log_x` | bool |  |  | Logarithmic lag axis (the correlator bins are logarithmic). |
| Update every (snapshots) | `corr_every` | int |  | 1 … 1000 (step 1) | Redraw this plot only on every N-th published snapshot (a snapshot is one data chunk batch); raise it to spare the CPU on fast streams. |
| Correlations | `corr_combinations` | choice |  | choices: `corr_combination_options` | The setup's: every detector (its inputs together), the two detectors' cross-correlation and each polarisation pair's cross-correlation (parallel x perpendicular: free of afterpulsing). Every combination: also each input alone and every pair of inputs -- more curves, more CPU (each costs about as much as the photons it sees). Applies from the next run; the FCS dock picks which to show. |
| Longest lag (fraction of the run) | `corr_max_lag_fraction` | float |  | 0.01 … 0.5 (step 0.05) | The longest lag shown, as a fraction of the time measured so far. Near the run's length there are hardly any photon pairs left and G(tau) turns up -- an artefact, not the sample; a tenth of the run is the usual limit. |
| Shortest lag | `corr_min_lag_s` | choice |  | choices: `corr_min_lag_options` | The correlation's first lag: photons are binned to it before they are correlated. Below the photons' mean spacing every cascade costs a step per photon, so 1 µs makes each curve about 3x cheaper than the 40 ns macro tick (measured on the instrument PC); the default 5 µs keeps the correlation stable at 6 MHz there (45 % of a core for the setup's four curves, 1 µs: 71 %) and covers diffusion (0.1-1 ms) fully -- and below about 1 µs a detector's own curve shows its dead time and afterpulsing, not the sample. Native: for antibunching on a pair's cross-correlation. |
| Cascades | `corr_n_casc` | int |  | 5 … 40 (step 1) | Multi-tau cascades: each doubles the lag range (with 8 lags per cascade and a 40 ns macro tick, 25 reach ~10 s). |
| Lags per cascade | `corr_n_bins` | int |  | 4 … 32 (step 1) | Lags per cascade: the curve's resolution (more: smoother, slower). |
| Keep the correlations with the recording | `corr_save` | bool |  |  | An integrated run (not Instrument setup) writes its correlation functions -- every curve computed -- beside the recording: &lt;recording>.correlations.json (also when the photons go into the project's .cs.pto). |

### Count rate

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Curve 0 channel | `rate_ch0` | int |  | -1 … 4095 (step 1) | Routing channel whose count rate is drawn; -1 draws the sum over all channels. |
| Curve 0 | `rate_show0` | bool |  |  | Draw count-rate curve 0. |
| Curve 1 channel | `rate_ch1` | int |  | -1 … 4095 (step 1) | Routing channel whose count rate is drawn; -1 draws the sum over all channels. |
| Curve 1 | `rate_show1` | bool |  |  | Draw count-rate curve 1. |
| Curve 2 channel | `rate_ch2` | int |  | -1 … 4095 (step 1) | Routing channel whose count rate is drawn; -1 draws the sum over all channels. |
| Curve 2 | `rate_show2` | bool |  |  | Draw count-rate curve 2. |
| Curve 3 channel | `rate_ch3` | int |  | -1 … 4095 (step 1) | Routing channel whose count rate is drawn; -1 draws the sum over all channels. |
| Curve 3 | `rate_show3` | bool |  |  | Draw count-rate curve 3. |
| All channels | `rate_all_show` | bool |  |  | Draw the sum over all windows. |
| Log Y scale | `rate_log_y` | bool |  |  | Logarithmic rate axis. |
| Rolling window | `rate_rolling` | bool |  |  | Show only the most recent points; off shows the whole retained history. |
| Window size (points) | `rate_window` | int |  | 10 … 10000 (step 1) | Number of most recent count-rate points kept in the rolling window. |
| Binning (points per bin) | `rate_binning` | int |  | 1 … 100 (step 1) | Average this many consecutive points into one; the bin count shown is the window size divided by this. |
| Update every (snapshots) | `rate_every` | int |  | 1 … 1000 (step 1) | Redraw this plot only on every N-th published snapshot (a snapshot is one data chunk batch); raise it to spare the CPU on fast streams. |

### MCS

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Bin width (ms) | `mcs_bin_width_ms` | float |  | 0.1 … 100.0 (step 0.1) | Width of one MCS intensity bin. Applied when the acquisition starts. |
| Rollaround (s) | `mcs_rollaround_s` | float |  | 0.01 … 100.0 (step 0.1) | Length of the displayed MCS window; older bins are dropped, which bounds memory. Applied when the acquisition starts. |
| Update every (snapshots) | `mcs_every` | int |  | 1 … 100 (step 1) | Redraw this plot only on every N-th published snapshot (a snapshot is one data chunk batch); raise it to spare the CPU on fast streams. |
| Manual Y range | `mcs_manual_y` | bool |  |  | Fix the counts axis to the limits below instead of fitting the data. |
| Y min | `mcs_y_min` | float |  | -1000000.0 … 1000000.0 (step 1.0) | Lower counts limit used with Manual Y range. |
| Y max | `mcs_y_max` | float |  | -1000000.0 … 1000000.0 (step 1.0) | Upper counts limit used with Manual Y range. |

### Macrotime

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Show macrotime plot | `macro_show` | bool |  |  | Draw the macrotime plot. |
| Plot type | `macro_type` | choice |  | choices: dt, absolute | dt plots the inter-photon time against time; absolute plots the photon time stamps against photon index. |
| Update every (snapshots) | `macro_every` | int |  | 1 … 1000 (step 1) | Redraw this plot only on every N-th published snapshot (a snapshot is one data chunk batch); raise it to spare the CPU on fast streams. |

### General

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Laser / color | `laser_name` | choice |  | choices: `laser_options` | The laser whose average power you are measuring. Only connected heads need calibration. |
| Diode value | `raw` | float |  | 0 … 1000000000 | Diode reading automatically sampled from connected diode. |
| Objective power (µW) | `uw` | float |  | 0 … 1000000 | Enter the simultaneous objective power reading from your calibrated external meter. |
| Species | `species` | int |  | 1 … 999 | Which species' decay is being edited. Switching keeps each species' edits; OK writes them all back. |
| Decay pattern file | `pattern_path` | str |  |  | Measured or saved decay pattern (.npy or text) that replaces the lifetimes for this species; empty = use the lifetimes. |
| Gaussian FWHM (ns) | `irf_fwhm_ns` | float |  | 0.0 … 1000.0 | Full width at half maximum of the Gaussian instrument response shared by all species; 0 = no IRF convolution. |
| Source | `address` | str |  |  | Camera index, Matrix Vision device, video file, or supported stream URL. Connect opens the selected source. |
| Preview gain | `display_gain` | float |  | 0.1 … 20.0 (step 0.1) | Brighten the live preview to inspect dim backreflection. Recorded image data is unchanged. |
| Recording file | `output` | str |  |  | New file for recorded frames. A name ending in .tif or .tiff records a multi-page TIFF: every captured frame becomes one page, needing no OpenCV. Any other name records a video file through the optional OpenCV package. Existing files are never overwritten; frame timestamps are saved alongside. |
| AVI FPS | `fps` | float |  | 0.1 … 240.0 (step 1.0) | Playback frame rate of an AVI or other video-file recording. A TIFF recording stores every captured frame with its own capture time, so this does not apply to it. |

### Settings

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| From | `settings_address` | choice |  | choices: `settings_options` | A settings file (⚙), a profile (★) or a measurement (⏱) of the workspace. Choosing a settings file or profile loads it at once: it connects the device and the laser it names and applies its settings (the laser's emission stays off). Settings files enter ChiSurf through the drop, like every input. |

### Source

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Source | `source_kind` | choice |  | choices: `source_options` | Where the photons come from: the simulator (a MultiHarp measuring a PIE smFRET sample with a known answer — its records go through the same device path as a real measurement), a photon stream from the Datasets workspace played back at measurement speed, or a PicoQuant device connected over USB. |
| Seed | `sim_seed` | int |  | 0 … 2147483647 (step 1) | Seeds diffusion and emission, so a run is reproducible. |
| Photon stream | `replay_address` | choice |  | choices: `photon_options` | A photons dataset of the Datasets workspace, played back at measurement speed. Drop the file on the ChiSurf window to add it. |
| Speed | `speed` | float |  | 0.1 … 100.0 (step 1.0) | How fast simulated or replayed photons arrive: 1 is the pace of the real measurement, 10 ten times faster. |

### Simulated molecules

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Excitation | `sim_scheme` | choice |  | choices: `scheme_options` | How the simulated sample is excited: PIE (a green and a red pulse per period, so stoichiometry is measured) or two colour (the green laser only). |
| Population 1: E | `sim_e_low` | float |  | 0.0 … 1.0 (step 0.05) | FRET efficiency of the first simulated population. Each molecule carries donor and acceptor; its photons are split between G\|G and R\|G by this E. |
| Population 2: E | `sim_e_high` | float |  | 0.0 … 1.0 (step 0.05) | FRET efficiency of the second simulated population. |
| Stoichiometry S | `sim_s` | float |  | 0.1 … 0.9 (step 0.05) | Stoichiometry of both populations: the share of donor-excited photons in all photons of a molecule (0.5 = equally bright under both lasers). |
| Concentration | `sim_concentration` | float |  | 0.1 … 20.0 (step 0.5) | Molecules of each population in the simulation box. Higher means more bursts per second, and more coincident molecules. |

### Simulated FCS sample

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Molecules in focus N | `fcs_n` | float |  | 0.05 … 200.0 (step 0.5) | Mean number of molecules in the focal volume (the inverse amplitude of the correlation curve). |
| D (µm²/s) | `fcs_d_um2_per_s` | float |  | 1.0 … 1000.0 (step 10.0) | Diffusion coefficient of the dye; with the simulated focus it sets the diffusion time. |
| Brightness (kHz) | `fcs_brightness_khz` | float |  | 1.0 … 2000.0 (step 10.0) | Photons per millisecond of one molecule at the focus centre. |

### Sample & instrument realism

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Preset | `realism_preset` | choice |  | choices: `realism_options` | Realistic: what a confocal smFRET measurement shows (donor-/acceptor-only molecules, bleaching, blinking, crosstalk, background, IRF, dead time). Ideal: everything off — the clean stream for teaching and exact tests. Editing a value makes it Custom. |
| Donor-only | `real_donor_only_fraction` | float |  | 0 … 1 (step 0.05) | Fraction of molecules without an active acceptor: an island at stoichiometry ≈ 1 and E ≈ 0. |
| Acceptor-only | `real_acceptor_only_fraction` | float |  | 0 … 1 (step 0.05) | Fraction of molecules without a donor: an island at stoichiometry ≈ 0. |
| Aggregates | `real_aggregate_fraction` | float |  | 0 … 0.1 (step 0.002) | Fraction of bright, slowly diffusing particles: rare bright spikes and long bursts. |
| Brightness spread | `real_brightness_cv` | float |  | 0 … 1 (step 0.05) | Molecule-to-molecule brightness spread (coefficient of variation): broadens burst sizes and the clusters. |
| Diffusion (µm²/s) | `real_diffusion_um2_per_s` | float |  | 1 … 1000 (step 10) | Translational diffusion coefficient; with the focus it sets the burst duration (80 µm²/s ≈ a 30 kDa protein). |
| γ | `real_gamma` | float |  | 0.1 … 5 (step 0.05) | Detection-efficiency × quantum-yield ratio of acceptor to donor. γ ≠ 1 shifts raw E; the corrected E uses it. |
| α (leakage) | `real_alpha` | float |  | 0 … 0.5 (step 0.01) | Donor emission leaking into R\|G: raises raw E, most visibly for donor-only molecules. |
| δ (direct exc.) | `real_delta` | float |  | 0 … 0.5 (step 0.01) | Direct excitation of the acceptor by the donor laser (relative to its own laser): raises raw E. |
| Donor lifetime (ns) | `real_tau_donor_ns` | float |  | 0.5 … 10 (step 0.1) | Donor lifetime without FRET; a FRET population decays with τ_D (1 − E). |
| Acceptor lifetime (ns) | `real_tau_acceptor_ns` | float |  | 0.5 … 10 (step 0.1) | Acceptor lifetime: decay of the directly excited acceptor and the delay of sensitised emission. |
| IRF FWHM (ns) | `real_irf_fwhm_ns` | float |  | 0 … 2 (step 0.05) | Instrument response width, with a small exponential tail and per-detector timing jitter. |
| Background donor (kHz) | `real_background_donor_khz` | float |  | 0 … 20 (step 0.1) | Bg_G\|G: uncorrelated background of G\|G (dark counts, ambient light), flat in micro time. |
| Background acceptor (kHz) | `real_background_acceptor_khz` | float |  | 0 … 20 (step 0.1) | Bg_R\|G: uncorrelated background of R\|G. |
| Scatter (kHz) | `real_scatter_donor_khz` | float |  | 0 … 20 (step 0.1) | Scattered and Raman light of the donor laser on G\|G: prompt window, instrument response only. |
| Afterpulsing | `real_afterpulse_probability` | float |  | 0 … 0.1 (step 0.001) | Probability that a detection repeats on the same detector shortly after (detector afterpulsing). |
| Dead time (ns) | `real_dead_time_ns` | float |  | 0 … 500 (step 5) | Detector dead time: a photon arriving within it after another is lost (count-rate saturation). |
| Acceptor bleaching (/ms) | `real_acceptor_bleach_per_ms` | float |  | 0 … 5 (step 0.01) | Acceptor photobleaching rate at the focus centre: bursts end as donor only — tails towards high S and low E. |
| Donor bleaching (/ms) | `real_donor_bleach_per_ms` | float |  | 0 … 5 (step 0.01) | Donor photobleaching rate at the focus centre: bursts end as acceptor only — tails towards low S. |
| Acceptor blinking (/ms) | `real_acceptor_blink_per_ms` | float |  | 0 … 20 (step 0.05) | Rate into the acceptor's dark state (it returns after ~0.2 ms): FRET drops for a while within a burst. |
| Drift (per min) | `real_drift_per_minute` | float |  | -0.5 … 0.5 (step 0.01) | Slow relative intensity change per minute (focus, laser power, evaporation). |

### TCSPC device

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Device | `device_index` | choice |  | choices: `device_options` | The TCSPC devices connected (PicoQuant MultiHarp, PicoHarp 330, HydraHarp 500 over USB; Becker & Hickl SPC cards over PCI), driven natively by libphacq. Connect opens and initialises it (PicoQuant: T3 mode, B&H: FIFO mode). |

### Laser

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Laser | `laser_kind` | choice |  | choices: `laser_options` | Auto uses the Sepia II driver when its library is installed, else the simulated laser. Why Sepia II is not available is shown on the status line. |

### Program

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Base oscillator | `laser_base` | choice |  | choices: `laser_base_options` | The oscillator's base frequency (the laser's own list: the Sepia II's SOM 828 offers internal oscillators, and external triggers in its settings below). Divided by the Divider it gives the repetition rate. |
| Divider | `laser_divider` | int |  | 1 … 65535 (step 1) | The oscillator's base frequency is divided by this to give the pulse rate the sequencer distributes. |

### Experiment setup

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Instrument setup | `setup_address` | choice |  | choices: `setup_options` | Which detector is donor and which acceptor, and the excitation windows: a setup row of the Datasets workspace (drop a detector setup JSON on the window), or the default for the measurement type — routing channel 0 donor, 1 acceptor; PIE splits the laser period into prompt and delay halves. A setup with gamma, beta, alpha and delta gives corrected FRET efficiency and stoichiometry. |
| Measurement type | `preset` | choice |  | choices: `preset_options` | How the setup is read: single colour, two colour, PIE, µs-ALEX, MFD or three-colour PIE. 'From the setup' takes the type the setup describes. The type decides the quantities (proximity ratio, stoichiometry, anisotropy), the live histograms and which quality checks apply. |
| Alternation period (µs) | `alex_period_us` | float |  | 1.0 … 10000.0 (step 10.0) | µs-ALEX only: the laser alternation period; the first half excites the donor, the second the acceptor. |
| Burst search | `burst_algorithm` | choice |  | choices: `burst_algorithm_options` | How bursts are found. Max-tree (recommended) needs no rate threshold: each burst is found at its own level above the local background, dim and bright ones alike. Bayesian blocks places the edges most exactly but costs the most time above 100 kHz. Sliding window is the fixed rate threshold, without delay. CUSUM tests a burst rate against the background rate. All but the sliding window show a burst about 0.75 s after it was measured. Changing the search during a run starts its burst table over; the recording keeps every photon. |
| Minimum photons | `min_photons` | int |  | 5 … 10000 (step 5) | A burst needs at least this many photons (L). |
| Minimum significance (σ) | `burst_significance` | float |  | 0.0 … 50.0 (step 0.5) | How far a burst's photons must exceed the local background, in standard deviations of the background. Lower finds dimmer bursts and more background clumps. |
| Window photons | `window_photons` | int |  | 2 … 1000 (step 1) | The sliding window: this many consecutive photons (m) ... |
| Window time (ms) | `window_time_ms` | float |  | 0.01 … 100.0 (step 0.05) | ... arriving within this time (T) belong to a burst. The same criterion as Burst Selection's sliding-window search, so the run can be re-analysed offline with identical bursts. |
| smFRET limit (kHz) | `burst_max_rate_khz` | float |  | 0.0 … 100000.0 (step 50.0) | Above this detected count rate (all detectors) the sample is too bright for single molecules: the live burst selection pauses -- the costliest part of the analysis, so the window stays responsive -- and only the trace (coarser bins), FCS, decays and count rates go on; it resumes below 80 %. The recording keeps every photon. 0: never pause. |

### Running trace

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Span (s) | `trace_window_s` | float |  | 0.01 … 600.0 (step 0.5) | How many seconds the running trace shows: the most recent ones, scrolling. Default 1 s. |
| Bin (ms) | `trace_bin_ms` | float |  | 0.01 … 1000.0 (step 0.5) | Bin width of the running trace. Default 1 ms (bursts last a few ms). |
| Fill the curves | `trace_fill` | bool |  |  | Fill each curve down to the baseline. Off (the default): the lines alone. A log y axis (right-click the axis: Log Scale) draws every stream upward, without fill. |

### Raster

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Pixels x | `scan_pixels_x` | int |  | 1 … 4096 (step 8) | Pixels per line. |
| Pixels y | `scan_pixels_y` | int |  | 1 … 4096 (step 8) | Lines per frame. |
| Width (µm) | `scan_area_x_um` | float |  | 0.01 … 1000.0 (step 1.0) | The scanned width; a pixel is width / pixels wide. |
| Height (µm) | `scan_area_y_um` | float |  | 0.01 … 1000.0 (step 1.0) | The scanned height. |
| X start (µm) | `scan_x0_um` | float |  | 0.0 … 100.0 (step 1.0) | The image's corner on the fast axis, in stage coordinates (the MT200's E-725 travels 0–100 µm; SymPhoTime starts its images at 10 µm). Picked points are stage coordinates too. |
| Y start (µm) | `scan_y0_um` | float |  | 0.0 … 100.0 (step 1.0) | The image's corner on the slow axis, in stage coordinates. |
| Dwell (ms) | `scan_dwell_ms` | float |  | 0.001 … 100.0 (step 0.01) | Time on one pixel. A line takes pixels x dwell; the line rate follows. |
| Frames | `scan_frames` | int |  | 1 … 10000 (step 1) | Frames per plane; their photons add up in the live image. |
| Bidirectional | `scan_bidirectional` | bool |  |  | Odd lines are scanned right to left (faster; needs a well-aligned scanner). |
| Z planes | `scan_z_planes` | int |  | 1 … 1000 (step 1) | Planes of a z stack (1: one plane). |
| Z step (µm) | `scan_z_step_um` | float |  | 0.01 … 100.0 (step 0.1) | Distance between the planes of a z stack. |

### Simulated sample

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Sample | `img_sample` | choice |  | choices: `img_sample_options` | What the simulated scan sees: beads (a few emitters each) on the dim outline of a cell, or single molecules on a clean coverslip (a few spots hold two molecules, which bleach in two steps) -- the sample to try picking and point measurements on. |
| Spots | `img_beads` | int |  | 0 … 500 (step 1) | Bright spots in the field: beads, or molecules (single, a few pairs); half of them with each lifetime. |
| τ₁ (ns) | `img_tau_1_ns` | float |  | 0.05 … 20.0 (step 0.1) | Lifetime of the first bead kind (mostly on detector 0). |
| τ₂ (ns) | `img_tau_2_ns` | float |  | 0.05 … 20.0 (step 0.1) | Lifetime of the second bead kind (mostly on detector 1). |
| Brightness | `img_brightness` | float |  | 0.1 … 10000.0 (step 5.0) | Photon rate of one emitter at the focus centre (a bead is a few emitters). Too bright piles up: watch the Pile-up light. |
| Bleaching (s) | `img_bleach_s` | float |  | 0.0 … 600.0 (step 0.5) | Mean time a simulated molecule shines under the parked focus of a point measurement before it bleaches (each molecule on its own; 0 never bleaches). |

### Scanner

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Address | `scanner_address` | str |  |  | What Connect opens without a settings file: empty for the first E-725 on USB, a USB serial, tcp:&lt;host> over the network, sim: the simulator. |

### Run

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Stop after | `stop_after` | bool |  |  | Off (default): measure until Stop or the backend's advertised single-acquisition limit. On: stop after Duration. The connected backend's limit is reported below; a finite hardware timer is never called unlimited. |
| Duration (s) | `duration_s` | float |  | 0.0 … 86400.0 (step 10.0) | The run's length with Stop after ticked (s); 0 with the tick means no limit. Without the tick nothing stops the run but your Stop. |
| Integration time (s) | `test_window_s` | float |  | 0.0 … 3600.0 (step 0.5) | Test mode (user mode Test, for setting up the instrument; nothing is written): the decays show the photons of the last this many seconds, as SymPhoTime's test integration time; 0 shows the whole test run. A device setting edited during a test run (a threshold, an edge, a channel offset, the binning) restarts the run with it at once. |
| Name | `run_name` | str |  |  | The recording's name: its file in the project's recordings folder and its row in Datasets. |
| Store photons | `recording_store` | choice |  | choices: `store_options` | Separate PTU file (default): the photons stay their own .ptu file on disk and the project links its path and checksum -- the recording survives a crashed project file and the archive picks it up. Embed: a copy is stored inside the project's .cs.pto when the run stops. Written beside the project while measuring, so a crash leaves the photons on disk. |

### Session

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Operator | `operator_name` | choice |  | choices: `operator_options` | Who measured: pick from the operators this instrument knows, or type a new name (it is kept for next time). In every recording's header (the archive's transfer reads it). Standard mode measures nothing without one. |
| Project | `project_name` | choice |  | choices: `project_options` | The project the session belongs to: pick one, or type a new one (it is kept). In every recording's header. |
| Sample | `sample_name` | str |  |  | What is on the microscope, in every recording's header. |
| Experiment type | `experiment_type` | str |  |  | Free text (e.g. PIE smFRET), in every recording's header. |
| Dyes | `dye_names` | str |  |  | The dyes in the sample (e.g. Atto488+Atto647N), in every recording's header. |

### Histogram

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Histogram | `plot_choice` | choice |  | choices: `plot_options` | Which of the measurement type's histograms to show: E–S (with its marginals) for PIE and ALEX, the proximity ratio for two colour, anisotropy and proximity ratio for MFD, burst size and duration for a single colour. |

### Image

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Map | `image_map` | choice |  | choices: `image_map_options` | Which map: intensity (all detectors), mean arrival time (fast FLIM), a single detector, or a micro-time window (PIE). |

### Points

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Click adds a point | `pick_on_click` | bool |  |  | A click on the image (not a drag, which pans it) adds a point there; its position is the stage coordinate under the pointer. |

### Auto-pick

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Max molecules | `autopick_max` | int |  | 0 … 1000 (step 1) | Take at most this many molecules, brightest first (0: every one found). |
| Min photons | `autopick_min` | float |  | 0.0 … 1000000000.0 (step 10.0) | A spot needs at least this many photons in the image (its summed intensity) to be taken. |
| Max photons | `autopick_max_brightness` | float |  | 0.0 … 1000000000.0 (step 10.0) | Spots brighter than this are left out (aggregates, beads); 0 sets no limit. |

### Measurement

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Time per point (s) | `point_time_s` | float |  | 0.1 … 3600.0 (step 1.0) | The longest a point is recorded. |
| Until bleached | `until_bleached` | bool |  |  | End a point early once its molecule has bleached: the count rate stays down near the background (the threshold is drawn in the trace). |
| Bg (kHz) | `bleach_background_kcps` | float |  | 0.0 … 10000.0 (step 0.5) | The count rate without a molecule, which the bleach rule's threshold sits above (0: the simulator's background, else none). |

### Survey

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Area | `survey_area_kind` | choice |  | choices: `survey_area_options` | The whole travel of the scanner (the E-725: 0–100 µm on both axes; read from its driver), or a custom area. |
| Tile overlap (µm) | `survey_overlap_um` | float |  | 0.0 … 100.0 (step 0.5) | How far neighbouring tiles overlap. With an overlap of at least twice the edge guard a molecule on a tile's edge is measured whole from its neighbour; a molecule measured already is never measured again. |
| Min molecules | `survey_min_molecules` | int |  | 1 … 10000 (step 1) | A tile with fewer molecules to measure is logged as empty and passed (Max molecules and Min/Max photons of Auto-pick apply per tile). |
| Stop after tiles | `survey_max_tiles` | int |  | 0 … 100000 (step 1) | End the survey after this many tiles (0: no limit). |
| Stop after molecules | `survey_max_molecules` | int |  | 0 … 1000000 (step 10) | End the survey once this many molecules have been measured (0: no limit). |
| Stop after (min) | `survey_max_minutes` | float |  | 0.0 … 100000.0 (step 10.0) | End the survey after this much time (0: no limit). |
| Scanner learning | `survey_learning` | choice |  | choices: `survey_learning_options` | The scanner learns its pattern (linearization and line triggers) before an image; that is learn_s (5 s on the MT200) per tile. All tiles of a survey have the same raster, so it can learn once: First tile only reuses everything for the next tiles; First tile, re-check line triggers (default) also re-measures the line triggers per tile in one recorded period (well under a second). Every tile learns each time, as for a single image. |
| Order | `survey_order` | choice |  | choices: `survey_order_options` | Spiral (default): the start tile, then ring after ring around it -- a coverslip is rarely flat, so the tiles nearest the focused spot come first. Serpentine: row by row, alternating direction. |
| Spiral centre | `survey_centre` | choice |  | choices: `survey_centre_options` | Where the spiral starts: where you focused -- the centre of the last image (default; the scanner parks at the stage centre after every image, so its position is not the focus) -- or the area's centre. |
| Edge guard (px) | `survey_guard_px` | int |  | 0 … 100 (step 1) | Spots closer than this to a tile's edge are left to the neighbouring tile (cut spots have biased positions and brightness). |
| Stop after empty tiles | `survey_max_empty` | int |  | 0 … 10000 (step 1) | End the survey after this many empty tiles in a row (0: never) -- a ring of empty tiles far out usually means the sample has left the focus. |
| Re-image after measuring | `survey_reimage` | bool |  |  | Image each tile again after its molecules were measured, to see what bleached (a second image dataset per tile). |

### Custom area

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| X start (µm) | `survey_x0_um` | float |  | 0.0 … 1000.0 (step 1.0) | The area's corner on the fast axis. |
| Y start (µm) | `survey_y0_um` | float |  | 0.0 … 1000.0 (step 1.0) | The area's corner on the slow axis. |
| Width (µm) | `survey_w_um` | float |  | 0.1 … 1000.0 (step 5.0) | The area's width. |
| Height (µm) | `survey_h_um` | float |  | 0.1 … 1000.0 (step 5.0) | The area's height. |

### Decays

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Burst photons only (off: total decay) | `decay_bursts_only` | bool |  |  | Off: live decay from all recorded photons. On: decay accumulated from photons in all accepted bursts, using tttrlib's burst-decay accumulator. This is not the last individual burst. Changing this view does not change the PTU or burst search. |
| Every detector input (off: per detector) | `decay_per_channel` | bool |  |  | On: the decay of every detector input as it is, named from the setup (a polarisation-resolved setup gives GVV, GVH, RVV, RVH: VV and VH of each colour). Off: one decay per detector of the setup, the sum of its inputs. The excitation windows (GG, GR, RG, RR are detector x window) are the vertical lines either way. Burst photons only always shows the detectors. |

### Count rates

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Count rates | `rates_preset` | choice |  | choices: `rates_preset_options` | Every split: the sync, each detector and its inputs, the PIE channels (excitation x detection: GG, GR, RR) and, with polarisation, per channel and polarisation. The detectors and their inputs: without the PIE channels. The unit's inputs only: the sync and each input. A preset replaces a pick in the table below. |
| Averaged over | `rate_window_s` | choice |  | choices: `rate_window_options` | The span the rates average over: the run's last seconds. Short: they follow fast changes (alignment) but scatter more; long: steadier numbers. Applies from the next run; between runs the unit's own counters are shown (about once a second). |
| Unit | `rates_unit` | choice |  | choices: `rates_unit_options` | Automatic: Hz, kHz or MHz as fits each rate. A fixed unit lines the numbers up for comparing channels. |
| Top bar | `rates_in_bar` | choice |  | choices: `rates_in_bar_options` | The rates in the top bar: the sync and the setup's inputs (the unit's counters, also between runs), the rates picked in the table above, or none. |

### Acquisition

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Mode | `excitation_mode` | choice |  | choices: CW, Pulsed | Excitation mode: CW (continuous) or Pulsed (pulsed laser; enables the micro-time / TCSPC axis). |
| Photons | `n_ph_max` | int |  | 1 … 2000000000 | Stop once this many photons are generated (fixed-COUNT mode, default 1e6; a training chunk is often ~1e5). For a fixed measurement DURATION set 'Max windows' > 0 instead (Independent-molecule mode requires that). |
| Photons/file | `n_ph_per_file` | int |  | 1 … 2000000000 | Split the streamed SPC output into files of this many photons each. |
| Output folder | `output_path` | str |  |  | Folder where SPC/photon-stream files are written. |
| Diffusion seed | `seed_diffusion` | int |  | 0 … | RNG seed for diffusion, geometry and state transitions. Fix it for reproducible traces; change it for independent replicates. |
| Emission seed | `seed_emission` | int |  | 0 … | RNG seed for emission, channel choice and background (independent of the diffusion seed). |

### Sample & brightness

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Species | `n_species` | int |  | 1 … 999 | Number of molecular / photophysical states (default 1). Brightness q, diffusion D and the N×N rate matrices are all sized by this. Use ≥2 for FRET states, species mixtures, or blinking (a bright + a dark state). |

### Geometry

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Box XY | `box_xy` | float |  | 0.001 … 1000000.0 | Lateral half-extent of the ellipsoidal simulation box (µm, default 2). Must exceed the focus by a few diffusion lengths; larger = more dilute but slower. Prefer 'Active margin' (Performance) to auto-shrink around the focus instead of a tiny box. |
| Box Z | `box_z` | float |  | 0.001 … 1000000.0 | Axial half-extent of the box (µm, default 4), usually ~2× box_xy for a prolate confocal volume. |
| Focus w0 (µm) | `focus_w0` | float |  | 0.001 … 1000000.0 | Excitation Gaussian 1/e² radii [w0 (lateral), z0 (axial)] in µm (default [0.3, 2.0]). Confocal: w0 ~0.2–0.4, aspect z0/w0 ~3–6. Field I ∝ exp(-2((x²+y²)/w0² + z²/z0²)). |
| Focus z0 (µm) | `focus_z0` | float |  | 0.001 … 1000000.0 | Excitation Gaussian 1/e² radii [w0 (lateral), z0 (axial)] in µm (default [0.3, 2.0]). Confocal: w0 ~0.2–0.4, aspect z0/w0 ~3–6. Field I ∝ exp(-2((x²+y²)/w0² + z²/z0²)). |
| Step | `dt` | float |  | 1e-06 … 1000000.0 | Diffusion/integration window in the macro-time unit (ms ⇒ 0.001 = 1 µs; default 0.01). Sets the diffusion resolution — do NOT enlarge it for speed (it is sub-stepped internally, so it won't help; use the Performance knobs instead). |

### Microtime

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| TAC channels | `n_tac_channels` | int |  | 1 … 1000000 | Number of micro-time (TCSPC/TAC) channels on the fluorescence-decay axis (default 4096; match the instrument, typically 1024–4096). N_tac × tac_dt should span one laser period. |
| TAC dt | `tac_dt` | float |  | 1e-06 … 1000000.0 | Micro-time channel width in NANOSECONDS (the TAC/TCSPC resolution; default ≈0.004 ns). Separate ns axis from the macro-time. |
| Laser period | `laser_period` | float |  | 1e-06 … 1000000.0 | Pulsed-excitation repetition period in NANOSECONDS (default 13.596 ≈ 73.5 MHz). Micro-times wrap modulo this. Only relevant in Pulsed mode. |

### Performance

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Coasting | `per_molecule_skip` | bool |  |  | Coasting: a molecule far from BOTH the focus and the box surface skips its per-window diffusion/emission and is caught up EXACTLY on wake. Large speedup for dilute samples and statistically exact (±0.1%) — safe to leave on for FCS/smFRET. No effect during a scan. |
| Two-step field lookup | `fast_grid_bbox` | bool |  |  | Reject far-from-focus field queries with a cheap 6-comparison bounding-box test before the trilinear interpolation. Drops the sub-threshold field tail — a small, statistically unbiased approximation. Safe to leave on; biggest help with large voxel grids. |
| Independent molecules | `independent_molecules` | bool |  |  | Simulate each molecule's WHOLE timeline independently (coasting far, fine-stepping near the focus) and merge the streams — embarrassingly parallel across molecules (combine with worker threads). REQUIRES 'Max windows' > 0 (fixed duration) and IGNORES N_ph_max. Big throughput win for dilute samples. |
| Analytic Gaussian focus | `analytic_excitation` | bool |  |  | Evaluate the excitation Gaussian analytically instead of sampling a voxel grid: zero construction cost and memory, and exact — but for a GAUSSIAN focus only. Leave OFF to use the general voxel grid, which supports any measured / ISM / aberrated PSF. Turn on only when the focus is a clean 3D Gaussian. |
| PSF / focus model | `psf_type` | choice |  | choices: gaussian3d, analytic_gaussian3d, gaussian_lorentzian, radial | Point-spread / molecule-detection function for the excitation focus. 'gaussian3d' = separable 3D Gaussian (waists [w0, z0]); 'analytic_gaussian3d' = same Gaussian evaluated grid-free (zero build cost, exact, Gaussian only — equivalent to 'Analytic Gaussian focus'); 'gaussian_lorentzian' = confocal MDF with a z-expanding waist w(z)²=w0²(1+(z/zR)²) (uses w0 and the Rayleigh range zR); 'radial' = a numeric/measured radially-symmetric PSF loaded from a file (see 'PSF file'). |
| Rayleigh range zR (µm) | `psf_zR` | float |  | 0.0 … 1000000.0 | Rayleigh range zR (µm) for the Gaussian-Lorentzian PSF: the axial distance over which the beam waist expands by √2 (w(z)²=w0²(1+(z/zR)²)). Confocal ~0.5–1.5 µm. Only used when PSF model = 'gaussian_lorentzian'. |
| PSF file (radial) | `psf_file` | str |  |  | Path to a numeric/measured radially-symmetric PSF sampled on the (r, z) half-plane: .npy (2D [nz, nr] array), .npz ('rz' + steps), or .mat (PyBroMo). Only used when PSF model = 'radial'. The PSF is filled into the voxel grid by bilinear interpolation at r=√(x²+y²). |
| PSF r step (µm) | `psf_r_step` | float |  | 0.0 … 1000000.0 | Radial (r) sample spacing of the numeric PSF file, in µm. Only used for PSF model = 'radial' when not supplied by the file itself (.npz). |
| PSF z step (µm) | `psf_z_step` | float |  | 0.0 … 1000000.0 | Axial (z) sample spacing of the numeric PSF file, in µm. Only used for PSF model = 'radial' when not supplied by the file itself (.npz). |
| Active margin (µm) | `active_margin` | float |  | 0.0 … 1000000.0 | Shrink the simulated box to the focus AABB + this margin (µm), holding concentration fixed, so molecules that never reach the focus are never simulated (open-volume only; default 0 = off, ~7× faster at ~2 µm). Exact for diffusion/FCS. WARNING for INTERNAL KINETICS: the margin must exceed √(2·D / k_min) so a molecule reaches its stationary bright/dark distribution BEFORE entering the focus — too small biases brightness (measured up to +6% for a fast ~2–3 kHz blinker at 1.5 µm). |
| Max windows | `max_windows` | int |  | 0 … 2000000000 | Fixed-DURATION stop: measurement duration = max_windows × dt (0 = unlimited, default 0). e.g. 10 min at dt = 1 µs ⇒ 6e8 windows. REQUIRED by Independent-molecule mode, which then ignores N_ph_max. |
| Coast safety | `coast_safety` | float |  | 1.0 … 1000000.0 | How conservative coasting is: a sleeper's per-step displacement std ≤ (distance-to-boundary) / coast_safety (default 3; 3–4 typical). Larger = safer but slower. Only used when Coasting is on. |
| Min coast windows | `min_coast_windows` | int |  | 1 … 1000000 | Never sleep a molecule for fewer than this many windows (default 8) — avoids coasting overhead on short gaps. Only used when Coasting is on. |
| Focus threshold | `focus_threshold` | float |  | 0.0 … 1000000.0 | Fraction of peak excitation that defines the effective-focus bounding box shared by Coasting, the two-step lookup and the Active margin (default 1e-3). Smaller ⇒ a larger, more conservative focus box. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `acq.simulation.run` | yes | Run the tttrlib Sim* photon simulator: Brownian diffusion of fluorophores through a confocal excitation focus, with N-state photophysics/FRET, rotational anisotropy and CW/pulsed emission, returning (or writing) the photon stream (macro-time window, routing channel, micro-time/TAC channel). Every parameter maps onto tttrlib's SimSystem / SimSpecies / SimGrid / SimIntegrator; this per-parameter help is the single source of truth shared by the GUI tooltips, the CLI, the Python API and this RPC method. Diffusion/rate/brightness units share one abstract MACRO-time unit (ChiSurf/BurstNet convention: milliseconds, so a rate of 1.0 = 1 kHz); the micro-time / TAC axis is a separate axis in nanoseconds. |

## Source

- Plugin package: `chisurf/plugins/core/acq/`
- Manifest: {src}`chisurf/plugins/core/acq/manifest.json`
- UI spec: {src}`chisurf/plugins/core/acq/gui/guided_alignment.view.json`
- UI spec: {src}`chisurf/plugins/core/acq/gui/live_plots.view.json`
- UI spec: {src}`chisurf/plugins/core/acq/gui/power.view.json`
- UI spec: {src}`chisurf/plugins/core/acq/gui/record.view.json`
- UI spec: {src}`chisurf/plugins/core/acq/gui/sim_decay_emtk.view.json`
- UI spec: {src}`chisurf/plugins/core/acq/gui/sim_setup_emtk.view.json`
- UI spec: {src}`chisurf/plugins/core/acq/gui/video.view.json`
