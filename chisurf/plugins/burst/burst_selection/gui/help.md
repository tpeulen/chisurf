# Burst selection — deciding what a burst is

This is the step every later burst number depends on. It reads raw TTTR files,
finds the bursts, filters them, and writes a burst folder that BVA, 2CDE, MLE,
H2MM and the FRET histograms all consume. Change something here and every
downstream result changes with it.

Press **Guide** for the walk-through.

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
acquisition. **Max-tree**, **Kalman**, **Bayesian changepoint (BOCPD)** and
**Bayesian Blocks** in the same list have no global rate threshold; they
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

## The setting people get wrong

**Do not put the size cut inside the search.** Search permissively (*L* = *m*)
and apply the real minimum-photon cut afterwards, on the **background-corrected**
size. A size cut applied during the search interacts with the threshold and
biases *which molecules you ever see* — dim molecules are removed preferentially,
and dim usually correlates with something you care about.

## The channel definition

The detector setup says which physical channel is donor, which is acceptor, and
which excitation period each belongs to. Nothing downstream re-checks it. A
swapped assignment produces a complete, plausible analysis with *E* reflected
about ½, and there is no fit statistic anywhere that reports it. Set it once,
against the hardware, and confirm it on a sample whose answer you know.

## Reading the diagnostic tabs

**dT** — inter-photon times. The background shows as a broad exponential; bursts
are the short-time excess. If there is no clear excess, the search has nothing to
find and no threshold will conjure it.

**Burst length** — how many photons per burst. Should fall smoothly. A spike at
the minimum means the cut is doing the selecting.

**MCS** — the intensity trace over time. This is where you see photobleaching,
a drifting focus, or an aggregate crossing.

**Decay** — the micro-time histogram of the selected photons, which is what any
lifetime fit will be run on.

**Summary** — counts and rates for the whole run.

**Runs** — the analyses stored in the file's `.pto` (one per search setting). Pick one,
then **Decay from selected bursts** pools the micro times of the bursts inside the
histogram range into one TCSPC decay, stores it beside that run and offers it to the
TCSPC fit window.

## Before you go on

1. **Vary the threshold by a factor of two.** A real population survives it. If
   the burst count and the histogram both move a lot, you are selecting the
   threshold, not the sample.
2. **Look at MCS across the whole file** before trusting any average over it.
3. **Check the donor-only population lands where it should** once corrections are
   applied downstream — the earliest sign that the channel definition is wrong.

It also runs headless: `csc burst-selection --help`.

## Further reading

- [Single-molecule FRET: bursts, E, S and the corrections](docs/concepts/smfret_bursts.md)
- [Finding bursts, step by step](docs/guides/13_burst_identification.md)
- [Background rates](docs/guides/15_background_rates.md)
- [Timestamps and bursts](docs/guides/33_timestamps_and_bursts.md)
- [Selecting FRET populations](docs/guides/28_selecting_fret_populations.md)
- [Exporting burst data](docs/guides/34_exporting_burst_data.md)
