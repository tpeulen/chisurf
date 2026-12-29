# CHANGELOG

## [26.1a1] - not yet released

First alpha of the 26 line, for testing and not yet for analyses you publish. The summary comes
first, the single entries follow.

### Summary

**The program**

- The windows are drawn on the GPU by emtk; Qt is no longer used. Docks, ribbon and themes are the
  same in every tool.
- A new look in neutral grey, dark or light (*Settings → Themes*), with four tints and the former
  look as *Classic*. *File → Setup → Settings → Theme* shows every theme as a small window before
  you choose it. A style sheet of your own stays in use and has a card there.
- The themes are compact: corners are nearly square, fields stand side by side where there is room,
  and the text is semi-bold. *Settings → Fonts → Text weight* makes it regular again.
- *Settings → Compact layout* switches between close rows and roomy ones. The *Theme* page of the
  settings also sets the accent colour, a tint of the greys, corners, outlines, table lines and
  shadows, for every theme.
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

- See *Results that change* below. It is ordered by field: fits of every kind, decays, FRET and
  structures, bursts and PDA, FCS, imaging, files.
- PDA histograms made burst by burst with development versions since 6 August 2026 are mirrored: read the
  data again.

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
- **Decay fits without a measured response:** the modelled peak leaves an error in the lifetimes. Simulated
  decays gave 3.95 to 4.02 ns for 4.0 ns, and at worst 0.82 and 4.18 ns for 1.0 and 4.5 ns, with a χ²r up to 4.5.
  A fit with a measured response does not have this error.
- **G-factor from a reference dye that rotates slowly** stays 2 to 3 % too large. Take a dye that rotates
  fast, or type G into the detector setup.
- **H2MM** can add a state that lives 1 to 100 clock ticks to bursts of a single species (4 of 8 simulated
  samples). Compare with ICL, which found one state in all of them.
- **The last point of a dataset** takes part in no fit; the lifetime of a test decay moves by less than
  0.0001 ns.
- **FCS files:** curves of ALV, ConfoCor3 and China files level off at 1, those of PyCorrFit, `.pqres` and
  `.dat` files at 0.
- **Browser version:** open a folder in one tab or program at a time; two writers of one `.pto` file are not
  kept apart there.
- **Six shipped examples** stop at their first import; they are listed with all other open points in
  [okf/references/known-issues.md](okf/references/known-issues.md).

### Results that change

Corrected calculations, by field. A result computed before differs by the amount given. Where an entry
names development versions, no released version had the error.

#### Fits of every kind

- **Fits with a parameter near its bound,** such as r0 at 0.4 or scatter at 0, could stop before the best χ² and say
  that they had converged (development versions since 14 September 2026). They can now end at a smaller χ² and other
  values.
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
- **Word report of a global fit.** Parameters of the same name in different local fits shared one row, and
  it held the value of the last fit: three curves with their own `N` showed one `N`. Each local fit has
  its own rows now (`1:N`, `2:N`, …). The fits themselves and the text report on the *Info* page were
  right; write old Word reports of global fits again.
- **Batch analysis** fits the files that were chosen. It fitted the last dataset of the session and
  reported it under each file's name; batch results made before should be repeated.
- **Sampling with shared parameters** (collapsed sampler): the prior of a shared parameter counted once
  per dataset, which made its error too small (0.000169 for a true 0.000227; now 0.000224), and
  draws outside the bounds were dropped afterwards. A dataset without free parameters of its own was left
  out of the sampling. The global fit itself was not affected.
- **Residuals 2D of image correlations and MFD histograms: the box you drag.** The fit used every
  point between the first and the last bin of the box in the unrolled map, and only the frame lag
  shown: for a box of 5 × 4 lags and 3 frame lags 55 points, 36 of them outside the box, instead of
  the 60 inside. Now it uses the bins in the box, in every frame lag. The rectangle typed into *First
  column* to *Last row* was right. The box shows what is fitted, also in a project opened again.
- **Reduced χ² of a fit with excluded points** (a rectangle of a map, points unticked in the data
  table) was divided by all points of the range after a run: 0.43 instead of 6.26 for 60 of 815
  points. The fitted values and their errors were right; fits without excluded points keep their χ².
- **Reported intervals.** A 95 % interval made from stored errors was ±1 standard deviation, 1.96 times too narrow;
  the standard deviation taken from a 95 % scan was 1.96 times too large.
- **Reweighting a chain** kept the old prior beside the new one: standard deviation 0.0704 instead of 0.0993 for an
  unchanged prior.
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

#### Fluorescence decays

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
- **Decay fits with an equation** (*Parse-Model*) average the equation over each channel; all versions so far took it at
  the start of the channel. A stretched exponential with 0.50 and 1.00 ns came out as 0.53 and 1.17 ns with channels of
  16 ps, and as 0.58 and 1.53 ns with 50 ps. The two equations for transient quenching had no value at time 0; they work
  now. The amplitude of a single exponential changes by half a channel width over the lifetime (1.4 % for 1.5 ns and
  50 ps).
- **Lifetimes that are short against a channel** came out too long: with channels of 50 ps 0.103 ns for 0.1 ns and
  0.301 ns for 0.3 ns, with 100 ps 0.110 and 0.305 ns; from 1 ns on below 0.05 % with 50 ps. The convolution with the
  response is now the exact integral over the channels, in all decay models. Simulated decays had the same error and
  are repaired, too. Repeat fits with lifetimes below about five channels.
- **Joint fits of VV and VH decays.** The second decay kept its old curve when a shared parameter
  moved. In the test case r0 = 0.38 came out as 0.26 with a χ²r of 1.70; now 0.372 ± 0.009 and 1.08.
- **Decay fits with a buffer curve measured for another time than the sample:** 4.38 ns for 4.00 ns
  with 300 s against 100 s. The curve is scaled by the measurement times now.
- **Groups of decays.** A global fit used only the shown curve of a group, and an added component
  reached only that one.
- **Polarised fits with G ≠ 1 divide the whole VH signal by G.** The engine
  divided the ideal VH decay by G before the l1/l2 mixing, so the parallel light
  that l2 mixes into the VH detector kept a factor of G. With IMP.bff 76101d97b
  the TCSPC models and the MFD patterns use
  `f_VV = f (1 + (2 - 3 l1) r)` and `f_VH = f (1 - (1 - 3 l2) r) / G`, where
  `G = S_VV/S_VH`. Fits with G = 1 or without mixing (l1 = l2 = 0) do not change;
  at G = 1.2, l1 = 0.03, l2 = 0.04 the curves move by up to 0.5 % (VV) and
  1.8 % (VH).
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
- **MaxEnt Decay** gives the mean, the width and the peaks with their errors. The *Sample* button is
  gone: its band did not depend on the number of photons.
- **MaxEnt Decay: peaks in the result table.** Noise at the shortest lifetimes could move or hide a peak: 2.4 ns
  for a peak at 4.5 ns, in 10 to 25 % of the draws.
- **Blind IRF of decays with several pulses (PIE) or with a pulse late in the window** failed or gave
  wrong lifetimes (2.8 and 33 ns for 3.8 ns). The highest pulse is described now and the others are
  named with their times. The running median no longer erases a response that is a few channels wide.
  Burst MLE and Burst IRF use the same estimate.
- **Simulated decays with more than 4096 channels.** Late photons wrapped to the start of the decay (18 % of them at
  8192 channels). The simulated card has at most 4096 channels, as its record holds.
- **VV/VH G-factor calculator.** The errors of l1 and l2 come from the counts and the error of
  G; they were the scatter between the references, for the example 0.001 instead of 0.028 (l1)
  and 0.012 (l2), or 0.002 for a common value. The automatic lifetime of the slow reference is
  counted from the maximum of the decay and corrected for the end of the window: 3.96 instead of
  8.85 ns for 4 ns. With ρ = 16 ns that moves the expected anisotropy from 0.245 to 0.304, and
  l1 = l2 with it. **Load example** keeps all three slow references.
- **G-factor with a background.** The default window lay inside the decay when the pulse comes early: 0.900 instead
  of 1.241 and 0.919 instead of 1.098 on shipped files, or no value.
- **Prompt of a response** was 0.03 to 0.13 ns too early (FWHM 0.05 to 0.30 ns).
- **Histogram-Microtime without polarization.** With an empty second selection the Qt window added a stream
  with the photons of all channels to the export: for the green detectors of the SPC example 8,192 rows and
  319,624 counts, of which 183,657 did not belong to the selection. The export is one stream, 4,096 rows and
  135,967 counts. The Qt window also showed 50 ps per bin for such a file whatever the file said; the tool
  takes the time step the reader reports.

#### FRET, distances and structures

- **Worm-like chain.** The distribution of distances lacked the factor R². For a contour length of
  100 Å and a persistence length of 30 Å the root mean square distance was 39.5 Å instead of 65 Å, and
  E at R0 = 52 Å 0.77 instead of 0.33. One coefficient of the distribution also had the wrong sign. A fitted
  persistence length was too long by a factor of 2.2 to 3.2 on a linear distance axis and 2.4 to 4.6 on the
  logarithmic one (chains with 30 to 8 Å). The factor depends on the chain, so old persistence lengths cannot be
  converted; fit again.
- **FRET models with *static κ²*** and no computed distribution (decay fits, *FRET Line Generator*) left out the
  7.6 % of the molecules with κ² below 0.01, which hardly transfer energy. This holds for development versions since
  14 September 2026. With R0 = 52 Å the efficiency was 0.839 instead of 0.828 at 30 Å and 0.641 instead of 0.637 at
  40 Å; a distance from the efficiency came out 1.4 Å too long at 25 Å, 0.6 Å at 30 Å and 0.1 Å at 45 Å. In the
  *FRET Line Generator* the static line changes most in the lifetime at short distances: 2.05 ns instead of 0.54 ns at
  20 Å for a donor of 4 ns. Repeat such fits when there are distances below 0.8 R0. *Dynamic κ²*, the default, does not
  change.
- **FRET: acceptor density** (development versions since August 2026). C/C0 came out too low, 0.51, 0.73 and 0.84 for 1.00
  in one, two and three dimensions (channels of 16 ps), or χ²r stayed at 6 to 25 (50 ps), and the wrong dimension could
  fit best. The efficiency is that of the fitted donor lifetimes. The amplitude n0 is a number of photons now, as in the
  lifetime models: the old value is the channel width times the new one. Fit such data again.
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
- **Score or screen structures with IMP** (FRET plugin, `imp-score`): dyes with three radii (AV3) in a plan that
  writes no `strip_mask` were scored on a computer with several cores as if the second and third radius met no atom.
  In the HIV reverse transcriptase example the distances were up to 0.6 Å off and the score was 68.55 instead of
  70.37. Development versions since 21 August 2026; docking on mean positions was right. The installers contain the
  IMP.bff without IMP and never ran this.
- **Accessible volumes use IMP.bff's faster link search by default.** Volumes are
  about 4 to 11 % smaller than with the search of the FPS program and mean dye
  positions move by up to 0.4 A; quenching estimates of a site can change a lot.
  Set `IMP_BFF_AV_LINK_SEARCH=fps` for the previous numbers.
- **DEER MaxEnt** took too wide a distribution: 6.6 Å for a true width of 3 Å, now 3.9 Å.
- **Donor-only fraction of the SAW-ν and Ising chain models.** The weights of the two chains were not
  normalised: with the start values they summed to 0.46 and 0.72. A real fraction of 0.30 came out
  as 0.16 and 0.24. The sum depends on the parameters of the chain, so old values cannot be
  converted; fit such data again. Gaussian distances and the worm-like chain did not have the error.
- **DEER Rice** is the distance between two points with Gaussian clouds in space, as its texts
  said. It was the two-dimensional distribution: for ν = 30 Å, σ = 10 Å a mean of 31.7 Å
  instead of 33.3 Å, for ν = 20 Å, σ = 15 Å 26.3 Å instead of 30.5 Å; narrow distributions
  hardly change. Repeat such fits: ν came out too large (by 0.1 Å at 40 Å with σ = 3 Å, by 1.7 Å at 30 Å with
  σ = 10 Å) and σ a little too small (9.7 to 9.8 instead of 10 Å). The tooltips of the DEER
  models now give the unit in use (Å).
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
- **FRET calculator, Gaussian distances.** The average runs over ±3.5σ instead of ±1.5σ,
  which had a real width of 0.74σ. Far from R₀ the efficiency changes: 70 Å with σ = 12 Å
  and R₀ = 52 Å gives E = 0.197 instead of 0.176; near R₀ it stays within 0.005.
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
- **κ² from anisotropies (`AnisotropyToKappaModel`)** is the mean over all directions of the
  donor-acceptor vector, ⟨κ²⟩ = ⅔ (1 + S_D S_A S_δ / 5), always between 0.6 and 0.8. The model placed
  both cone axes on that vector, whatever the angle between them, and gave values from −2.5 to 9.
  Contradictory anisotropies give NaN; the value read as 0.
- **FRET calculator, plots.** p(R), p(k) and p(τ) are probability densities. The curves showed the
  weight of each sampled distance, so the maximum of p(k) was at the rate of the mean distance
  (0.32 1/ns in the example; the density has it at 0.19 1/ns). The numbers in the fields are unchanged.
- **Distance distributions near contact.** Mean 10 Å and width 6 Å had 21.8 % instead of 6.6 % of the weight at the
  lower limit.
- **FRET lines: a Gaussian distance with a width below the axis step** (about 1 Å) is a single
  distance; E at 50 Å is 0.559, was 0.585. With a width of 0 the result was NaN. Needs IMP.bff 0.15.0a2.

#### Bursts, PDA and single molecules

- **PDA histograms made burst by burst** (the default segmentation) were mirrored since 6 August
  2026: bursts with 75 % donor photons were fitted as 25 %. Read the data again; a histogram stored
  in a project stays mirrored.
- **PDA axes S1/(S0+S1), S0/S1, E and R with time bins** were mirrored since the same day: 0.80
  for 0.20, 41 Å for 65.5 Å. The fitted distances were right.
- **The linearization of the active detector setup reached files of other instruments.** A table with 3666
  channels put every photon of a file with 256 channels into channel 0, without a message: lifetimes,
  phasors and decays were wrong. Such a file is refused now, and the message names both numbers.
- **Pixel phasor with a frequency in MHz** for a file without a micro-time width gave g = 1 everywhere;
  now it says that the width is missing.
- **Three-colour PDA with exchanging states.** Rates of two states came out as 285 and 380 per second
  for 200 and 300, or the fit stopped early; now 204 ± 11 and 304 ± 17. Rates between three states
  came out as 466, 667, 560 and 655 for 200, 300, 250 and 400; now they are right within their errors
  of 5 to 7 %, and an evaluation takes about a second instead of 0.04 s. Fits use 11 instead of 5 integration points per
  distance and take about three times longer; saved projects keep their number.
- **Burst lifetime fits with a window that starts behind the pulse.** fit23, fit24 and fit25 took the channels
  before the start as channels without light, and the lifetime grew. PhotonMLE was right.
- **Background around bursts.** The strict selection took the step over a burst that was cut out for
  a gap between background photons. From about one burst per hundred background photons on, almost
  nothing was kept, and the rates were 0 or random. A µs-ALEX reference file of 25 minutes gives
  6.2 kHz instead of 0.67 kHz; files where the selection worked change by at most 0.12 %. Accurate
  FRET, burst variance and lifetimes of the affected measurements change with it.
- **A background that could not be determined is not subtracted.** Where molecules are in the focus
  nearly all the time, no time is left to count the background in. The rate of a single photon was
  stored there and used. Now the record holds no number, every step says why, and a buffer
  measurement, or nothing, takes its place; the same in ndXplorer. Records written before with such
  a warning are treated alike.
- **Photon-by-photon kinetics of PIE and µs-ALEX data** counts as acceptor only what comes in the
  window of the donor excitation. The directly excited acceptor photons went in as FRET.
- **PDA histograms, burst variance and H2MM of a burst run** take the channels and gates of that
  run; they used fixed channels without gates.
- **Accurate FRET with factors from a light path.** The light path contains the quantum yields of
  the dyes already, and those given in the tool were multiplied in once more: with 0.8 for the donor
  and 0.3 for the acceptor, γ was too small by the factor 0.375. They count once now, and the donor is
  found by its excitation, not by the order of the names. Simulate a light path saved before again.
- **Accurate FRET** reads the background of its own burst run, not that of the newest one in the
  file. The FRET check leaves a factor that the data do not determine at the value it had.
- **Files with different clocks in one batch** keep their own times, and a fusion of bursts covers
  every file of the measurement.
- **Burst FCS** no longer rounds diffusion times to a grid with steps of 30 %.
- **Burst FCS on Windows**: a population sent from ndXplorer is correlated alone. All bursts of the run
  were correlated instead.
- **Range of PDA and MFD histograms.** Changing one of the four range fields left a single row in the fit
  (27 of 600 points in the test case), without a message. Repeat fits whose range was changed there.
- **Accurate FRET, background.** The photons left after the background are no longer cut at 0,
  in Accurate FRET, the ALEX Suite and ndX's calibration. The cut raised the mean of a channel
  that is mostly background and gave donor-only bursts S = 1 exactly; a burst may now have a
  negative count, and E or S outside 0 to 1. The direct excitation (δ) is corrected for the cut
  in S that selects its bursts; it was 2-3 % too low. ndX's calibration of the cal1 ALEX example
  now gives γ 0.782, α 0.141, β 1.027, δ 0.037. A factor whose uncertainty could not be
  determined has none.
- **H2MM, unmeasured rates.** A rate out of a state is listed as a bound when it predicts
  less than one event in the time spent in that state, not in all bursts. For a state with
  4 % occupancy the bound is 25 times higher (7 instead of 0.25 1/s in the DNA example).
- **H2MM example generator.** The file carries its clock (1 µs per tick), so rates are in
  1/s and dwell times in ms; they were per tick.
- **ALEX Suite, Simple mode: donor lifetime.** Accurate FRET assumed a donor lifetime of 4.0 ns
  for every sample. It now takes the median of the donor-only bursts and reports it. This matters
  with a single FRET population, where γ comes from the lifetimes: for a simulated donor of
  2.8 ns (true γ 0.65, E 0.50) γ was 0.27 and E 0.70; now they are 0.66 and 0.49. With two or more
  populations γ comes from the intensities and does not change. Without burst lifetimes, or with
  fewer than 20 donor-only bursts, the intensities alone are used. What the calibration could not
  determine is listed too.
- **Dynamic two-state PDA.** The spread of the time fraction was wrong by up to 114 % (10 % of the time in state 1,
  20 exchanges). 20 000 bursts with x1 = 0.10 and K = 10 were fitted as 0.0957 and 9.74, now as simulated.
- **Burst background from scripts:** 0.28, 0.25, 0.04, 0.04 and 4.19 kHz for true 2.0, 1.0, 0.5, 0.2 and 5.0 kHz, now
  within 1 %.
- **Accurate FRET: starting values from the light path.** The dyes were not found: Cy3B and ATTO 647N gave no gamma,
  alpha = 0 and delta = 26.7 instead of 1.25, 0.075 and 0.0375.
- **Burst recurrence.** 100 molecules that return within 50 ms had a median recurrence time of 0.38 s, now 0.045 s.
- **H2MM: dwell times** cut off by the start or end of a burst are left out of the histogram and the mean. A fit that
  did not converge says so.
- **Burst-wise FCS.** Lags longer than the burst entered the fit as a baseline of zero. A curve that does not fall
  has no diffusion time now.
- **Three-colour PDA from photons.** The choice of fixed time bins had no effect. In the plot, equal states of width
  2 and 10 Å had areas of 0.35 and 0.65, and states beyond 130 Å were missing.
- **PDA: α, α_A, γ and δ** are computed from the present parameters whenever they are read. A failed
  model update left the values of earlier parameters.

#### FCS and counting

- **Errors of the confocal volume** (Burst Analysis, *Data Selection*) were about two times too small: 0.20 fL for a
  volume that scatters by 0.42 fL. They now come from fits that leave out one tenth of the measurement each. The values
  do not change.
- **Reference diffusion coefficients of sucrose and ribonuclease A.** The table held the values at 20 °C as values at 25 °C;
  they are 524.7 and 136.2 µm²/s now (458.6 and 119.0 before). A calibration with one of them gave a lateral
  radius 7 % and a confocal volume 18 % too small. The dyes are unchanged.
- **FCS: diffusion times of the correlator's curves** were 3.8 % too small. The lag time is the middle
  of its bin now, not the lower edge.
- **FCS correlation with the method `laurence`** (the default of the FCS Correlator and of `csc fcs-correlate`): the
  curve of light without correlation fell below 1 at long lags, and a fit read this as slower diffusion. The denser the
  sample and the shorter the measurement, the more. Simulated photons, 50 µm²/s, 12 s in 6 parts: with 20 molecules in
  the focus 28 before, 53 now, the same as with `wahl`; with 1 molecule 52 and 53. Development versions since July 2026
  had this error; the formula of tttrlib 0.26 was further off at long lags. Correlate and fit dense samples again.
- **FCS equations from PAM** (18 models) take the lag time in ms, like all others; they read it as
  seconds. Saved fits are converted.
- **FCS: error bars of parameters from merged curves** come from the scatter of the pieces, about 2.7
  times larger: the points of a curve do not vary independently.
- **FIDA: histograms with 16, 32, 64 or 128 bins** (highest count per bin 15, 31, 63 or 127). The
  model and `fida.fit_fida` computed a wrong curve, P(0) = 0.81 instead of 0.40 in the test case,
  and the fit ended at a χ²r of about 10⁵. Other lengths were right. Fit such histograms again.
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
- **FCS with the photon filter.** A micro-time range typed as `0:2048`, or a detector name such as `G|G` in the field
  for channel numbers, was skipped without a message, and all photons were correlated. Both forms of a range,
  `0:2048` and `0-2048`, are read now; other text is named and nothing is correlated.
- **Two-focus FCS.** The effective volume was 4.3 % too small and the concentration 4.5 % too high (waists 0.25 µm).
- **ALV-7004 files.** Count rate and duration of the first curve stood for all curves (dual channel: 152.07 instead of
  85.07 kHz).
- **2D lifetime correlation.** The micro-time gate applied to one of four steps; the simulator put 1.4 % of the photons
  into the last channel (χ²ᵣ 6.48 instead of 1.08).
- **PCH: χ² without the number of time bins** was a wrong number and is "unknown" now.
- **2D-FLCS: the logarithmic axis** follows the MATLAB program of the method (Ishii and Tahara 2013,
  doi:10.1021/jp406861u and doi:10.1021/jp406864e): a bin begins at the whole number below its edge, not at the
  nearest one. In maps with more than about 16 logarithmic bins, about 0.5 % of the photon pairs lie in the
  neighbouring bin.

#### Imaging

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
- **Image browser and "Open in ndX"**: a photon on the border of two time windows counts once
  (183,657 photons in an example instead of 184,225), and the last window is no longer missing.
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
- **Simulated confocal lifetime images** (Spot Finder and Region MLE examples, CLSM
  Simulator): photons emitted after the laser period are counted in the next one. They were
  left out, so a periodic fit of the example gave 3.30 and 2.08 ns for 3.6 and 2.2 ns; it
  now gives 3.54 and 2.15 ns. The stored example files are written again.
- **Image correlation and pair correlation: error bars.** The standard error over the frame pairs
  (ICS) and over the time segments (pCF) divides by n − 1. Error bars grow by 41 % for two, 15 % for
  four, 7 % for eight (the default number of pCF segments) and 1 % for fifty; χ²r falls by the
  square of that.
- **Pixel and region MLE** added up the photons of all detectors of the setup, so the lifetime was a mixture of the
  dyes. One detector is selected now.
- **Image resolution (FRC).** The edge of the image and uneven brightness passed for resolution: 3.6 and 2.2 px for
  a true 10 px, now 7.9 and 8.0 px.
- **CLSM-Draw: mean arrival time** of a scan was the sum over the frames, 65 ns instead of 3.82 ns for 40 frames.
- **Particle tracking.** A gap of 1 bridged nothing; it bridges one missing frame now, so there are fewer and longer
  tracks (143 instead of 193 in the test). The command line gave D = 0.115 instead of 0.5 µm²/s.
- **PSF calculator.** The lateral width for radial polarisation was too small (181 nm, now 241 nm) and the length of the
  Gaussian model four times too short (115 nm, now 457 nm); 520 nm, NA 1.4 in oil. Compute such foci again.
- **Circularity of regions** (Spot Finder, region tables and files) uses the outline of the pixels and is at most 1. A
  square of 3 × 3 pixels had 1.77, one of 7 × 7 pixels 1.07, now 1 and 0.95; a round spot of 10 pixels radius had 0.92, now
  about 1. Set thresholds on the circularity again.
- **PSF determination.** A bead seen in several planes was counted in each of them (7 beads as 21).
- **CLSM simulator.** A stack of 100 frames of 64 × 64 px was read as one image of 100 × 64 px.
- **RICS precision for membranes:** relative error of D 0.472 instead of 0.486 (1 µm²/s, 8 µs). A best dwell time at
  the end of the range is named as such.

#### Files and other tools

- **Laser period and measurement time** come from the photon file.
- **Line and frame markers of a scan** are no longer counted as photons of the detector with the same
  number.
- **LUTs computed with the LUT tool while a detector setup with a LUT was active** came from data
  that this setup had already corrected, so the new table described what was left. The tool
  now reads the photons as recorded. Compute such tables again.
- **Reaction-System (stopped flow).** The scheme is integrated from the time of mixing. It began
  at the first point of the data whatever its time, and `timeshift` had no effect.
- **Reaction-System (stopped flow): scaling.** The scaling of a trace uses the points of the fit range only.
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
- **Linearisation tables of a scan** are computed from its photons. The line and frame markers were counted as photons
  of the detectors 1, 2 and 4.
- **Count rates:** the time runs from the first to the last photon, not from zero. The command line follows the file type
  and the clock of the detector setup.
- **Light-path simulator**: light that is split and meets again counts once. A detector with a
  responsivity curve only is converted to quantum efficiency; one without any curve is named.

### Added

#### The program and its help

- **Start page** in the workspace: add data, load an example or open a project, with one sentence for
  each kind of analysis and the next step.
- **Help, Guide and Load example** stand in the first row of every tool. New examples: the whole burst
  workflow, intensity, micro-time and phasor images, the CLSM generator.
- **Help and program are linked**: every help page opens its tool, its example and its tour, and every tool its
  theory, guide and manual pages. The search finds a tool by the words of the task.
- **Every help page has the same structure**, with an example whose answer is known.
- **Greyed buttons say what they need** in their tooltip; empty plots say what fills them.
- **Stop for calculations** in the image tools, in the lifetime-FCS simulator and on the busy card.
  *Run remaining* reports what ran and why a step could not.
- **Tables scroll inside their own height**, with the header row staying in view, and an empty table says
  why it is empty. All header rows look the same.
- **Plots of many points** draw 4 to 13 times faster, and dense areas show all samples.

#### Analysis

- **Image correlation fits have a range:** *First column*, *Last column*, *First row* and *Last row* in the Analysis
  panel.
- **A running fit can be stopped.** The parameters are those of its last step.
- **Notes beside the result of a fit**: a parameter at a bound, parameters the data do not determine, a
  fit that stopped early, a pile-up correction that lacks the measurement time or is not possible, and
  error bars of an FCS curve that are too small. A project keeps them.
- **FRET distance distributions** have a linear distance axis, and a range and number of points.
- **Several diffusion components** in the general FCS model, with their shares of the amplitude.
- **Photon-by-photon kinetics has gates** for `G|G` and `R|G`, filled from the detector setup.
- **Burst MLE says when the IRF shift stopped at its limit**, and what that does to the lifetimes.
- **Accurate FRET says beside the result which factor the data do not determine**, in the window and
  on the command line, and names a background that comes from the model of Burst MLE.
- **The objective of a fit is a setting:** `tcspc.noise_model` for decays and `optimization.noise_model` for all
  other data; a `noise_model=` argument of `Fit` goes before both. Both are `default` in the shipped settings, so
  no fit changes. With errors of √N this weighting is biased low where counts are small: −31 % at 3 counts per
  bin, −11 % at 10 and −1 % at 100 (400 bins, 4000 trials). `poisson` has no such bias. The page
  [Fitting objectives](docs/concepts/fitting_objectives.md) says what each choice costs and when to change it.
- **VV/VH G-factor calculator:** l1 and l2 from a reference that rotates slowly, and a batch of decays in one run.
- **ChiMOL**, the molecular viewer: density maps are contoured 5 to 10 times faster (about 100 ms instead of
  500 to 770 ms for 180³ points), and the surface follows while a level is dragged. Maps have a third style
  `solid`, the quality presets `coarse`, `normal`, `smooth` and `fine`, *Hide Dust* and a Gaussian filter.
  Spheres and sticks are exact shapes instead of triangles, and a cartoon of T4 lysozyme appears in 82 ms
  instead of 4.4 s. A command line stands in the viewport: Return goes to it, Tab completes, Up recalls. The
  browser version runs the same viewer with the same commands.

#### Documentation

- **The documentation can be read from the beginning.** A reading order from the introduction to the
  theory and to the work in the program. New: what ChiSurf is for and what not, which measurement
  answers which question, a map from data to path, a first hour, an introduction to each method, a
  glossary, and one table of symbols and units.
- **Every analysis has a model summary** in the documentation: assumptions, equations as computed, names in
  the program, where it fails, and how it was checked (23 theory pages).
- **Theory pages state the fitted equation** with the parameter names of the program, the objective,
  the limits of the model and how uncertainties are obtained: decays, anisotropy, distance
  distributions, FCS and DEER. New: theory and guide for DEER, with a simulated trace.
- **The manual lists the models of every experiment** with their theory page and guide; nine guides
  state aim, data and time at the top and end with a result to compare with.
- **Guides say first what they give and at the end how to check it.** 21 guides open with *At a glance* (aim,
  data, time, result); 18 of them end with *Check your result*: the numbers of the tool's own example beside
  the simulated truth, for FCS, PCH, scan images, N&B, burst identification, H2MM, accessible volumes, MFD
  and MaxEnt among others.
- **Image correlation theory** says which lags are fitted, where the errors of the parameters come from and
  where they are still too small.
- **Guides, manual and help name what the windows show.** Every guide, manual chapter and help page of a tool
  was compared with the program: menu paths, captions of buttons and fields, commands, and the numbers of the
  examples from runs. Each introduction says how your own file gets into the tools: drop it on the ChiSurf
  window and pick it in the **Input** section of the tool. The guides index has a table of where each guide
  starts in the menus.

#### Command line

- **`csc fcs-correlate`** correlates photon files from the command line.
- **`accurate-fret --estimate-background`** counts the background around the bursts before it
  calibrates; without a background alpha and delta come out about 20 % too high.
- **`python -m chisurf --self-test`** checks an installation without a window: the packages, the reference data, all examples, a project saved and read, and two fits with a known answer. Every installer is checked this way before it is published.

### Changed

- **Burst folder export** (*File → Data*, was *Legacy Export*) is the one place that writes a burst folder, also with
  `csc export-burst-folder m000.pto folder`. It writes one `.bur` per photon file and the `Info` folder. The CSV files of
  ALEX-Suite come from the same window or from `csc alex-suite export-csv`.
- **Units in round brackets** and written-out labels in all tools; fits are listed by the name of their
  model; the detector setup has one name.
- **Messages are sentences**; files are shown by name, with the path as the tooltip.
- **More room for data.** Tables are as high as their rows, the lists of datasets and fits share their dock by
  their rows, *First point*, *Last point* and *Search fit settings too* are one row, the plots of a fit stand a few
  pixels apart, the buttons of the console stand beside its tabs, *Tools* has two columns where they fit.
- **Trace Browser:** the y axis shows the range of the data until limits are typed.
- **The legend of a plot** takes the corner with the least data.
- **The log is quiet:** the level is WARNING (`log_level: 30`). A settings file or `CHISURF_LOG_LEVEL` sets
  another one.
- **A `settings_chisurf.yaml` written by ChiSurf before 26.1** holds every former default as if it had been chosen.
  Rename it once to get the new ones.
- **A settings file that cannot be read stays in place.** ChiSurf starts with the defaults and says so in the log. Saving
  a setting keeps the unreadable file beside the new one.
- **Hidden-Markov fits** use the compiled recursions of tttrlib: 1.1 to 1.6 times faster, same results.

### Removed

- **Stochastic (Gillespie) reaction simulation.** `chisurf.core.math.reaction` keeps the deterministic reaction system;
  the two example notebooks of the stochastic one are gone with it.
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
- **VV/VH Anisotropy Decay is gone.** *VV/VH G-Factor Calculator* does its work: G from the tails, typed backgrounds, a
  table of many files, and **Save sample...** writes VV and VH as a decay that the anisotropy fits read.
- **FRET docking and screening compute accessible volumes with IMP.bff only.** The field *AV backend* is gone, and with it
  `--av-backend` and `csc fret info-backends`. LabelLib gave about 10 % more points for the same dye. Also gone from
  `csc fret`: `select-pairs --method legacy` (use `network`, `olga` or `sites`) and `evaluate --input-type` (use `--pdb`,
  `--pdb-dir`, or `--top` with `--traj`).
- **Trace Browser: second names of the server's methods.** `trace_browser.list_files`, `get_metadata`, `set_metadata`,
  `load_trace` and `export_csv` answer under the names that `trace_browser.contract.describe` lists.
- **Modules that only forwarded to others, or that no tool used,** are gone from the plugins. A script that stops with an
  import error finds the function in the module that defines it: `tttr_lut_tools.api.lut` for the linearisation tables,
  `spectra_downloader.gui.app.SpectraApp` for the spectra window, `tttr_header_edit.gui.editor.HeaderEditor` for the header
  editor.
- **Setups of an installation without the database are not taken over on their own.** *Import setups library* (detector
  setups) and *Import JSON* (FCS pairs) read `detector_setups.json` and `fcs_channel_setups.json`.
- **Settings of development versions in an old form are not read:** light-path presets with
  `emission_splitter_probe_id`, detector setups with the fields `calibration` and `crosstalk`, and AI settings in one flat
  list or with old provider names. Set them again.
- **A project holds no arrangement of windows.** The main window keeps its own in the settings folder. Projects that hold
  one open as before.
- **`--emtk-shell`** is gone; the main window needs no option. In the console `%matplotlib qt` and `%matplotlib widget`
  are gone; figures appear in the text.
- **For scripts:** `chisurf.cs` (the main window), `chisurf.action_execute` and `chisurf.action_catalog` are gone. Use
  `chisurf.core.actions.dispatch(name, payload)` and `get_action_catalog()`. `ChiSurfAPI` has the modes `local` and
  `server`. The Python client of the server calls each method by its one name, `client.dataset__list()` and
  `client.fit__run(...)`; the short names `list_datasets`, `run_fit` and so on are gone. Undo and redo use
  `history.navigate(index)`; the replay of events and the `.jsonl` files of the history are gone.
- **For plugins:** a plugin is what its `manifest.json` declares. `name`, `icon` and `gui` in `__init__.py` do nothing.
- **Second names, ignored parameters, modules that only forwarded and functions that nothing used** are gone from the
  core: a TCSPC reader takes `polarization` (not `mode`), region properties have one name each (`area`, not scikit-image's
  older synonyms), the fit range of a decay comes from `get_analysis_range` (not `initial_fit_range`).
  `test/test_no_legacy_components.py` keeps them out.
- **View specs (`*.view.json`):** the scheme refuses options that no part of the program reads, among them
  `rebuild_on_change`, `dock_group`, `axes_source`, `nav_width` and the `guards` of a file list. The setting
  `data_loading: drop_guards` is gone with them.
- **GROMACS XTC trajectories are not read.** ChiSurf reads and writes DCD; a trajectory that exists only as
  `.xtc` has to be converted by the program that wrote it.
- **pdb2pqr is not needed:** ProteinMC builds the amide hydrogen of the backbone itself.
- **Fit files `.fit.json`** (a fit saved before October 2026, with two screenshots beside it) are not loaded.
  Save the project, or save the fit again with *File → Fits → Save Current Fit…*.

### Fixed

- TAC linearisation from a reference dye: the channel width of a Becker & Hickl `.spc` file without a `.set` file is no
  longer guessed. The tool took macro clock / channels (3.32 ps where 3.87 ps is right in our data), and every lifetime
  was too short by the same factor. It now asks for the width and the laser period. Make such tables again.
- **PDB files written by ChiSurf have the atom names in the columns of the format.** The name was shifted by one column
  (`"  CA"` for `" CA "`), so that programs that look for C-alpha atoms, such as the network design of IMP.bff,
  found none.
- **G-Factor Calculator: the table of a batch takes off the background of each sample**, as the sample form and the
  plots do. It took off the background of the reference, so that the same file had another r(inf) in the table. Run
  a batch again when the samples and the reference have different backgrounds.

#### The program, its windows and its help

- **Open Project (project database): *Open / Restore* asks about unsaved work first**, and the restored version is then
  the open project. The window still named the former project, so *Save Project* (Ctrl+S) wrote the restored data
  over the former file. *Save* there opens the same dialog as *File → Project → Save Project*.
- **A project saved into the database** counts as saved; every new action asked about unsaved work again.
- **VV/VH files with counts below zero** (background subtracted) are read whole. The first negative number was taken
  for the end of the data.
- **Burst MLE, *Split by H2MM state*** takes the states of the H2MM run that was made from the fitted bursts. It
  took the newest H2MM run of the file, also when that one belonged to another burst search.
- **Plugin Manager: *Move up* and *Move down* change the order in the ribbon**, and a plugin that is switched off is gone from
  the ribbon, whichever way the settings name it.
- **Welcome wizard:** the step *Settings* has its check mark when the settings folder exists; it was always ticked.
- **Datasets:** the header *Experiment* and numbers of members like 3.1 are shown in full.
- **Plugins you install yourself** with the Plugin Manager are in the menus after the next start and open.
  The window listed only the plugins shipped with ChiSurf. Plugin Check tests them too.
- **Spectra Downloader** opens where the program folder is read-only. Its database `spectra.db` lies in the
  settings folder now, not in the program folder.
- **Light theme**: measured curves that were white are visible.
- **Cut texts:** headers of tables, buttons and axis titles are whole at 1100 x 720; every tool is tested for it.
- **Input section:** with an example in use it says so, instead of asking for files.
- **Before the first fit** a start far from the data is called *not fitted yet*; it was given as a χ²ᵣ of 1e10.
- **Global fit:** the intervals of the *Info* tab stand under the names of the parameters; *Add*, *Remove* and *Clear*
  stand above the list of local fits.
- **Acquisition:** the trace axis follows a steady signal, the legend stands above the plot, *Points* opens beside the
  image.
- **Burst MLE** shows the background share of the fit beside the one expected from the rate outside the bursts.
- **Microtime Histogram** takes the detector setup of an ALEX Suite run and lists only curves that are drawn.
  **FCS Merger** marks the row of the highlighted curve.
- **ChiMOL inside ChiSurf** is sharp on a Retina screen.
- **Fit plots are calmer.** The curves keep their hues and lose the glare; the model is drawn at the full line width, the
  data, the IRF, the residuals and their autocorrelation at half of it; the shade of the fit range is fainter. Colours and
  width that you chose in *Settings → Plots* stay.
- **LUT tools**: the channel plot is drawn 40 times faster.
- **The Tab key** reaches the fields and buttons of windows with docks; it went back and forth between
  the dividers.
- **Long dashed curves** no longer slow the program down (3.7 s per frame for 16,000 points, now 20 ms).
- **Guided tours**: hints use the names shown in the window, and a tour waits while the tool calculates.
  The tour of Region MLE includes the fit; that of MaxEnt Decay ends with the result table and its errors.
- **Guides** go on past a control that is greyed.
- **Pipelines** take the inputs in the order of the ports, name a missing input, and keep description and owner when they
  are saved again.
- **AI agent:** *Cancel* and the time limit stop running code.
- **Assistant**: burst tools no longer lose the last photon of each burst, and a tool call is taken from the text
  only where the model makes one.
- **Formulas can be read**: I_DD, R_DA or E_PR have real subscripts in the help, in plots and in labels.
  Some formulas of the help were wrong, for example 32 instead of 3/2.
- **The explanation of a plot** shows over the whole plot, not only over its legend.
- **Browser version:** a saved project, table or folder of results arrives in the browser's downloads;
  before, it was lost with the page.
- **The Count Rate tool opens on the web page.** Its window imported the command
  line module, which needs `click`; the page does not ship that package.
- **Console: Ctrl+C right after Enter** interrupts the command; it could be dropped unseen.
- **Two ChiSurf windows opened together for the first time**: the second could have no session ("UNIQUE constraint failed: flr_sample_users.user_id") or replace the database the first had just opened. The database is copied aside and gets its name when it is complete; the accounts are made in one write transaction (MMFDB).
- **A tool closed while it was computing stayed in memory** with all its images: with one 93-frame scan in Imaging Tools, the program kept 1.7 GB. It is freed when the calculation ends, and 0.4 GB are left.
- **Record: a reference dye picked right after another one** could come back as the first when both names have the same length.
- The buttons, messages and tooltips of the laser window, the laser cards, the live-acquisition
  calibration table, the drop dialog and the table viewer that were English in every language are
  translated (German, French), and every control has a tooltip. The Record window, and labels the
  laser window draws through its own helpers, are still partly English. Record: *Embed* stores the
  photons in `.cs.pto`, not `.cs.ptu`, as its help said.
- Settings no code read are gone from the shipped `settings_chisurf.yaml` and leave a user file when
  it is loaded: `gui.application_font_size`, `table`, `fit_models`, `dock_tab_colors`,
  `fit_progress_close_delay_ms`, `memory_widget_update_interval_ms`, `collapsible_box`, `ribbon`,
  `dev_mode`, and the fonts and colours of `gui.editor` (the code editor keeps its own).
- The AI assistant asks `gpt-6-luna` by default with OpenAI and OpenRouter; OpenAI switches the
  former defaults `gpt-4o` and `gpt-4o-mini` off on 14 January 2027. A model the provider no longer
  has is reported with what to do (choose another one in Settings → AI). A saved model setting is
  not changed.
- Help reader: a `\|` inside a table cell is a bar and no longer starts a new column (23 pages
  showed shifted columns), and narrow columns keep their longest word.

#### Projects, files and containers

- **Burst folders keep their analyses on the way out and back.** An imported folder could not be written again
  ("ambiguous"), because every table came in as a lifetime fit. Each table is now taken in as what it is (lifetimes,
  BVA, 2CDE, H2MM, burst FCS, fusion), and the detectors and micro-time windows of `Info/analysis.json` come with it.
  Bursts that an analysis skipped keep their place: the column *Burst Index* says which burst a row belongs to.
- **Burst folders written from containers of the acquisition or of the AI agent** had a `.bur` without the zero rows of
  the format, beside tables with them. A program that joins them by position gave a burst the BVA, 2CDE or
  lifetime of another one. Export such folders again; the containers are right.
- **Burst folders of several photon files:** the bursts of the second file and the following were read from the photons
  of the first file. Import such folders again.
- **`Info/*.mti`** of a burst folder gives the length of the measurement in ms, as ndXplorer reads it; it was written
  in s.
- **Projects** are loaded from the path they were saved to, also with a dot in the name, and a damaged
  node graph no longer keeps a whole project closed.
- **A project over 1 MiB can be saved to a separate MMFDB server.** The server takes 1 MiB in one request;
  a project with a few measurements ended with "MMFDB server unavailable: Broken pipe". It is sent as a
  file now, up to 64 MiB. The server needs the mmfdb of this release.
- **A project with a loaded dataset could not be saved to MMFDB** when one of its
  history events was recorded under a name with underscores (`dataset_add`): the
  database takes only the dictionary's names (`dataset.add`).
- **A measurement can be added** while the configured MMFDB database is absent.
- **Reference spectra and dyes of a new database** are written in one step instead of 25 000. That took minutes on
  Windows, and an import that was interrupted left a part of them.
- **Repeating a stored burst search or micro-time shift** from the database left a copy of the photon file in
  the temporary folder each time (`mmfdb_replay_…`). The copies are removed now; old ones can be deleted.
- **Zenodo Deposit:** the example record has placeholders for the creators, the server and the notes.
- **Photon files are written completely or not at all.** A file cut off by a full disk was reported as written, and
  micro times too large for the format were clipped. Both are an error now.
- **Simulated SPC files** carry the clock of the simulation.
- **A `.pto` that is just being made is not read as an empty one.** A step that read it at that moment
  found no photons, or a part of them, and said nothing; two steps that made the same container at once
  lost the results of one. The container now appears complete, and one that is made again keeps its old
  state until then, also when the program is stopped in between.
- **A `.pto` read while another step stores its results** could look like one without bursts or
  results, also seconds after they were stored; and a container made by another step in the moment
  before was replaced by an empty one.
- **A step that reads a measurement while another one writes to it** no longer reports missing bursts.
- **Two results written at the same moment into one container**: the second could be refused and lost (burst variance beside 2CDE and the background).
- **Analyses in a `.pto` file were lost in three cases.** Converting a recording a second time
  emptied its container; now it is kept when the photons are the same, and otherwise moved aside as
  `<name>.stale-<time>.pto`. Importing a folder of burst files, and exporting tables with their
  measurement, removed the container `<first raw file>.pto` from the output folder if there was one.
- Saving a detector or FCS setup waits while another ChiSurf process writes to the same database;
  the save was lost with "database is locked".
- **What is set for one dropped file no longer applies to the next one.** The settings window of a
  file whose format cannot be told changed the reader the whole program uses: after a file read as
  VV/VH halves, also after *Skip*, every further decay was cut into halves without a word. With
  several files dropped at once, the second could change how the first was read.
- **µs-ALEX files converted by older versions** open with the right alternation period and channel width.
- **Time Window tool:** a second file handed over while the first one was loading was not shown.

#### Fits and decays

- **Lazy Lifetime Analysis fits a decay as the workspace has it.** It read the file of the decay again and by its own rules:
  a text file with a header ended in *Error loading decay data*, and channel numbers were taken for nanoseconds. A file
  that holds VV and VH together goes into the VV/VH fit whole, as before.
- **Batch Analysis** names data of another experiment than that of the template and does not fit them.
- **Batch Analysis and the Word report of a fit** list only the components the model has. With two
  lifetimes, `a2` and `t2` stood in the table with their start values.
- A lifetime mixture follows the fits it is made of; it kept an outdated chi2r.
- The example of MaxEnt Decay has an instrument response and gives back its lifetimes, 1.02 and 4.54 ns for 1.0 and
  4.5 ns. The window says when no response is loaded.
- **Samplers:** the warm-up is in the form again; a stored 0 switched it off.
- **A fit that is being sampled or scanned** takes no second job that would move its parameters.
- **Results of a fit whose data, range or model changed** are no longer shown as its current ones.
  Parameter scans fit the other parameters at every point and work for global fits.
- **Data in use by a fit are not removed.** Projects that name the pulse train or the distance points as
  earlier versions did can be loaded.
- **FRET and other described models fit about four times faster**; the 2D correlation without the linear
  matrix no longer needs 3.6 GB.
- Global View saves networks as `.graphml` (it wrote GraphML into a `.gml` file, which other
  programs take for another format) and opens both. An `experiment_configs.yaml` left in the
  settings folder, which is not read any more, is named in the log at the start.
- **The convolution type of a parsed decay equation works.** *Type* wrote a switch the model does
  not have, so it always showed *per* while the equation was convolved for one laser pulse. It now
  shows *exp* (the calculation is unchanged) and *per* convolves for a pulse train. The *Convolve*
  switch, which did nothing for parsed equations and the MaxEnt models, is gone from those three
  editors.

#### Bursts and single molecules

- **Burst MLE, *Load example*:** the rotation is fixed, because the photons of the example are not polarised. It was fitted
  with r0 fixed at 0, where nothing determines it.
- **Data Selection:** the tooltip of a row names every number with its unit, also those whose column does not
  fit into the table.
- **H2MM:** a settings file carries the detector definition that its donor and acceptor name.
- **ALEX Suite**: the run of the automatic analysis is found by the later steps; the 2CDE map holds every burst.
- **ebFRET** no longer needs a moving mouse to go on.
- **2CDE** without a single value is not stored over a good result.
- **Photon-by-photon kinetics** finds the raw files of its default folder. Without acceptor photons it reported a rate
  of 1 000 000 per second; *Fix efficiencies* held 0.2 and 0.8 for every sample and has a field *Efficiencies* now.
- **Burst Analysis: the IRF step** gave 8192 channels to decays of 256, and no lifetime was fitted.
- **A group of three-colour data** offers the three-colour models.
- **Hidden Markov model** reads the traces of the trace browser and shows the reason of a failure.
- **2CDE, burst variance, H2MM and kinetics refuse a detector setup without a donor or a FRET acceptor
  detector.** A setup with only `G|G` and `R|R` was accepted, and R|R was taken as the FRET acceptor.
- **Burst Analysis: every step follows a new search.** The steps after it dropped nothing and showed
  the results of the old bursts. A search that finds nothing stops there and says what to change;
  all files of a measurement are analysed; a failed step shows why and keeps no old result; the
  background of every file and the fit of the kinetics are stored. Locked steps no longer show the
  mark for "can run".
- **FRET check** recognises dilute PIE and µs-ALEX measurements.
- ndX calibration from ChiSurf: when the window cannot compute its columns or update its plots with
  the new constants, or a stored calibration cannot be read, the log, the status line and the
  calibration report say so; it was silent. The population finder is HDBSCAN by default, as in ndX.
  (`plugins/ndxplorer/calibration_bridge.py`)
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
  burst folder, MMFDB, the result returned to the CLI, RPC and Python) now names the search and
  holds all of its settings, defaults written out, and the windows and detectors; replay,
  `reproduce_burst_search` and what-if replays read them. An older record without a search is
  replayed as the count-rate search with the settings of that time, and the log says so; if its
  metadata name the search, that one runs. The assistant's burst analysis and the live acquisition
  record their search the same way. The container's operation also names the algorithm, which was
  always empty. (`burst_selection/api/record.py`)
- ALEX Suite: the button beside *Next* reads *Run remaining* as in Burst Analysis (it read `>>`),
  and a setup proposed from the first file is to be reviewed in *1. Setup* (the message said "step
  0").
- MFD Prepare names a wrong detector gate once, with the number of files that have it, not once per
  file. Beside files already loaded, the tools say "The workspace has no … yet" instead of "No … yet".
- Burst variance says how many bursts were too short to be tested, and that a shorter *Window
  length* tests more when most were (the default window of 1 ms leaves out most bursts of about 1
  ms).
- Burst cleanup reports the quantile the SVA cut was made with (it said 99 % for a cut at 95 %), and
  cuts on the newest SVA of a run when the SVA was repeated with other settings.
- The Burst Selection window shows the names in *First File* and *Last File* (they were NaN), and
  with several files its histogram and counts take the bursts of the shown file only.
- **Burst MLE: a Fit23 score left on no longer stops a PhotonMLE fit.** *2I\*: P+2S* and *BIFL
  scatter* belong to Fit23; with PhotonMLE they are greyed out and not used. Before, the fit ended
  with an error.
- **A hidden-Markov fit could stop improving without a message.** One sequence that the model cannot produce
  made the transition counts of all sequences undefined, in that step and every later one. Such a sequence
  adds no counts.

#### FCS and counting

- **FCS kinetics model:** the main window no longer stays busy for good when a session holds a fit with
  this model.
- **FCS files:** the lag times of SymPhoTime's `.pqres` files are read in ms, with count rates and noise;
  exports of PyCorrFit are recognised when they are dropped on the window.
- **FCS Correlator:** a channel preset sets the bins, cascades and fine grid of its pair and clears the
  last window.
- **FCS calculator** opens also when the MMFDB database of the settings is missing.
- **FCS filter calculator** refuses a detector without photons in the file; it took the photons of all
  detectors instead.
- **FCS merger** reads the `.cor` files that ChiSurf writes and curves without photon numbers, and keeps the errors of
  a single file.
- **2D-FLCS:** *Duration (s)* of the simulator has an effect; *Load example* always simulated 10 s.
- **PCH and FIDA:** the parameters of a species that is off are fixed.
- FCS photon filter: *invert* keeps the photons the filter rejects and no longer brings back those
  of other channels, micro times or above *max dMT* (modes *burst*, *bocpd*, *kalman*, *cusum*;
  *count_rate* already did so). A Photon-HDF5 file with one group per spot (`/photon_data0`, …) is
  refused with the groups named; it opened as an empty measurement.
- **The photokinetic bunching factor drifted off its own limit.** `X(tau)` must tend to exactly 1, because a generator conserves probability — its columns sum to zero, so the stationary mode does not decay. The eigen-decomposition returns that eigenvalue as round-off instead (~1e-18 of the largest rate), and clipping the eigenvalues to `Re <= 0` kept it as a very slow decay: for a rhodamine scheme `X` fell 3e-9 below 1 at a one-second lag and 3e-6 at a thousand. Fixed in the engine (`IMP.bff`); the residual is now 6e-15 at every lag.
- **Kristine FCS files:** count rate, duration and weights are read from the right columns; count rates near
  zero gave small weights. A fifth column is read as a mask.
- **FCS: counts per molecule** use the total count rate of the detectors when the file gives it, not the mean
  per detector.

#### Imaging

- **Spot Finder:** the texts say that the threshold of *log* and *dog* is in units of the image.
- **Imaging Tools read PTU images whatever the unsaved setup says.** Such an image was refused or read as
  SPC-130.
- **Pixel MLE of long scans** works at full time resolution: 1.6 GB of memory instead of 172 GB for a scan of
  40 frames. New switch *Sum frames*.
- **CLSM simulator** no longer says "Saved" without a file when the name has no known ending.
- **Phasor calculator** shows all digits of the coordinates in a narrow window; **Image resolution** names the threshold in the legend as in the form ("Fixed 1/7").
- **Imaging Tools: memory.** The four pixel maps of a detection window share one count movie, and the movies of micro time and phasor keep only the pixels with photons. With a 93 x 512 x 512 scan open in the Browser, CLSM Draw and the Spot Finder, the program holds 0.4 GB of arrays instead of 1.1 GB; the numbers are the same. Memory of images no longer in use goes back to the system on Linux and macOS.
- **CLSM Draw opened every file as the setup's container type**, so an imaging HDF5's back-reference to an HT3 file failed inside tttrlib with "Unknown exception". A file that names its own container opens as what it is.
- **Event-mode Richardson-Lucy deconvolution was allocator-bound**: the PSF interpolator took its offset as a vector and built two more per call, and each photon allocated three vectors inside the OpenMP loops — about 1e8 allocations for 20k photons over 10 iterations, contending on the allocator lock, so the run time did not depend on the PSF at all. About 11x faster now (tttrlib).

#### Structures and FRET tools

- **The spread of the distances between two dye clouds** (`standard_deviation_of_distances` in Python) is computed again;
  every call ended in an error.
- **A PDB file with several models** is read as a trajectory, one frame per model.
- **Förster radius calculator:** a typed quantum yield, extinction coefficient or refractive index counts
  although the pair is in the table; dyes with only an excitation spectrum are offered as acceptors.
- **HydroPro:** a failed run no longer shows the result of an earlier one; HYDRO++ takes solvent and mass
  from the form.
- **Residue-level structure model:** residues it does not know (DNA, renamed histidines) are named; it no
  longer stops.
- **Screening a structure library** ended every time with an error and left a file named "None".
- **FRET trajectory:** a file that cannot be read is named, and the previous trajectory stays.
- **ChiMOL plays a trajectory in draft quality on slow computers too.** The shading nobody can see between two frames was computed whenever a frame took longer than 0.35 s, which made it slower still.
- **κ² orientation-factor Monte-Carlo now runs in the compiled `IMP.bff` engine** instead of scalar Python loops, and two dependent bugs are fixed with it: `chisurf.core.fluorescence.general.kappa2_to_distance_ratio` and `convolve_distance_with_k2_ratio` imported a module path that never existed and raised on every call (nothing exercised them, so nothing said so); and the kappa² distribution calculator's "known δ" cone model (`rAD_known=True`) crashed with a shape-mismatch error the moment it was used, because its grid sweep returned a 2-D array that a downstream weighted-mean computed as a matrix product instead of a sum. Both are fixed and covered by new tests.
- **ChiMOL: a selection is marked on the molecule** wherever it is made, also in the browser version. The
  marks were scattered dots.

#### Installers, Windows and macOS

- **Installers: the session starts.** The list of what ChiSurf starts (`chisurf/startup/services.d`) was not packed, because a folder with a dot in its name is no Python package, so an installed copy had no session on any system. The settings of LLTF, the structures of the docking and screening examples and the example trajectory were missing too.
- **Installers: *Load example* works in every tool.** The build removed all folders named `examples` from the installed program: the examples of the docking tool, dye quenching and the eight trajectory tools failed, and the assistant had no example prompts.
- Dynamic two-state PDA and the errors of MaxEnt Decay work in the installed program; they needed scipy, which it does
  not contain.
- **Importing a CIF file** reads dye properties, spectra and sequence references in an installed program too; a package it needed for them was not in the installers. The contours of a phasor density (RPC) had the same defect.
- **Windows: the dye references are found.** Git rewrote the line ends of text files when the package was built, so the checksum of the reference data did not match and tools that need a reference dye stopped.
- **Windows: text with accents, µ or Å in project, settings and export files.** Files were read and written in the code page of the computer; they are UTF-8 on every system now. The same holds for the output of programs ChiSurf starts.
- **Windows: files that name other files can go to another system.** Projects, docking projects, Trace Browser ratings and links between containers stored `data\file.ptu`; they store `data/file.ptu` now, and both are read.
- **Windows: tables and curves of the detector `G|G` are written.** `|` is not allowed in a file name there; it becomes `_`.
- **Windows: Record opens the camera that was saved**, the updater finds micromamba, macros and the code editor accept paths with backslashes, the *HYDROPRO* example runs, the Audifier plays, no console window flashes for a program ChiSurf starts, and the unsaved project of a running ChiSurf is no longer taken for an abandoned one.
- **Windows: Burst Analysis runs through.** A burst fusion and the steps after a search did not find the run by the name it was listed under, `m000.pto\run` instead of `m000.pto/run`.
- **Terminal on Windows** says that there are no shell panes there, instead of an error.
- **Windows: no processes are left behind** when ChiSurf crashes or is ended from outside. The workers of burst fits
  (1-3 GB each) did not notice it there and stayed.
- **Windows: crashes and a standing process on a busy computer.** Python asks WMI for the version of Windows, gives up when the answer takes more than about a second, and the query then writes to memory that is no longer its own. ChiSurf asked on two threads at once, while its window opened. It reads the version without WMI now.
- **macOS: the app starts on Apple silicon when it is opened from the Finder.** Its executable is a script, which macOS ran under Rosetta; the arm64 Python in it then took the processor for an Intel one and stopped before the window opened. `Info.plist` names the architecture now.
- **macOS: a start goes on when its window is covered** or on another space. It waited for the splash screen to be drawn, which macOS does not do for a window nobody can see.

#### Command line and scripts

- **`csc img-coloc`** names a channel that the image does not have, and the channels it has, instead of a traceback.
- **`maxent-decay lifetime` and `maxent-decay fret`** work on the command line; both ended with an error.
- **PDA service: three colours** gave an empty histogram.
- **The kinetics fit called from Python on a burst run** uses the run's own detectors and gates.
- `sample_fit` called from Python without `method` uses the sampler of the settings (shipped
  `blocked`), as the window and the server do; it used `ensemble`.
- The contracts of the plugins name the commands `csc` has (`csc burst-fusion`, `csc burst-bva`, …;
  some named a `chisurf …` command that does not exist). The help of the PDA rate schemes no longer
  says that linking two rates imposes detailed balance: a link makes them equal.
- `csc burst-selection analyze`, the RPC jobs and `AnalysisSettings()` search as the Burst Selection
  window does (sliding window; 1130 bursts in the ten example files). They used a count-rate filter
  (4611 bursts); `--search count_rate` still selects it. Values of `--settings-file` are only
  replaced by options given on the command line.
- **The action `parameter.link` links in the direction every other entrance does.** The *source*
  parameter now follows the *target*, as over RPC, in Global View, in the history replay and for
  `parameter.unlink`; the action alone had it the other way round. A script that dispatches it must
  swap the two.
- **A fit could not be renamed**, including through `fit.create`'s own `fit_name` argument: `Fit.name` was a computed property with no setter, shadowing `Base`'s, so every assignment raised "can't set attribute". An explicit name now wins over the derived "Model - Data" one.
- **A run never recorded the chi2 it reached**, so listing fits reported no chi2 even for a fit that had been run — "not fitted yet" and "nobody stored it" were indistinguishable. Listing still evaluates no models; a run records what it achieved.
- **Removing fits by stale indices reported "no fits specified"** instead of saying which ones no longer exist. An index is only valid until the first removal shifts the list.
- **Shipped examples:** the ALEX script and the reaction notebook start again; the example command of the
  FRET lines names parameters that exist.
- **The protein-unfolding examples did not run.** Both imported the classic TCSPC models that were removed; the headless one exited 1 and the interactive one asked for three model names that are no longer registered. Both run on the described models and reproduce the recorded reference output to 1e-8.

#### Documentation

- Documentation: three sentences that lost text on the built pages are whole again.
- Documentation: one word for one thing (micro-time, macro-time, G-factor, ndX) and no words of the developers
  on user pages; the PCH guide names the right menu; the background in the PDA theory is a mean count.
- Documentation: statements set right after a comparison with the literature and with runs. Static
  orientations of the dyes keep ⟨κ²⟩ at 2/3 but lower the mean efficiency (0.38 instead of 0.50 at R0); the
  DEER range is 15 to 80 Å; the mean count of a PCH bin is 0.157·ε·⟨N⟩; the PSF calculator gives 251, 182
  and 184 nm at its defaults; 41 of the 151 sites of the QuEst example have no accessible volume; the
  reference dyes include Alexa 488 (435 µm²/s at 22.5 °C). The FCS calibration chapter says that its example
  uses the diffusion coefficient of Rhodamine 6G.
- Documentation: the developer pages describe the present program; plans of finished work are removed.

### For developers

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
- **The RPC server could stop answering mid-session, and nothing said why.** A ZMQ context leaked by `rpc_is_available()` on its timeout path — the path it exists to answer — and by a closed client that silently reopened itself with a fresh context on the next call. Terminating a context blocks while a socket of that context is still open, and the destructor that terminates an abandoned one runs wherever the garbage collector happens to be: it ran on the server's own worker thread, in the middle of a request, and the server never answered again. Both are closed now, and a closed client stays closed until `connect()` reopens it. `test/server` went from 47 failures and a thirteen-minute hang to 694 passing in ninety seconds.
- **Plugin manifests and view specs were never validated.** Both validators import `jsonschema` inside a `try`, and `jsonschema` was undeclared in every manifest — so the import failed, the `except` returned "no errors", and every document passed. It is a declared dependency now, and the validators no longer catch its absence.
- **A `sqlite3.Connection` passed as a database path can no longer silently create a database named after the object's repr.** `MFDatabase.__init__` and `parse_database_target` stringified whatever they were handed, so a stray Connection as `db_path` made SQLite quietly create a file literally named `<sqlite3.Connection object at 0x…>` in the working directory and bootstrap the full schema into it — the real database untouched, nothing logged (the five such strays once found in the repository root are exactly this, four with a bootstrapped schema and one zero-byte from a bare `sqlite3.connect` read in `local_admin_status`). Both mmfdb entry points now raise a `TypeError` that says to pass the connection as `connection=`, `local_admin_status` validates its argument the same way, and a regression test pins that no file is created.
- **`chisurf/core`'s loose single-file modules are grouped into named subpackages**, because a flat top level mixing registries, GUI-seams, helpers and CLI made the core's shape unreadable. Four groups emerge: `core/runtime/` holds the execution seams (`presentation`, `progress`, `analysis_cache`, `compat`); `core/registry/` holds the machine-readable registries (`tttrlib`, `parameter_groups`, `file_formats` with its JSON); `core/support/` holds the cross-cutting helpers (`i18n`, `http`, `decorators`, `labels`, `units`, `expressions`, `common`); and `core/plotting/` holds model-side plot data (`transforms`, the old `plot_transforms`). `cli.py` + `cli_support.py` became the `core/cli/` package — the `csc` entry point is unchanged. The de-facto core API (`data`, `datastore`, `curve`, `base`, `parameter`, `nodes`, `info`) stays at the top level. Dead code left: `core/utils.py` (a vendored Python-2-era unittest backport with zero importers anywhere) is deleted, and `core/parameter_group_registry.py` remains only as a re-export shim because the ndxplorer submodule imports that path. The move also surfaced and fixed a latent bug: the CLI's plugin discovery derived `chisurf/plugins` from `__file__` and silently found nothing from the new location — the registration tests caught it, and the path is now derived correctly. Two import-time debug scripts that dumped PNGs into the working directory on every pytest run (`test/tcspc/test_irf.py`'s pasted tail and the assertion-free `test_irf_truncation.py`) are gone.
- **ChiSurf no longer patches NumPy on import.** It wrote the NumPy 1 aliases back into the `numpy` module, so every library in the process saw a NumPy that was not the one it was installed against, and code here could be written against names its NumPy does not have. The eight call sites that relied on it (`np.trapz` in the Förster overlap integral and the light-path spectral propagation, `np.bool8` in ndxplorer) use the current spellings.
- **The fake `distutils` for Python 3.12 is gone.** Importing ChiSurf injected stand-in `distutils`, `distutils.version` and `distutils.spawn` modules into `sys.modules`. It was already dead: setuptools ships `_distutils_hack`, so the real import resolves, and `mdtraj` — the package it named as its reason — is not a dependency any more.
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
- **Licence tracker** (`build_tools/license_tracker.py`): writes `docs/development/licenses.md` and
  `licenses.json` from the dependencies of `pyproject.toml`. `--check` and `test/test_license_tracker.py`
  fail for a dependency whose licence cannot be classified.
- **Live acquisition** decodes BH SPC-130 records with tttrlib's `decode_records`; ChiSurf's own copy of the
  decoder is gone. The decoded data are the same (two `.spc` files compared).
- **Packages and installers are built with pixi and rattler-build** (`rattler-recipe/`); the conda-build
  recipe is gone.

## Previous Releases

- 25.04.06 (tag `v25.04.07`, 7 April 2025), the last release with the Qt windows:
  https://doi.org/10.5281/zenodo.15170559.
