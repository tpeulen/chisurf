# LUT Tools

Correct the unequal width of the micro-time channels of a detector. The tool computes a table (LUT) for each routing channel and adds it to the detector setup; from then on every tool reads the corrected micro times.

## What goes in

A measurement with constant light (daylight or a lamp, no laser), at least some million photons, or the decay of a reference dye. [Load example](chisurf:example/tttr_lut_tools) brings one.

## Steps

The micro-time channels of a TAC are not equally wide, so the histogram of constant light is
not flat. From that histogram the tool computes a cumulative table that maps the raw micro
time of every photon onto an axis of equal widths (Felekyan et al., Rev. Sci. Instrum. 2005),
one table per routing channel.

1. Pick the photon streams of the flat-light measurement in the **Input** table: the TTTR
   files and container streams of the Datasets workspace (drop the files on the ChiSurf window).
2. The upper plot is the raw TAC histogram of the **Preview channel**. Drag the orange region
   (its edges, or the small square in its middle) to the flat plateau. The red line is the
   offset (**Noffset**), the green line the **Low-count threshold**. **Auto-detect region**
   finds a plateau; when the histogram is not flat it can fail, and the status line says so.
3. The lower plot is the corrected preview: the same photons after linearization. It should
   be flat. It uses at most the number of photons in **Preview photons**.
4. **Add all channels to setup** computes a LUT for every routing channel (each channel with
   its own plateau, except the shown one, which keeps your region) and assigns them all.

**Save LUT file...** and **Export corrected...** are optional: they write the LUT of the shown
channel, or the corrected micro times of its photons, to a file.

## Without flat light: a reference-dye decay

Set **LUT from** to *Reference-dye decay* when no flat light was recorded but a reference dye
(Rh110, fluorescein) was, with the same TAC settings. The code widths are estimated from the
dye's tail and from the pre-pulse block before the peak (the previous pulse's tail, one laser
period later); all channels share the dye's lifetime.

* **Code width (ns)** and **Laser period (ns)**: from the header for PicoQuant T3 data; for
  Becker & Hickl SPC files enter the period (1 / sync rate). An SPC file does not record the code
  width either: it is read from the `.set` file beside it. Without one enter the width; it is
  never guessed, because every lifetime scales with it.
* **Linear start** and **Linear stop** are the range the LUT covers (default: every counted code).
* **Free end (ns)** (1.4 ns): a TAC end that widens (the decay curves up without a LUT) is
  fitted code by code from the decay the rest predicts, outside the lifetime fit.
* **Known lifetime (ns)**: give the dye's lifetime when it is known (Rh110 in water 4.0 ns).
  A fitted lifetime can trade against the slow trend; a given one cannot.
* **INL order** 1 (default) needs the pre-pulse block; 0 corrects code-to-code widths only.
* **Tail delay (ns)** (default 1.5 ns) must clear the detector response. The info line repeats
  the lifetime with the tail starting 0.5 and 1 ns later; if it still moves, start later.
* The info line shows the lifetime at order 1 and at order 0: a large difference is a slow
  non-linearity that would otherwise have gone into the lifetime. **Split repeats** adds a
  statistical error. A lifetime far from the dye's known value means the windows or the range
  need attention.

## settings.tttr.json (optional)

Only needed to share a correction between setups, or to import a LUT you already have as a
file. Pick preview streams, pick a LUT file (or a settings.tttr.json) in the setup **Input**
table, select a LUT and assign it to the active channel
(**Selected**) or to all channels (**All**), set a **Shift**, then press **Save JSON**.
The column **Show** of the channel table chooses which channels the plot draws.

## Results

Opened from the detector setup, **Apply to detector setup** hands the assigned LUTs and shifts
to the setup. Every reader that selects that setup (with **Apply TAC linearization (LUT) when
reading** ticked) then linearizes the photons when it reads them, so the previews here and the
analyses use the same photons.

## Problems

- The corrected histogram is not flat: the region contains an edge, or there are too few photons. Ten thousand photons per channel give 1 % noise.
- *Auto-detect region* fails: the light was not constant in time, or the laser was on.
- A table is valid for one electronics card, one range and one routing channel. Measure it again after a change.

## Learn more

- Introduction: [Introduction to fluorescence decays](docs/getting_started/intro_decays.md)
- Theory: [TAC linearization: code widths from flat light or from a reference decay](docs/concepts/tac_linearization.md)
- Guide: [TAC linearization: microtime LUTs](docs/guides/37_tttr_microtime_lut.md)
