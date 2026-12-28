# Burst cleanup

Remove bursts that do not belong to a population although their stoichiometry fits: molecules that bleached or blinked, aggregates, and two molecules at once. Do this before a distribution is fitted (PDA).

## What goes in

A burst run of the Datasets. Quantities it lacks (2CDE, burst variance of *S*) are computed first and stored with it.

## Steps

1. Pick the [burst run](chisurf:tool/burst_cleanup#workspace_input_rows).
2. Set the [range of S](chisurf:tool/burst_cleanup#s_lo) of the doubly labelled molecules.
3. Choose the [cuts](chisurf:tool/burst_cleanup#cut_sva) and the factor k.
4. Press [Clean up](chisurf:tool/burst_cleanup#run).

Each cut removes the bursts above *Q3 + k·IQR* of its quantity (Q3: the value that a quarter of the bursts exceed; IQR: the range that holds the middle half), measured inside the range of S. The usual k is 1.5.

| Cut | What it removes |
|---|---|
| **\|T_GX − T_RR\|** — mean macro time of the donor-excited minus the acceptor-excited photons | acceptor bleaching and blinking during the burst |
| **ALEX-2CDE** (τ = 100 µs) | acceptor photophysics on the burst timescale |
| **Photons per burst** — fence on log N | aggregates and several molecules at once (the bright tail is 7–20× the median) |
| **Duration** | the same multi-molecule tail in time |
| **SVA flag** — outside the SVA static region | bursts whose stoichiometry changes inside the burst (window-S SD above the burst's own static bound; SVA Class 0) |

FRET-2CDE is computed and stored, **not cut**: under conformational dynamics it is the signal. A quantity the run does not have yet (2CDE, SVA) is computed and stored beside the
bursts first.

## Results

The plots show each quantity with its limit as a red line. The result is stored beside the bursts as `<run>/cleanup` — **Cleanup keep** (1/0),
**Cleanup selected**, **|TGX-TRR| (ms)** per burst, the thresholds in its parameters — so the
PDA step, the burst table and ndX read the same mask.

On the command line: `csc burst-cleanup cleanup m.pto/<run>`.

## Problems

- More than about a fifth of the bursts is removed: look at the [plots](chisurf:tool/burst_cleanup#fences) before you go on. The range of S may contain a second population.
- A cut changes the FRET histogram: the removed bursts were not a random part. Report the cuts with the result.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [Burst cleanup before a population analysis](docs/concepts/burst_cleanup.md)
- Theory: [Stoichiometry variance analysis (SVA)](docs/concepts/sva.md)
- Theory: [FRET-2CDE and ALEX-2CDE](docs/concepts/burst_2cde.md)
- Guide: [SVA and burst cleanup](docs/guides/117_burst_sva.md)
- Literature: {cite}`kudryavtsev2012`; {cite}`tomov2012`
