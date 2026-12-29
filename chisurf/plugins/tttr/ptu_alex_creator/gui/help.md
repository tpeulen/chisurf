# ALEX Creator

Convert a µs-ALEX measurement, in which two lasers alternate every few microseconds, into a file that is analysed like PIE data: the phase in the alternation becomes the micro time of each photon.

## What goes in

A photon file (TTTR, also `.sm`) from the **Input** table. [Load example](chisurf:example/ptu_alex_creator) makes one.

## Steps

1. Click the row of the file in the **Input** table.
2. Press [Detect period](chisurf:tool/ptu_alex_creator#detect_period). It measures the period from the photons. A file whose detectors do not alternate is refused, and the period is kept.
3. Adjust [Period and Shift](chisurf:tool/ptu_alex_creator#period_shift) if needed. Both are in units of the macro time, not in seconds. **Shift** moves the start of the donor excitation; choose it so that no excitation range is cut by the ends of the histogram.
4. Check the [excitation ranges](chisurf:tool/ptu_alex_creator#redetect_regions) that were found, correct their bounds and tick **Review**.
5. Press [Save as…](chisurf:tool/ptu_alex_creator#choose_save).

For many files, select them under [Batch](chisurf:tool/ptu_alex_creator#batch_files) and press **Use selected**, choose an output folder and press [Run batch](chisurf:tool/ptu_alex_creator#run_batch). **Convert each** writes one file per input; **Merge into one** puts the measurements behind each other in time and writes one file.

## Results

The histogram shows the photons of each detector over one period. The detector that sees the donor is bright in one range and dark in the other. The new file holds every photon of the old one; its micro time is the phase, and the old micro time is gone.

The excitation ranges describe the file for the detector setup. They remove no photons.

## Problems

- The two ranges smear into each other: the period is slightly wrong. An error of one part in 10 000 is enough to shift the phase over a long measurement; use **Detect period**.
- No clear ranges: the file may hold no alternation, or the lasers overlap. The conversion works, but *S* will have no meaning.
- The macro time still contains the alternation. Analyses of arrival times (H2MM, FCS) see it; the theory page explains how it is taken out.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [µs-ALEX — alternating excitation, and the titration it enables](docs/concepts/us_alex.md)
- Theory: [Folding the µs-ALEX alternation out of the clock](docs/concepts/alternation_fold.md)
- Guide: [Turning ALEX alternation into micro-time (ALEX Creator)](docs/guides/100_alex_creator.md)
- Guide: [Folding the µs-ALEX alternation](docs/guides/118_alternation_fold.md)
