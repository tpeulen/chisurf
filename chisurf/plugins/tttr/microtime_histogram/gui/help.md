# Micro-time histogram

Turns photon streams into the decay the TCSPC analysis fits: the micro-times are histogrammed per detector, split into
parallel (VV) and perpendicular (VH) streams, gated by excitation window and optionally by bursts, and written as one
column.

## Inputs and options (tab 1)
- **Generate synthetic demo** writes a deterministic PTU to the application settings cache and replaces queued inputs
  with that file and its synthetic detector definition. It contains 3000 VV and 1500 VH photons, with 32 ps micro-time
  channels and a four-channel FWHM (0.128 ns). This is a control demonstration, not an instrument calibration.
  Press **Compute** separately; no saved setup or measurement file is overwritten.
- **Run** — **Compute** reads the selected photons in the background; **Save** writes the decay to *Output*; **Save as…**
  asks for another name; **Transfer to ChiSurf** saves and adds the TCSPC dataset. *Autosave after compute* writes
  *Output* once the computation succeeds.
- **Photon streams** — the **Input** table lists the photon streams of the Datasets workspace (TTTR files, or the
  streams of a `.pto` container); files enter ChiSurf by dropping them on the ChiSurf window. Select streams -- and a
  detector setup row, to use that definition -- then **Use selected**; *Open in…* on a dataset or dragging it onto
  this window does the same. Tick a queued stream to include it; **All / None / Remove / Clear** act on the list
  (right-click a row to remove it). Headerless SPC files need their subtype in *TTTR format*.
- **Burst selections** — pick burst runs of the workspace (`m000.pto/<run>`, a burst search's bursts in the
  measurement's provenance); photon bounds are inclusive, overlaps are counted once and bounds are clipped to the
  stream. **Find TTTR** queues the container that embeds the photons (one stream: a burst search counts the
  photons of all its streams in one sequence, so the bursts' indices are the container's), else looks four folders
  up for the matching photon files. Streams of a container queued one by one get the container's bursts shifted
  onto them. **From ndX**: *Send selection to → TCSPC decay* (or *Save → Burst IDs → Compute microtime
  histogram*) opens this tool on only the gated bursts and waits: set up the histogram, then **Compute**; the status
  line names the gate.
- **Detector and channels** — the detector chooses the interleaved routing channels (parallel, perpendicular, ...) and
  the G-factor; *Parallel* / *Perpendicular* can be edited. Switching *Polarization resolved* merges or splits the current
  ordered routes and synchronizes the working detector definition, retaining the time step, G-factor and shifts.
  Without polarization resolution the export contains one selected stream, with no VH photons appended.
- **Reading and gates** — *Excitation window* applies a half-open micro-time window `[start, stop)` (the setup's windows and gates), *Binning* groups adjacent bins.
- **Time step, G-factor and shifts** — *dt* is read from the file header (typing a value keeps it); a µs-ALEX
  container whose micro time is the folded alternation phase counts macro ticks, so *dt* is the macro-time tick
  (12.5 ns) even where its header still says 1 s; the shifts pad or
  clip the VV / VH histogram (the photon Micro-time Shifter instead wraps modulo the TAC period).

## Detector definition (tab 2)
The full shared detector editor: routing, PIE windows, TTTR reading, G-factor, TAC linearization and optical parameters.

## Outputs
The export is the VV bins followed by the VH bins as one integer column. The diagnostic combined trace is VV + 2G VH,
its FWHM is the width between the integer crossings of half the maximum. Transfer hands the time step, G-factor and
polarization to the TCSPC workspace.

Further reading: [Microtime histogram workflow](docs/guides/89_microtime_histogram.md),
[Histogram timing and polarization](docs/concepts/microtime_histogram.md),
[Decays and correlation curves straight from a photon file](docs/guides/73_tttr_decay_and_correlation.md),
[TCSPC lifetime fitting](docs/concepts/tcspc_lifetime.md).
