# Burst-wise FCS

Correlate only the photons of single-molecule bursts, to get the diffusion time of the molecules in a population without the solvent between the bursts.

## What goes in

- A burst run from the [Input section](chisurf:tool/burst_fcs_correlator#workspace_input_rows).
- Channel pairs: from a detector setup or a file with channel pairs, picked the same way, or entered in the table.

[Load example](chisurf:example/burst_fcs_correlator) brings simulated bursts with a known diffusion time.

## Steps

1. Pick the burst run and press **Use selected**.
2. Check the [channel pairs](chisurf:tool/burst_fcs_correlator#pairs). The same channel on both sides gives an autocorrelation, two different ones a cross-correlation.
3. Set **Padding** (ms), the time before and after each burst that is correlated too, and, if needed, the points per cascade (**FCS bins**) and the number of **Cascades**. **Fine grid** also uses the micro times, for lag times below the laser period.
4. Press [Run FCS](chisurf:tool/burst_fcs_correlator#run).
5. Click a row of the [curves](chisurf:tool/burst_fcs_correlator#curves) to see it.
6. Choose the [fit](chisurf:tool/burst_fcs_correlator#fit_mode) and drag the two lines of the [fit window](chisurf:tool/burst_fcs_correlator#fit_min_line).

## Results

- **Simple** fits one diffusing species: $G(\tau) = b + G_0 (1 + \tau/\tau_D)^{-1} (1 + \tau/(S^2\tau_D))^{-1/2}$ with the axial ratio S = 3.5 fixed. It has no term for blinking: start the fit window above the triplet time, a few µs.
- **MaxEnt** gives a distribution of diffusion times instead of one value.
- **None** shows the curve only.

Diffusion times are written to the container of the measurement. They are times, not diffusion coefficients: convert them with the size of your focus in the [Diffusion/Volume Calculator](chisurf:tool/fcs_calculator).

## Problems

- One burst has too few photons for a reliable curve. Compare the average of many bursts, not single values.
- The diffusion time grows with the padding or is close to the burst duration: the curve is cut by the length of the burst. Compare samples only with equal settings.
- The fit crosses the end of the curve or ends below 0: a burst ends when the molecule leaves the focus, so its curve falls faster than the model, and the offset $b$ is free. Read the diffusion time, not the offset, and end the fit window where the curve has reached its base.
- Bursts are selected for being long and bright. Their diffusion time is not that of all molecules in the solution.

## Learn more

- Introduction: [Introduction to fluorescence correlation spectroscopy](docs/getting_started/intro_fcs.md)
- Theory: [FCS: the correlation curve and its models](docs/concepts/fcs_correlation.md)
- Guide: [FRET-FCS](docs/guides/16_fret_fcs.md)
