# Burst cleanup

A burst inside the FRET stoichiometry window can still be the wrong kind of event. Before
the population is fitted (PDA), the cleanup removes the bursts whose photophysics or
brightness sets them apart from the population — each by a **Tukey upper fence**,
`Q3 + k·IQR` of the quantity, measured inside the S selection (k = 1.5):

| cut | catches |
|---|---|
| **\|T_GX − T_RR\|** — mean macro time of the donor-excited minus the acceptor-excited photons | acceptor bleaching and blinking during the burst |
| **ALEX-2CDE** (τ = 100 µs) | acceptor photophysics on the burst timescale |
| **Photons per burst** — fence on log N | aggregates and several molecules at once (the bright tail is 7–20× the median) |
| **Duration** | the same multi-molecule tail in time |
| **SVA flag** — outside the SVA static region | bursts whose stoichiometry changes inside the burst (window-S SD above the burst's own static bound; SVA Class 0) |

FRET-2CDE is computed and stored, **not cut**: under conformational dynamics it is the
signal. A quantity the run does not have yet (2CDE, SVA) is computed and stored beside the
bursts first.

The result is stored beside the bursts as `<run>/cleanup` — **Cleanup keep** (1/0),
**Cleanup selected**, **|TGX-TRR| (ms)** per burst, the thresholds in its parameters — so the
PDA step, the burst table and ndX read the same mask.

On BmrA C436A-L62C (µs-ALEX, 0.3 ≤ S ≤ 0.75) the cleanup keeps 87.0 % of 15 263 bursts:
|T_GX − T_RR| removes 717, ALEX-2CDE 550, photons 283, duration 871, SVA 309 (overlapping): 13 275 kept.

Headless: `csc burst-cleanup cleanup m.pto/<run>`.

## Further reading

- [Burst cleanup](docs/concepts/burst_cleanup.md)
- [Stoichiometry variance analysis](docs/concepts/sva.md)
- [FRET-2CDE / ALEX-2CDE](docs/concepts/burst_2cde.md)
- [Guide: SVA, burst cleanup and burst-wise PDA](docs/guides/117_burst_sva.md)
- Kudryavtsev et al. 2012, PIE/ALEX filters: [10.1002/cphc.201100822](https://doi.org/10.1002/cphc.201100822)
- Tomov et al. 2012, 2CDE: [10.1016/j.bpj.2011.11.4025](https://doi.org/10.1016/j.bpj.2011.11.4025)
