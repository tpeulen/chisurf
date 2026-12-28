# Lazy Lifetime Analysis

Fit one decay with a sum of exponentials without setting anything by hand: fit range, background, shift of the instrument response and, if you want, the number of lifetimes are chosen by rules. In **VV/VH** mode the tool fits a parallel and a perpendicular decay together and gives the rotation times as well.

## Steps

1. Pick the decay and its IRF in the [Input section](chisurf:tool/lltf#workspace_input_rows), or press [Load example](chisurf:example/lltf).
2. Choose the [mode](chisurf:tool/lltf#mode) and the **Number of Lifetimes**, or let the tool find it with [Find Optimal](chisurf:tool/lltf#Find%20Optimal).
3. Press [Fit](chisurf:tool/lltf#Fit).
4. Look at the residuals in the [Results](chisurf:tool/lltf#Results): they must scatter around zero without a pattern.

## What goes in

The **Input** section lists the decay curves in the workspace: files dropped on
the ChiSurf window are read there, and *Open in…* on a Datasets row (or dragging
the row onto this tool) does the same as picking it here. Select the decay and
its IRF, then **Use selected**: the curve named *IRF* (or *prompt*) is the
instrument response, else the second one picked; a curve named *VH* fills the VH
row of a VV/VH fit. The fitted decay goes back to the workspace as a child of
the decay it was fitted to.

## What it decides for you

1. **Fit range** — from where the rise crosses `start_fraction` of the peak to
   where the counts reach `area` of the total (then back to the last channel
   with `count_threshold` counts).
2. **Background** — the mean of the last `average_window` channels, as a start.
3. **IRF shift** — a grid scan over `irf_time_shift_scan_range`, refined by the
   fit.
4. **Number of components** — only with *Find Optimal Number of Lifetimes*.

Everything except the four fitting options on the panel lives in the **Config
File**; **Edit…** opens it.

## Results

Species fractions (they sum to 1 — not intensity fractions) and lifetimes, the
IRF shift, two backgrounds and χ². No uncertainties. The results are written as
`<decay>_fit.json` and `<decay>_fit.png` to the output directory.

## VV/VH mode

- **Data → VV/VH**: the decay file is a stacked VV/VH file (one column), a
  three-column file (time, VV, VH), or the VV channel with **VH File**. One IRF
  serves both channels unless **VH IRF** is given.
- The model is VV = F (1 + (2 − 3 l1) r), VH = F (1 − (1 − 3 l2) r) / G with
  r(t) = Σ b exp(−t/ρ) (+ r∞); both channels are fitted together, sharing one
  scale, each with its own background and IRF shift.
- **G, l1, l2** come from the data when it carries them, else from the
  configuration; **Override calibration** uses the panel's. G is not fitted —
  a wrong G shows as a misfit and a wrong ρ. Measure it with the VV/VH G-Factor
  Calculator.
- **Load example** simulates a pair with a known answer (1 + 4 ns, ρ 1.5 ns,
  r0 0.35, G 1.2). On the command line: `csc lltf fit-vvvh`.
- **r(t)** shows data and fit, both reconvolved; the fit is made on the
  decays, not on this noisy curve.

## Problems

- **Change the fit range** (`start_fraction`, `area`). On the example decay a
  short component moves from 0.78 to 1.27 ns between two reasonable ranges.
- **Check the automatic number of lifetimes.** Its F test is an
  approximation (an added component sits on a parameter boundary). Read the χ²ᵣ of
  every model in the JSON (`optimal_fitting`) and decide yourself.
- **The fit assumes raw photon counts** (Noise Model `poisson`, the Poisson
  deviance). For a curve that is not counts (normalised, background-subtracted,
  averaged) choose `neyman`, which weights each channel by its own value and is
  biased at low counts: 3.0 + 4.5 ns comes back as about 2.4 + 4.1 ns, where the
  deviance gives 2.8–3.0 + 4.4–4.5 ns at 2×10⁶ photons.
- **Test it on a synthetic decay** made with your IRF, window and photon count
  (Synthetic Decay Generator, `csc synth-decay`).

## Learn more

- Introduction: [Introduction to fluorescence decays](docs/getting_started/intro_decays.md)
- Theory: [TCSPC: fluorescence-lifetime fitting](docs/concepts/tcspc_lifetime.md)
- Theory: [Fitting objectives: which statistic a fit minimises](docs/concepts/fitting_objectives.md)
- Guide: [The decay tools, Lazy Lifetime Analysis and synthetic decays](docs/guides/76_decay_analysis_tools.md)
- Guide: [Maximum-entropy decay analysis](docs/guides/62_maxent_decay.md)
