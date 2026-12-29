# FCS-Merger

Average repeated FCS measurements into one curve with errors, and leave out those that were disturbed.

## What goes in

Correlation curves of the same sample, measured under the same conditions: the pieces of step 4 of the FCS tool, or
curves of the Datasets workspace. [Load example](chisurf:example/fcs_merger) brings a set with one disturbed curve.

## Steps

1. The pieces of the FCS tool are listed already. For other curves, select them in the table of the workspace and press
   **Use selected**; [Folder](chisurf:tool/fcs_merger#lineEdit) shows where they lie.
2. Compare count rates and durations in the [table](chisurf:tool/fcs_merger#tableWidget) and the curves in the plot **FCS**.
3. Untick the curves that do not belong (a click on **Use**, or a double click on the row).
4. [Save](chisurf:tool/fcs_merger#toolButton_3) the mean, or press **Add to ChiSurf** to fit it.

## Why merge at all

A single short FCS acquisition is noisy, and the noise is worst exactly where
the information is: at short lag, where few photon pairs contribute. Longer
acquisitions fix that but expose the sample to more photobleaching, more drift
and more chances for an aggregate to wander through.

Many short acquisitions plus a merge gets the statistics without the exposure —
**and** gives you something a single long run cannot: the ability to look at the
repeats and throw away the ones that went wrong.

## What is averaged, and what that assumes

The curves are averaged point by point in lag, and every curve counts the same. That is the right operation only
if every curve is a measurement of **the same thing**, because the mean of a set
of correlation curves is not generally the correlation curve of their union:

- **G(0) = 1/N.** Averaging curves taken at different concentrations gives a
  mean whose amplitude is the mean of the reciprocals, not the reciprocal of the
  mean. If the count rates differ across your repeats, the merged amplitude is
  not a concentration you can quote.
- **A drifting focus changes τ_D**, not just the amplitude, so merging across a
  realignment broadens the merged decay and reports a diffusion time nothing in
  the sample has.
- **Bleaching within a run** adds a slow component that averaging preserves
  faithfully — it does not cancel out just because several runs have it.

The count-rate and duration columns are there to make these visible before you
merge, not after.

## Which curves to leave out

**Aggregates.** One bright particle
crossing the focus produces a large, slow correlation contribution, and because
G is normalised by the *square* of the mean intensity, a single such event can
dominate a whole curve. In the plot it shows as an
amplitude well above the others and a shoulder at long lag.

Averaging that curve in does not dilute it — it moves the mean. Untick it.

Also exclude:

- **curves whose count rate differs markedly** from the rest (a different sample
  state, a different focus depth, or a bubble);
- **the first curve of a session**, often taken before the temperature settled;
- **anything whose shape is qualitatively different**, rather than noisier. Noise
  averages down; a different shape does not.

The rule of thumb: if you would not have believed the curve on its own, it does
not become believable by being averaged with better ones.

## Results

**FCS** — every loaded curve, with the unticked ones dashed and grey. This is
the screening view: look for one curve sitting above the family, or a shoulder
the others do not have.

**FCS Merged** — the merge of the ticked curves. It should look like the family it
came from, with less scatter. If it has a feature none of the individual curves
has, something in the set is dominating it.

**Errors** — the error of a point is the scatter of the ticked curves at this lag, divided by the
square root of their number (the standard error of the mean). A single curve has none. The
ticked curves are kept with the result. From five curves on, a fit takes the error bars of its
parameters from them, because neighbouring points of a correlation curve do not vary independently.

**Add to ChiSurf** saves the mean to the file named in **Target** and adds it as an FCS dataset, ready to fit. The lag
time is in ms.

## Problems

- **Do the ticked curves agree in amplitude?** If not, they are not the same
  concentration and the merged G(0) means nothing.
- **Do they agree in shape?** Overlay is what merging assumes; scatter is what
  it fixes.
- **How many curves survived?** A mean of three is a mean of three, however
  smooth it looks. The improvement in noise goes as √n and nothing more.
- **Would the conclusion change if you unticked the most extreme curve?** If it
  would, the answer rests on that curve and not on the merge.

## Learn more

- Introduction: [Introduction to fluorescence correlation spectroscopy](docs/getting_started/intro_fcs.md)
- Theory: [FCS: the correlation curve and its models](docs/concepts/fcs_correlation.md)
- Guide: [FCS toolbox: from photon stream to a curve worth fitting](docs/guides/75_fcs_toolbox.md)
- Guide: [Combining measurements / technical repeats](docs/guides/35_combining_repeats.md)
- Guide: [Diffusion FCS](docs/guides/09_diffusion_fcs.md)
- Manual: [Correlation merging](docs/manual/correlation_merging.md)
