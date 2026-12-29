# FCS

Compute correlation curves from photon streams: G(τ), how much more likely a second photon is at lag τ after a first
one, normalised so that uncorrelated photons give 1. The amplitude G(0) − 1 is about one over the mean number of
molecules in the focus; the lag where the curve falls is the time a molecule needs to cross it.

## What goes in

Photon files (TTTR) of a solution, best several measurements of the same sample, and a detector setup. The files
come from the Datasets workspace: drop them on the ChiSurf window, or use **File → Add data…**.

## Steps

1. **Detector setup**: the detector setup, and which detectors are the logical channels of A and B.
2. **Files & Steps**: select the photon files in the table of the workspace and press **Use selected** (ticked files
   are correlated; a folder adds the TTTR files in it). Choose whether the photon filter (3) and the merger (5) run. [Load example](chisurf:example/fcs_correlator) adds a simulated measurement whose curve falls near 0.5 ms.
   A Burst-ID (`.bst`) file switches the filter off. With several files, **Correlate files separately** correlates
   each file on its own (Splits within each file) and the merger averages the files' pieces (`<file>-<n>`); off, the
   files' photons are stacked into one stream first.
   The file table lists every file (a folder's files under it); its **Regions** column counts each file's time
   regions. Select one file to draw its count-rate trace below. With **✏ Draw** on, drag on the trace to add a time
   region, drag an edge to move it, right-click a region to remove it; only the photons inside a file's regions are
   filtered and correlated (a file without regions is used whole). **To all files** copies the regions to the other
   files.
3. **Photon / Burst Filter**: keep only the photons in bursts or under a count-rate cut, so that aggregates and
   background do not dominate the curve. The plots show what is kept; drag the blue lines to set min / max dMT.
4. **Correlator**: routing channels and micro-time windows of A and B (empty = all detectors), multi-tau **Bins per cascade** and
   **Cascades**, **Splits** (the stream is cut into pieces correlated separately: their spread is the error, an odd
   one flags a bubble or bleaching), **Method** (Laurence at the start, Wahl, Felekyan), **Use the micro times** for
   lag times below the laser period. **Correlate** adds the mean of the pieces to Datasets as `FCS · <file>`. Picking filters under **Lifetime filters** (a
   Filter Calculator export or a `.npy`/`.npz` matrix from the Datasets workspace) switches to
   lifetime-filtered (FLCS) species correlation.
5. **FCS Merger**: untick the pieces that do not belong; the mean and its standard error are saved as `.cor` or added
   to ChiSurf for fitting. Every `.cor` gets
   a settings file beside it, `<name>.cor.json`: the raw files (with checksums), their regions, the filter and
   correlator settings and the pieces merged. `python -m chisurf.plugins.fcs.fcs_correlator.provenance <name>.cor.json`
   computes the curve again from the raw photons.

## Results

A curve that starts at 1 + 1/N and falls to 1, over the lag time in ms. Judge it before you fit: it must reach 1 at long lag times and stay there, and the pieces must lie on each other within their noise.

## Problems

- The curve does not come down to 1 at long times: bleaching, drift of the laser, or aggregates passing. Leave out the pieces concerned.
- A rise below about 1 µs is no diffusion: afterpulsing of the detector. Use the cross-correlation of two detectors that see the same light.
- The amplitude is very small: too many molecules in the focus, or much background, which lowers the amplitude by the square of the signal fraction.

## The other FCS tools

**Filter Calc...** in the Correlator step opens the FCS Filter Calculator in its own window with the ticked files as
its mixed decay (the calculator keeps a mixed decay you loaded there yourself). 2D-FLCS, Lifetime-FCS Simulator,
Burst-wise FCS and the Diffusion/Volume Calculator are buttons of their own in **Spectroscopy → Correlation**, each with
its own **Help** and **Guide**.

## Learn more

- Introduction: [Introduction to fluorescence correlation spectroscopy](docs/getting_started/intro_fcs.md)
- Theory: [FCS: the correlation curve and its models](docs/concepts/fcs_correlation.md)
- Theory: [Filtered FCS (fFCS/FLCS) and 2D-FLCS](docs/concepts/filtered_fcs.md)
- Guide: [Diffusion FCS](docs/guides/09_diffusion_fcs.md)
- Guide: [FCS toolbox: from photon stream to a curve worth fitting](docs/guides/75_fcs_toolbox.md)
- Guide: [Three-photon correlation g(3)](docs/guides/06_nsfcs_second_order.md)
- Manual: [Correlator](docs/manual/correlator.md)
