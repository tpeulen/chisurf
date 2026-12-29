# Histogram-Microtime

Make a fluorescence decay from a photon file, ready for a lifetime fit.

## Steps

1. Pick the [photon streams](chisurf:tool/microtime_histogram#photon_input) and press **Use selected**, or press [Load example](chisurf:example/microtime_histogram).
2. Choose the detector and its [VV and VH channels](chisurf:tool/microtime_histogram#parallel_text).
3. Check the [time step](chisurf:tool/microtime_histogram#dt_ns) (ns per channel). It decides every lifetime.
4. Press [Compute](chisurf:tool/microtime_histogram#compute) and look at the [decay](chisurf:tool/microtime_histogram#plot).
5. [Save](chisurf:tool/microtime_histogram#save) it, or **Export dataset to Workspace** to fit it.

Process the sample, the IRF and the background with the same settings.

## What is computed

The micro times are histogrammed per detector, split into
parallel (VV) and perpendicular (VH) streams, gated by excitation window and optionally by bursts, and written as one
column.

## Inputs and options (tab 1)

- **Load example** writes a deterministic PTU to the application settings cache and replaces queued inputs
  with that file and its synthetic detector definition. It contains 3000 VV and 1500 VH photons, with 32 ps micro-time
  channels and a four-channel FWHM (0.128 ns). This is a control demonstration, not an instrument calibration.
  Press **Compute** separately; no saved setup or measurement file is overwritten.
- **Run** — **Compute** reads the selected photons in the background; **Save** writes the decay to *Output*; **Save as…**
  asks for another name; **Export dataset to Workspace** saves and adds the TCSPC dataset. *Autosave after compute* writes
  *Output* once the computation succeeds.
- **Photon streams** — the **Input** table lists the photon streams of the Datasets workspace (TTTR files, or the
  streams of a `.pto` container); files enter ChiSurf by dropping them on the ChiSurf window. Select streams -- and a
  detector setup row, to use that definition -- then **Use selected**; *Open in…* on a dataset or dragging it onto
  this window does the same. A stream of a container that an ALEX Suite run or a burst search has analysed brings the
  detector setup stored there, unless you have chosen one.
  Tick a queued stream to include it; **All / None / Remove / Clear** act on the list
  (right-click a row to remove it). Headerless SPC files need their subtype in *TTTR format*.
- **Burst selections** — pick burst runs of the workspace (`m000.pto/<run>`, a burst search's bursts in the
  measurement's provenance); photon bounds are inclusive, overlaps are counted once and bounds are clipped to the
  stream. **Find TTTR** queues the container that embeds the photons (one stream: a burst search counts the
  photons of all its streams in one sequence, so the bursts' indices are the container's), else looks four folders
  up for the matching photon files. Streams of a container queued one by one get the container's bursts shifted
  onto them. **From ndX**: *Send selection to → TCSPC decay* (or *Save → Burst IDs → Compute microtime
  histogram*) opens this tool on only the gated bursts and waits: set up the histogram, then **Compute**; the status
  line names the gate.
- **Detector and channels** — the detector chooses the interleaved routing channels (VV, VH, ...) and
  the G-factor; **VV** and **VH** can be edited. Switching *Polarization resolved* merges or splits the current
  ordered routes and synchronizes the working detector definition, retaining the time step, G-factor and shifts.
  Without polarization resolution the plot shows one curve, *Decay*, and the export contains one selected stream, with
  no VH photons appended.
- **Reading and gates** — *Excitation window* applies a half-open micro-time window `[start, stop)` (the setup's windows and gates), *Binning* groups adjacent bins.
- **Time step, G-factor and shifts** — **Channel width (ns)** is read from the file header (typing a value keeps it); a µs-ALEX
  container whose micro time is the folded alternation phase counts macro ticks, so the channel width is the macro-time tick
  (12.5 ns) even where its header still says 1 s; the shifts pad or
  clip the VV / VH histogram (the [Microtime Shifter](chisurf:tool/microtime_shifter) instead wraps the photons modulo the TAC period).

## Detector definition (tab 2)

The full shared detector editor: routing, PIE windows, TTTR reading, G-factor, TAC linearization and optical parameters.

## Results

The export is the VV bins followed by the VH bins as one integer column. The diagnostic combined trace is VV + 2G VH,
its FWHM is the width between the integer crossings of half the maximum. It hands the time step, G-factor and
polarization to the TCSPC workspace.

## Problems

- The decay has two peaks: it contains two excitation pulses (PIE). Choose one *Excitation window*.
- Fewer counts than expected: the binning or a burst selection leaves photons out; the status line gives the number.
- Too coarse: with *Binning* the channel must stay much narrower than the IRF.

Further reading: [Microtime histogram workflow](docs/guides/89_microtime_histogram.md),
[Histogram timing and polarization](docs/concepts/microtime_histogram.md),
[Decays and correlation curves straight from a photon file](docs/guides/73_tttr_decay_and_correlation.md),
[TCSPC lifetime fitting](docs/concepts/tcspc_lifetime.md).

## Learn more

- Introduction: [Introduction to fluorescence decays](docs/getting_started/intro_decays.md)
- Theory: [Micro-time histograms: the decay of a detector, a polarization and a window](docs/concepts/microtime_histogram.md)
- Guide: [Histogramming micro times per detector and polarization (Histogram-Microtime)](docs/guides/89_microtime_histogram.md)
- Guide: [Decays and correlation curves straight from a photon file](docs/guides/73_tttr_decay_and_correlation.md)
