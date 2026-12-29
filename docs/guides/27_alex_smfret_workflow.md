---
type: Guide
title: A complete µs-ALEX smFRET burst-analysis workflow
description: This tutorial walks the full end-to-end pipeline for freely-diffusing single-molecule FRET with alternating-laser excitation (µs-ALEX), the way a typical analysis notebook is structured…
tags: [guides, fret, smfret, bursts]
---

# A complete µs-ALEX smFRET burst-analysis workflow

:::{admonition} Theory
:class: seealso
The burst-analysis theory behind this workflow — burst search, accurate $E$/$S$,
and the leakage/direct-excitation/$\gamma$/$\beta$ corrections — is in the
concept page {ref}`concept-smfret-bursts`.
:::

:::{admonition} In the GUI
:class: tip
**ALEX Suite** walks the same steps as a pipeline you press **Next** through —
setup, files, µs-ALEX alternation (converted on arrival), burst search,
background, accurate FRET, E–S histogram — with a simulated demo measurement to
try it on: [Coming from ALEX-Suite](66_alex_suite.md#simple-mode-drop-the-files-read-the-results).
:::

This tutorial walks the full end-to-end pipeline for freely-diffusing
single-molecule FRET with alternating-laser excitation (µs-ALEX), the way a
typical analysis notebook is structured — but using ChiSurf's
`BurstWorkflow` class, where each step is one line.

## The steps

1. **Load** the TTTR data (PTU, HT3, SPC, Photon-HDF5) and declare the detector setup.
2. **Background** — the rate of every detector from the inter-photon times between the bursts.
3. **Burst search** — a sliding window: at least *L* photons in a row, each with *m* photons
   inside the window *T*.
4. **Apparent E–S histogram** — the 2-D map of the raw ratios, where the donor-only, the
   acceptor-only and the FRET populations are told apart.
5. **Corrections** — leakage α and direct excitation δ from the donor-only and acceptor-only
   bursts, then γ and β from the FRET populations; the result is the accurate E and S.
6. **Select** the FRET population, **clean** it (photophysics, two molecules in one burst,
   bursts whose stoichiometry changes inside the burst: [SVA](../concepts/sva.md),
   [burst cleanup](../concepts/burst_cleanup.md)) and **fit** its FRET histogram with the
   [PDA histograms](120_pda_histograms.md) tool.

µs-ALEX data goes through the same steps with the alternation folded into the micro-time in
front. That is the **ALEX Suite** ([guide 66](66_alex_suite.md)); its *Simple* mode runs all of
it on the files you drop.

## In ChiSurf

**Spectroscopy → Single-Molecule → Burst Analysis** is a numbered list of steps on the left and
the tool of the open step on the right. Tick **Advanced** (above the list) to see every step:

| step | what it does |
|---|---|
| 0. Setup Selection | the detectors, micro-time windows and calibration all later steps use |
| 1. Data Selection | the measurements, and the buffer / IRF / reference files beside them |
| 2. Burst Selection | the burst search |
| 2.1 Burst Fusion (optional) | joins the pieces of one transit |
| 2.2 Burst variance | BVA, SVA and anisotropy variance ([guide 119](119_burst_variance.md)) |
| 2.3 Burst 2CDE | FRET-2CDE / ALEX-2CDE ([guide 01](01_fret_2cde.md)) |
| 3. Burst MLE | one lifetime per burst ([guide 21](21_lifetime_from_bursts.md)) |
| 3.1 Burst segmentation (H2MM) | hidden states inside the bursts ([guide 19](19_h2mm_hidden_markov.md)) |
| 3.2 Burst cleanup (optional) | removes outlier bursts ([guide 117](117_burst_sva.md)) |
| 4. More samples | the same analysis on further samples ([guide 116](116_more_samples.md)) |

*Simple* mode shows steps 0–4 without the numbered sub-steps; the variance analysis and 2CDE then
run by themselves after the search. The side tools below the list (Advanced) — Browser, Accurate FRET,
Burst FCS, Kinetics (GS), Background, IRF & Background — read the same bursts.

Each step gets what the earlier ones produced: the setup of step 0, the files of step 1 and the
bursts of step 2 (or the fused ones). The line at the bottom names all three. **Next** runs the
open step if it has something to run and moves on when it is done; **Run remaining** does that for
all steps up to the side tools; **Back** goes back without computing.

1. **0. Setup Selection**: without a stored setup, press **Choose photon files**. It leads to step 1;
   a setup is proposed from the first file you add there, and you check it back here.
   In Advanced mode you choose a stored detector setup here, or define one and **Save** it.
2. **1. Data Selection** has two tables: *Workspace data* lists the photon files of the
   Datasets workspace (a file dropped on the ChiSurf window is added), *Files of this workflow* has
   one row per role. Drag a file onto the **Measurement** row (right-click → **Add to** does the
   same); a buffer, an IRF and a reference dye go onto their rows.
3. **Next** to **2. Burst Selection**. Check the search settings and press **Next** again: it
   searches every file and moves on.

```{figure} figures/27_burst_analysis_pipeline.png
:name: fig-27-burst-analysis-pipeline
:width: 100%

Step 2 after the search on the ten BH SPC-130 files of a double-labelled DNA sample
(`burst_selection/tests/data/bh_spc132_sm_dna`; setup `G|G` 0/8, `R|G` 1/9). Search: sliding
window with L = 20, m = 10, T = 0.5 ms, max dT 0.15 ms and at least 60 photons per burst (the
`#60` in the name of the run). It finds 1130 bursts with 264 806 of the 1 791 775 photons. Top
right: count rate of the first 10 s of `m000.spc`, all photons blue, burst photons orange. Below:
proximity-ratio histogram of the bursts in the visible window.
```

The detector setup is edited in one place, step 0. The later steps show its name and an
**Edit setup…** link back there; an edit reaches every open step. A running job finishes on the
setup it started with, so run again what an edit affects.

```{figure} figures/burst_shared_setup.png
:name: fig-burst-shared-setup
:width: 100%

Step 0 of the same analysis: the reading routine, the PIE windows, the two detectors with G-factor
and mixing factors, the TAC linearisation tables and **Optical Setup…**.
```

Opening **3. Burst MLE** takes the IRF and the background from the photons outside the bursts by
itself; **1. Auto IRF/background** does it again and fits the pooled decay, **2. Fit bursts** then
fits every burst.

```{figure} figures/burst_shared_mle.png
:name: fig-burst-shared-mle
:width: 100%

Step 3 after **1. Auto IRF/background**: the model *PhotonMLE (global lifetime and anisotropy)* on
the photons of `G|G` in the bursts of the first file, VV then VH. τ = 2.07 ns
with 12.5 % background, 2I* = 0.98. The rotation time ends at its lower limit: with G = 1 and
no reference measurement, the anisotropy of this short decay is not determined.
```

The window can also be scripted, for example to hand it a detector definition:

```python
from chisurf.plugins.burst.burst_analysis.gui.native import create_app

hub = create_app()
setup = hub.ensure_child("setup")
setup.page.load_definition(your_detector_definition)
mle = hub.select("mle")  # Receives the same acquisition model, lazily.
state = hub.export_settings()
# Later: another_hub.restore_settings(state)
hub.close()
```

The same pipeline from Python is the `BurstWorkflow` class, where each step is
one line:

```python
from chisurf.plugins.burst.burst_analysis.api.workflow import BurstWorkflow, Setup

wf = BurstWorkflow.demo()                         # private MMFDB; or BurstWorkflow.connect(url, ...)
h = wf.register("m000.spc")                       # store the measurement, get its handle

setup = Setup.from_channels(**{"G|G": (0, 8), "R|G": (1, 9)}, file_type="SPC-130")
bursts = wf.select_bursts(h, setup=setup, method="burst", min_photons=20)

# further observables, one line each; donor and acceptor default to the first two detectors
bursts.two_cde()                                  # FRET-2CDE          (guide 01)
bursts.bva()                                      # burst variance     (guide 08)
wf.close()
```

On `m000.spc` of that dataset this finds 114 bursts with a mean FRET-2CDE of 12.2; 5 % of the
bursts are above the static bound of BVA, the rate a static population gives. The burst table holds
the photon count of every detector of the setup, under the name the setup gives it
(`Number of Photons (G|G)`, …).

With PIE data, give the acceptor-excitation photons a detector of their own through micro-time
windows: `Setup([Detector("G|G", (0, 8)), Detector("R|G", (1, 9), ((0, 2048),)),
Detector("R|R", (1, 9), ((2048, 4095),))])`. (The DNA files above have a single laser: there is no
acceptor excitation to separate.) The search itself uses every photon of the setup's channels; the
micro-time windows apply to the counts, BVA, 2CDE and H2MM.

The correction factors are managed by {src}`chisurf/core/fluorescence/fret/calibration.py`
(see [tutorial 14](14_multiparameter_es.md)); the background by
[tutorial 15](15_background_rates.md); and the burst search by
[tutorial 13](13_burst_identification.md). `BurstWorkflow.simulate(fret=…,
exchange_rate=…)` generates a known-ground-truth dataset to validate the
whole pipeline.

## Result

The µs-ALEX $E$–$S$ jointplot: two FRET populations at mid stoichiometry, plus
the donor-only ($S\to1$) and acceptor-only ($S\to0$) species that the
stoichiometry gate removes. The marginal histograms are the projected $E$ and
$S$ distributions.

```{figure} figures/alex_workflow.png
:name: fig-alex-workflow
:width: 90%

µs-ALEX smFRET burst analysis.
```

## See also

- The same pipeline as a guided window, in the order the ALEX-Suite program had
  it: [Coming from ALEX-Suite](66_alex_suite.md).
- `BurstWorkflow`: {src}`chisurf/plugins/burst/burst_analysis/api/workflow.py`.
- Population selection: [tutorial 28](28_selecting_fret_populations.md); histogram fitting: [tutorial 29](29_fret_histogram_fitting.md).
