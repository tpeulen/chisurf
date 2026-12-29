# CHANGELOG

## [26.1a1] - not yet released

First alpha of the 26 line, for testing and not yet for analyses you publish. The summary comes
first, the single entries follow.

### Summary

**The program**

- The windows are drawn on the GPU by emtk; Qt is no longer used. Docks, ribbon and themes are the
  same in every tool.
- A new look in neutral grey, dark or light (*Settings → Themes*), with four tints and the former
  look as *Classic*. A style sheet of your own stays in use.
- All data are in one workspace. A project is one `.cs.pto` file, with undo and automatic saving;
  work that has no project yet is kept in a temporary one.
- File dialogs list name, size and date, sort and search, and keep favourite and recent folders;
  the working folder is one click away.
- Analyses are written into the `.pto` container of the measurement. Burst folders
  (`.bur`, `.bg4`, …) are the exchange with other programs: *File → Data → Formats* reads them and
  *File → Data → Burst folder export* writes them.
- A part of the tools runs in the browser.
- An AI agent (*Help → AI Agent*) works with a local or a remote model. The same functions are
  open to scripts through `csc` and to other agents through an MCP server.
- German and French translations; about one text in five is still English in both.
- ChiSurf is under the MIT licence. IMP.bff, which the installers contain, is under the
  LGPL-2.1-or-later; its notice and the way to its source are included.
- scipy, pandas, matplotlib and IPython are no longer needed.

**Analysis**

- One naming in every tool and file: detectors `G|G`, `R|G`, `R|R`, backgrounds `Bg_<detector>` in
  kHz, polarisations VV and VH, ranges `lo:hi`.
- Burst Analysis leads from the photon file to the fitted lifetimes. New or rewritten: burst
  searches (count rate, CUSUM/SPRT, Lee, dual colour), fusion, cleanup, 2CDE, variance analysis,
  maximum-likelihood lifetimes, H2MM, ebFRET, PDA histograms with rate schemes.
- Reference measurements give the G-factor, the background of the buffer, the confocal volume and
  the shifts of the response, with a report.
- Decays: joint VV/VH fits, linearisation, maximum entropy, and one estimate of the instrument
  response used by every tool.
- Correlation and imaging: 2D-FLCS, photon filters, number and brightness, Fourier ring
  correlation, maximum-likelihood lifetimes per pixel.
- Accessible volumes, docking and screening are computed by IMP.bff.
- Record measures and analyses at the same time. A project can be deposited on Zenodo.

**Numbers that differ from earlier versions**

- See *Results that change* below: FCS error bars, P(R_DA), κ² models, image correlation,
  and others.
- Polarised fits with G ≠ 1 and mixing (l1, l2 ≠ 0), and accessible volumes with the default link
  search (*Fixed* and *Changed* below).

**For scripts and clients of the server**

- The JSON-RPC server answers a failed call with a code for its kind: `NOT_FOUND` -32004,
  `INVALID_INPUT` -32005, `INVALID_STATE` -32006, `OPERATION_FAILED` -32007. The codes -32600 to
  -32603 now mean an error of the protocol only.
- `chisurf.core.fio` has moved to `chisurf.plugins.core.formats`.
- tttrlib 0.27 is required, and the IMP.bff commit named in `pixi.lock`.

**Known limits**

- *Docking & Screening* opens but cannot dock, refine, screen or score in the installed program: this needs an
  IMP.bff that is built with IMP, and the installers contain the one without. **Run** says so. For the same reason
  ProteinMC writes no RMF trajectory. How to see which one is there: guide 88, *FRET docking*.
- All others: [okf/references/known-issues.md](okf/references/known-issues.md).

### Results that change

Corrected calculations. A result computed before differs by the amount given.

- **PDA histograms made burst by burst** (the default segmentation) were mirrored since 6 August
  2026: bursts with 75 % donor photons were fitted as 25 %. Read the data again; a histogram stored
  in a project stays mirrored.
- **PDA axes S1/(S0+S1), S0/S1, E and R with time bins** were mirrored since the same day: 0.80
  for 0.20, 41 Å for 65.5 Å. The fitted distances were right.
- **Three-colour PDA with two exchanging states.** Rates came out as 285 and 380 per second for 200
  and 300, or the fit stopped early; now 204 ± 11 and 304 ± 17. With three or more states the rates
  are still too fast by some tens of percent. Fits use 11 instead of 5 integration points per
  distance and take about three times longer; saved projects keep their number.
- **Worm-like chain.** The distribution of distances lacked the factor R². For a contour length of
  100 Å and a persistence length of 30 Å the root mean square distance was 39.5 Å instead of 65 Å, and
  E at R0 = 52 Å 0.77 instead of 0.33. Old persistence lengths cannot be converted; fit again.
- **FRET models with *static κ²*** and no computed distribution (decay fits, *FRET Line Generator*) left out the
  7.6 % of the molecules with κ² below 0.01, which hardly transfer energy. This holds for development versions since
  14 September 2026. With R0 = 52 Å the efficiency was 0.839 instead of 0.828 at 30 Å and 0.641 instead of 0.637 at
  40 Å; a distance from the efficiency came out 1.4 Å too long at 25 Å, 0.6 Å at 30 Å and 0.1 Å at 45 Å. In the
  *FRET Line Generator* the static line changes most in the lifetime at short distances: 2.05 ns instead of 0.54 ns at
  20 Å for a donor of 4 ns. Repeat such fits when there are distances below 0.8 R0. *Dynamic κ²*, the default, does not
  change.
- **Decay fits with a time axis longer than the laser period** (time-tagged data are often stored so) took the light of
  the earlier pulses from the end of the axis, in all versions so far. A lifetime of 4.0 ns came out as 3.95 ns on an
  axis of 12.8 ns and as 3.35 ns on 65.5 ns, with a period of 12.5 ns; now 4.00 ns. Channels that the recording leaves
  empty after the period have to be outside the fit range. Fit such data again.
- **MaxEnt Decay without a response** assumes a pulse in the first channel. The light of that channel counted twice
  there: 1.0 and 4.5 ns came out as 1.85 and 5.28 ns, now as 1.02 and 4.53 ns. This holds for development versions since
  15 September 2026; older ones were not tested. Fit again what was fitted without a response.
- **Decays that begin in the first or second channel, without a measured response.** The decay models take a peak at the
  rise of the decay, and half of its light in the first channel was missing, in all versions with a modelled response.
  Means of 20 simulated decays (1e6 photons, 50 ps): 3.98 ns for 4.00 ns, now 3.997; 0.90 and 4.31 ns for 1.00 and
  4.50 ns, now 0.99 and 4.45, and 1.00 and 4.49 with a known background. Decays that rise later do not change. A
  modelled response is an approximation: when χ²r stays above 1, measure the response.
- **FRET: acceptor density** (development versions since August 2026). C/C0 came out too low, 0.51, 0.73 and 0.84 for 1.00
  in one, two and three dimensions (channels of 16 ps), or χ²r stayed at 6 to 25 (50 ps), and the wrong dimension could
  fit best. The efficiency is that of the fitted donor lifetimes. The amplitude n0 is a number of photons now, as in the
  lifetime models: the old value is the channel width times the new one. Fit such data again.
- **Decay fits with an equation** (*Parse-Model*) average the equation over each channel; all versions so far took it at
  the start of the channel. A stretched exponential with 0.50 and 1.00 ns came out as 0.53 and 1.17 ns with channels of
  16 ps, and as 0.58 and 1.53 ns with 50 ps. The two equations for transient quenching had no value at time 0; they work
  now. The amplitude of a single exponential changes by half a channel width over the lifetime (1.4 % for 1.5 ns and
  50 ps).
- **Fits with a parameter near its bound,** such as r0 at 0.4 or scatter at 0, could stop before the best χ² and say
  that they had converged (development versions since 14 September 2026). They can now end at a smaller χ² and other
  values.
- **Accessible volumes of NMR structures** took the atoms of all models together as obstacles (development versions since
  August 2026). Now the first model counts. In ubiquitin (1D3Z, ten models) the volumes had 25 to 70 % of their points,
  and mean distances were up to 6.8 Å off.
- **FRET tools: every field of a labelling plan counts.** The contact volume, the strip mask, the radius
  scale, the link search and the chain weighting of a position were dropped without a word. With the T4
  lysozyme example (33 distances, contact volume of 3 Å with a share of 0.55) the mean distances are 3.5 Å
  shorter on average and at most 6.3 Å, the distances from the mean efficiency 2.8 and 5.3 Å. Plans without
  such fields change by at most 0.03 Å (T4 lysozyme) or 0.08 Å (transglutaminase 2), because the backbone of
  the labelled residue is an obstacle now, as in IMP.bff and ChiMOL. With tight sites it matters more: up to
  1.2 Å for HIV reverse transcriptase. Compute distances, scores and screenings from such plans again. A
  field that no volume reads, a misspelled one for example, is named once in the log.
- **An empty accessible volume has no distance.** The distance, the efficiency and the residual of a pair
  with a buried label were 0 or -1, and `BasicAV` gave the distance from the origin of the coordinates
  (58.3 Å in one case). They are NaN now. χ² is the sum over the other pairs and says how many are missing. A
  screening lists the structures with all pairs first.
- **Burst lifetime fits with a window that starts behind the pulse.** fit23, fit24 and fit25 took the channels
  before the start as channels without light, and the lifetime grew. PhotonMLE was right.
- **Score or screen structures with IMP** (FRET plugin, `imp-score`): dyes with three radii (AV3) in a plan that
  writes no `strip_mask` were scored on a computer with several cores as if the second and third radius met no atom.
  In the HIV reverse transcriptase example the distances were up to 0.6 Å off and the score was 68.55 instead of
  70.37. Development versions since 21 August 2026; docking on mean positions was right. The installers contain the
  IMP.bff without IMP and never ran this.
- **Joint fits of VV and VH decays.** The second decay kept its old curve when a shared parameter
  moved. In the test case r0 = 0.38 came out as 0.26 with a χ²r of 1.70; now 0.372 ± 0.009 and 1.08.
- **Decay fits with a buffer curve measured for another time than the sample:** 4.38 ns for 4.00 ns
  with 300 s against 100 s. The curve is scaled by the measurement times now.
- **Groups of decays.** A global fit used only the shown curve of a group, and an added component
  reached only that one.
- **Global View, Load…** brought links back the wrong way round: the parameter that others followed
  became a follower itself, and other links were lost. The file now says which parameter follows which,
  and Load breaks links the file does not have. Older files give values and fixed flags only, with a
  message. Check the links of fits set up with Load, then run them again.
- **Decay, FRET and FCS fits after a link was removed.** When another parameter of the fit had been fixed
  or freed while the link existed, the unlinked parameter stayed fixed: the next run kept the value of
  the parameter it had followed (4.00 ns where the decay had 3.06 ns; χ²r 16.7 instead of 3.3). Saved
  projects kept the wrong flag. Look at the *fixed* box of parameters that were linked once, free
  them and run again. Results of fits run while the link existed are right.
- **Bounds** of decay, FRET and FCS parameters were reset by every run; a limit of 3 ns gave 4 ns.
- **Noise model of a single fit.** The one that was chosen is used; *Poisson* was ignored.
- **Parameters that the data do not determine** have no error bar. They had one without meaning.
- **FCS: diffusion times of the correlator's curves** were 3.8 % too small. The lag time is the middle
  of its bin now, not the lower edge.
- **Instrument response from a reference dye** (Burst MLE, Burst Analysis, *IRF Estimation*). The rotation of the dye was
  found up to 50 % too long, so the response came out too wide and lifetimes fitted with it too short: 8 to 41 ps in
  simulations, 2.96 instead of 3.00 ns in the example of Burst Analysis. They are now right within 1 to 6 ps, except for
  some dyes with a low initial anisotropy (up to 13 ps too short). Expect lifetimes that are about 9 ps longer with a
  million photons of the dye, and 27 ps with 100 000. A dye takes 3 to 5 s the first time. When one lifetime
  and one rotation do not describe the dye, the window says that the response is uncertain. Fit again what was fitted
  with a reference dye; a response measured with a scatterer is not affected.
- **G factor of a reference dye that rotates slowly.** The tail began while the dye was still polarised. For a dye like
  Alexa 647 (lifetime 1.15 ns, rotation 1 ns) G came out 7 % too large; it is now 2 to 3 % too large. With a rotation of
  0.6 ns, 2 % became about 1 %. Dyes that have depolarised by then keep their G.
- **FCS correlation with the method `laurence`** (the default of the FCS Correlator and of `csc fcs-correlate`): the
  curve of light without correlation fell below 1 at long lags, and a fit read this as slower diffusion. The denser the
  sample and the shorter the measurement, the more. Simulated photons, 50 µm²/s, 12 s in 6 parts: with 20 molecules in
  the focus 28 before, 53 now, the same as with `wahl`; with 1 molecule 52 and 53. Development versions since July 2026
  had this error; the formula of tttrlib 0.26 was further off at long lags. Correlate and fit dense samples again.
- **FCS equations from PAM** (18 models) take the lag time in ms, like all others; they read it as
  seconds. Saved fits are converted.
- **FCS: error bars of parameters from merged curves** come from the scatter of the pieces, about 2.7
  times larger: the points of a curve do not vary independently.
- **DEER MaxEnt** took too wide a distribution: 6.6 Å for a true width of 3 Å, now 3.9 Å.
- **Laser period and measurement time** come from the photon file.
- **Line and frame markers of a scan** are no longer counted as photons of the detector with the same
  number.
- **Background around bursts.** The strict selection took the step over a burst that was cut out for
  a gap between background photons. From about one burst per hundred background photons on, almost
  nothing was kept, and the rates were 0 or random. A µs-ALEX reference file of 25 minutes gives
  6.2 kHz instead of 0.67 kHz; files where the selection worked change by at most 0.12 %. Accurate
  FRET, burst variance and lifetimes of the affected measurements change with it.
- **Photon-by-photon kinetics of PIE and µs-ALEX data** counts as acceptor only what comes in the
  window of the donor excitation. The directly excited acceptor photons went in as FRET.
- **PDA histograms, burst variance and H2MM of a burst run** take the channels and gates of that
  run; they used fixed channels without gates.
- **Word report of a global fit.** Parameters of the same name in different local fits shared one row, and
  it held the value of the last fit: three curves with their own `N` showed one `N`. Each local fit has
  its own rows now (`1:N`, `2:N`, …). The fits themselves and the text report on the *Info* page were
  right; write old Word reports of global fits again.
- **Accurate FRET with factors from a light path.** The light path contains the quantum yields of
  the dyes already, and those given in the tool were multiplied in once more: with 0.8 for the donor
  and 0.3 for the acceptor, γ was too small by the factor 0.375. They count once now, and the donor is
  found by its excitation, not by the order of the names. Simulate a light path saved before again.
- **Accurate FRET** reads the background of its own burst run, not that of the newest one in the
  file. The FRET check leaves a factor that the data do not determine at the value it had.
- **Files with different clocks in one batch** keep their own times, and a fusion of bursts covers
  every file of the measurement.
- **Burst FCS** no longer rounds diffusion times to a grid with steps of 30 %.
- **Number & Brightness with a background.** The background was taken off the mean, but its shot noise
  stayed in the variance: constant light of 4 counts with a background of 2 had ε = 1.0 instead of 0,
  and molecules of 0.5 had 1.5. Results with *Background* = 0 do not change.
- **Number & Brightness with a dead time.** The correction restored the mean but over-corrected the
  variance, so light that does not fluctuate got ε = ⟨k⟩τ/T (0.11 at 20 counts and τ/T = 0.005). Mean,
  variance and covariance are corrected now; this differs from PAM, which corrects each count.
- **Cross N&B with detrending** divides by the degrees of freedom the lines leave, as one channel does;
  the cross brightness was too low, by 19 % for segments of ten frames.
- **Phasor: pixels without enough photons** have no phasor. They were stored as g = s = −1, which gave
  them a phase lifetime of 1/ω (2.0 ns at 80 MHz) in the exported table and in the mean of the
  command line.
- **FIDA: histograms with 16, 32, 64 or 128 bins** (highest count per bin 15, 31, 63 or 127). The
  model and `fida.fit_fida` computed a wrong curve, P(0) = 0.81 instead of 0.40 in the test case,
  and the fit ended at a χ²r of about 10⁵. Other lengths were right. Fit such histograms again.
- **Donor-only fraction of the SAW-ν and Ising chain models.** The weights of the two chains were not
  normalised: with the start values they summed to 0.46 and 0.72. A real fraction of 0.30 came out
  as 0.16 and 0.24. The sum depends on the parameters of the chain, so old values cannot be
  converted; fit such data again. Gaussian distances and the worm-like chain did not have the error.
- **FCS: modelled error bars.** The noise model `suren`, used for every curve without
  its own uncertainties, divided its term "shot noise times signal" by the number of
  channels squared instead of by channels times counts per channel (Koppel 1974). Error
  bars were up to 1.4 times too small around and above the diffusion time; the first
  lags are unchanged. χ²r of fits to such curves falls, and parameters move slightly.
- **FCS: error of merged curves.** The merger divides by n − 1, as the correlator does.
  Error bars grow by 5 % for ten curves, 22 % for three, 41 % for two.
- **FCS: China `.mat` files.** The mean count rate is the mean of the trace. It was too
  large by one over the bin width in seconds (10 times for the 0.1 s bins of the
  instrument), and for the cross-correlation it is now per detector. This also corrects
  the error bars and the counts per molecule.
- **DEER Rice** is the distance between two points with Gaussian clouds in space, as its texts
  said. It was the two-dimensional distribution: for ν = 30 Å, σ = 10 Å a mean of 31.7 Å
  instead of 33.3 Å, for ν = 20 Å, σ = 15 Å 26.4 Å instead of 30.5 Å; narrow distributions
  hardly change. Repeat such fits: both ν and σ came out too large. The tooltips of the DEER
  models now give the unit in use (Å).
- **LUTs computed with the LUT tool while a detector setup with a LUT was active** came from data
  that this setup had already corrected, so the new table described what was left. The tool
  now reads the photons as recorded. Compute such tables again.
- **Reaction-System (stopped flow).** The scheme is integrated from the time of mixing. It began
  at the first point of the data whatever its time, and `timeshift` had no effect.
- **Reaction-System (stopped flow): scaling.** The scaling of a trace uses the points of the fit range only.
- **Accessible volumes: P(R_DA).** `pRDA` pairs each probability with the centre of its
  bin. The default axis gave the lower edge, 2.6 % too short; the decay model *FRET:
  Structure fit* used the upper edge, 2.6 % too long (transfer rates 14 % too low).
  `dRDA`, `dRDAE` and `dRmp` did not have the error. A saved structure fit keeps its
  stored distributions until its structures are loaded again.
- **`LabeledStructure.acceptor_label`** built the acceptor's accessible volume at the donor's
  site; distances and efficiencies of the class were wrong until `update()` was called.
- **κ² Distribution, model DWT (Diffusion).** The trapped fractions are r∞/r₀ of each dye,
  as documented. The calculator passed −√(r∞/r₀) and +√(r∞/r₀). With the default
  anisotropies at E = 0.5 the mean κ² is 0.64 instead of 0.74 and the relative distance
  error 0.02 instead of 0.06; with r_D∞ = 0.15, r_A∞ = 0.20 it is 0.60 instead of 1.05.
- **κ² Distribution, model WIC (Cone).** The donor's order parameter is positive when
  r_D∞/r₀ is above 1/4, where the negative root (below −1/2) does not exist. The distance
  error was up to twice too large there (0.08 instead of 0.15 for r_D∞ = 0.15,
  r_A∞ = 0.20, r₀ = 0.38), with negative κ² values. Weaker anisotropies are unchanged.
- **FRET pair selection without the AV backend** (and `rmsd_matrix`): distances and RMSD
  were ten times too large, from a conversion of nanometres the program no longer uses.
  Every efficiency was practically zero and the chosen pairs arbitrary. Runs with an
  `fps.json` and accessible volumes took another path and did not have the error.
- **MaxEnt Decay** gives the mean, the width and the peaks with their errors. The *Sample* button is
  gone: its band did not depend on the number of photons.
- **MaxEnt Decay: peaks in the result table.** Noise at the shortest lifetimes could move or hide a peak: 2.4 ns
  for a peak at 4.5 ns, in 10 to 25 % of the draws.
- **Blind IRF of decays with several pulses (PIE) or with a pulse late in the window** failed or gave
  wrong lifetimes (2.8 and 33 ns for 3.8 ns). The highest pulse is described now and the others are
  named with their times. The running median no longer erases a response that is a few channels wide.
  Burst MLE and Burst IRF use the same estimate.
- **Image correlation (RICS, STICS, TICS, iMSD): the scan times of a photon file** are measured from
  the scanner's markers. They were taken from the header, which many files leave empty or fill with a
  placeholder: 0.03 µs per pixel for a scan with 20 µs, or 11.1 µs and 3.33 ms without a word for a
  Leica file. D and the flow are proportional to these times. A TIFF stack has none; the program now
  says what it assumes. The same holds for *Flow Maps*, where lines were taken to follow each other
  without the way back (velocities 27 % too high in the example file).
- **Image correlation: the map.** Every lag is averaged over the pixels that have a partner in the
  image. Before, pixels were paired with the opposite edge, which made D too small and N too large
  when the whole map was fitted: 0.84 of D and 1.12 of N for D = 5 µm²/s in images of 64 x 64 pixels,
  half of D for 0.5 µm²/s; now 0.99 and 1.00, and 1.0 ± 0.5. In images of 512 pixels the error was 2 %.
  A region of any shape gives the amplitude of the full image.
- **Image correlation of dim or small images.** The map was normalised only when its values were
  large: images of 0.02 counts per pixel gave N = 1.3 for 2.0, images of 0.01 gave 6.0.
- **Split and convert** to a format with fewer micro-time channels joins channels until they fit. All
  photons beyond the last channel of the new format were put into that channel (27 % of the photons
  from an HT3 file with 1 ps channels to SPC-130). The original is deleted, where asked for, only
  after every written file was read back.
- **Split and convert: scans written as Photon-HDF5.** The format has no markers; those of a scan (line and frame)
  were written as photons, and with *keep original* off the scan was then deleted. Markers are left out with a
  message now, and the original stays. Look at files made this way before you use their count rates.
- **Split and convert: `.sm` files.** tttrlib up to 0.26.2 reads the event types of these files at random. Photons
  were left out of SPC-600 files and written as markers into PTU, HT3 and SPC-130. Every event of an `.sm` file is
  a photon now, also in a container converted earlier. Convert again from the original. Selection, burst search and
  correlation of the `.sm` file itself were not affected.
- **Batch analysis** fits the files that were chosen. It fitted the last dataset of the session and
  reported it under each file's name; batch results made before should be repeated.
- **Linearisation tables of a scan** are computed from its photons. The line and frame markers were counted as photons
  of the detectors 1, 2 and 4.
- **Count rates:** the time runs from the first to the last photon, not from zero. The command line follows the file type
  and the clock of the detector setup.
- **Simulated decays with more than 4096 channels.** Late photons wrapped to the start of the decay (18 % of them at
  8192 channels). The simulated card has at most 4096 channels, as its record holds.
- **Image browser and "Open in ndX"**: a photon on the border of two time windows counts once
  (183,657 photons in an example instead of 184,225), and the last window is no longer missing.
- **Light-path simulator**: light that is split and meets again counts once. A detector with a
  responsivity curve only is converted to quantum efficiency; one without any curve is named.
- **Sampling with shared parameters** (collapsed sampler): the prior of a shared parameter counted once
  per dataset, which made its error too small (0.000169 for a true 0.000227; now 0.000224), and
  draws outside the bounds were dropped afterwards. A dataset without free parameters of its own was left
  out of the sampling. The global fit itself was not affected.
- **Burst FCS on Windows**: a population sent from ndXplorer is correlated alone. All bursts of the run
  were correlated instead.
- **Image correlation in membranes:** the model has a choice *Geometry*, 3D or membrane. The membrane
  equation was there but could not be chosen in the window; the 3D one gives N too small by √2 there.
- **Image correlation: shot noise.** The zero lag within a frame, where every photon meets itself, no
  longer counts in the fit. A sample without blinking got a dark fraction of 0.46; for one with 0.30
  and 30 µs the fit gave 0.54 and 11 µs, now 0.27 and 23 µs.
- **Image correlation: "Stack" and "None"** as average gave G + 1. All choices now give the
  correlation of the fluctuations. With a region selected, the estimated frame time was that of the
  region's lines instead of the image's.
- **Pixel intensity maps: the count rate** was 1000 times too small, and a background in kHz was
  therefore subtracted 1000 times too strongly.
- **Image correlation, flow `v_x`, `v_y`.** The fitted velocity is that of the sample, with
  the same sign as in Flow Maps; on carpets with frame lags it had the opposite sign. In
  RICS maps (frame lag 0) a flow fit now works; before, the term fitted only half of the
  map and returned no flow. The lag time is |ξ·t_pixel + ψ·t_line − Δ·t_frame|: the frame
  term had the wrong sign, which moved lag times beside the peak by up to 2·ψ·t_line.
  Fits of RICS maps without flow do not change.
- **Image correlation (RICS, STICS, TICS, iMSD): the errors of the parameters** come from the scatter
  between parts of the series. They were 2 to 13 times too small, because neighbouring lags vary together.
  Below five frames per frame lag they stay too small, and the fit says so; the correlation of a single
  image has no errors.
- **Range of PDA and MFD histograms.** Changing one of the four range fields left a single row in the fit
  (27 of 600 points in the test case), without a message. Repeat fits whose range was changed there.
- **FRET calculator, Gaussian distances.** The average runs over ±3.5σ instead of ±1.5σ,
  which had a real width of 0.74σ. Far from R₀ the efficiency changes: 70 Å with σ = 12 Å
  and R₀ = 52 Å gives E = 0.197 instead of 0.176; near R₀ it stays within 0.005.
- **Accurate FRET, background.** The photons left after the background are no longer cut at 0,
  in Accurate FRET, the ALEX Suite and ndX's calibration. The cut raised the mean of a channel
  that is mostly background and gave donor-only bursts S = 1 exactly; a burst may now have a
  negative count, and E or S outside 0 to 1. The direct excitation (δ) is corrected for the cut
  in S that selects its bursts; it was 2-3 % too low. ndX's calibration of the cal1 ALEX example
  now gives γ 0.782, α 0.141, β 1.027, δ 0.037. A factor whose uncertainty could not be
  determined has none.
- **Simulated confocal lifetime images** (Spot Finder and Region MLE examples, CLSM
  Simulator): photons emitted after the laser period are counted in the next one. They were
  left out, so a periodic fit of the example gave 3.30 and 2.08 ns for 3.6 and 2.2 ns; it
  now gives 3.54 and 2.15 ns. The stored example files are written again.
- **Iso-UNRES potential** (Monte Carlo of proteins, potential energy of trajectories). Four
  errors, all in one direction: the term was far too weak.
  - One half of the table held the standard deviations of the energies. Leu before Ile in the
    sequence attracted with 0.01 kcal/mol, Ile before Leu with 1.58. The table is symmetric now.
  - Like charges (15 pairs with a negative energy, among them Glu-Glu, Asp-Glu and Arg-Lys) had
    a narrow well of up to −1.5 kcal/mol; they repel at every distance, as in UNRES.
  - The last residue of the structure was left out.
  - The energy is converted from kcal/mol to kT by division by 0.593; it was multiplied.

  Over 90 frames of the T4 lysozyme example the mean is −298 kT; five of its frames score
  −622, −66, −236, −228 and −235 instead of −128, 62, 1, 5 and 3. In a Monte Carlo run the
  term now holds the side chains together; check the weight of runs that used it.
- **Miyazawa-Jernigan potential.** The table was in the order Ala, Cys, Asp ... and read in the
  order Cys, Met, Phe ..., so each pair scored with the energy of another one (Cys-Cys −2.72,
  that of Ala-Ala, instead of −5.44). T4 lysozyme frames score −1121 instead of −910 on
  average. A table of your own must be in the order given in `POTENTIAL_FILES.md`.
- **Distance distributions narrower than the step of their axis** give the result of the single
  distance (IMP.bff). They had too little weight, and a width of zero gave NaN.
- **An accessible volume without a grid point** has no mean distance and no efficiency (NaN); it
  was a crash.
- **H2MM, unmeasured rates.** A rate out of a state is listed as a bound when it predicts
  less than one event in the time spent in that state, not in all bursts. For a state with
  4 % occupancy the bound is 25 times higher (7 instead of 0.25 1/s in the DNA example).
- **H2MM example generator.** The file carries its clock (1 µs per tick), so rates are in
  1/s and dwell times in ms; they were per tick.
- **VV/VH G-factor calculator.** The errors of l1 and l2 come from the counts and the error of
  G; they were the scatter between the references, for the example 0.001 instead of 0.028 (l1)
  and 0.012 (l2), or 0.002 for a common value. The automatic lifetime of the slow reference is
  counted from the maximum of the decay and corrected for the end of the window: 3.96 instead of
  8.85 ns for 4 ns. With ρ = 16 ns that moves the expected anisotropy from 0.245 to 0.304, and
  l1 = l2 with it. **Load example** keeps all three slow references.
- **PCH.** The model sums over any number of molecules; it stopped at 30. Fits with `avgN` below
  15 do not change. At 20 the mean of the model curve was 0.9 % low, at 30 it was 13 % low, and
  it could never exceed that of 30 molecules; the fit then made the brightness too high.
  `pch_open_system` has no `maxN` any more.
- **FCS saturation calculator and *FCS (kinetics)*.** They start with ε = 27 000 M⁻¹cm⁻¹, the value of
  the default dye (Rhodamine 6G) at the default 488 nm; it was 80 000. The default curve at 2 mW now
  has V_eff/V₀ = 2.67 instead of 3.50. Saved settings and projects keep their value.
- **Cyanine 5 scheme** (and `--scheme isomerisation`). The excitation light also drives the dark
  isomer back, with 0.04 of the absorption of the trans form. About 40 % of the molecules are in the
  isomer at low FCS powers instead of 97 %, and the predicted G(0) at 0.05 mW and 640 nm is 2.5
  instead of 270 times the unsaturated one.
- **κ² from anisotropies (`AnisotropyToKappaModel`)** is the mean over all directions of the
  donor-acceptor vector, ⟨κ²⟩ = ⅔ (1 + S_D S_A S_δ / 5), always between 0.6 and 0.8. The model placed
  both cone axes on that vector, whatever the angle between them, and gave values from −2.5 to 9.
  Contradictory anisotropies give NaN; the value read as 0.
- **FRET calculator, plots.** p(R), p(k) and p(τ) are probability densities. The curves showed the
  weight of each sampled distance, so the maximum of p(k) was at the rate of the mean distance
  (0.32 1/ns in the example; the density has it at 0.19 1/ns). The numbers in the fields are unchanged.
- **Residuals 2D of image correlations and MFD histograms: the box you drag.** The fit used every
  point between the first and the last bin of the box in the unrolled map, and only the frame lag
  shown: for a box of 5 × 4 lags and 3 frame lags 55 points, 36 of them outside the box, instead of
  the 60 inside. Now it uses the bins in the box, in every frame lag. The rectangle typed into *First
  column* to *Last row* was right. The box shows what is fitted, also in a project opened again.
- **Reduced χ² of a fit with excluded points** (a rectangle of a map, points unticked in the data
  table) was divided by all points of the range after a run: 0.43 instead of 6.26 for 60 of 815
  points. The fitted values and their errors were right; fits without excluded points keep their χ².
- **FCS with the photon filter.** A micro-time range typed as `0:2048`, or a detector name such as `G|G` in the field
  for channel numbers, was skipped without a message, and all photons were correlated. Both forms of a range,
  `0:2048` and `0-2048`, are read now; other text is named and nothing is correlated.
- **Image correlation and pair correlation: error bars.** The standard error over the frame pairs
  (ICS) and over the time segments (pCF) divides by n − 1. Error bars grow by 41 % for two, 15 % for
  four, 7 % for eight (the default number of pCF segments) and 1 % for fifty; χ²r falls by the
  square of that.
- **ALEX Suite, Simple mode: donor lifetime.** Accurate FRET assumed a donor lifetime of 4.0 ns
  for every sample. It now takes the median of the donor-only bursts and reports it. This matters
  with a single FRET population, where γ comes from the lifetimes: for a simulated donor of
  2.8 ns (true γ 0.65, E 0.50) γ was 0.27 and E 0.70; now they are 0.66 and 0.49. With two or more
  populations γ comes from the intensities and does not change. Without burst lifetimes, or with
  fewer than 20 donor-only bursts, the intensities alone are used. What the calibration could not
  determine is listed too.
- **Reported intervals.** A 95 % interval made from stored errors was ±1 standard deviation, 1.96 times too narrow;
  the standard deviation taken from a 95 % scan was 1.96 times too large.
- **Dynamic two-state PDA.** The spread of the time fraction was wrong by up to 114 % (10 % of the time in state 1,
  20 exchanges). 20 000 bursts with x1 = 0.10 and K = 10 were fitted as 0.0957 and 9.74, now as simulated.
- **Pixel and region MLE** added up the photons of all detectors of the setup, so the lifetime was a mixture of the
  dyes. One detector is selected now.
- **Burst background from scripts:** 0.28, 0.25, 0.04, 0.04 and 4.19 kHz for true 2.0, 1.0, 0.5, 0.2 and 5.0 kHz, now
  within 1 %.
- **Accurate FRET: starting values from the light path.** The dyes were not found: Cy3B and ATTO 647N gave no gamma,
  alpha = 0 and delta = 26.7 instead of 1.25, 0.075 and 0.0375.
- **Image resolution (FRC).** The edge of the image and uneven brightness passed for resolution: 3.6 and 2.2 px for
  a true 10 px, now 7.9 and 8.0 px.
- **CLSM-Draw: mean arrival time** of a scan was the sum over the frames, 65 ns instead of 3.82 ns for 40 frames.
- **G-factor with a background.** The default window lay inside the decay when the pulse comes early: 0.900 instead
  of 1.241 and 0.919 instead of 1.098 on shipped files, or no value.
- **Two-focus FCS.** The effective volume was 4.3 % too small and the concentration 4.5 % too high (waists 0.25 µm).
- **Burst recurrence.** 100 molecules that return within 50 ms had a median recurrence time of 0.38 s, now 0.045 s.
- **Reweighting a chain** kept the old prior beside the new one: standard deviation 0.0704 instead of 0.0993 for an
  unchanged prior.
- **Prompt of a response** was 0.03 to 0.13 ns too early (FWHM 0.05 to 0.30 ns).
- **H2MM: dwell times** cut off by the start or end of a burst are left out of the histogram and the mean. A fit that
  did not converge says so.
- **Burst-wise FCS.** Lags longer than the burst entered the fit as a baseline of zero. A curve that does not fall
  has no diffusion time now.
- **Particle tracking.** A gap of 1 bridged nothing; it bridges one missing frame now, so there are fewer and longer
  tracks (143 instead of 193 in the test). The command line gave D = 0.115 instead of 0.5 µm²/s.
- **PSF determination.** A bead seen in several planes was counted in each of them (7 beads as 21).
- **Three-colour PDA from photons.** The choice of fixed time bins had no effect. In the plot, equal states of width
  2 and 10 Å had areas of 0.35 and 0.65, and states beyond 130 Å were missing.
- **Distance distributions near contact.** Mean 10 Å and width 6 Å had 21.8 % instead of 6.6 % of the weight at the
  lower limit.
- **ALV-7004 files.** Count rate and duration of the first curve stood for all curves (dual channel: 152.07 instead of
  85.07 kHz).
- **CLSM simulator.** A stack of 100 frames of 64 × 64 px was read as one image of 100 × 64 px.
- **2D lifetime correlation.** The micro-time gate applied to one of four steps; the simulator put 1.4 % of the photons
  into the last channel (χ²ᵣ 6.48 instead of 1.08).
- **RICS precision for membranes:** relative error of D 0.472 instead of 0.486 (1 µm²/s, 8 µs). A best dwell time at
  the end of the range is named as such.
- **PCH: χ² without the number of time bins** was a wrong number and is "unknown" now.
- **F-test.** A comparison that cannot be computed showed a confidence of 1.00000.
- **Undefined results are NaN with a message, no longer a number that looks valid:**
  - the log evidence of a fit with a singular covariance or failed residuals (was 0, better than
    any model with residuals);
  - a background rate that cannot be estimated (was 0 kHz). The burst search then uses the rate of
    the whole stream, averages leave the file out, corrections name the channel, an MFD fit stops.
    A tail fit that does not converge gives no rate; it gave the inverse of the mean interval;
  - the background factor of an FCS amplitude when the background is not below the count rate (was
    1, no correction);
  - the mean lifetime of a quenching simulation without an emitted photon (was 0 ns), and its
    ratio of contact to free volume without a free volume (was 0).
- **PDA: α, α_A, γ and δ** are computed from the present parameters whenever they are read. A failed
  model update left the values of earlier parameters.
- **FRET lines: a Gaussian distance with a width below the axis step** (about 1 Å) is a single
  distance; E at 50 Å is 0.559, was 0.585. With a width of 0 the result was NaN. Needs IMP.bff 0.15.0a2.

### Added

- **Start page** in the workspace: add data, load an example or open a project, with one sentence for
  each kind of analysis and the next step.
- **Help, Guide and Load example** stand in the first row of every tool. New examples: the whole burst
  workflow, intensity, micro-time and phasor images, the CLSM generator.
- **Help and program are linked**: every help page opens its tool, its example and its tour, and every tool its
  theory, guide and manual pages. The search finds a tool by the words of the task.
- **Every help page has the same structure**, with an example whose answer is known.
- **Every analysis has a model summary** in the documentation: assumptions, equations as computed, names in
  the program, where it fails, and how it was checked (23 theory pages).
- **Guides say first what they give and at the end how to check it.** 21 guides open with *At a glance* (aim,
  data, time, result); 18 of them end with *Check your result*: the numbers of the tool's own example beside
  the simulated truth, for FCS, PCH, scan images, N&B, burst identification, H2MM, accessible volumes, MFD
  and MaxEnt among others.
- **Image correlation theory** says which lags are fitted, where the errors of the parameters come from and
  where they are still too small.
- **Greyed buttons say what they need** in their tooltip; empty plots say what fills them.
- **Stop for calculations** in the image tools, in the lifetime-FCS simulator and on the busy card.
  *Run remaining* reports what ran and why a step could not.
- **Tables scroll inside their own height**, with the header row staying in view, and an empty table says
  why it is empty. All header rows look the same.
- **Plots of many points** draw 4 to 13 times faster, and dense areas show all samples.
- **Image correlation fits have a range:** *First column*, *Last column*, *First row* and *Last row* in the Analysis
  panel.
- **A running fit can be stopped.** The parameters are those of its last step.
- **Notes beside the result of a fit**: a parameter at a bound, parameters the data do not determine, a
  fit that stopped early, a pile-up correction that lacks the measurement time or is not possible, and
  error bars of an FCS curve that are too small. A project keeps them.
- **FRET distance distributions** have a linear distance axis, and a range and number of points.
- **Several diffusion components** in the general FCS model, with their shares of the amplitude.
- **`csc fcs-correlate`** correlates photon files from the command line.
- **`accurate-fret --estimate-background`** counts the background around the bursts before it
  calibrates; without a background alpha and delta come out about 20 % too high.
- **Photon-by-photon kinetics has gates** for `G|G` and `R|G`, filled from the detector setup.
- **Burst MLE says when the IRF shift stopped at its limit**, and what that does to the lifetimes.
- **Accurate FRET says beside the result which factor the data do not determine**, in the window and
  on the command line, and names a background that comes from the model of Burst MLE.
- **The documentation can be read from the beginning.** A reading order from the introduction to the
  theory and to the work in the program. New: what ChiSurf is for and what not, which measurement
  answers which question, a map from data to path, a first hour, an introduction to each method, a
  glossary, and one table of symbols and units.
- **Theory pages state the fitted equation** with the parameter names of the program, the objective,
  the limits of the model and how uncertainties are obtained: decays, anisotropy, distance
  distributions, FCS and DEER. New: theory and guide for DEER, with a simulated trace.
- **The manual lists the models of every experiment** with their theory page and guide; nine guides
  state aim, data and time at the top and end with a result to compare with.
- **Every fixed-structure fit with a complete BFF graph can now declare the
  same native fitting-decision search.**
  `chisurf.core.fitting.mcts.fixed_structure` preserves the user's free/fixed
  policy, accepts explicit complete parameter-group declarations, and exposes
  initialization, native refinement, and termination states without a Python
  score or evaluator. Parse, FCS, PCF, and stopped-flow equation models and all
  four native General FCS diffusion modes use this one capability. Fits whose
  full objective is not representable by BFF return a structured refusal and
  remain unchanged. (`chisurf/core/fitting/mcts/fixed_structure.py`)

- **Headless TCSPC lifetime fits can now declare a complete BFF-native model
  search problem.** `chisurf.core.fitting.mcts.native` maps model-owned
  parameter groups, structures, actions, and scoring settings onto
  `IMP.bff.FittingModelSearchProblem` without Python evaluation callbacks or
  fallback optimization. The first family capability covers component-count
  search for plain lifetime models with a Poisson-deviance/BIC score, keeps
  user-fixed parameters and links authoritative, uses only canonical native
  owner ports, and returns machine-readable refusal reasons when the objective
  or a requested structure cannot be represented. Winner application is an
  explicit transactional headless operation; the GUI is not wired yet.
  (`chisurf/core/fitting/mcts/native.py`,
  `chisurf/core/fitting/mcts/tcspc_lifetime.py`)

- **The fitting objective is now a setting, and is documented.** Which statistic
  a fit minimises decides what the fitted parameters *are*, and it was hardcoded
  as `noise_model="default"` in `Fit.__init__` and read from nowhere — so every
  fit in the program used weighted least squares because a constructor default
  said so, not because anyone chose it. Two keys now carry it:
  `tcspc.noise_model` for photon-counting decays and `optimization.noise_model`
  for everything else, resolved per fit by
  `chisurf.core.fitting.default_noise_model` from the data's experiment and the
  model's package (the model is consulted too, because a curve built in a script
  has no experiment attached). A `noise_model=` argument to `Fit` still
  overrides both.

  Both ship as `default`, so **no fit changes**. The new
  [fitting objectives](docs/concepts/fitting_objectives.md) concept page
  explains the four statistics, what the least-squares weightings cost, and when
  to switch:

  - The `default` weighting is the **Neyman** chi-square when the error column is
    `sqrt(N)`, and it is biased low at small counts, because a channel that
    happens to fluctuate down is given more weight. Measured on 400 Poisson bins
    over 4000 trials: **−31 % at 3 counts/bin, −11 % at 10, −1 % at 100** against
    +0.1 % for model weighting. Nothing in a residual plot shows it.
  - On a decay that matters more than the percentage suggests. The bias tracks
    counts per bin, and a decay always has a low-count tail whatever its peak —
    which is where the long lifetimes are — so it distorts the recovered
    *shape*, not just the scale.
  - `poisson` (the `2I*` deviance) carries no such bias and is the correct
    estimator for counts. It is **not** the default, and the reason is the
    optimiser rather than the statistics: on the repository's own convergence
    fixture, started far from the answer, the `poisson` fit stops at `tau = 7.24`
    against a true `4.0`. The objective prefers the truth by a wide margin
    (1.47 there against 875 at 7.24) — the search does not reach it, because
    `optimization.leastsq.epsfcn` was tuned against weighted least squares. A
    silently wrong lifetime is worse than a slightly biased one, so the biased
    but convergent estimator stays until the optimiser handles the deviance as
    reliably.

  Switching also moves confidence intervals, because the support-plane threshold
  differs between a likelihood and a least-squares objective — correct, but it
  means intervals from different settings are not comparable.

### Removed

- **Burst searches write containers only.** *Zip output*, *Remove folder* and the choice of output formats are gone, with
  `--format` and `--legacy-output` of `csc burst-selection` and `output_formats`, `legacy_output` and
  `legacy_output_folder_name` of the server's method. `--output-dir` names the folder of the containers; `"store": false`
  searches without writing. **Burst folder export** writes a folder for other programs, and MMFDB registers the container.

- **Burst Fusion has no output folder and no file type to set.** The fused bursts are a new run of the measurement's
  container, also when the bursts came from a burst folder; that folder is only read. The options `--output` and
  `--file-type` of `csc burst-fusion` are gone.

- **BID→Analysis writes the container and nothing beside it.** The `Info` folder, *Unique output folder* and *ZIP output*
  are gone; `convert_bid_file` returns the container and refuses a list that holds no burst of the measurement.

- **Burst MLE reads and writes containers only.** `MleSession.add_burst_files` takes a `.pto` or a run in one and refuses
  a `.bur` table: import the burst folder first (drop it on the ChiSurf window). The fits go into the run; **Burst folder
  export** writes `bg4`, `br4` and `by4` for other programs. *Split by H2MM state* reads the states of the container.

- **`csc burst-bva` and `csc burst-2cde` have no `--output` and no `--save-settings`.** The table goes into the burst run, with its
  settings. The server methods `burst_fcs.parse_bst` and `burst_fcs.parse_bur` are gone: burst FCS reads burst runs.

- **One name for each function of the core tools' interfaces.** Help pages are read and saved with `help.docs.list`,
  `help.docs.read` and `help.docs.save` (not `help.list_docs`, `help.read_doc`, `help.save_doc`); `read_vv_vh(path, split=True)`
  returns the channels by name, and `read_vv_vh_pair(path)` returns VV and VH; `download_structure` replaces
  `download_pdb_file`; the light-path simulation takes a light-path graph only. The connection of MMFDB Admin is read from
  `mmfdb.client` in the settings, not from `mmfdb.rpc_host` and `mmfdb.pub_port`.

- **Plugin Manager: only plugins with a `manifest.json` are listed and installed.** The pin to a toolbar and the choice of the
  window kind are gone; neither had an effect. *Plugin Check* names a plugin without a window *no GUI*.

- **ChiSurf no longer patches NumPy on import.** It wrote the NumPy 1 aliases back into the `numpy` module, so every library in the process saw a NumPy that was not the one it was installed against, and code here could be written against names its NumPy does not have. The eight call sites that relied on it (`np.trapz` in the Förster overlap integral and the light-path spectral propagation, `np.bool8` in ndxplorer) use the current spellings.

- **The fake `distutils` for Python 3.12 is gone.** Importing ChiSurf injected stand-in `distutils`, `distutils.version` and `distutils.spawn` modules into `sys.modules`. It was already dead: setuptools ships `_distutils_hack`, so the real import resolves, and `mdtraj` — the package it named as its reason — is not a dependency any more.

- **Lumis Quest has left the repository.** The game now lives in its own repository (`~/dev/lumis_quest`), where it can be made good on its own before it is embedded again. It keeps the stack it had here: the `chigame` engine (WebGPU via `wgpu`, WGSL shaders, `rendercanvas` surfaces) is vendored into that repository unchanged, and three resolver shims mean that dropping the package back under `chisurf/plugins/misc/games/` rebinds every seam to the host's engine, review API and emtk widgets without a rewrite. Removed with it: the Games-hub panel and manifest entry, the shared `characters.py` walker module only it used, the Konami-code easter egg that was its hidden entrance (`chisurf/gui/easter_egg.py` and its install hook in the main window), and the chigame audio test that borrowed the game as a fixture — the music-context coverage it carried moved into the game's own suite. The remaining games (Number Quest, Minesweeper, Tetris, Pong, Breakout) are untouched.

- **Ninja Adventure has moved to Lumis Quest.** The port of the CC0 reference map lives in `~/dev/lumis_quest` now (`lumis_quest/ninja_adventure/`), with its tests, its renders and the map and art importers. What only it used in chigame went with it: the actor, steering, tile-map, room-camera, weather and texture-atlas modules, the vendored pixel pack, and its four music tracks. Breakout, Tetris, Number Quest, Pong and Minesweeper play Junkala's loops again (`level_1`, `title_screen`, `level_2`, `level_3`), and the soundtrack is back to 6.75 MB. Lumis Quest's engine resolver uses the application's chigame only when it still carries those systems.

### Fixed

- **Plugin Manager: *Move up* and *Move down* change the order in the ribbon**, and a plugin that is switched off is gone from
  the ribbon, whichever way the settings name it.
- **Welcome wizard:** the step *Settings* has its check mark when the settings folder exists; it was always ticked.
- **Burst folders keep their analyses on the way out and back.** An imported folder could not be written again
  ("ambiguous"), because every table came in as a lifetime fit. Each table is now taken in as what it is (lifetimes,
  BVA, 2CDE, H2MM, burst FCS, fusion), and the detectors and micro-time windows of `Info/analysis.json` come with it.
- **Burst folders of several photon files:** the bursts of the second file and the following were read from the photons
  of the first file. Import such folders again.
- **`Info/*.mti`** of a burst folder gives the length of the measurement in ms, as ndXplorer reads it; it was written
  in s.
- **A project over 1 MiB can be saved to a separate MMFDB server.** The server takes 1 MiB in one request;
  a project with a few measurements ended with "MMFDB server unavailable: Broken pipe". It is sent as a
  file now, up to 64 MiB. The server needs the mmfdb of this release.
- **FCS kinetics model:** the main window no longer stays busy for good when a session holds a fit with
  this model.
- **Windows: no processes are left behind** when ChiSurf crashes or is ended from outside. The workers of burst fits
  (1-3 GB each) did not notice it there and stayed.
- **Reference spectra and dyes of a new database** are written in one step instead of 25 000. That took minutes on
  Windows, and an import that was interrupted left a part of them.
- **Datasets:** the header *Experiment* and numbers of members like 3.1 are shown in full.
- **Burst MLE, *Load example*:** the rotation is fixed, because the photons of the example are not polarised. It was fitted
  with r0 fixed at 0, where nothing determines it.
- **µs-ALEX files converted by older versions** open with the right alternation period and channel width.
- **A PDB file with several models** is read as a trajectory, one frame per model.
- **FCS files:** the lag times of SymPhoTime's `.pqres` files are read in ms, with count rates and noise;
  exports of PyCorrFit are recognised when they are dropped on the window.
- **FCS Correlator:** a channel preset sets the bins, cascades and fine grid of its pair and clears the
  last window.
- **Förster radius calculator:** a typed quantum yield, extinction coefficient or refractive index counts
  although the pair is in the table; dyes with only an excitation spectrum are offered as acceptors.
- **HydroPro:** a failed run no longer shows the result of an earlier one; HYDRO++ takes solvent and mass
  from the form.
- **Batch Analysis** names data of another experiment than that of the template and does not fit them.
- **Batch Analysis and the Word report of a fit** list only the components the model has. With two
  lifetimes, `a2` and `t2` stood in the table with their start values.
- **Plugins you install yourself** with the Plugin Manager are in the menus after the next start and open.
  The window listed only the plugins shipped with ChiSurf. Plugin Check tests them too.
- **Repeating a stored burst search or micro-time shift** from the database left a copy of the photon file in
  the temporary folder each time (`mmfdb_replay_…`). The copies are removed now; old ones can be deleted.
- **Data Selection:** the tooltip of a row names every number with its unit, also those whose column does not
  fit into the table.
- **Spectra Downloader** opens where the program folder is read-only. Its database `spectra.db` lies in the
  settings folder now, not in the program folder.
- **H2MM:** a settings file carries the detector definition that its donor and acceptor name.
- **FCS calculator** opens also when the MMFDB database of the settings is missing.
- **Residue-level structure model:** residues it does not know (DNA, renamed histidines) are named; it no
  longer stops.
- **PSF calculator:** the summary says where the radial focus and the length of the Gaussian are wrong.
- **Spot Finder:** the texts say that the threshold of *log* and *dog* is in units of the image.
- **Burst MLE example:** the rotation is fixed, because the photons of the example are not polarised.
- **Shipped examples:** the ALEX script and the reaction notebook start again; the example command of the
  FRET lines names parameters that exist.
- A lifetime mixture follows the fits it is made of; it kept an outdated chi2r.
- The example of MaxEnt Decay has an instrument response and gives back its lifetimes, 1.02 and 4.54 ns for 1.0 and
  4.5 ns. The window says when no response is loaded.
- Dynamic two-state PDA and the errors of MaxEnt Decay work in the installed program; they needed scipy, which it does
  not contain.
- **Imaging Tools read PTU images whatever the unsaved setup says.** Such an image was refused or read as
  SPC-130.
- **ALEX Suite**: the run of the automatic analysis is found by the later steps; the 2CDE map holds every burst.
- **ebFRET** no longer needs a moving mouse to go on.
- **Light theme**: measured curves that were white are visible.
- **A measurement can be added** while the configured MMFDB database is absent.
- **LUT tools**: the channel plot is drawn 40 times faster.
- **The Tab key** reaches the fields and buttons of windows with docks; it went back and forth between
  the dividers.
- **Long dashed curves** no longer slow the program down (3.7 s per frame for 16,000 points, now 20 ms).
- **Guided tours**: hints use the names shown in the window, and a tour waits while the tool calculates.
  The tour of Region MLE includes the fit; that of MaxEnt Decay ends with the result table and its errors.
- **Guides** go on past a control that is greyed.
- **Pixel MLE of long scans** works at full time resolution: 1.6 GB of memory instead of 172 GB for a scan of
  40 frames. New switch *Sum frames*.
- **FCS filter calculator** refuses a detector without photons in the file; it took the photons of all
  detectors instead.
- **2CDE** without a single value is not stored over a good result.
- **Screening a structure library** ended every time with an error and left a file named "None".
- **Photon-by-photon kinetics** finds the raw files of its default folder. Without acceptor photons it reported a rate
  of 1 000 000 per second; *Fix efficiencies* held 0.2 and 0.8 for every sample and has a field *Efficiencies* now.
- **Burst Analysis: the IRF step** gave 8192 channels to decays of 256, and no lifetime was fitted.
- **A group of three-colour data** offers the three-colour models.
- **FCS merger** reads the `.cor` files that ChiSurf writes and curves without photon numbers, and keeps the errors of
  a single file.
- **FRET trajectory:** a file that cannot be read is named, and the previous trajectory stays.
- **Samplers:** the warm-up is in the form again; a stored 0 switched it off.
- **2D-FLCS:** *Duration (s)* of the simulator has an effect; *Load example* always simulated 10 s.
- **`csc img-coloc`** names a channel that the image does not have, and the channels it has, instead of a traceback.
- **Zenodo Deposit:** the example record has placeholders for the creators, the server and the notes.
- **CLSM simulator** no longer says "Saved" without a file when the name has no known ending.
- **A fit that is being sampled or scanned** takes no second job that would move its parameters.
- **Photon files are written completely or not at all.** A file cut off by a full disk was reported as written, and
  micro times too large for the format were clipped. Both are an error now.
- **Pipelines** take the inputs in the order of the ports, name a missing input, and keep description and owner when they
  are saved again.
- **PDA service: three colours** gave an empty histogram.
- **Hidden Markov model** reads the traces of the trace browser and shows the reason of a failure.
- **Time Window tool:** a second file handed over while the first one was loading was not shown.
- **AI agent:** *Cancel* and the time limit stop running code.
- **Projects** are loaded from the path they were saved to, also with a dot in the name, and a damaged
  node graph no longer keeps a whole project closed.
- **Simulated SPC files** carry the clock of the simulation.
- **Assistant**: burst tools no longer lose the last photon of each burst, and a tool call is taken from the text
  only where the model makes one.
- **Results of a fit whose data, range or model changed** are no longer shown as its current ones.
  Parameter scans fit the other parameters at every point and work for global fits.
- **A `.pto` that is just being made is not read as an empty one.** A step that read it at that moment
  found no photons, or a part of them, and said nothing; two steps that made the same container at once
  lost the results of one. The container now appears complete, and one that is made again keeps its old
  state until then, also when the program is stopped in between.
- **Formulas can be read**: I_DD, R_DA or E_PR have real subscripts in the help, in plots and in labels.
  Some formulas of the help were wrong, for example 32 instead of 3/2.
- **The explanation of a plot** shows over the whole plot, not only over its legend.
- **Browser version:** a saved project, table or folder of results arrives in the browser's downloads;
  before, it was lost with the page.
- **`maxent-decay lifetime` and `maxent-decay fret`** work on the command line; both ended with an error.
- **A `.pto` read while another step stores its results** could look like one without bursts or
  results, also seconds after they were stored; and a container made by another step in the moment
  before was replaced by an empty one.
- **Data in use by a fit are not removed.** Projects that name the pulse train or the distance points as
  earlier versions did can be loaded.
- **FRET and other described models fit about four times faster**; the 2D correlation without the linear
  matrix no longer needs 3.6 GB.
- **PCH and FIDA:** the parameters of a species that is off are fixed.
- **2CDE, burst variance, H2MM and kinetics refuse a detector setup without a donor or a FRET acceptor
  detector.** A setup with only `G|G` and `R|R` was accepted, and R|R was taken as the FRET acceptor.
- **The kinetics fit called from Python on a burst run** uses the run's own detectors and gates.
- **Burst Analysis: every step follows a new search.** The steps after it dropped nothing and showed
  the results of the old bursts. A search that finds nothing stops there and says what to change;
  all files of a measurement are analysed; a failed step shows why and keeps no old result; the
  background of every file and the fit of the kinetics are stored. Locked steps no longer show the
  mark for "can run".
- **FRET check** recognises dilute PIE and µs-ALEX measurements.
- **A step that reads a measurement while another one writes to it** no longer reports missing bursts.
- **A background that could not be determined is not subtracted.** Where molecules are in the focus
  nearly all the time, no time is left to count the background in. The rate of a single photon was
  stored there and used. Now the record holds no number, every step says why, and a buffer
  measurement, or nothing, takes its place; the same in ndXplorer. Records written before with such
  a warning are treated alike.
- Documentation: three sentences that lost text on the built pages are whole again.
- Documentation: one word for one thing (micro-time, macro-time, G-factor, ndX) and no words of the developers
  on user pages; the PCH guide names the right menu; the background in the PDA theory is a mean count.
- **What is set for one dropped file no longer applies to the next one.** The settings window of a
  file whose format cannot be told changed the reader the whole program uses: after a file read as
  VV/VH halves, also after *Skip*, every further decay was cut into halves without a word. With
  several files dropped at once, the second could change how the first was read.
- **Installers: the session starts.** The list of what ChiSurf starts (`chisurf/startup/services.d`) was not packed, because a folder with a dot in its name is no Python package, so an installed copy had no session on any system. The settings of LLTF, the structures of the docking and screening examples and the example trajectory were missing too.
- **Installers: *Load example* works in every tool.** The build removed all folders named `examples` from the installed program: the examples of the docking tool, dye quenching and the eight trajectory tools failed, and the assistant had no example prompts.
- **`python -m chisurf --self-test`** checks an installation without a window: the packages, the reference data, all examples, a project saved and read, and two fits with a known answer. Every installer is checked this way before it is published.
- **Windows: the dye references are found.** Git rewrote the line ends of text files when the package was built, so the checksum of the reference data did not match and tools that need a reference dye stopped.
- **Windows: text with accents, µ or Å in project, settings and export files.** Files were read and written in the code page of the computer; they are UTF-8 on every system now. The same holds for the output of programs ChiSurf starts.
- **Windows: files that name other files can go to another system.** Projects, docking projects, Trace Browser ratings and links between containers stored `data\file.ptu`; they store `data/file.ptu` now, and both are read.
- **Windows: tables and curves of the detector `G|G` are written.** `|` is not allowed in a file name there; it becomes `_`.
- **Windows: Record opens the camera that was saved**, the updater finds micromamba, macros and the code editor accept paths with backslashes, the *HYDROPRO* example runs, the Audifier plays, no console window flashes for a program ChiSurf starts, and the unsaved project of a running ChiSurf is no longer taken for an abandoned one.
- **Windows: Burst Analysis runs through.** A burst fusion and the steps after a search did not find the run by the name it was listed under, `m000.pto\run` instead of `m000.pto/run`.
- **Terminal on Windows** says that there are no shell panes there, instead of an error.
- **ChiMol plays a trajectory in draft quality on slow computers too.** The shading nobody can see between two frames was computed whenever a frame took longer than 0.35 s, which made it slower still.
- **Phasor calculator** shows all digits of the coordinates in a narrow window; **Image resolution** names the threshold in the legend as in the form ("Fixed 1/7").
- **Console: Ctrl+C right after Enter** interrupts the command; it could be dropped unseen.
- **Importing a CIF file** reads dye properties, spectra and sequence references in an installed program too; a package it needed for them was not in the installers. The contours of a phasor density (RPC) had the same defect.
- **macOS: the app starts on Apple silicon when it is opened from the Finder.** Its executable is a script, which macOS ran under Rosetta; the arm64 Python in it then took the processor for an Intel one and stopped before the window opened. `Info.plist` names the architecture now.
- **Two ChiSurf windows opened together for the first time**: the second could have no session ("UNIQUE constraint failed: flr_sample_users.user_id") or replace the database the first had just opened. The database is copied aside and gets its name when it is complete; the accounts are made in one write transaction (MMFDB).
- **macOS: a start goes on when its window is covered** or on another space. It waited for the splash screen to be drawn, which macOS does not do for a window nobody can see.
- **Windows: crashes and a standing process on a busy computer.** Python asks WMI for the version of Windows, gives up when the answer takes more than about a second, and the query then writes to memory that is no longer its own. ChiSurf asked on two threads at once, while its window opened. It reads the version without WMI now.
- **A tool closed while it was computing stayed in memory** with all its images: with one 93-frame scan in Imaging Tools, the program kept 1.7 GB. It is freed when the calculation ends, and 0.4 GB are left.
- **Imaging Tools: memory.** The four pixel maps of a detection window share one count movie, and the movies of micro time and phasor keep only the pixels with photons. With a 93 x 512 x 512 scan open in the Browser, CLSM Draw and the Spot Finder, the program holds 0.4 GB of arrays instead of 1.1 GB; the numbers are the same. Memory of images no longer in use goes back to the system on Linux and macOS.
- **Two results written at the same moment into one container**: the second could be refused and lost (burst variance beside 2CDE and the background).
- **Record: a reference dye picked right after another one** could come back as the first when both names have the same length.
- **Analyses in a `.pto` file were lost in three cases.** Converting a recording a second time
  emptied its container; now it is kept when the photons are the same, and otherwise moved aside as
  `<name>.stale-<time>.pto`. Importing a folder of burst files, and exporting tables with their
  measurement, removed the container `<first raw file>.pto` from the output folder if there was one.

- ndX calibration from ChiSurf: when the window cannot compute its columns or update its plots with
  the new constants, or a stored calibration cannot be read, the log, the status line and the
  calibration report say so; it was silent. The population finder is HDBSCAN by default, as in ndX.
  (`plugins/ndxplorer/calibration_bridge.py`)

- The buttons, messages and tooltips of the laser window, the laser cards, the live-acquisition
  calibration table, the drop dialog and the table viewer that were English in every language are
  translated (German, French), and every control has a tooltip. The Record window, and labels the
  laser window draws through its own helpers, are still partly English. Record: *Embed* stores the
  photons in `.cs.pto`, not `.cs.ptu`, as its help said.

- A repeated analysis of the same bursts (SVA, BVA, 2CDE, ...) with other settings is read as its
  newest result everywhere: the burst table joined the oldest one while the burst cleanup read the
  newest. Going back to earlier settings rewrites that result and makes it the newest again; what
  was derived from it keeps its parent. A result that a gap in the container would take in front
  of an earlier one of the same name is written behind it; the same holds for pictures, summaries
  and the description of the sample. (`core/formats/pto.py`; the join is ndXplorer's
  `io/pto_reader.py`)

- **A replayed burst selection repeats the search that ran.** The MMFDB record of a burst selection
  held the numbers of the count-rate search but not which search ran, so a replay always ran the
  count-rate search: with the sliding window, max-tree or any other search it gave other bursts than
  the run it repeats. Every record of a burst search (the measurement's `.pto`, the `Info` file of a
  legacy folder, MMFDB, the result returned to the CLI, RPC and Python) now names the search and
  holds all of its settings, defaults written out, and the windows and detectors; replay,
  `reproduce_burst_search` and what-if replays read them. An older record without a search is
  replayed as the count-rate search with the settings of that time, and the log says so; if its
  metadata name the search, that one runs. The assistant's burst analysis and the live acquisition
  record their search the same way. The container's operation also names the algorithm, which was
  always empty. (`burst_selection/api/record.py`)

- Saving a detector or FCS setup waits while another ChiSurf process writes to the same database;
  the save was lost with "database is locked".

- `sample_fit` called from Python without `method` uses the sampler of the settings (shipped
  `blocked`), as the window and the server do; it used `ensemble`.

- ALEX Suite: the button beside *Next* reads *Run remaining* as in Burst Analysis (it read `>>`),
  and a setup proposed from the first file is to be reviewed in *1. Setup* (the message said "step
  0").

- The contracts of the plugins name the commands `csc` has (`csc burst-fusion`, `csc burst-bva`, …;
  some named a `chisurf …` command that does not exist). The help of the PDA rate schemes no longer
  says that linking two rates imposes detailed balance: a link makes them equal.

- FCS photon filter: *invert* keeps the photons the filter rejects and no longer brings back those
  of other channels, micro times or above *max dMT* (modes *burst*, *bocpd*, *kalman*, *cusum*;
  *count_rate* already did so). A Photon-HDF5 file with one group per spot (`/photon_data0`, …) is
  refused with the groups named; it opened as an empty measurement.

- MFD Prepare names a wrong detector gate once, with the number of files that have it, not once per
  file. Beside files already loaded, the tools say "The workspace has no … yet" instead of "No … yet".

- Global View saves networks as `.graphml` (it wrote GraphML into a `.gml` file, which other
  programs take for another format) and opens both. An `experiment_configs.yaml` left in the
  settings folder, which is not read any more, is named in the log at the start.

- Settings no code read are gone from the shipped `settings_chisurf.yaml` and leave a user file when
  it is loaded: `gui.application_font_size`, `table`, `fit_models`, `dock_tab_colors`,
  `fit_progress_close_delay_ms`, `memory_widget_update_interval_ms`, `collapsible_box`, `ribbon`,
  `dev_mode`, and the fonts and colours of `gui.editor` (the code editor keeps its own).

- Burst variance says how many bursts were too short to be tested, and that a shorter *Window
  length* tests more when most were (the default window of 1 ms leaves out most bursts of about 1
  ms).

- The AI assistant asks `gpt-6-luna` by default with OpenAI and OpenRouter; OpenAI switches the
  former defaults `gpt-4o` and `gpt-4o-mini` off on 14 January 2027. A model the provider no longer
  has is reported with what to do (choose another one in Settings → AI). A saved model setting is
  not changed.

- Burst cleanup reports the quantile the SVA cut was made with (it said 99 % for a cut at 95 %), and
  cuts on the newest SVA of a run when the SVA was repeated with other settings.

- `csc burst-selection analyze`, the RPC jobs and `AnalysisSettings()` search as the Burst Selection
  window does (sliding window; 1130 bursts in the ten example files). They used a count-rate filter
  (4611 bursts); `--search count_rate` still selects it. Values of `--settings-file` are only
  replaced by options given on the command line.

- The Burst Selection window shows the names in *First File* and *Last File* (they were NaN), and
  with several files its histogram and counts take the bursts of the shown file only.

- Help reader: a `\|` inside a table cell is a bar and no longer starts a new column (23 pages
  showed shifted columns), and narrow columns keep their longest word.

- **Burst MLE: a Fit23 score left on no longer stops a PhotonMLE fit.** *2I\*: P+2S* and *BIFL
  scatter* belong to Fit23; with PhotonMLE they are greyed out and not used. Before, the fit ended
  with an error.

- **The action `parameter.link` links in the direction every other entrance does.** The *source*
  parameter now follows the *target*, as over RPC, in Global View, in the history replay and for
  `parameter.unlink`; the action alone had it the other way round. A script that dispatches it must
  swap the two.

- **The convolution type of a parsed decay equation works.** *Type* wrote a switch the model does
  not have, so it always showed *per* while the equation was convolved for one laser pulse. It now
  shows *exp* (the calculation is unchanged) and *per* convolves for a pulse train. The *Convolve*
  switch, which did nothing for parsed equations and the MaxEnt models, is gone from those three
  editors.

- **The RPC server could stop answering mid-session, and nothing said why.** A ZMQ context leaked by `rpc_is_available()` on its timeout path — the path it exists to answer — and by a closed client that silently reopened itself with a fresh context on the next call. Terminating a context blocks while a socket of that context is still open, and the destructor that terminates an abandoned one runs wherever the garbage collector happens to be: it ran on the server's own worker thread, in the middle of a request, and the server never answered again. Both are closed now, and a closed client stays closed until `connect()` reopens it. `test/server` went from 47 failures and a thirteen-minute hang to 694 passing in ninety seconds.

- **Plugin manifests and view specs were never validated.** Both validators import `jsonschema` inside a `try`, and `jsonschema` was undeclared in every manifest — so the import failed, the `except` returned "no errors", and every document passed. It is a declared dependency now, and the validators no longer catch its absence.

- **The photokinetic bunching factor drifted off its own limit.** `X(tau)` must tend to exactly 1, because a generator conserves probability — its columns sum to zero, so the stationary mode does not decay. The eigen-decomposition returns that eigenvalue as round-off instead (~1e-18 of the largest rate), and clipping the eigenvalues to `Re <= 0` kept it as a very slow decay: for a rhodamine scheme `X` fell 3e-9 below 1 at a one-second lag and 3e-6 at a thousand. Fixed in the engine (`IMP.bff`); the residual is now 6e-15 at every lag.

- **A fit could not be renamed**, including through `fit.create`'s own `fit_name` argument: `Fit.name` was a computed property with no setter, shadowing `Base`'s, so every assignment raised "can't set attribute". An explicit name now wins over the derived "Model - Data" one.

- **A run never recorded the chi2 it reached**, so listing fits reported no chi2 even for a fit that had been run — "not fitted yet" and "nobody stored it" were indistinguishable. Listing still evaluates no models; a run records what it achieved.

- **Removing fits by stale indices reported "no fits specified"** instead of saying which ones no longer exist. An index is only valid until the first removal shifts the list.

- **CLSM Draw opened every file as the setup's container type**, so an imaging HDF5's back-reference to an HT3 file failed inside tttrlib with "Unknown exception". A file that names its own container opens as what it is.

- **Event-mode Richardson-Lucy deconvolution was allocator-bound**: the PSF interpolator took its offset as a vector and built two more per call, and each photon allocated three vectors inside the OpenMP loops — about 1e8 allocations for 20k photons over 10 iterations, contending on the allocator lock, so the run time did not depend on the PSF at all. About 11x faster now (tttrlib).

- **The protein-unfolding examples did not run.** Both imported the classic TCSPC models that were removed; the headless one exited 1 and the interactive one asked for three model names that are no longer registered. Both run on the described models and reproduce the recorded reference output to 1e-8.

- **A `sqlite3.Connection` passed as a database path can no longer silently create a database named after the object's repr.** `MFDatabase.__init__` and `parse_database_target` stringified whatever they were handed, so a stray Connection as `db_path` made SQLite quietly create a file literally named `<sqlite3.Connection object at 0x…>` in the working directory and bootstrap the full schema into it — the real database untouched, nothing logged (the five such strays once found in the repository root are exactly this, four with a bootstrapped schema and one zero-byte from a bare `sqlite3.connect` read in `local_admin_status`). Both mmfdb entry points now raise a `TypeError` that says to pass the connection as `connection=`, `local_admin_status` validates its argument the same way, and a regression test pins that no file is created.

- **κ² orientation-factor Monte-Carlo now runs in the compiled `IMP.bff` engine** instead of scalar Python loops, and two dependent bugs are fixed with it: `chisurf.core.fluorescence.general.kappa2_to_distance_ratio` and `convolve_distance_with_k2_ratio` imported a module path that never existed and raised on every call (nothing exercised them, so nothing said so); and the kappa² distribution calculator's "known δ" cone model (`rAD_known=True`) crashed with a shape-mismatch error the moment it was used, because its grid sweep returned a 2-D array that a downstream weighted-mean computed as a matrix product instead of a sum. Both are fixed and covered by new tests.

- **2D-FLC: the log-axis quantization now follows the reference MATLAB, and
  the method papers are cited.** The photon-pair kernels live in tttrlib
  (PRD-036) and were proven against the original `TK_Create2DFDC_04.m` by
  running the .m itself in Octave: its log bin edges are real-valued, so the
  effective integer edge is the *floor*, while the kernels (and this plugin's
  numba originals before them) quantized to nearest — ~0.5% of pairs landed
  in the neighbouring bin. tttrlib now floors and pins the .m's own output as
  a test fixture; this plugin's `flc_2d_fdc.npz` parity fixture was
  re-recorded through the delegated path (call-site pin; correctness anchored
  by the MATLAB fixture upstream). 2D-FDC matrices with more than ~16 log
  bins can shift by ~0.5% of their pairs versus previously computed ones.
  Docstrings in `flc_2d/{__init__,api,core}.py` now cite the method (Ishii &
  Tahara, J. Phys. Chem. B 117(39), 11414–11422 and 11423–11432, 2013,
  doi:10.1021/jp406861u, doi:10.1021/jp406864e) and the single-molecule
  application the code was written for (Kondo et al., Proc. Natl. Acad. Sci.
  USA 116(23), 11247–11252, 2019, doi:10.1073/pnas.1821207116).

- **Polarised fits with G ≠ 1 divide the whole VH signal by G.** The engine
  divided the ideal VH decay by G before the l1/l2 mixing, so the parallel light
  that l2 mixes into the VH detector kept a factor of G. With IMP.bff 76101d97b
  the TCSPC models and the MFD patterns use
  `f_VV = f (1 + (2 - 3 l1) r)` and `f_VH = f (1 - (1 - 3 l2) r) / G`, where
  `G = S_VV/S_VH`. Fits with G = 1 or without mixing (l1 = l2 = 0) do not change;
  at G = 1.2, l1 = 0.03, l2 = 0.04 the curves move by up to 0.5 % (VV) and
  1.8 % (VH).

- **The Count Rate tool opens on the web page.** Its window imported the command
  line module, which needs `click`; the page does not ship that package.

- **A project with a loaded dataset could not be saved to MMFDB** when one of its
  history events was recorded under a name with underscores (`dataset_add`): the
  database takes only the dictionary's names (`dataset.add`).

### Changed

- **Burst folder export** (*File → Data*, was *Legacy Export*) is the one place that writes a burst folder, also with
  `csc export-burst-folder m000.pto folder`. It writes one `.bur` per photon file and the `Info` folder. The CSV files of
  ALEX-Suite come from the same window or from `csc alex-suite export-csv`.
- **Units in round brackets** and written-out labels in all tools; fits are listed by the name of their
  model; the detector setup has one name.
- **Messages are sentences**; files are shown by name, with the path as the tooltip.
- **The legend of a plot** takes the corner with the least data.
- **Accessible volumes use IMP.bff's faster link search by default.** Volumes are
  about 4 to 11 % smaller than with the search of the FPS program and mean dye
  positions move by up to 0.4 A; quenching estimates of a site can change a lot.
  Set `IMP_BFF_AV_LINK_SEARCH=fps` for the previous numbers.

- **`chisurf/core`'s loose single-file modules are grouped into named subpackages**, because a flat top level mixing registries, GUI-seams, helpers and CLI made the core's shape unreadable. Four groups emerge: `core/runtime/` holds the execution seams (`presentation`, `progress`, `analysis_cache`, `compat`); `core/registry/` holds the machine-readable registries (`tttrlib`, `parameter_groups`, `file_formats` with its JSON); `core/support/` holds the cross-cutting helpers (`i18n`, `http`, `decorators`, `labels`, `units`, `expressions`, `common`); and `core/plotting/` holds model-side plot data (`transforms`, the old `plot_transforms`). `cli.py` + `cli_support.py` became the `core/cli/` package — the `csc` entry point is unchanged. The de-facto core API (`data`, `datastore`, `curve`, `base`, `parameter`, `nodes`, `info`) stays at the top level. Dead code left: `core/utils.py` (a vendored Python-2-era unittest backport with zero importers anywhere) is deleted, and `core/parameter_group_registry.py` remains only as a re-export shim because the ndxplorer submodule imports that path. The move also surfaced and fixed a latent bug: the CLI's plugin discovery derived `chisurf/plugins` from `__file__` and silently found nothing from the new location — the registration tests caught it, and the path is now derived correctly. Two import-time debug scripts that dumped PNGs into the working directory on every pytest run (`test/tcspc/test_irf.py`'s pasted tail and the assertion-free `test_irf_truncation.py`) are gone.

### Added

- **Fifth Wikipedia mining tranche (structural alignment).** Kabsch 1976 and 1978
  added to `docs/references/bibliography.yaml` and cited from the molecular
  viewer guide's structural alignment section. The MD trajectory domain
  confirmed the harvest saturation: 7 articles, 173 works, 2 landed.
  (`docs/references/bibliography.yaml`, `docs/guides/44_molecular_viewer.md`)

- **Lumis Quest left prototype stage.** The dark manifold's ruins are worth entering: every collapsed premises can be **salvaged** once for a crafting reagent, deterministic per cell so a reload cannot reroll the find (this also fixes a crash — the action key called salvage methods that did not exist). The battle screen is a **place** now instead of two flat rectangles: a banded sky, a silhouetted treeline and ground tiled with the land's own terrain art, all read off where Iris stands and which side of the manifold she is on. And with the model off, a page's keeper now speaks **from the page they keep** — its opening claim and a seeded "Did you know?" — instead of the shared greeting bank.

- **ChiMOL contours density maps 5–10× faster, and the level drag is live.** A 180³ map took 500–770 ms per contour and now takes ~100 (the reference viewer's habits, ported: the map is read in its own precision, normals are sampled only at surface vertices, and the range/histogram/recent contours are computed once and remembered — a colour edit, an opacity change or a surface/mesh toggle no longer re-runs marching cubes at all). Dragging a level now lets the surface follow at a reduced budget with the full contour cut on release, and a level change swaps only the map's own scene objects instead of re-meshing every representation in the scene. The in-viewport controls now follow Chimera's volume panel: a persistent selected threshold that the colour well, alpha slider and level readout act on, a working colour picker (a palette drawn in the panel, so it also works in the browser — the old well cycled presets by marker index and could not change a colour twice), and drag-off-the-histogram to delete a level. The third display style is now Chimera's `solid` — direct volume rendering, the histogram markers composited as an unlit colour/opacity transfer function — replacing the opaque box-per-voxel that read as a wall of cubes; the `volume` command stops refusing and switches a map to it. And the `mesh` style stopped drawing random chords: the line pipeline had silently ignored index lists (the map wireframe was the only indexed line geometry in the tree), and the fixed wireframe now follows Chimera's defaults — square mesh (only edges in grid planes) with normal-shaded lines. Map surfaces gained **quality presets** wrapping Chimera's rendering options — `coarse` / `normal` / `smooth` (its surface smoothing) / `fine` (its surface subdivision, then smoothed) — from a new row in the density panel or `volume_quality map, smooth`. Two of Chimera's map tools are ported — **Hide Dust** (`hide_dust`: hide disconnected contour crumbs below a size, `show_dust` restores) and the **Gaussian filter** (`volume_gaussian`: a smoothed copy as a new map) — and a new **Tools** menu groups the working tools into Map / Measure / Panels submenus, every entry a typeable command. The in-viewport chrome became real windows: the PyMOL object column is the **Object List** window and the mouse block the **Mouse** window (snapped top- and bottom-right at first start), every window has a visible close button, windows **snap to sides and corners and anchor there** (overshooting the edge counts as hitting it; anchored windows follow their edge through resizes; the glue is announced live by an accent border and edge bands while dragging; `set window_snap, off` disables it), windows **stick to each other** — dragged near another window they snap flush and aligned, windows that touch move as a group (the partners light up while dragging; Shift-drag detaches one), and placements/visibility/fold state are **remembered between restarts**. The density panel gained per-map **eye** (show/hide) and **close** (unload) buttons. In-viewport windows keep out of the prompt/status band; the mouse block wears chimol's own colours instead of PyMOL's; **hover tooltips** explain every chrome control (object-menu letters, mouse-binding cells spelled out, the density panel's buttons); the **object list has an eye** per row — the eye shows/hides, the name activates (`activate` command); the density panel opens more compact; `load_map` opens EMDB maps at their **deposited contour level**; and the hierarchy panel's switches now hide the object whose tree they show — with a map active they used to act on the map and do nothing visible. Menu saves go through a real **file dialog** (Save Molecule As…, Save Image As…, Export) instead of a filename text box; the Qt status bar is replaced by the viewer's **own status line** (bottom-right, browser-capable, switchable); the chrome is **fully strippable** via `show_menubar` / `show_toolbar` / `show_command_line` / `show_status` — all off leaves a bare 3-D viewer for embedding; the **Build menu** appears with the editing tools that already existed (bond/unbond with orders, remove, alter, pseudoatom, h_add, mutagenesis) and Edit ▸ Undo/Redo are wired to the real commands; and an **atom-selection bug** is fixed — at the Atoms mouse-selection level, `show <rep>, sele` changed the whole residue instead of exactly the picked atoms. The scene exports as a **3-D model**: `save figure.glb` writes binary glTF — the format PowerPoint places on a slide via Insert ▸ 3D Models — and `.stl` / `.wrl` write STL and VRML 2.0; spheres and sticks are tessellated back from their impostors, colours carried per vertex, all under **File ▸ Export**.

- **ChiMOL's spheres and sticks are analytic primitives, not meshes.** `show spheres` on T4 lysozyme built 124,704 triangles in NumPy on every rebuild and now builds none — an impostor is the *exact* sphere where a tessellation is a polyhedron — and sticks went from 33,216 vertices to 2,768 capped cylinders with PyMOL's midpoint colour split. `ray` draws both. Separately, `as <representation>` was rebuilding the whole scene eleven times per command; it rebuilds once, so `as sticks` takes 9 ms instead of 81.

- **ChiMOL draws a cartoon 54× faster.** Showing a cartoon of T4 lysozyme took 4.4 seconds and now takes 82 ms: its 19,908 vertices missed the GPU compute threshold by ninety-two, and fell back to a CPU route that grows with vertex×atom pairs. The threshold for the per-vertex shading kernels is now set from measurements rather than guessed. The neighbour queries underneath are 4–12× faster too, and a bug that stopped structures loading in the browser went with them.

- **ChiMOL in a browser is now the same ChiMOL.** The page runs the viewer and the command layer the desktop runs — `load`, `as cartoon`, `as spheres`, `select`, `bg_color` all work in a tab — rather than a parallel browser-only viewer with its own commands, which is what it had. Along the way the engine stopped needing SciPy at all (neighbour queries are an in-tree grid, the distance transform an in-tree exact transform), `fetch` works in a page, and the web server moved off port 8765, which ChiSurf's own server uses.

- **A selection looks like a selection again, and works in the browser.** The marker geometry moved out of the Qt widget into the engine, so a selection made in the sequence strip marks the molecule wherever ChiMOL runs, and `select resi 20-40` works in the web build. Two defects behind the "scattered dots" report are fixed with it: the markers were drawn by the *sphere* pipeline because their glyph was never read, and at PyMOL's three-pixel floor the indicator's three bands cannot exist — the width band is now 7–16 pixels, carried to existing profiles by a settings migration.

- **ChiMOL has a command line inside the viewport**, beside the docked console — PyMOL's internal/external split, both running the same command layer. It is drawn as GPU quads by the engine, needs no toolkit, and is what lets the browser build be typed at: Return focuses it, Tab completes, Up recalls, and command output and errors appear above it. Fixed with it: a headless `grab_image` had been returning the molecule without the panel since the chrome became quads.

- **The gamespace is pinned against silently vanishing**: a regression test asserts the Games hub stays menu-visible regardless of `plugins.show_demo_plugins`, all six games (Lumis Quest included) stay listed in it, and the individual games stay out of the production menus — the arrangement that resolved "the built-in games appear to have disappeared".

- **License tracker** (`build_tools/license_tracker.py`):
  - Generates `doc/licenses.md` + `doc/licenses.json` from the dependencies declared in `pyproject.toml`, resolved against installed package metadata (overrides for packages that ship none), plus the bundled compiled components; no JS/wasm is bundled anywhere in the tree.
  - The report opens with the compatibility answer: current license GPL-2.0, most permissive possible **GPL** — the binding constraint is **PyQt5/sip** (GPL v3), which also surfaces the GPL-2.0-only vs GPL-3.0-only combination wrinkle worth a deliberate call.
  - `--check` mode and `test/test_license_tracker.py` fail when a new dependency arrives without a classifiable license, so the answer stays current.

- **Implemented the first PRD-02 sample-tracking foundation**:
  - Added `SampleDefinition`, `sample_manager` CRUD/link helpers, and `measured_sample` relationship vocabulary.
  - Added a modal sample picker and TTTR/PCH/PDA import integration that stores `sample_id` in dataset metadata.
  - Project archiving now links dataset artifacts to samples, and mmfdb-admin raw/processed tables show linked sample names.
  - Added MMFDB sample manager regression tests.

- **Refactored root tests and prototypes into permanent test suite**:
  - Moved functional `chimol` command tests from root to `test/plugins/test_chimol_*.py` using `pytest`.
  - Consolidated Windows-specific path and file-handle tests into `test/core/test_win_unicode_paths.py`.
  - Migrated core dataset grouping verification to `test/core/test_grouping.py`.
  - Archived experimental prototypes and debug-specific scripts in `AGENT/TEST/` and `AGENT/MD/` per `AGENTS.md` guidelines.

- **macOS App Bundle Build now generates a `.dmg` artifact**:
  - Updated `build_tools/osx/build-osx-app.sh` to create a disk image (`.dmg`) using `hdiutil`.
  - The DMG contains the `ChiSurf.app` bundle and a convenient link to `/Applications`.
  - Updated `.github/workflows/pixi-ci.yml` to propagate `CHISURF_VERSION` to the DMG build step via `$GITHUB_ENV`.
  - Fixed a regression in `build-osx-app.sh` where `PYTHONPATH: unbound variable` caused CI failures by quoting the launcher heredoc delimiter.
  - Hardened the `ChiSurf` launcher to use absolute paths for `PYTHONPATH` and `QT_PLUGIN_PATH`, ensuring the bundle remains self-contained regardless of the current working directory.

### Removed

- **Dropped the `pdb2pqr` dependency.** ProteinMC's statistical hydrogen-bond
  potential only ever used one hydrogen per residue — the backbone amide
  `H` — from the structures `pdb2pqr` protonated. `Structure.protonate()`
  now builds that atom in-tree from ideal geometry instead of shelling out
  to an external all-atom protonation tool, so `pdb2pqr` is no longer a
  dependency (removed from `pixi.toml` and the `full` extra).

### Changed

- **Hidden-Markov fitting runs on the photon library's compiled lattice.** The
  forward, backward, posterior and Viterbi recursions were compiled in-tree; they
  are now one implementation in the library, shared rather than duplicated, and
  **1.1–1.6× faster** than what they replace. Results are unchanged: the lattice
  is checked bit-for-bit against a recording of the previous kernels, which was
  itself cross-checked against hmmlearn.

- **Live acquisition decodes BH SPC-130 records with the photon library's own
  decoder.** The acquisition tool carried a hand-maintained numba transcription
  of the library's record processor, written because the library exposed that
  decoder only behind a *file* reader while acquisition decodes records
  arriving from the card in memory. It exposes `decode_records` now, so the
  transcription is deleted and the format has one implementation again.
  Verified against two real `.spc` files: identical macro times, micro times,
  routing channels and overflow counter, so nothing about decoded data changes.
  The wrap counter is still carried across chunk boundaries — that is the part
  acquisition owns, and the test now pins it by decoding a real file in
  4096-record chunks rather than by comparing two copies of the same algorithm.

### Removed

- **GROMACS XTC trajectories are no longer read.** ChiSurf reads DCD, which is
  lossless where XTC quantises, and writes DCD too — so a trajectory that only
  exists as `.xtc` has to be converted by the tool that wrote it. This removes
  the XDR bit-unpacking decoder, the only place in ChiSurf where coordinates
  were rescaled on the way in (XTC is nanometres, everything else ångström).
  File dialogs, the converter's format list and the CLI help no longer offer it.

### Fixed

- **A hidden-Markov fit could silently stop improving.** If any observation was
  impossible under the current model, that sequence's expected transition counts
  became `nan` and — because the counts of every sequence share one accumulator
  — took the whole transition matrix with them, for that iteration and every
  one after it. The state posteriors stayed clean, so nothing looked wrong.
  An impossible sequence now contributes no transition counts.

- **The acquisition panel drew three of its controls on top of each other.**
  The output-folder row, the Save/Load Settings buttons and the whole "Show"
  group box were all placed at the same grid row, and Qt stacks overlapping
  cells silently: "Fluorescence Decays" and "Count Rate" sat behind the folder
  line edit and "Save Settings" on top of "Correlation Curve". All controls are
  now visible, and spare vertical space goes to the plot area instead of
  inflating the checkbox group.

### Changed

- **Maximum-entropy TCSPC now runs entirely in the photon library.** The
  `maxent_decay` plugin carried its own numba copies of the fractional IRF shift
  and the single-shot and periodic exponential convolutions. They are deleted;
  the lifetime and distance design matrices come from
  `tttrlib.tcspc_build_fi_lifetimes` / `tcspc_build_fi_distances` in one call
  each. Results agree with the numba original to 2.2e-15 relative -- the
  compiled loop contracts its multiply-add where the interpreted one did not --
  pinned by `test/fluorescence/test_maxent_tcspc_parity.py` against outputs
  recorded before the port landed. Delegating the *kernels* instead would have
  been 10.6× slower than numba — argument marshalling dominates a
  512-channel convolution — so the whole matrix crosses the boundary at once.

- **MMFDB: `flr_sample` is now the canonical sample-name source (flrCIF/pdbx-aligned)** ⚠️ *breaking*:
  - `flr_sample.description` now holds the **display name** (the sample's primary
    human-readable identifier); the optional longer free-text description is stored
    in `flr_sample.details`. Previously `description` held the long text and the
    name lived only in the `mmfdb_sample` index, which caused nameless/missing
    samples in the dataset browser and a dual-write across the two tables.
  - Sample reads (browser, mmfdb-admin) now resolve the name from the authoritative
    `flr_sample` row rather than the `mmfdb_sample` index. Existing names are
    backfilled on schema migration.
  - **Migration note for API consumers**: any code that read `flr_sample.description`
    as the long description must now read `flr_sample.details`; `description` is the
    display name. The structured-sample full-description API exposes `description`
    (display name); `details` is persisted on the row.
  - Updated `test_mmfdb_admin_prd02b_structured_sample_services` to assert the new
    semantics and that the long description is preserved in `flr_sample.details`.

- **Cleaned up project root directory**:
  - Removed over 40 temporary scripts, old reports, and junk files from the root.
  - Moved legacy notebooks to the `notebooks/` directory.
  - Organized agent-generated reports, audits, and core agent documentation (`AGENTS.md`, `AGENTS_PLAN.md`, `handover.md`, `ROADMAP.md`, `TODO.md`) into the `AGENT/` directory.
  - Established `AGENT/TEST/` as the canonical location for temporary/ad-hoc development scripts.

### Fixed

- **Quiet by default, everywhere the level was set**:
  - ndX's `WARNING` default was being re-raised to `INFO` by chisurf itself on import — from `chisurf/__init__.py`'s import-time default, its settings fallback, and the shipped `settings_chisurf.yaml` (`log_level: 20`). All three now default to `WARNING` (30); a settings file or `CHISURF_LOG_LEVEL` stating a level is honoured as before.
  - The plot-update hot path's f-string log calls use lazy `%` formatting; measured logging overhead on a 50k-point `update_plots` is 2 µs (0.8 %) — the hot path is unchanged with logging enabled vs removed.

- **ndX: cryptic buttons carry short labels**:
  - The seven emoji-only main-window buttons are now `📁 Browse`, `📊 Data`, `🎨 Contrast`, `🔄 Update`, `🧹 Clear`, `📷 Screenshot`, `💾 Save`; the axis rows' single-letter `u`/`r` buttons read `Set`/`Auto`, and the `Auto` buttons gained the tooltip they never had.
  - Icons are paired with labels, not replaced; button sizes and spacing unchanged.

- **ndX: the playback readout is a hover, not a permanent row**:
  - The `slice X/Y · N points` info line under the transport was always visible for information rarely needed. It is removed from the panel; the same live readout is now the tooltip of the Step row (row, slider and value box), refreshed on every step and across panel rebuilds. The step value box already sits to the right of the slider.
  - Regression test `test_playback_panel.py::test_the_readout_is_a_hover_not_a_row`.

- **ndX: the DataFrame Editor opens a burst table in ~0.2 s instead of ~5 s**:
  - chitable retired `DataFrameSource` (deliberately pandas-free); ndX's import of it raised, the ImportError was swallowed by the standalone-fallback machinery, and every ChiSurf user silently got the per-cell `QTableWidget` editor. The container read itself was never the problem (0.12 s profiled).
  - The chitable branch now adapts the frame through `ArraySource` with cell edits written back to the frame; the public surface (`DataFrameEditor(df)`, `.dataframe`, `edit_dataframe`) is unchanged.
  - The standalone fallback hoists the per-cell `df.iloc[i, j]` to per-column arrays and bounds the column-resize scan.
  - A guard test now fails loudly if the chitable branch ever rots into the fallback again while chisurf is importable.

- **ndX: the window is titled by the opened file's name, and the log is quiet by default**:
  - Opening a file never set a window title at all; the only path on screen was the header's working-directory field. `open_files` now titles the window `ndX - <filename>` (`(+N)` for multi-selection, kept on append), the same convention the mmfdb-admin/trace-browser launchers already used; the full path(s) are the header Path field's tooltip. Tests: `test_window_title.py`.
  - Default log level is `WARNING` instead of `INFO` (ndX logged every plot update and file operation); `-v/--verbose` restores `INFO`, `--debug` unchanged.

- **ndX: clicking the 2D histogram while the Gaussian-Fit dock is activated now adds a local Gaussian instead of starting a selection**:
  - Point mode existed but only the `Fit Gaussians` menu action armed it; reaching the dock's tab directly left clicks rubber-banding a new selection.
  - The dock area's `currentChanged` now drives the same visibility hook: point mode is armed exactly while the Fit tab is the activated tab, and disarmed when any other tab is activated or the tab is hidden.
  - Regression test `test_dock_conversion.py::test_switching_to_the_fit_tab_arms_point_mode`.

- **Fixed `RuntimeError: wrapped C/C++ object of type WgpuRenderer has been deleted` at app shutdown**:
  - Qt destroys an embedded widget without a `closeEvent`, so `rendercanvas` kept the canvas registered as open; at `aboutToQuit` its loop probed the dead wrapper, and PyQt raises `RuntimeError` where the loop's guard expects `AttributeError`.
  - Both canvas sites (`chimol` `WgpuRenderer`, `chigame` `gpu.create_widget`) now mark the canvas closed via a `destroyed` hook that writes only through the captured instance dict, which survives the C++ half's deletion.
  - Verified by destroying the parent widget and calling `loop.stop(force=True)`: crashed before, clean after; `test_wgpu_view.py` 26/26.

- **Fixed Chimol RMF rendering scale mismatch (nm/Å-like distortion)**:
  - `MolView.set_rmf_data` now centers and scales RMF coordinates and radii by `_scale_factor`, matching `set_frames` and `add_structure`.
  - Previously RMF-loaded structures were displayed in raw Angstrom units while cartoon/bond/bead sizes were scaled, causing distorted or "weird" rendering.
  - Added regression test `test_set_rmf_data_scales_frames_and_radii_consistently`.

- **Resolved submodule compilation errors with outdated Eigen**:
  - Added `eigen` and `cmake` to the macOS and Linux distribution environments and configured `CMAKE_PREFIX_PATH` and `CMAKE_ARGS` to ensure submodules (like `LabelLib`) use the modern Eigen version from the environment instead of their bundled legacy versions. This fixes compilation errors on newer compilers (AppleClang 17).

- **Resolved CMake compatibility errors with submodules**:
  - Pinned `cmake < 3.27` in `rattler-recipe/recipe.yaml` and `.github/workflows/pixi-ci.yml`. This preserves compatibility for older submodules (like `LabelLib`) that use `cmake_minimum_required(VERSION < 3.5)`, which was removed in newer CMake versions.

- **Resolved missing Bioconda channel in build scripts**:
  - Added `bioconda` channel to `micromamba` and `rattler-build` commands in `build_tools/osx/build-osx-app.sh`, `build_tools/linuxdeploy/build.sh`, and `build_tools/run_rattler_build.py` to resolve missing `tttrlib` dependency on macOS and Linux.
  - Conditionally excluded `bioconda` on Windows in `run_rattler_build.py` and `.github/workflows/pixi-ci.yml` to honor the existing pip-based `tttrlib` installation on that platform.


- **Optimized NDXplorer data loading with background computation and caching**:
  - Offloaded expensive data processing and column computation to background threads to prevent UI blocking.
  - Implemented `FileMetadataCache` in `modules/ndxplorer` to accelerate subsequent loads of previously processed datasets.
  - Resolved UI hang during large folder ingestion by ensuring background tasks do not block the main event loop.

- **Improved NDXplorer plot responsiveness and axis selection**:
  - Fixed root cause of empty axis selectors after folder-drop loads by hardening parameter metadata collection.
  - Ensured UI correctly re-enables after all data loading and append paths.
  - Added automatic hiding of image-specific controls for non-image datasets.

- **Kristine FCS file loading now correctly restores count rate, acquisition time, and masks**:
  - Re-synchronized `read_kristine` indexing in `chisurf/fio/fluorescence/fcs/kristine.py` to match the non-transposed `(n_points, n_columns)` data layout.
  - Added full support for an optional 5th 'mask' column in Kristine FCS files and generic CSV datasets.
  - Corrected duration and count rate extraction from column 2 (indices `[0, 2]` and `[1, 2]`) and uncertainty/weight extraction from column 3.
  - Resolved a bug in `read_fcs` (`chisurf/fio/fluorescence/fcs/__init__.py`) where CSV-loaded datasets were not correctly populated into the internal dataset list.
  - This resolves a regression where count rates were read as near-zero (lag-time values), causing small weights and suppressed weighted residuals in FCS fits.
  - Extended `DataCurve` and `DataGroup` (`chisurf/data.py`) to properly store, serialize, and load mask data, fixing crashes when loading 5-column ASCII datasets.

- **Resolved Windows access violation crash during MCP server startup**:
  - Refactored GUI synchronization to ensure Qt objects (`_GuiExecutor`, `_GuiSyncInvoker`) are initialized on the main GUI thread during startup, avoiding `killTimer` and cross-thread destruction warnings.
  - Implemented explicit `asyncio` event loop policy for the MCP server thread on Windows, utilizing `ProactorEventLoopPolicy` for improved stability with HTTP transports.
  - Pre-initialized GUI executors during the `startup_interface` stage to eliminate race conditions and thread-safety issues during lazy initialization in background threads.
  - Added pre-import of `chisurf.mcp.server` in the main thread to ensure proper module and Qt class registration before the background MCP thread starts.

- **Fixed ValueError: too many values to unpack (expected 4) and associated "huge residuals" during Curve/DataCurve slicing**:
  - Resolved a fundamental regression in `Curve.__getitem__` (in `chisurf/curve.py`) where incorrectly using `d.flatten()` on 2xN arrays caused slices to return x-axis values (time/lags) as y-axis values (correlation/amplitudes).
  - Updated `calculate_weighted_residuals` in `chisurf/fitting/__init__.py` and `DataCurve.save` in `chisurf/data.py` to handle the 5-tuple returned by `DataCurve` slicing.
  - Refactored `DataCurve.__getitem__` in `chisurf/data.py` to directly access data properties, bypassing the unstable legacy `super()` implementation.
  - Corrected `DataCurve.__getitem__` type hints for better developer visibility and tool consistency.
  - This fix restores accuracy to FCS fits, weighted residual plots, and chi-squared calculations which were broken by the cross-axis slicing error.

- **Resolved persistent SIGBUS (EXC_ARM_DA_ALIGN) startup crash on macOS ARM64 (Apple Silicon)** by sanitizing UI elements (Emojis, special symbols) that triggered incompatible rendering paths in CoreText.
- **Hardened `build-osx-app.sh` by removing `DYLD_LIBRARY_PATH`** to prevent library conflicts with system frameworks and ensured the ribbon correctly renders in-window by changing `RibbonBar` inheritance from `QMenuBar` to `QWidget`.
- **Fixed `ModuleNotFoundError` for `chisurf.plugins._dev` in bundled application** by implementing a global development-plugin proxy system in `chisurf/plugins/__init__.py`.
- **Restored `ChiSurf.icns` icon association and launcher environment fixes** for the macOS application bundle.

### Changed

- **Updated `quest` dependencies for NumPy 2.0 compatibility**:
  - Updated `modules/quest/pyproject.toml` to require `numpy >= 2.0`.
  - Removed obsolete `pymol-open-source` dependency from build environment.

- **ChiSurf distribution now managed exclusively by pixi with rattler-build**:
  - Removed conda-build recipe (`conda-recipe/` directory deleted) — superseded by `rattler-recipe/`
  - Removed `.condaignore` file (conda-build-specific)
  - Removed `micromamba` from runtime dependencies; moved to `[feature.build.dependencies]` in `pixi.toml`
  - All build and distribution tasks now use `pixi run` with the `build` feature
  
- **Implemented dynamic entry points discovery for build recipes and installers**:
  - Created `rattler-recipe/collect_entry_points.py` to dynamically discover all entry points at build time from two sources:
    1. Static entry points from `pyproject.toml` (`[project.scripts]` and `[project.gui-scripts]`)
    2. Dynamic plugin entry points via AST-parsing of `cli_entrypoint` variables in `chisurf/plugins/*/` `__init__.py` files
  - Added `collect-entry-points` pixi task (required before build) that generates `rattler-recipe/entry_points.json`
  - Updated `rattler-recipe/recipe.yaml` to load entry points from generated JSON instead of hardcoding — supports all 26 entry points (18 static + 8 dynamic from plugins)
  - Updated `build_tools/win/create_installer_script.py` to read from `entry_points.json`, enabling plugin CLI entry points to appear in Inno Setup installer menus
  - Updated `build_tools/win/build-setup.bat` to call entry points collection before package builds
  
- **Updated CI workflow for pixi-based distribution and GitHub Releases**:
  - Renamed `.github/workflows/conda-release.yml` → `build-release.yml` (more accurately reflects pixi-based build)
  - Removed Anaconda.org upload step (no longer conda-centric)
  - Added GitHub Releases upload for tagged releases using `softprops/action-gh-release@v1`
  - Artifacts (`.conda` and `.tar.bz2` packages) are now uploaded to GitHub Releases on tag creation
  
- **Windows installer (`setup.exe`) remains on build path**:
  - Inno Setup flow preserved; uses pixi-managed environment instead of raw micromamba
  - `build-setup.bat` still creates distributable environment via `micromamba create` (now a build-only dependency)

### Added

- **VV/VH G-factor plugin now supports slow-dye (FP) anisotropy-mixing calibration in estimate mode**: after fast-dye tail matching for `g`, users can load a separate FP VV/VH file to estimate linked `l1/l2` from steady-state anisotropy (`rho` default `16 ns`, lifetime estimated from decay first moment).
  - Added FP controls/outputs and estimate warnings in `chisurf/plugins/vv_vh_g_factor/__init__.py` (`load_fp_vv_vh_file`, `calculate_fp_mixing_estimate`, linked `l1=l2` solve, `dt` input, editable `tau`/target `rS` with manual override toggles, single `l1/l2` estimate output).
  - Moved VV/VH g-factor plugin controls into a Designer-editable UI file `chisurf/plugins/vv_vh_g_factor/wizard.ui` and simplified linked output display to a single `l1/l2 est` field.
  - Updated VV/VH plotting in `chisurf/plugins/vv_vh_g_factor/__init__.py`: tail-matched decays (`VV` and `VH*G`) are now overlaid in the main decay plot, and the secondary plot now shows time-resolved anisotropy `r(t)` with uncorrected/corrected traces.
  - Added direct manual override inputs in `chisurf/plugins/vv_vh_g_factor/__init__.py` / `chisurf/plugins/vv_vh_g_factor/wizard.ui`: editable `g` value (accepted on user entry) and editable linked `l1/l2` value (accepted directly on user entry).
  - Clamped anisotropy display range to `[-0.5, 1.5]` in the `r(t)` plot for both fast and slow dye traces.
  - Switched VV/VH plugin entry points to dynamic loading (`importlib`) in `chisurf/gui/widgets/experiments/tcspc/csv_tcspc_widget.py` and `chisurf/gui/widgets/wizard/tttr_channeldefinition/tttr_channel_definition_tttr_io.py`.
  - Updated the TCSPC CSV reference button flow in `chisurf/gui/widgets/experiments/tcspc/csv_tcspc_widget.py` to propagate plugin-derived `l1/l2` only when FP/slow-dye calibration was actually processed (`fp_estimate_available`), in addition to `g` and `vh_shift`.
  - Updated TCSPC CSV reference launch to initialize VV/VH plugin `dt [ns/ch]` from current reader settings (`dt` + optional rebin scaling) in `chisurf/gui/widgets/experiments/tcspc/csv_tcspc_widget.py`.
  - Migrated batch decay processing into `chisurf/plugins/vv_vh_g_factor/__init__.py` (new `Batch...` action): now opens as a modal batch window and applies full corrected anisotropy processing (`g`, `l1`, `l2`, shift, optional background correction) while exporting VV/VH-anisotropy-compatible batch outputs (`filename`, `r_inf`, `region_min`, `region_max`, `bg_vv`, `bg_vh`, `g_factor`).
  - Simplified FP override UX in `chisurf/plugins/vv_vh_g_factor/__init__.py` / `chisurf/plugins/vv_vh_g_factor/wizard.ui`: removed manual tau/rS checkboxes; entering values in `tau` or target `rS` now directly enables manual override and supersedes computed values.

### Deprecated

- **Deprecated embedded browser plugin and moved notebook opening to system browser**.
  - Marked `chisurf/plugins/misc/browser/__init__.py` (`Tools:Miscellaneous:Browser`) as hidden/deprecated (`menu_hidden = True`, `deprecated = True`) so it no longer appears in normal plugin menus.
  - Updated notebook menu launch in `chisurf/gui/__init__.py` (`populate_notebooks` / `add_notebook`) to open notebook URLs via `webbrowser.open_new_tab(...)` instead of routing through the embedded browser plugin.

- **Deprecated plugin**: `chisurf/plugins/vv_vh_anisotropy/__init__.py` (`VV/VH Anisotropy Decay`) is now marked obsolete.
  - Added plugin metadata flags (`menu_hidden = True`, `deprecated = True`) so it no longer appears in normal plugin menus.
  - Added explicit runtime deprecation warning and in-window notice to direct users to the VV/VH G-Factor + reader anisotropy workflow.
  - Improved `r(t)` computation in `chisurf/plugins/vv_vh_g_factor/__init__.py` to use separate `l1` and `l2` terms in the anisotropy denominator; corrected traces now use active corrected parameters (`g`, `l1`, `l2`) while raw traces remain uncorrected (`l1=l2=0`).
  - Extended detector wizard integration in `chisurf/gui/widgets/wizard/tttr_channeldefinition/tttr_channel_definition_tttr_io.py` (`on_calc_g_factor`) to prefill FP `dt` from effective microtime resolution and propagate plugin-provided `l1/l2` estimates to detector setup fields alongside `g_factor`.
  - Added focused calibration math coverage in `test/test_vv_vh_g_factor_fp_calibration.py`.

- **Completed Phase 11 - Advanced Undo/Redo Features**: Enhanced the undo/redo system to support complex model operations and improved history navigation UX.
  - Added model actions (`model_add_component`, `model_remove_component`, `model_normalize_amplitudes`, `model_absolute_amplitudes`, `model_change_irf`, `model_unload_irf`, `model_update`, `model_set_correction`, `model_set_linearization`, `model_unload_lintable`, `model_unload_background_curve`, `model_remove_local_fit`, `model_clear_local_fits`, `model_append_global_parameter`, `model_append_fit`) to state-bearing actions for undo/redo navigation in `chisurf/gui/widgets/history_browser.py` (`_is_state_action`).
  - Extended domain snapshot capture in `chisurf/history_replay.py` (`capture_domain_snapshot`) to include comprehensive model state (components, configuration, IRF settings, corrections, etc.).
  - Implemented model state reconstruction in `chisurf/history_replay.py` (`reconstruct_model_state`) to rebuild model configuration and component state from history events.
  - Added model state application in `chisurf/gui/main.py` (`_apply_model_state`) to apply reconstructed model state during history navigation, including component add/remove operations, IRF changes, correction settings, and other model configurations.
  - Updated snapshot-to-replay conversion in `chisurf/history_replay.py` (`snapshot_to_replay_state`) to handle model state.
  - Added comprehensive tests in `test/test_history_replay_state.py` (`test_reconstruct_model_state`, `test_reconstruct_model_state_multiple_fits`) for model undo/redo functionality.
  - Cross-reference: `AGENTS_PLAN.md` Phase 11, `handover.md` Phase 11 completion.

### Added

- **NDXplorer now supports drag-and-drop for `.er4` sampling files**: 
  - Dropping `.er4` files onto the preview area now automatically triggers the sampling import dialog.
  - Implemented in `modules/ndxplorer/ndxplorer/utils/working_path_helpers.py`.

- **Added dataset masking support in NDXplorer**:
  - Implemented `MaskDrawingWidget`, `MaskOverlayWidget`, and `DrawingOverlayWidget` in `modules/ndxplorer` for interactive ROI-based masking of 2D datasets.
  - Integrated drawing overlay layer into surface plots for immediate visual mask feedback.

- **Added test fixtures for NDXplorer masking**: 
  - Included sample fluorescence data and unit test fixtures for dataset masking validation in `modules/ndxplorer/ndxplorer/tests/fixtures/`.

- **Dev Mode Source Jumping**: Developer-focused feature for navigating from UI elements to their source code locations.
  - Added `is_dev_mode()` and `dev_mode_settings()` helpers in `chisurf/settings/__init__.py` to gate dev-mode features (mirrors `enable_experimental` setting).
  - Added `chisurf/gui/devtools/source_jump.py` with source resolution functions (`resolve_widget_source`, `resolve_object_source`, `resolve_focused_widget_source`, `resolve_fit_window_source`, `open_in_editor`) for mapping widgets/objects to source file locations.
  - Added `chisurf/gui/widgets/code_badge.py` with `CodeBadgeButton` (tiny floating `</>` overlay) and `install_code_badge()` for adding jump-to-source buttons on widgets.
  - Upgraded `chisurf/plugins/misc/code_editor/text_editor.py` (`CodeEditor`) with `open_file(path, line)` and `goto_line(line)` methods for line-aware source navigation.
  - Modified `chisurf/gui/decorators.py` (`init_with_ui`) to store `_chisurf_ui_path` on widgets for `.ui` file resolution.
  - Added code badges on main dock panels (`Read data`, `Datasets`, `Analysis`, `Plot settings`, `History`, `Macro`) and MDI fit windows when dev mode is enabled.
  - Added Developer menu with "Open Source for Focus" (`Ctrl+Alt+J`), "Refresh Code Badges", and "Dev Mode Settings..." actions.
  - Added `gui.dev_mode` settings section in `chisurf/settings/settings_chisurf.yaml` for badge visibility and location configuration.
- **History checkpoint system for faster undo/redo navigation**: large history streams now use periodic state snapshots to accelerate cursor jumps, avoiding full event replay from the start.
  - Added checkpoint infrastructure in `chisurf/history.py` (`OperationHistory.__init__`, `set_checkpoint_capture`, `create_checkpoint`, `get_checkpoint_before`, `get_events_from_checkpoint`, `clear_checkpoints`, `checkpoint_count`, `_maybe_create_checkpoint`).
  - Added domain state capture function in `chisurf/history_replay.py` (`capture_domain_snapshot`) to serialize current datasets, fits, parameters, links, fit ranges, and setup state.
  - Added snapshot-to-replay-state converter in `chisurf/history_replay.py` (`snapshot_to_replay_state`) for applying checkpoint state during cursor navigation.
  - Updated history cursor handler in `chisurf/gui/main.py` (`_on_history_cursor_changed`) to use checkpoints when available, falling back to full event replay if no checkpoint exists.
  - Wired checkpoint capture into history browser setup in `chisurf/gui/main.py` (history browser placeholder replacement).
  - Default checkpoint interval is 50 events; checkpoints are automatically invalidated when history is loaded/replaced.

### Fixed

- **macOS app bundle (`ChiSurf.app`) did not work — three bugs fixed in `build_tools/osx/build-osx-app.sh`**:
  1. **`PYTHONPATH: unbound variable` crash at build time**: heredoc delimiter was unquoted (`<< LAUNCHER`), so bash expanded `$PYTHONPATH` at write-time; `-u` flag in `set -euo pipefail` aborted the build. Fixed: `<< 'LAUNCHER'` (quoted delimiter).
  2. **"No such file or directory" for python at launch time**: `SCRIPT_DIR` in the launcher resolved to `ChiSurf.app/Contents` instead of `ChiSurf.app`, causing doubled paths (`Contents/Contents/bin/python`). Fixed: `cd "$(dirname "$0")/../.."` to go two levels up correctly.
  3. **Missing dylibs (`libquadmath`, Qt, HDF5, etc.) caused `numpy` ImportError**: only 4 dylibs were hardcoded for copying; all transitive dependencies were absent. Fixed: `cp -a "$APP_PATH/lib/"*.dylib` copies every dylib from the conda env.
  - Also hardened the launcher: `PYTHONNOUSERSITE=1` prevents user site-packages interference; `PYTHONPATH` is set exclusively (not appended) so the dev tree can't shadow bundle packages; `cd "$HOME"` at startup avoids the CWD being picked up as a package root; `QT_PLUGIN_PATH` points into the bundle.

- **TCSPC convolve widget FWHM display now updates even when synthetic IRF is active**.
  - Added `ConvolveWidget._refresh_fwhm_display` in `chisurf/models/tcspc/widgets/convolve.py` and wired it into initialization/state/IRF-change/unload paths so the FWHM field is populated from the active IRF model even without a loaded external IRF curve.

- **TTTR Audifier now opens as its own top-level window instead of a dock widget**.
  - Updated `chisurf/plugins/tttr/audifier/__init__.py` (`_bootstrap_plugin`) to stop docking into the main window and always show a standalone widget window.

- **Plugin visibility now defaults to hiding broken and CLI-only plugins unless dev/experimental mode is enabled**.
  - Updated plugin filtering in `chisurf/gui/__init__.py` (`populate_plugins`), `chisurf/gui/widgets/ribbon/ribbon_plugins.py` (`_create_plugins_category`), and `chisurf/gui/widgets/ribbon/ribbon_categories.py` (`_add_setup_plugins_to_main`, `_add_help_plugins_to_main`).
  - In normal mode, broken and CLI-only plugins are hidden entirely; in dev/experimental mode they remain visible for diagnostics.

- **Global-fit dataset could be removed accidentally**: dataset removal guard checked only `"Global Dataset"`, so reserved `"Global-fit"` entries could disappear.
  - Added canonical global-dataset guard in `chisurf/macros/core_data.py` (`_is_global_fit_dataset`) and applied it to dataset removal.
  - Added explicit restore operation `restore_global_fit_dataset` in `chisurf/macros/core_data.py` and exposed action `dataset.restore_global_fit` in `chisurf/actions/dataset_actions.py`.

- **MCP fit feedback ergonomics for LLM agents**: fit quality had to be inferred indirectly, making autonomous retry logic brittle.
  - Added per-fit `chi2` in `describe_state` output in `chisurf/mcp/server.py`.
  - Added `get_fit_quality` MCP tool in `chisurf/mcp/server.py` to report fit name/dataset/chi2 directly.
  - Added `run_fit_with_quality` MCP tool in `chisurf/mcp/server.py` to run fits with optional retries and return before/after chi2 plus improvement flags.

- **TCSPC CSV reader `dt` propagation bug in setup widget**: when "scale with rebin" was off, `dt` was incorrectly rewritten as `1.0 * rebin` instead of using the spinbox value.
  - Fixed `CsvTCSPCWidget.onParametersChanged` in `chisurf/gui/widgets/experiments/tcspc/csv_tcspc_widget.py` to preserve the user-entered `dt` when scaling is disabled.

- **IRF actions incomplete in action-controller path**: IRF unload/change behavior was partially broken due missing macro support and action->macro argument mismatch.
  - Added robust IRF resolution + unload implementation in `chisurf/macros/model.py` (`change_irf`, `unload_irf`).
  - Updated `chisurf/actions/model_actions.py` IRF actions to pass resolved fit objects (`fit=...`) instead of invalid `fit_idx` kwargs.

- **GUI IRF change regression for non-first fit windows**: IRF selection from a fit widget could target the wrong fit and the selected IRF was immediately cleared.
  - Updated `ConvolveWidget.change_irf` in `chisurf/models/tcspc/widgets/convolve.py` to resolve and pass the active fit-group index and to stop auto-dispatching `model.unload_irf` right after `model.change_irf`.
  - Updated `ConvolveWidget.onUnloadIRF` to unload IRF for the correct active fit group.
  - Hardened IRF actions in `chisurf/actions/model_actions.py` to default to `cs.current_fit` when `fit_index` is omitted.

- **TCSPC fit creation via MCP/GUI failed silently due missing widget handlers**: `fit.add` emitted history events but created no fits because per-dataset creation raised UI callback `AttributeError`s that were swallowed by the batch loop.
  - Restored missing IRF unload callback in `chisurf/models/tcspc/widgets/convolve.py` (`ConvolveWidget.onUnloadIRF`).
  - Restored missing lifetime UI button callbacks in `chisurf/models/tcspc/widgets/lifetime.py` (`LifetimeWidget.onAddLifetime`, `LifetimeWidget.onRemoveLifetime`, `LifetimeWidget.onAbsoluteAmplitudes`).
  - Added handler contract coverage in `test/test_convolve_widget_contract.py` to guard required callback presence.

- **MCP debug/control usability for live ChiSurf sessions**: MCP connection mode and diagnostics were difficult to debug from OpenCode when targeting a running GUI process.
  - Added MCP transport CLI options and streamable-HTTP runtime support in `chisurf/mcp/server.py` (`_parse_args`, `resolve_transport_kwargs`, `main`) so ChiSurf can expose a stable remote MCP endpoint.
  - Added minimal debug-oriented MCP tools in `chisurf/mcp/server.py` (`ping`, `list_runtime_vars`, `get_runtime_var`, `set_runtime_var`, `show_message`) for quick runtime inspection and on-screen PyQt message feedback.
  - Updated GUI MCP autostart invocation in `chisurf/gui/__init__.py` (`setup_gui` stage `start_mcp`) to launch MCP as streamable HTTP on `127.0.0.1:8765/mcp`.
  - Updated OpenCode MCP config in `opencode.json` to connect as remote MCP (`type: remote`, `url: http://127.0.0.1:8765/mcp`) instead of spawning a separate local MCP process.
  - Added focused coverage for transport kwargs in `test/test_mcp_server.py` (`test_resolve_transport_kwargs_streamable_http`, `test_resolve_transport_kwargs_stdio`).

- **Ribbon auto-fold not working after unpinning**: the ribbon would stay visible even when unpinned because the auto-fold timer was never started when toggling auto-fold on.
  - Fixed `toggle_auto_fold(enabled=True)` in `chisurf/gui/widgets/ribbon/ribbon_auto_fold.py` to restart the timer when enabling auto-fold.
  - Fixed `_setup_pin_button()` to stop the timer if ribbon starts pinned, preventing inconsistent state.
  - Removed redundant timer start from `__init__` since `_setup_auto_fold()` handles it.
  - Added `pinned` setting to `chisurf/settings/settings_chisurf.yaml` for visibility.
- **DataGroup classes now properly initialize unique_identifier**: `ExperimentDataCurveGroup` and `ExperimentDataGroup` were not passing `*args` and `**kwargs` to the `Base` class during initialization, causing `unique_identifier` to be missing from `meta_data` and raising `KeyError` when grouping datasets.
  - Fixed in `chisurf/data.py` by changing inheritance order to `class DataGroup(chisurf.base.Base, list)` so `super().__init__()` properly calls both base initializers.
- **DataGroup classes now have a filename property**: grouped datasets were missing the `filename` attribute that the dataset selector expects, causing `AttributeError` when updating the UI after grouping.
  - Added `filename` property to `DataGroup` in `chisurf/data.py` that returns the filename of the first member.
  - Fixed in `chisurf/data.py` (`DataGroup.__init__`) to forward `*args` and `**kwargs` to the base class.
- **Chato direct FCS command now supports folder-based global fits with linked diffusion/shape parameters**: commands targeting a directory (e.g. `...\\test\\data\\fcs\\kristine`) previously failed with `File not found` because only single-file paths were supported.
  - Updated `chisurf/plugins/_dev/chato/frontend/dock.py` (`_extract_first_path_like`, `_resolve_fcs_curve_paths`, `_linkable_global_fcs_parameter_names`, `_handle_direct_fcs_fit_command`) to load multiple FCS curves from a folder, group datasets, create one global fit, link `td*` and `s/shape` parameters across the fit group, and run optimization.
  - Added focused regression coverage in `test/test_chato_direct_fcs_paths.py`.

- Prevented silent history-event loss for unregistered action types by adding dispatcher-error fallback in `chisurf/runtime/actions.py` (`record_action`): if routed execution fails (e.g., unknown action name), the event is now still recorded via direct history fallback instead of being dropped.
- **Plugin widget UI loading now fails fast with clear path errors after plugin moves/restructure**: missing or stale `.ui` paths previously surfaced as less actionable Qt load failures.
  - Added cached UI path resolution and explicit existence checks in `chisurf/gui/decorators.py` (`_resolve_ui_path_cached`, `resolve_ui_path`, `init_with_ui.load_ui`).
- **Grouped dataset fits now default-link non-nuisance parameters across local fits**: grouped fits previously started largely unlinked, requiring repetitive manual linking for lifetime/rotational/distance parameters.
  - Added automatic non-nuisance linking in `chisurf/macros/core_fit.py` (`_collect_group_nuisance_parameter_names`, `_auto_link_non_nuisance_group_parameters`, `add_fit`), excluding nuisance-style groups (`generic`, `corrections`, `convolve`, and `*nuisance*`).
  - Added a structured history event `fit_group_auto_link` recording how many master/follower links were created.
- **Adding multiple fits from GUI is faster for multi-selection workflows**: creating many fits in one action previously repeated top-level UI repaint/unfreeze cycles and full `cs.update()` calls for each fit.
  - Updated `chisurf/macros/core_fit.py` (`add_fit`) to batch multi-dataset fit creation with deferred UI refresh (`_defer_cs_update`) and shared UI-freeze scope (`_ui_updates_frozen`).
- **Data table no longer stalls UI during frequent fit refreshes**: table updates used expensive per-refresh geometry autosizing and copied curve data on every update.
  - Optimized `chisurf/plots/table_plot.py` (`_FitTableModel.set_arrays`, `FitTablePlot.__init__`, `FitTablePlot._get_arrays`, `FitTablePlot._refresh_arrays_into_model`, `FitTablePlot.showEvent`) to avoid `ResizeToContents`, avoid unnecessary model resets, avoid deep curve copies, and defer updates while hidden.
- **Grouped-parameter unlink now clears stale underline styling on follower widgets**: after removing fit-group links, dependent parameter rows could remain visually underlined until a later UI refresh, even though links were already removed.
  - Added explicit post-link/unlink visual refresh in `chisurf/gui/widgets/fitting/parameter_widgets.py` (`FittingParameterWidget._refresh_group_link_visuals`, `FittingParameterWidget.onLinkFitGroup`) so all same-named parameter controllers in the active fit group are finalized immediately.
  - Added regression contract coverage in `test/test_parameter_widget_link_visuals.py` (`test_group_unlink_refreshes_visual_state_for_related_widgets_contract`).
- **Project load no longer passes non-finite anisotropy calibration values into lifetime model construction**: loading saved projects with `NaN`/`inf` reader calibration (`g_factor/l1/l2`) could crash on Windows during anisotropy parameter initialization.
  - Hardened calibration parsing/application in `chisurf/macros/core_fit.py` (`_coerce_finite_float`, `_resolve_dataset_anisotropy_calibration`, `_apply_anisotropy_calibration_to_fit`, `add_fit`) to ignore non-finite values before model creation.
  - Removed a stray `fit_close` history emit from the end of `load_project` in `chisurf/macros/core_fit.py` that referenced undefined close-context variables.
  - Added regression coverage in `test/test_core_fit_anisotropy_calibration.py` (`test_resolve_dataset_anisotropy_calibration_ignores_non_finite_values`, `test_apply_anisotropy_calibration_ignores_non_finite_values`).
- **Project save/load now preserves grouped datasets and grouped-fit membership**: grouped datasets were reloaded as flat datasets and local fits were reattached to separate fit groups.
  - Added dataset tree snapshot persistence (`ui_state.dataset_layout`) in `chisurf/macros/core_fit.py` (`save_project`) and restored grouped dataset objects during `load_project`.
  - Updated fit reconstruction in `chisurf/macros/core_fit.py` (`load_project`) to map grouped local-fit dataset IDs back to a single grouped dataset index (deduplicated), preserving original grouped fit composition.
- **Grouped fit filenames now keep per-fit identity labels (VV/VH, etc.)**: indexed-only names made grouped exports hard to map back to channels/conditions.
  - Updated grouped save naming in `chisurf/fitting/fit.py` (`FitGroup.save`) to derive a per-fit suffix from each local dataset name (common prefix removed), with safe fallback to index when needed.
- **Grouped fit export no longer overwrites to a single output set**: `FitGroup.save(...)` reused the same filename for every local fit, so only one fit's files survived on disk.
  - Fixed grouped filename generation in `chisurf/fitting/fit.py` (`FitGroup.save`) to write each local fit to a unique indexed base (`_00`, `_01`, ...), preserving all grouped outputs.
- **Fit-group parameter linking now uses a stable master fit**: middle-checkbox linking from a non-first local fit could make that selected fit the master, leading to inconsistent master/follower orientation across sessions.
  - Updated fit-group linking in `chisurf/macros/core_fit.py` (`link_fit_group`) so group links always target the parameter of the first local fit; non-master flags are reset before relinking.
  - Added regression coverage in `test/test_fit_group_link_master.py` (`test_link_fit_group_always_uses_first_fit_as_master`).
- **Line-plot metrics overlay no longer uses rich-text HTML updates during fit refresh**: `pyqtgraph.TextItem.setHtml(...)` remained a crash hot path in some Windows save/switch workflows.
  - Switched line-plot metrics rendering to plain text and added a save-time overlay suspension guard in `chisurf/plots/lineplot/lineplot.py` (`LinePlot._build_metrics_overlay_text`, `LinePlot.update`) and `chisurf/macros/core_fit.py` (`save_fit`).
- **`Ctrl+S` now reliably triggers "Save Current Fit"**: save-fit keyboard shortcut behavior was inconsistent depending on focus/widget context.
  - Bound `Ctrl+S` as an application shortcut for `actionSaveCurrentFit` in `chisurf/gui/main.py` (`Main.define_actions`).
- **Fit-export filenames now drop source extensions from dataset names**: exports based on names like `...dat VV` previously produced awkward filenames such as `...dat VV_info.txt` and `...dat VV_weighted residuals.csv`.
  - Updated save-name stem handling in `chisurf/macros/core_fit.py` (`save_fit`, `save_fits`) to remove trailing source extensions before writing CSV/TXT/DOCX/fit.json outputs.
- **Windows save could fail with `FileNotFoundError` for deep fit-export paths**: long VV/VH export filenames (e.g. `..._weighted residuals.csv`) could exceed classic Windows path limits and fail mid-save even when the folder exists.
  - Added long-path normalization in `chisurf/fio/ascii.py` (`_windows_extended_path`, `Csv.save`) to automatically use Windows extended-length path prefixes for deep output paths.
- **Save-fit crash in grouped VV/VH lifetime workflows**: saving grouped fits could trigger an access-violation in `pyqtgraph.TextItem.setHtml(...)` while fit selection changes refreshed line plots.
  - Hardened metrics-overlay updates in `chisurf/plots/lineplot/lineplot.py` (`LinePlot._metrics_text_alive`, `LinePlot.update`) to verify Qt object lifetime (`sip.isdeleted`) before calling `updateTextPos()`/`setHtml()`.
- **TCSPC CSV `Reference` picker now uses the central last-used-folder flow**: `pushButton_inspect` now opens via the shared `get_filename(...)` helper and honors `chisurf.working_path` consistently.
  - Updated file selection in `chisurf/gui/widgets/experiments/tcspc/csv_tcspc_widget.py` (`CsvTCSPCWidget.openVvVhGFactorPlugin`) and hardened cancel handling in `chisurf/gui/widgets/general.py` (`get_filename`) so cancel no longer resets `chisurf.working_path`.
- **Anisotropy fit setup now respects TCSPC reader `g_factor/l1/l2` values**: fit creation previously applied only `g_factor`, so `l1/l2` from CSV reader settings were ignored when initializing anisotropy model parameters.
  - Updated fit-calibration resolution/application in `chisurf/macros/core_fit.py` (`_resolve_dataset_anisotropy_calibration`, `_apply_anisotropy_calibration_to_fit`, `add_fit`) to propagate `g_factor`, `l1`, and `l2` from reader/metadata into model kwargs and anisotropy parameters.
- **TCSPC CSV reader UI now exposes `l1/l2` calibration controls near `rep.rate` and `g-factor`**: users can edit anisotropy leakage factors directly in the reader panel and optionally link `l1`/`l2` with a dedicated checkbox (default off).
  - Updated UI and parameter propagation in `chisurf/gui/widgets/experiments/tcspc/tcspc_csv.ui` (`doubleSpinBox_l1`, `doubleSpinBox_l2`, `checkBox_link_l1_l2`, `actionL1L2Changed`) and `chisurf/gui/widgets/experiments/tcspc/csv_tcspc_widget.py` (`CsvTCSPCWidget.updateUI`, `CsvTCSPCWidget.onParametersChanged`, `_sync_l2_from_l1`, `_on_link_l1_l2_toggled`).
- **TCSPC reader anisotropy calibration now carries `g_factor`, `l1`, and `l2` consistently**: reader calibration was effectively g-only and left `l1/l2` scattered across downstream components.
  - Updated calibration defaults/annotation in `chisurf/experiments/tcspc/reader.py` (`TCSPCReader._default_anisotropy_calibration`, `TCSPCReader._annotate_anisotropy_calibration`, `TCSPCReader.read`) and extended CSV reader calibration propagation in `chisurf/fio/fluorescence/tcspc.py` (`read_tcspc_csv`, `_annotate_anisotropy_meta`).
- **Grouped line-plot autocorrelation traces were hard to compare in "display group" mode**: autocorrelation curves from multiple local fits overlapped on the same baseline.
  - Added automatic per-fit vertical offsets for grouped autocorrelation traces in `chisurf/plots/lineplot/lineplot.py` (`LinePlot._plot_group_curves`, `LinePlot._compute_group_curve_offsets`) so grouped `a.corr.` curves are stacked for readability while keeping the active fit centered.
- **Grouped line-plot weighted residuals were hard to compare in "display group" mode**: weighted residual traces from multiple local fits overlapped on the same baseline, reducing readability.
  - Added automatic per-fit vertical offsets for grouped weighted residuals in `chisurf/plots/lineplot/lineplot.py` (`LinePlot._plot_group_curves`, `LinePlot._compute_group_curve_offsets`) so traces are stacked like pyqtgraph multi-curve displays while keeping the active fit centered.
- **Plugin check dangerous-call detection no longer flags `ast.literal_eval`**: replaced brittle substring scanning for `eval`/`exec` with AST-based call analysis so safe calls like `ast.literal_eval(...)` pass while true dangerous calls are still blocked.
  - Updated plugin safety checks in `chisurf/macros/plugin_check.py` (`_contains_dangerous_operations`, `_resolve_call_name`, `PluginTestRunner._test_plugin`, `PluginTestRunner._test_plugin_chisurf_way`)
- **FCS CPM now uses total detector count rate by default**: corrected CPM display to use total count rate per molecule instead of per-detector mean when total-rate metadata is available.
  - Updated total-rate resolution in `chisurf/models/fcs/fcs.py` (`ParseFCSWidget._resolve_total_mean_count_rate`, `ParseFCSWidget.update_model`) and applied it to CPM/CPM_all and signal countrate `S`
  - Updated TTTR correlator `.cor` export in `chisurf/gui/widgets/wizard/tttr_correlator/tttr_correlator.py` (`WizardTTTRCorrelator.save_correlations`) to write total detector count rate `(ca + cb) / duration / 1000`
  - Updated Zeiss Confocor3 import in `chisurf/fio/fluorescence/fcs/confocor3.py` (`read_zeiss_fcs`) to store explicit `mean_count_rate_total` metadata for two-channel curves
- **TTTR microtime histogram plugin launch crash**: fixed missing UI file resolution that raised `FileNotFoundError` when loading the plugin wizard.
  - Corrected UI path in `chisurf/plugins/tttr/microtime_histogram/wizard.py` (`MicrotimeHistogram.__init__` decorator)
- **Dataset removal now confirms and closes dependent fits**: removing datasets/groups now displays a single confirmation dialog, logs how many dependent fits would be closed, and automatically closes those fits before removing the data.
  - Added dataset expansion/fit dependency helpers in `chisurf/macros/core_data.py` and fire the confirmation dialog only once.
- **TCSPC fits honor reader g_factor**: anisotropy models now derive the initial `g` value from the TCSPC reader metadata so the g parameter matches the detector calibration used during data import.
  - Added dataset-level g_factor resolution/parsing in `chisurf/macros/core_fit.py` (`_resolve_dataset_g_factor`, `_apply_g_factor_to_fit`, `add_fit`).
  - Hardened g-factor assignment in `chisurf/macros/core_fit.py` so anisotropy objects with scalar `_g` state no longer crash fit creation (`'float' object has no attribute 'value'`).
- **TCSPC anisotropy widget `r_ss` showed `NaN` persistently**: fixed missing model/fit wiring so the `r_ss` output parameter can resolve lifetime-model values instead of falling back to invalid context.
  - Passed `fit`/`model` when constructing `AnisotropyWidget` in `chisurf/models/tcspc/widgets/lifetime.py` and `chisurf/models/tcspc/widgets/gaussian.py`
  - Added context inference fallback in `chisurf/models/tcspc/widgets/anisotropy.py` (`AnisotropyWidget.__init__`)
- **TCSPC anisotropy widget `rS,I` mismatch**: corrected intensity-domain steady-state anisotropy computation to match ChiSurf anisotropy channel conventions and objective-mixing model.
  - `rS,I` now unmixed VV/VH channel integrals using `l1/l2` and computes anisotropy with ChiSurf convention `r = (VV - VH) / (g*VV + 2*VH)` in `chisurf/models/tcspc/widgets/anisotropy.py` (`_compute_steady_state_anisotropy_intensity`).
  - Fixed grouped dataset handling: for `VV/VH` fits the widget now uses both curves from `ExperimentDataCurveGroup` (instead of only `current_dataset`) before unmixing/integration.
  - Fixed g-factor insensitivity in local `VV`/`VH` views by always using dual-channel computation whenever both channels are available from stacked data or fit-group pairing.
  - Corrected channel extraction for stacked/local VH paths to avoid mixing up 1D/2D channel arrays; this removes large `rS,I` bias (often ~2x) caused by using wrong channel slices in dual-group contexts.

- **Fitting progress dialog wraps long fit names**: prevents the fit-run progress window from becoming extremely wide when a fit has a very long name.
  - Updated `FittingControllerWidget.onRunFit` in `chisurf/gui/widgets/fitting/fit_controller.py` to wrap/break the fit name for the progress label.
  - Updated `EnhancedProgressDialog` in `chisurf/gui/widgets/progress.py` to use a word-wrapping label; added `wrap_text` helper.

- **Line plot defaults to group display for multi-fit FitGroups**: when plotting a fit group with multiple local fits, the "display group" checkbox is auto-enabled so all fits are rendered by default.
  - Updated `LinePlot._auto_enable_display_group_if_grouped` and call sites in `chisurf/plots/lineplot/lineplot.py`.

- **Line plot metrics overlay is more compact for multi-fit groups**: reduces on-plot clutter by using a smaller font and rendering chi2r/DW values as a lightweight table with the active fit highlighted.
  - Updated metrics overlay rendering in `chisurf/plots/lineplot/lineplot.py` (`LinePlot._build_metrics_overlay_html`).

- **Output parameters are visually distinct in the fit parameter editor**: output/result parameters now render with a subtle text highlight (bold + color) by default.
  - Updated `FittingParameterWidget._update_role_visuals` in `chisurf/gui/widgets/fitting/parameter_widgets.py`.

- **TCSPC generic widget output labels renamed for compactness**: `nPh(Fl)`/`nPh(Bg)` are now shown as `#PhF`/`#PhB`.
  - Updated output parameter labels in `chisurf/models/tcspc/widgets/generic.py`.
- **Add/remove action buttons now have semantic colors in TCSPC editors**: add buttons are styled green and remove buttons red for quicker visual affordance.
  - Updated button styling in `chisurf/models/tcspc/widgets/anisotropy.py` (`AnisotropyWidget.__init__`), `chisurf/models/tcspc/widgets/gaussian.py` (`GaussianWidget.__init__`), and `chisurf/models/tcspc/widgets/lifetime.py` (`LifetimeWidget.__init__`).
- **Anisotropy add/remove controls are explicit normal push buttons**: prevented any toggle/radio-button behavior by forcing non-checkable push-button semantics for the anisotropy component actions.
  - Updated `chisurf/models/tcspc/widgets/anisotropy.py` (`AnisotropyWidget.__init__`).
- **Anisotropy add/del controls moved next to diagnostics actions**: relocated `add`/`del` to the left of `VV/VH diag` and inserted a horizontal spacer between component controls and diagnostics tools for clearer grouping.
  - Updated control-row layout in `chisurf/models/tcspc/widgets/anisotropy.py` (`AnisotropyWidget.__init__`).

- **Simplified ChiSurf version naming scheme**: Changed from date-style `YY.YYYYMMDD` to simplified `YY.XX.YY` for releases and `YY.devZZZ` for dev builds. Updated version computation in `chisurf/info.py` (`_compute_version`), build-time baking in `build_tools/_build_backend.py`, conda fallback in `conda-recipe/meta.yaml`, Windows build bootstrap in `build_tools/win/build-setup.bat`, and updater version parsing/sorting in `chisurf/plugins/chisurf/updater/updater.py`. Updated documentation in `docs/VERSIONING.md`, `docs/RELEASES.md`, and `build_tools/BUILD_INSTRUCTIONS.md`.

- **Resolved persistent SIGBUS (EXC_ARM_DA_ALIGN) startup crash on macOS ARM64 (Apple Silicon)** by sanitizing UI elements (Emojis, special symbols) that triggered incompatible rendering paths in CoreText.
- **Hardened `build-osx-app.sh` by removing `DYLD_LIBRARY_PATH`** to prevent library conflicts with system frameworks and ensured the ribbon correctly renders in-window by changing `RibbonBar` inheritance from `QMenuBar` to `QWidget`.
- **Fixed `ModuleNotFoundError` for `chisurf.plugins._dev` in bundled application** by implementing a global development-plugin proxy system in `chisurf/plugins/__init__.py`.
- **Restored `ChiSurf.icns` icon association and launcher environment fixes** for the macOS application bundle.

### Changed

- **Updated `quest` dependencies for NumPy 2.0 compatibility**:
  - Updated `modules/quest/pyproject.toml` to require `numpy >= 2.0`.
  - Removed obsolete `pymol-open-source` dependency from build environment.

- **ChiSurf distribution now managed exclusively by pixi with rattler-build**:
  - Removed conda-build recipe (`conda-recipe/` directory deleted) — superseded by `rattler-recipe/`
  - Removed `.condaignore` file (conda-build-specific)
  - Removed `micromamba` from runtime dependencies; moved to `[feature.build.dependencies]` in `pixi.toml`
  - All build and distribution tasks now use `pixi run` with the `build` feature
  
- **Implemented dynamic entry points discovery for build recipes and installers**:
  - Created `rattler-recipe/collect_entry_points.py` to dynamically discover all entry points at build time from two sources:
    1. Static entry points from `pyproject.toml` (`[project.scripts]` and `[project.gui-scripts]`)
    2. Dynamic plugin entry points via AST-parsing of `cli_entrypoint` variables in `chisurf/plugins/*/` `__init__.py` files
  - Added `collect-entry-points` pixi task (required before build) that generates `rattler-recipe/entry_points.json`
  - Updated `rattler-recipe/recipe.yaml` to load entry points from generated JSON instead of hardcoding — supports all 26 entry points (18 static + 8 dynamic from plugins)
  - Updated `build_tools/win/create_installer_script.py` to read from `entry_points.json`, enabling plugin CLI entry points to appear in Inno Setup installer menus
  - Updated `build_tools/win/build-setup.bat` to call entry points collection before package builds
  
- **Updated CI workflow for pixi-based distribution and GitHub Releases**:
  - Renamed `.github/workflows/conda-release.yml` → `build-release.yml` (more accurately reflects pixi-based build)
  - Removed Anaconda.org upload step (no longer conda-centric)
  - Added GitHub Releases upload for tagged releases using `softprops/action-gh-release@v1`
  - Artifacts (`.conda` and `.tar.bz2` packages) are now uploaded to GitHub Releases on tag creation
  
- **Windows installer (`setup.exe`) remains on build path**:
  - Inno Setup flow preserved; uses pixi-managed environment instead of raw micromamba
  - `build-setup.bat` still creates distributable environment via `micromamba create` (now a build-only dependency)

### Added

- **VV/VH G-factor plugin now supports slow-dye (FP) anisotropy-mixing calibration in estimate mode**: after fast-dye tail matching for `g`, users can load a separate FP VV/VH file to estimate linked `l1/l2` from steady-state anisotropy (`rho` default `16 ns`, lifetime estimated from decay first moment).
  - Added FP controls/outputs and estimate warnings in `chisurf/plugins/vv_vh_g_factor/__init__.py` (`load_fp_vv_vh_file`, `calculate_fp_mixing_estimate`, linked `l1=l2` solve, `dt` input, editable `tau`/target `rS` with manual override toggles, single `l1/l2` estimate output).
  - Moved VV/VH g-factor plugin controls into a Designer-editable UI file `chisurf/plugins/vv_vh_g_factor/wizard.ui` and simplified linked output display to a single `l1/l2 est` field.
  - Updated VV/VH plotting in `chisurf/plugins/vv_vh_g_factor/__init__.py`: tail-matched decays (`VV` and `VH*G`) are now overlaid in the main decay plot, and the secondary plot now shows time-resolved anisotropy `r(t)` with uncorrected/corrected traces.
  - Added direct manual override inputs in `chisurf/plugins/vv_vh_g_factor/__init__.py` / `chisurf/plugins/vv_vh_g_factor/wizard.ui`: editable `g` value (accepted on user entry) and editable linked `l1/l2` value (accepted directly on user entry).
  - Clamped anisotropy display range to `[-0.5, 1.5]` in the `r(t)` plot for both fast and slow dye traces.
  - Switched VV/VH plugin entry points to dynamic loading (`importlib`) in `chisurf/gui/widgets/experiments/tcspc/csv_tcspc_widget.py` and `chisurf/gui/widgets/wizard/tttr_channeldefinition/tttr_channel_definition_tttr_io.py`.
  - Updated the TCSPC CSV reference button flow in `chisurf/gui/widgets/experiments/tcspc/csv_tcspc_widget.py` to propagate plugin-derived `l1/l2` only when FP/slow-dye calibration was actually processed (`fp_estimate_available`), in addition to `g` and `vh_shift`.
  - Updated TCSPC CSV reference launch to initialize VV/VH plugin `dt [ns/ch]` from current reader settings (`dt` + optional rebin scaling) in `chisurf/gui/widgets/experiments/tcspc/csv_tcspc_widget.py`.
  - Migrated batch decay processing into `chisurf/plugins/vv_vh_g_factor/__init__.py` (new `Batch...` action): now opens as a modal batch window and applies full corrected anisotropy processing (`g`, `l1`, `l2`, shift, optional background correction) while exporting VV/VH-anisotropy-compatible batch outputs (`filename`, `r_inf`, `region_min`, `region_max`, `bg_vv`, `bg_vh`, `g_factor`).
  - Simplified FP override UX in `chisurf/plugins/vv_vh_g_factor/__init__.py` / `chisurf/plugins/vv_vh_g_factor/wizard.ui`: removed manual tau/rS checkboxes; entering values in `tau` or target `rS` now directly enables manual override and supersedes computed values.

### Deprecated

- **Deprecated embedded browser plugin and moved notebook opening to system browser**.
  - Marked `chisurf/plugins/misc/browser/__init__.py` (`Tools:Miscellaneous:Browser`) as hidden/deprecated (`menu_hidden = True`, `deprecated = True`) so it no longer appears in normal plugin menus.
  - Updated notebook menu launch in `chisurf/gui/__init__.py` (`populate_notebooks` / `add_notebook`) to open notebook URLs via `webbrowser.open_new_tab(...)` instead of routing through the embedded browser plugin.

- **Deprecated plugin**: `chisurf/plugins/vv_vh_anisotropy/__init__.py` (`VV/VH Anisotropy Decay`) is now marked obsolete.
  - Added plugin metadata flags (`menu_hidden = True`, `deprecated = True`) so it no longer appears in normal plugin menus.
  - Added explicit runtime deprecation warning and in-window notice to direct users to the VV/VH G-Factor + reader anisotropy workflow.
  - Improved `r(t)` computation in `chisurf/plugins/vv_vh_g_factor/__init__.py` to use separate `l1` and `l2` terms in the anisotropy denominator; corrected traces now use active corrected parameters (`g`, `l1`, `l2`) while raw traces remain uncorrected (`l1=l2=0`).
  - Extended detector wizard integration in `chisurf/gui/widgets/wizard/tttr_channeldefinition/tttr_channel_definition_tttr_io.py` (`on_calc_g_factor`) to prefill FP `dt` from effective microtime resolution and propagate plugin-provided `l1/l2` estimates to detector setup fields alongside `g_factor`.
  - Added focused calibration math coverage in `test/test_vv_vh_g_factor_fp_calibration.py`.

- **Completed Phase 11 - Advanced Undo/Redo Features**: Enhanced the undo/redo system to support complex model operations and improved history navigation UX.
  - Added model actions (`model_add_component`, `model_remove_component`, `model_normalize_amplitudes`, `model_absolute_amplitudes`, `model_change_irf`, `model_unload_irf`, `model_update`, `model_set_correction`, `model_set_linearization`, `model_unload_lintable`, `model_unload_background_curve`, `model_remove_local_fit`, `model_clear_local_fits`, `model_append_global_parameter`, `model_append_fit`) to state-bearing actions for undo/redo navigation in `chisurf/gui/widgets/history_browser.py` (`_is_state_action`).
  - Extended domain snapshot capture in `chisurf/history_replay.py` (`capture_domain_snapshot`) to include comprehensive model state (components, configuration, IRF settings, corrections, etc.).
  - Implemented model state reconstruction in `chisurf/history_replay.py` (`reconstruct_model_state`) to rebuild model configuration and component state from history events.
  - Added model state application in `chisurf/gui/main.py` (`_apply_model_state`) to apply reconstructed model state during history navigation, including component add/remove operations, IRF changes, correction settings, and other model configurations.
  - Updated snapshot-to-replay conversion in `chisurf/history_replay.py` (`snapshot_to_replay_state`) to handle model state.
  - Added comprehensive tests in `test/test_history_replay_state.py` (`test_reconstruct_model_state`, `test_reconstruct_model_state_multiple_fits`) for model undo/redo functionality.
  - Cross-reference: `AGENTS_PLAN.md` Phase 11, `handover.md` Phase 11 completion.

### Added

- **NDXplorer now supports drag-and-drop for `.er4` sampling files**: 
  - Dropping `.er4` files onto the preview area now automatically triggers the sampling import dialog.
  - Implemented in `modules/ndxplorer/ndxplorer/utils/working_path_helpers.py`.

- **Added dataset masking support in NDXplorer**:
  - Implemented `MaskDrawingWidget`, `MaskOverlayWidget`, and `DrawingOverlayWidget` in `modules/ndxplorer` for interactive ROI-based masking of 2D datasets.
  - Integrated drawing overlay layer into surface plots for immediate visual mask feedback.

- **Added test fixtures for NDXplorer masking**: 
  - Included sample fluorescence data and unit test fixtures for dataset masking validation in `modules/ndxplorer/ndxplorer/tests/fixtures/`.

- **Dev Mode Source Jumping**: Developer-focused feature for navigating from UI elements to their source code locations.
  - Added `is_dev_mode()` and `dev_mode_settings()` helpers in `chisurf/settings/__init__.py` to gate dev-mode features (mirrors `enable_experimental` setting).
  - Added `chisurf/gui/devtools/source_jump.py` with source resolution functions (`resolve_widget_source`, `resolve_object_source`, `resolve_focused_widget_source`, `resolve_fit_window_source`, `open_in_editor`) for mapping widgets/objects to source file locations.
  - Added `chisurf/gui/widgets/code_badge.py` with `CodeBadgeButton` (tiny floating `</>` overlay) and `install_code_badge()` for adding jump-to-source buttons on widgets.
  - Upgraded `chisurf/plugins/misc/code_editor/text_editor.py` (`CodeEditor`) with `open_file(path, line)` and `goto_line(line)` methods for line-aware source navigation.
  - Modified `chisurf/gui/decorators.py` (`init_with_ui`) to store `_chisurf_ui_path` on widgets for `.ui` file resolution.
  - Added code badges on main dock panels (`Read data`, `Datasets`, `Analysis`, `Plot settings`, `History`, `Macro`) and MDI fit windows when dev mode is enabled.
  - Added Developer menu with "Open Source for Focus" (`Ctrl+Alt+J`), "Refresh Code Badges", and "Dev Mode Settings..." actions.
  - Added `gui.dev_mode` settings section in `chisurf/settings/settings_chisurf.yaml` for badge visibility and location configuration.
- **History checkpoint system for faster undo/redo navigation**: large history streams now use periodic state snapshots to accelerate cursor jumps, avoiding full event replay from the start.
  - Added checkpoint infrastructure in `chisurf/history.py` (`OperationHistory.__init__`, `set_checkpoint_capture`, `create_checkpoint`, `get_checkpoint_before`, `get_events_from_checkpoint`, `clear_checkpoints`, `checkpoint_count`, `_maybe_create_checkpoint`).
  - Added domain state capture function in `chisurf/history_replay.py` (`capture_domain_snapshot`) to serialize current datasets, fits, parameters, links, fit ranges, and setup state.
  - Added snapshot-to-replay-state converter in `chisurf/history_replay.py` (`snapshot_to_replay_state`) for applying checkpoint state during cursor navigation.
  - Updated history cursor handler in `chisurf/gui/main.py` (`_on_history_cursor_changed`) to use checkpoints when available, falling back to full event replay if no checkpoint exists.
  - Wired checkpoint capture into history browser setup in `chisurf/gui/main.py` (history browser placeholder replacement).
  - Default checkpoint interval is 50 events; checkpoints are automatically invalidated when history is loaded/replaced.

### Fixed

- **macOS app bundle (`ChiSurf.app`) did not work — three bugs fixed in `build_tools/osx/build-osx-app.sh`**:
  1. **`PYTHONPATH: unbound variable` crash at build time**: heredoc delimiter was unquoted (`<< LAUNCHER`), so bash expanded `$PYTHONPATH` at write-time; `-u` flag in `set -euo pipefail` aborted the build. Fixed: `<< 'LAUNCHER'` (quoted delimiter).
  2. **"No such file or directory" for python at launch time**: `SCRIPT_DIR` in the launcher resolved to `ChiSurf.app/Contents` instead of `ChiSurf.app`, causing doubled paths (`Contents/Contents/bin/python`). Fixed: `cd "$(dirname "$0")/../.."` to go two levels up correctly.
  3. **Missing dylibs (`libquadmath`, Qt, HDF5, etc.) caused `numpy` ImportError**: only 4 dylibs were hardcoded for copying; all transitive dependencies were absent. Fixed: `cp -a "$APP_PATH/lib/"*.dylib` copies every dylib from the conda env.
  - Also hardened the launcher: `PYTHONNOUSERSITE=1` prevents user site-packages interference; `PYTHONPATH` is set exclusively (not appended) so the dev tree can't shadow bundle packages; `cd "$HOME"` at startup avoids the CWD being picked up as a package root; `QT_PLUGIN_PATH` points into the bundle.

- **TCSPC convolve widget FWHM display now updates even when synthetic IRF is active**.
  - Added `ConvolveWidget._refresh_fwhm_display` in `chisurf/models/tcspc/widgets/convolve.py` and wired it into initialization/state/IRF-change/unload paths so the FWHM field is populated from the active IRF model even without a loaded external IRF curve.

- **TTTR Audifier now opens as its own top-level window instead of a dock widget**.
  - Updated `chisurf/plugins/tttr/audifier/__init__.py` (`_bootstrap_plugin`) to stop docking into the main window and always show a standalone widget window.

- **Plugin visibility now defaults to hiding broken and CLI-only plugins unless dev/experimental mode is enabled**.
  - Updated plugin filtering in `chisurf/gui/__init__.py` (`populate_plugins`), `chisurf/gui/widgets/ribbon/ribbon_plugins.py` (`_create_plugins_category`), and `chisurf/gui/widgets/ribbon/ribbon_categories.py` (`_add_setup_plugins_to_main`, `_add_help_plugins_to_main`).
  - In normal mode, broken and CLI-only plugins are hidden entirely; in dev/experimental mode they remain visible for diagnostics.

- **Global-fit dataset could be removed accidentally**: dataset removal guard checked only `"Global Dataset"`, so reserved `"Global-fit"` entries could disappear.
  - Added canonical global-dataset guard in `chisurf/macros/core_data.py` (`_is_global_fit_dataset`) and applied it to dataset removal.
  - Added explicit restore operation `restore_global_fit_dataset` in `chisurf/macros/core_data.py` and exposed action `dataset.restore_global_fit` in `chisurf/actions/dataset_actions.py`.

- **MCP fit feedback ergonomics for LLM agents**: fit quality had to be inferred indirectly, making autonomous retry logic brittle.
  - Added per-fit `chi2` in `describe_state` output in `chisurf/mcp/server.py`.
  - Added `get_fit_quality` MCP tool in `chisurf/mcp/server.py` to report fit name/dataset/chi2 directly.
  - Added `run_fit_with_quality` MCP tool in `chisurf/mcp/server.py` to run fits with optional retries and return before/after chi2 plus improvement flags.

- **TCSPC CSV reader `dt` propagation bug in setup widget**: when "scale with rebin" was off, `dt` was incorrectly rewritten as `1.0 * rebin` instead of using the spinbox value.
  - Fixed `CsvTCSPCWidget.onParametersChanged` in `chisurf/gui/widgets/experiments/tcspc/csv_tcspc_widget.py` to preserve the user-entered `dt` when scaling is disabled.

- **IRF actions incomplete in action-controller path**: IRF unload/change behavior was partially broken due missing macro support and action->macro argument mismatch.
  - Added robust IRF resolution + unload implementation in `chisurf/macros/model.py` (`change_irf`, `unload_irf`).
  - Updated `chisurf/actions/model_actions.py` IRF actions to pass resolved fit objects (`fit=...`) instead of invalid `fit_idx` kwargs.

- **GUI IRF change regression for non-first fit windows**: IRF selection from a fit widget could target the wrong fit and the selected IRF was immediately cleared.
  - Updated `ConvolveWidget.change_irf` in `chisurf/models/tcspc/widgets/convolve.py` to resolve and pass the active fit-group index and to stop auto-dispatching `model.unload_irf` right after `model.change_irf`.
  - Updated `ConvolveWidget.onUnloadIRF` to unload IRF for the correct active fit group.
  - Hardened IRF actions in `chisurf/actions/model_actions.py` to default to `cs.current_fit` when `fit_index` is omitted.

- **TCSPC fit creation via MCP/GUI failed silently due missing widget handlers**: `fit.add` emitted history events but created no fits because per-dataset creation raised UI callback `AttributeError`s that were swallowed by the batch loop.
  - Restored missing IRF unload callback in `chisurf/models/tcspc/widgets/convolve.py` (`ConvolveWidget.onUnloadIRF`).
  - Restored missing lifetime UI button callbacks in `chisurf/models/tcspc/widgets/lifetime.py` (`LifetimeWidget.onAddLifetime`, `LifetimeWidget.onRemoveLifetime`, `LifetimeWidget.onAbsoluteAmplitudes`).
  - Added handler contract coverage in `test/test_convolve_widget_contract.py` to guard required callback presence.

- **MCP debug/control usability for live ChiSurf sessions**: MCP connection mode and diagnostics were difficult to debug from OpenCode when targeting a running GUI process.
  - Added MCP transport CLI options and streamable-HTTP runtime support in `chisurf/mcp/server.py` (`_parse_args`, `resolve_transport_kwargs`, `main`) so ChiSurf can expose a stable remote MCP endpoint.
  - Added minimal debug-oriented MCP tools in `chisurf/mcp/server.py` (`ping`, `list_runtime_vars`, `get_runtime_var`, `set_runtime_var`, `show_message`) for quick runtime inspection and on-screen PyQt message feedback.
  - Updated GUI MCP autostart invocation in `chisurf/gui/__init__.py` (`setup_gui` stage `start_mcp`) to launch MCP as streamable HTTP on `127.0.0.1:8765/mcp`.
  - Updated OpenCode MCP config in `opencode.json` to connect as remote MCP (`type: remote`, `url: http://127.0.0.1:8765/mcp`) instead of spawning a separate local MCP process.
  - Added focused coverage for transport kwargs in `test/test_mcp_server.py` (`test_resolve_transport_kwargs_streamable_http`, `test_resolve_transport_kwargs_stdio`).

- **Ribbon auto-fold not working after unpinning**: the ribbon would stay visible even when unpinned because the auto-fold timer was never started when toggling auto-fold on.
  - Fixed `toggle_auto_fold(enabled=True)` in `chisurf/gui/widgets/ribbon/ribbon_auto_fold.py` to restart the timer when enabling auto-fold.
  - Fixed `_setup_pin_button()` to stop the timer if ribbon starts pinned, preventing inconsistent state.
  - Removed redundant timer start from `__init__` since `_setup_auto_fold()` handles it.
  - Added `pinned` setting to `chisurf/settings/settings_chisurf.yaml` for visibility.
- **DataGroup classes now properly initialize unique_identifier**: `ExperimentDataCurveGroup` and `ExperimentDataGroup` were not passing `*args` and `**kwargs` to the `Base` class during initialization, causing `unique_identifier` to be missing from `meta_data` and raising `KeyError` when grouping datasets.
  - Fixed in `chisurf/data.py` by changing inheritance order to `class DataGroup(chisurf.base.Base, list)` so `super().__init__()` properly calls both base initializers.
- **DataGroup classes now have a filename property**: grouped datasets were missing the `filename` attribute that the dataset selector expects, causing `AttributeError` when updating the UI after grouping.
  - Added `filename` property to `DataGroup` in `chisurf/data.py` that returns the filename of the first member.
  - Fixed in `chisurf/data.py` (`DataGroup.__init__`) to forward `*args` and `**kwargs` to the base class.
- **Chato direct FCS command now supports folder-based global fits with linked diffusion/shape parameters**: commands targeting a directory (e.g. `...\\test\\data\\fcs\\kristine`) previously failed with `File not found` because only single-file paths were supported.
  - Updated `chisurf/plugins/_dev/chato/frontend/dock.py` (`_extract_first_path_like`, `_resolve_fcs_curve_paths`, `_linkable_global_fcs_parameter_names`, `_handle_direct_fcs_fit_command`) to load multiple FCS curves from a folder, group datasets, create one global fit, link `td*` and `s/shape` parameters across the fit group, and run optimization.
  - Added focused regression coverage in `test/test_chato_direct_fcs_paths.py`.

- Prevented silent history-event loss for unregistered action types by adding dispatcher-error fallback in `chisurf/runtime/actions.py` (`record_action`): if routed execution fails (e.g., unknown action name), the event is now still recorded via direct history fallback instead of being dropped.
- **Plugin widget UI loading now fails fast with clear path errors after plugin moves/restructure**: missing or stale `.ui` paths previously surfaced as less actionable Qt load failures.
  - Added cached UI path resolution and explicit existence checks in `chisurf/gui/decorators.py` (`_resolve_ui_path_cached`, `resolve_ui_path`, `init_with_ui.load_ui`).
- **Grouped dataset fits now default-link non-nuisance parameters across local fits**: grouped fits previously started largely unlinked, requiring repetitive manual linking for lifetime/rotational/distance parameters.
  - Added automatic non-nuisance linking in `chisurf/macros/core_fit.py` (`_collect_group_nuisance_parameter_names`, `_auto_link_non_nuisance_group_parameters`, `add_fit`), excluding nuisance-style groups (`generic`, `corrections`, `convolve`, and `*nuisance*`).
  - Added a structured history event `fit_group_auto_link` recording how many master/follower links were created.
- **Adding multiple fits from GUI is faster for multi-selection workflows**: creating many fits in one action previously repeated top-level UI repaint/unfreeze cycles and full `cs.update()` calls for each fit.
  - Updated `chisurf/macros/core_fit.py` (`add_fit`) to batch multi-dataset fit creation with deferred UI refresh (`_defer_cs_update`) and shared UI-freeze scope (`_ui_updates_frozen`).
- **Data table no longer stalls UI during frequent fit refreshes**: table updates used expensive per-refresh geometry autosizing and copied curve data on every update.
  - Optimized `chisurf/plots/table_plot.py` (`_FitTableModel.set_arrays`, `FitTablePlot.__init__`, `FitTablePlot._get_arrays`, `FitTablePlot._refresh_arrays_into_model`, `FitTablePlot.showEvent`) to avoid `ResizeToContents`, avoid unnecessary model resets, avoid deep curve copies, and defer updates while hidden.
- **Grouped-parameter unlink now clears stale underline styling on follower widgets**: after removing fit-group links, dependent parameter rows could remain visually underlined until a later UI refresh, even though links were already removed.
  - Added explicit post-link/unlink visual refresh in `chisurf/gui/widgets/fitting/parameter_widgets.py` (`FittingParameterWidget._refresh_group_link_visuals`, `FittingParameterWidget.onLinkFitGroup`) so all same-named parameter controllers in the active fit group are finalized immediately.
  - Added regression contract coverage in `test/test_parameter_widget_link_visuals.py` (`test_group_unlink_refreshes_visual_state_for_related_widgets_contract`).
- **Project load no longer passes non-finite anisotropy calibration values into lifetime model construction**: loading saved projects with `NaN`/`inf` reader calibration (`g_factor/l1/l2`) could crash on Windows during anisotropy parameter initialization.
  - Hardened calibration parsing/application in `chisurf/macros/core_fit.py` (`_coerce_finite_float`, `_resolve_dataset_anisotropy_calibration`, `_apply_anisotropy_calibration_to_fit`, `add_fit`) to ignore non-finite values before model creation.
  - Removed a stray `fit_close` history emit from the end of `load_project` in `chisurf/macros/core_fit.py` that referenced undefined close-context variables.
  - Added regression coverage in `test/test_core_fit_anisotropy_calibration.py` (`test_resolve_dataset_anisotropy_calibration_ignores_non_finite_values`, `test_apply_anisotropy_calibration_ignores_non_finite_values`).
- **Project save/load now preserves grouped datasets and grouped-fit membership**: grouped datasets were reloaded as flat datasets and local fits were reattached to separate fit groups.
  - Added dataset tree snapshot persistence (`ui_state.dataset_layout`) in `chisurf/macros/core_fit.py` (`save_project`) and restored grouped dataset objects during `load_project`.
  - Updated fit reconstruction in `chisurf/macros/core_fit.py` (`load_project`) to map grouped local-fit dataset IDs back to a single grouped dataset index (deduplicated), preserving original grouped fit composition.
- **Grouped fit filenames now keep per-fit identity labels (VV/VH, etc.)**: indexed-only names made grouped exports hard to map back to channels/conditions.
  - Updated grouped save naming in `chisurf/fitting/fit.py` (`FitGroup.save`) to derive a per-fit suffix from each local dataset name (common prefix removed), with safe fallback to index when needed.
- **Grouped fit export no longer overwrites to a single output set**: `FitGroup.save(...)` reused the same filename for every local fit, so only one fit's files survived on disk.
  - Fixed grouped filename generation in `chisurf/fitting/fit.py` (`FitGroup.save`) to write each local fit to a unique indexed base (`_00`, `_01`, ...), preserving all grouped outputs.
- **Fit-group parameter linking now uses a stable master fit**: middle-checkbox linking from a non-first local fit could make that selected fit the master, leading to inconsistent master/follower orientation across sessions.
  - Updated fit-group linking in `chisurf/macros/core_fit.py` (`link_fit_group`) so group links always target the parameter of the first local fit; non-master flags are reset before relinking.
  - Added regression coverage in `test/test_fit_group_link_master.py` (`test_link_fit_group_always_uses_first_fit_as_master`).
- **Line-plot metrics overlay no longer uses rich-text HTML updates during fit refresh**: `pyqtgraph.TextItem.setHtml(...)` remained a crash hot path in some Windows save/switch workflows.
  - Switched line-plot metrics rendering to plain text and added a save-time overlay suspension guard in `chisurf/plots/lineplot/lineplot.py` (`LinePlot._build_metrics_overlay_text`, `LinePlot.update`) and `chisurf/macros/core_fit.py` (`save_fit`).
- **`Ctrl+S` now reliably triggers "Save Current Fit"**: save-fit keyboard shortcut behavior was inconsistent depending on focus/widget context.
  - Bound `Ctrl+S` as an application shortcut for `actionSaveCurrentFit` in `chisurf/gui/main.py` (`Main.define_actions`).
- **Fit-export filenames now drop source extensions from dataset names**: exports based on names like `...dat VV` previously produced awkward filenames such as `...dat VV_info.txt` and `...dat VV_weighted residuals.csv`.
  - Updated save-name stem handling in `chisurf/macros/core_fit.py` (`save_fit`, `save_fits`) to remove trailing source extensions before writing CSV/TXT/DOCX/fit.json outputs.
- **Windows save could fail with `FileNotFoundError` for deep fit-export paths**: long VV/VH export filenames (e.g. `..._weighted residuals.csv`) could exceed classic Windows path limits and fail mid-save even when the folder exists.
  - Added long-path normalization in `chisurf/fio/ascii.py` (`_windows_extended_path`, `Csv.save`) to automatically use Windows extended-length path prefixes for deep output paths.
- **Save-fit crash in grouped VV/VH lifetime workflows**: saving grouped fits could trigger an access-violation in `pyqtgraph.TextItem.setHtml(...)` while fit selection changes refreshed line plots.
  - Hardened metrics-overlay updates in `chisurf/plots/lineplot/lineplot.py` (`LinePlot._metrics_text_alive`, `LinePlot.update`) to verify Qt object lifetime (`sip.isdeleted`) before calling `updateTextPos()`/`setHtml()`.
- **TCSPC CSV `Reference` picker now uses the central last-used-folder flow**: `pushButton_inspect` now opens via the shared `get_filename(...)` helper and honors `chisurf.working_path` consistently.
  - Updated file selection in `chisurf/gui/widgets/experiments/tcspc/csv_tcspc_widget.py` (`CsvTCSPCWidget.openVvVhGFactorPlugin`) and hardened cancel handling in `chisurf/gui/widgets/general.py` (`get_filename`) so cancel no longer resets `chisurf.working_path`.
- **Anisotropy fit setup now respects TCSPC reader `g_factor/l1/l2` values**: fit creation previously applied only `g_factor`, so `l1/l2` from CSV reader settings were ignored when initializing anisotropy model parameters.
  - Updated fit-calibration resolution/application in `chisurf/macros/core_fit.py` (`_resolve_dataset_anisotropy_calibration`, `_apply_anisotropy_calibration_to_fit`, `add_fit`) to propagate `g_factor`, `l1`, and `l2` from reader/metadata into model kwargs and anisotropy parameters.
- **TCSPC CSV reader UI now exposes `l1/l2` calibration controls near `rep.rate` and `g-factor`**: users can edit anisotropy leakage factors directly in the reader panel and optionally link `l1`/`l2` with a dedicated checkbox (default off).
  - Updated UI and parameter propagation in `chisurf/gui/widgets/experiments/tcspc/tcspc_csv.ui` (`doubleSpinBox_l1`, `doubleSpinBox_l2`, `checkBox_link_l1_l2`, `actionL1L2Changed`) and `chisurf/gui/widgets/experiments/tcspc/csv_tcspc_widget.py` (`CsvTCSPCWidget.updateUI`, `CsvTCSPCWidget.onParametersChanged`, `_sync_l2_from_l1`, `_on_link_l1_l2_toggled`).
- **TCSPC reader anisotropy calibration now carries `g_factor`, `l1`, and `l2` consistently**: reader calibration was effectively g-only and left `l1/l2` scattered across downstream components.
  - Updated calibration defaults/annotation in `chisurf/experiments/tcspc/reader.py` (`TCSPCReader._default_anisotropy_calibration`, `TCSPCReader._annotate_anisotropy_calibration`, `TCSPCReader.read`) and extended CSV reader calibration propagation in `chisurf/fio/fluorescence/tcspc.py` (`read_tcspc_csv`, `_annotate_anisotropy_meta`).
- **Grouped line-plot autocorrelation traces were hard to compare in "display group" mode**: autocorrelation curves from multiple local fits overlapped on the same baseline.
  - Added automatic per-fit vertical offsets for grouped autocorrelation traces in `chisurf/plots/lineplot/lineplot.py` (`LinePlot._plot_group_curves`, `LinePlot._compute_group_curve_offsets`) so grouped `a.corr.` curves are stacked for readability while keeping the active fit centered.
- **Grouped line-plot weighted residuals were hard to compare in "display group" mode**: weighted residual traces from multiple local fits overlapped on the same baseline, reducing readability.
  - Added automatic per-fit vertical offsets for grouped weighted residuals in `chisurf/plots/lineplot/lineplot.py` (`LinePlot._plot_group_curves`, `LinePlot._compute_group_curve_offsets`) so traces are stacked like pyqtgraph multi-curve displays while keeping the active fit centered.
- **Plugin check dangerous-call detection no longer flags `ast.literal_eval`**: replaced brittle substring scanning for `eval`/`exec` with AST-based call analysis so safe calls like `ast.literal_eval(...)` pass while true dangerous calls are still blocked.
  - Updated plugin safety checks in `chisurf/macros/plugin_check.py` (`_contains_dangerous_operations`, `_resolve_call_name`, `PluginTestRunner._test_plugin`, `PluginTestRunner._test_plugin_chisurf_way`)
- **FCS CPM now uses total detector count rate by default**: corrected CPM display to use total count rate per molecule instead of per-detector mean when total-rate metadata is available.
  - Updated total-rate resolution in `chisurf/models/fcs/fcs.py` (`ParseFCSWidget._resolve_total_mean_count_rate`, `ParseFCSWidget.update_model`) and applied it to CPM/CPM_all and signal countrate `S`
  - Updated TTTR correlator `.cor` export in `chisurf/gui/widgets/wizard/tttr_correlator/tttr_correlator.py` (`WizardTTTRCorrelator.save_correlations`) to write total detector count rate `(ca + cb) / duration / 1000`
  - Updated Zeiss Confocor3 import in `chisurf/fio/fluorescence/fcs/confocor3.py` (`read_zeiss_fcs`) to store explicit `mean_count_rate_total` metadata for two-channel curves
- **TTTR microtime histogram plugin launch crash**: fixed missing UI file resolution that raised `FileNotFoundError` when loading the plugin wizard.
  - Corrected UI path in `chisurf/plugins/tttr/microtime_histogram/wizard.py` (`MicrotimeHistogram.__init__` decorator)
- **Dataset removal now confirms and closes dependent fits**: removing datasets/groups now displays a single confirmation dialog, logs how many dependent fits would be closed, and automatically closes those fits before removing the data.
  - Added dataset expansion/fit dependency helpers in `chisurf/macros/core_data.py` and fire the confirmation dialog only once.
- **TCSPC fits honor reader g_factor**: anisotropy models now derive the initial `g` value from the TCSPC reader metadata so the g parameter matches the detector calibration used during data import.
  - Added dataset-level g_factor resolution/parsing in `chisurf/macros/core_fit.py` (`_resolve_dataset_g_factor`, `_apply_g_factor_to_fit`, `add_fit`).
  - Hardened g-factor assignment in `chisurf/macros/core_fit.py` so anisotropy objects with scalar `_g` state no longer crash fit creation (`'float' object has no attribute 'value'`).
- **TCSPC anisotropy widget `r_ss` showed `NaN` persistently**: fixed missing model/fit wiring so the `r_ss` output parameter can resolve lifetime-model values instead of falling back to invalid context.
  - Passed `fit`/`model` when constructing `AnisotropyWidget` in `chisurf/models/tcspc/widgets/lifetime.py` and `chisurf/models/tcspc/widgets/gaussian.py`
  - Added context inference fallback in `chisurf/models/tcspc/widgets/anisotropy.py` (`AnisotropyWidget.__init__`)
- **TCSPC anisotropy widget `rS,I` mismatch**: corrected intensity-domain steady-state anisotropy computation to match ChiSurf anisotropy channel conventions and objective-mixing model.
  - `rS,I` now unmixed VV/VH channel integrals using `l1/l2` and computes anisotropy with ChiSurf convention `r = (VV - VH) / (g*VV + 2*VH)` in `chisurf/models/tcspc/widgets/anisotropy.py` (`_compute_steady_state_anisotropy_intensity`).
  - Fixed grouped dataset handling: for `VV/VH` fits the widget now uses both curves from `ExperimentDataCurveGroup` (instead of only `current_dataset`) before unmixing/integration.
  - Fixed g-factor insensitivity in local `VV`/`VH` views by always using dual-channel computation whenever both channels are available from stacked data or fit-group pairing.
  - Corrected channel extraction for stacked/local VH paths to avoid mixing up 1D/2D channel arrays; this removes large `rS,I` bias (often ~2x) caused by using wrong channel slices in dual-group contexts.

- **Resolved persistent SIGBUS (EXC_ARM_DA_ALIGN) startup crash on macOS ARM64 (Apple Silicon)** by sanitizing UI elements (Emojis, special symbols) that triggered incompatible rendering paths in CoreText.
- **Hardened `build-osx-app.sh` by removing `DYLD_LIBRARY_PATH`** to prevent library conflicts with system frameworks and ensured the ribbon correctly renders in-window by changing `RibbonBar` inheritance from `QMenuBar` to `QWidget`.
- **Fixed `ModuleNotFoundError` for `chisurf.plugins._dev` in bundled application** by implementing a global development-plugin proxy system in `chisurf/plugins/__init__.py`.
- **Restored `ChiSurf.icns` icon association and launcher environment fixes** for the macOS application bundle.

## Previous Releases

(Add previous release notes here if available)
