# Setup Selection

Choose or define the detectors and excitation windows of your instrument (step 0 of Burst Analysis). A setup saved here is available in every other tool; it is the same editor as [Channel Definition](chisurf:tool/setup_channel_definition).

- **Setup** chooses a saved setup; the last used one opens when the step starts.
  **Save**, **Rename** and **Delete** act on the store.
- **TTTR reading routine** sets the file type and reads the timing (macro- and
  micro-time resolution, binning) from a measurement.
  Drop measurement files on Setup Selection to preview the first file and add
  all of them to Data Selection for the next step.
- **Detectors** lists each detector's routing channels — parallel first, then
  perpendicular — its micro-time gates, G factor and the polarisation mixing
  l1 / l2. **PIE windows** names the micro-time range of each excitation.
- **LUT handling** assigns or computes per-channel linearisation tables; the
  decay preview shows the gates over a measured decay.

What the later steps take from here: the burst search reads the detectors and
windows (its per-detector burst columns are named after them), BVA, 2CDE, the MLE
fits and H2MM read the detector definition, Accurate FRET the window names.

The other steps show the setup and a link **Edit setup…** that leads back here. A running job finishes with the setup it started with.

## Learn more

- Guide: [Photon burst identification](docs/guides/13_burst_identification.md)
