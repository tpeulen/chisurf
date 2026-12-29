# Burst Selection

Find the bursts of photons that single molecules emit while they cross the focus. Every later step of a burst analysis uses this selection.

## What goes in

Photon files (TTTR) of a diluted solution (much less than one molecule in the focus) and a detector setup. [Load example](chisurf:example/burst_selection) brings a stream with known bursts.

## Steps

1. Choose the detector setup and check the [detectors](chisurf:tool/burst_selection#detectors).
2. Choose the [search](chisurf:tool/burst_selection#algorithm_choice) and its threshold.
3. Press [Run](chisurf:tool/burst_selection#toolAction_run).
4. Look at the [count rate](chisurf:tool/burst_selection#trace): the marked bursts must be the peaks that you would mark.
5. Set the smallest [number of photons](chisurf:tool/burst_selection#min_photons) and look at the [histogram](chisurf:tool/burst_selection#histogram).
6. Go on with **Next**, or [export](chisurf:tool/burst_selection#export_cif) the bursts.

The plots show a **window of the active file**: set its **Start** and **Length**
above the plots (any tab, Simple mode too). In the Burst Analysis pipeline the
search runs **ahead**, in the background, as soon as the files, the setup and the
settings are known: a line above the search settings shows it, and **Next**
with the same settings only writes the bursts it found.

## How a burst is found

A measurement is a long timestamp stream that is mostly background. The
**sliding-window** search runs a window of *m* consecutive photons along it. A
burst opens where these *m* photons fall inside a time *T*, that is where the
local count rate exceeds *m*/*T* (default 10 photons in 0.5 ms = 20 kHz), and
closes when the rate falls back.

*m*/*T* is **one fixed threshold for the whole measurement**. Set *T* so that
*m*/*T* is several times the background rate (about six times is common), and
check it again when the background or the laser power drifts over a long
acquisition. **Max-tree (threshold-free)**, **Kalman (rate change)**, **Bayesian changepoint (BOCPD)** and
**Bayesian Blocks (optimal segmentation)** in the list **Search** have no global rate threshold; they
follow the local rate.

**Search detectors** selects the photons that drive burst detection. Check one
or several detectors; each uses its routing channels and its own PIE gate.
**All** uses the full photon stream.
The default minimum burst size is 60 photons, adjustable in the filter.

**Dual-color burst search (DCBS)** requires overlapping bursts found
independently in each checked detector. With **All** selected it uses G|G and
R|G: donor and acceptor emission under donor excitation. It uses each detector's PIE gate, including when detectors share
the same physical routing channel. The resulting burst spans retain photons
from all channels for downstream analysis. Select at least two detectors.

## The size cut comes last

**Do not put the size cut inside the search.** Search permissively (*L* = *m*)
and apply the real minimum-photon cut afterwards, on the **background-corrected**
size. A size cut applied during the search interacts with the threshold and
biases *which molecules you ever see* — dim molecules are removed preferentially,
and dim usually correlates with something you care about.

## The detector setup

The detector setup says which physical channel is donor, which is acceptor, and
which excitation period each belongs to. Nothing downstream re-checks it. A
swapped assignment produces a complete, plausible analysis with *E* reflected
about ½, and there is no fit statistic anywhere that reports it. Set it once,
against the hardware, and confirm it on a sample whose answer you know.

## Results

**Inter-photon time** — the times between photons. The background shows as a broad exponential; bursts
are the short-time excess. If there is no clear excess, the search has nothing to
find, whatever the threshold.

**Histogram**, feature *Number of Photons* — how many photons per burst. Should fall smoothly. A spike at
the minimum means the cut is doing the selecting.

**Count rate** — the intensity trace over time. This is where you see photobleaching,
a drifting focus, or an aggregate crossing.

**Micro-time decay** — the micro-time histogram of the selected photons, which is what any
lifetime fit will be run on.

**Summary** — counts and rates for the whole run.

**Runs** — the analyses stored in the file's `.pto` (one per search setting). Pick one,
then **Decay from selected bursts** pools the micro times of the bursts inside the
histogram range into one TCSPC decay, stores it beside that run and offers it to the
TCSPC fit window.

## Problems

1. **Vary the threshold by a factor of two.** A real population survives it. If
   the burst count and the histogram both move a lot, you are selecting the
   threshold, not the sample.
2. **Look at the count rate across the whole file** (move **Start**) before trusting any average over it.
3. **Check the donor-only population lands where it should** once corrections are
   applied downstream — the earliest sign that the detector setup is wrong.

On the command line: `csc burst-selection --help`.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](docs/concepts/smfret_bursts.md)
- Guide: [Photon burst identification and the burst list](docs/guides/13_burst_identification.md)
- Guide: [Selecting and comparing FRET populations](docs/guides/28_selecting_fret_populations.md)
- Guide: [Background rates](docs/guides/15_background_rates.md)
- Guide: [Working with timestamps and bursts (the data model)](docs/guides/33_timestamps_and_bursts.md)
- Guide: [Exporting burst data](docs/guides/34_exporting_burst_data.md)
