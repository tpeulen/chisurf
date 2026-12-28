# FRET check

See in one pass whether a single-molecule FRET measurement is good: the tool recognizes the experiment, finds the bursts, corrects them and lists what is wrong in plain words.

## What goes in

A photon file (TTTR) or a photon stream of the Datasets: PicoQuant PTU and HT3, Becker & Hickl SPC, ALEX SM, or a container. Under **Try it without a file** you can simulate an example. The file is read on your computer and sent nowhere.

## Steps

1. Pick a file, or choose an example and press [Simulate](chisurf:tool/fret_check#data_loaded).
2. Check in [Channels](chisurf:tool/fret_check#channels) what was recognized: PIE or µs-ALEX, the detectors of donor and acceptor, the excitation windows. Correct it if needed and press **Apply**.
3. Look at the [time trace](chisurf:tool/fret_check#trace): the count rate in steps of 1 ms, with the bursts shaded.
4. Look at [E and S](chisurf:tool/fret_check#ndx) of the bursts, with the histogram of each.
5. Read the [verdict](chisurf:tool/fret_check#quality) and write the **Report** (PDF).

## Results

Each check has a colour. Green: as in a good measurement. Amber: look at it, it may be fine. Red: correct it before you use the data; the list of issues names the cause and the remedy.

The background is measured between the bursts and subtracted from each burst. The correction factors start at γ = β = 1 and α = δ = 0, which means "no correction". Set yours under **Corrections**, or let the tool determine them (needs PIE or ALEX), before you compare *E* with a distance.

## Problems

- Donor and acceptor are exchanged: *S* of the donor-only bursts lies near 0 instead of 1. Exchange the detectors in **Channels**.
- Few bursts: too dilute, or the threshold is too high. Very many photons outside the bursts: too concentrated, so two molecules share a burst.
- The check is a first look. For the analysis use [Burst Analysis](chisurf:tool/burst_analysis).

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [FRET check — is this smFRET measurement usable?](docs/concepts/fret_check.md)
- Guide: [Checking an smFRET measurement](docs/guides/112_fret_check.md)
