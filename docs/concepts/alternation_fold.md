---
type: Concept
title: Folding the µs-ALEX alternation out of the clock
description: Why every time-resolved analysis of µs-ALEX photons (H2MM, Gopich-Szabo, BVA, SVA, burst-wise PDA, burst-wise FCS) runs on a folded clock by default, how the fold is defined, how its time scale is converted back to real seconds, and which quantities deliberately stay on the real clock.
tags: [concepts, alex, bursts, hmm, fcs, pda]
anchor: concept-alternation-fold
---

(concept-alternation-fold)=
# Folding the µs-ALEX alternation out of the clock

Under microsecond alternating-laser excitation ([µs-ALEX](us_alex.md)) the donor and the
acceptor laser take turns with a period *P* (typically 100 µs): in every period the
donor-excitation photons arrive in one slot of time and the acceptor-excitation photons in
another. The [ALEX conversion](../guides/100_alex_creator.md) writes the phase of every photon in
that period into its micro time, so stoichiometry and FRET are computed as for PIE data. The
**macro time**, however, still carries the alternation, and any analysis that models photon
arrival *times* sees it as a property of the molecule:

- an [H2MM](h2mm.md) of FRET bursts with the streams DD, DA and AA finds states that cycle
  DD/DA → AA at the alternation rate. In a µs-ALEX data set of the transporter BmrA (2026-11,
  *P* = 100 µs) the model selected six states with rates of ~60 000 s⁻¹ — the lasers;
- a correlation curve between the two excitations is zero at lags shorter than the gap
  between the windows, rises to its maximum near half a period and oscillates with *P*;
- a time window shorter than a period sees one laser only, and a window of 2.5 periods holds two
  or three donor half-periods depending on where it starts.

ChiSurf therefore **folds the alternation out of the clock by default** for ALEX data. Every
period is mapped onto one excitation slot and the slots are overlaid, as if both lasers were on
together; the photons then look like PIE data and dynamics slower than the period are unchanged.

## Definition

The period is divided into slots starting at phases *s₀ < s₁ < …*; *L* is the longest slot. A
photon at macro time *t* with alternation phase *φ* (its micro time after the conversion) maps to

$$
\psi = (\varphi - s_0) \bmod P,\qquad c = t - \psi,\qquad
t' = \left\lfloor \frac{c\,L}{P} \right\rfloor + \mathrm{pos}(\psi) + L ,
$$

where pos(ψ) is the position of the photon inside the folded period — ψ − (s_k − s₀) in slot
*k*. For two equal slots at phase 0 this is the fold
*t′ = ⌊t/P⌋·P/2 + (t mod P) mod P/2* (plus a constant). The cycle start *c* is computed per
photon, so the fold is exact in a container whose files start at different phases. The native
kernel is `tttrlib.AlternationFold` / `TTTR.get_folded_macro_times`
([tttrlib documentation](https://github.com/Fluorescence-Tools/tttrlib)); ChiSurf's
`chisurf.core.fluorescence.excitation.alternation_fold` uses it and falls back to an identical
NumPy transcription.

### Slots around the excitation windows

Every excitation window must lie inside one slot, or part of it is moved to the other end of the
folded period. The slots are placed from the detector windows of the setup
(`AlternationFold.from_windows`): equal slots of *P/n* when every window fits into its own, with
the boundaries centred in the gaps; otherwise each boundary in the middle of a gap.

### Aligned windows: the common window

The detection windows of the two lasers rarely have the same length or position in their slot
(BmrA: 578–3782 and 4278–7762 of 8000 — offsets 578 and 278). A plain overlay then leaves a few
microseconds of every folded period in which only one excitation is gated, and a photon HMM fits
that as a state visited once per period (simulated static molecules: an S = 0 state at
~3·10⁵ s⁻¹). The fold therefore aligns the windows: the centred **common window** of length
min(window lengths) of every slot is placed on one folded interval. Photon-by-photon analyses
that compare the excitations (H2MM, Gopich–Szabo) use only the photons inside it; analyses of
one excitation's photons (BVA, PDA) or of whole periods (SVA) use all.

### Whole periods

A burst search on the real clock starts and ends a burst at an arbitrary phase, so the first and
last period of a burst hold only part of one excitation's window. On the folded clock this is a
short state with S near 0 or 1 at every burst edge (simulated static molecules: an extra state
leaving at ~15 000 s⁻¹). Photon-by-photon analyses drop the partial first and last period of every
burst; SVA counts windows of whole periods from the first complete one; PDA windows start at the
first complete period.

## Time scale

One folded tick is, on average, *P / L* macro ticks of real time — the **tick scale**: 2 for a
50/50 duty cycle, *P / L*ₘₐₓ for an unequal one. Every rate, dwell time, lag and window length is
converted with `macro_time_resolution × tick_scale`, so results are reported in real seconds
either way. Within a period the conversion is not uniform (the gaps between the windows are
skipped); for dynamics slower than the period this does not matter, and dynamics faster than the
period are not resolved by µs-ALEX anyway.

## What is folded and what is not

| quantity | clock | why |
|---|---|---|
| H2MM, Gopich–Szabo (photon by photon) | folded, common window, whole periods | the model would fit the alternation as states |
| BVA time windows | folded | a window shorter than *P* falls into the acceptor half on the raw clock; photon slices are unchanged |
| SVA windows | folded, whole periods from the first complete one | counts are those of the raw clock without the partial edge periods |
| burst-wise PDA windows | folded, from the first complete period | every window of length *T* holds the same donor-excitation time |
| burst-wise FCS | folded (macro-time grid) | the cross-excitation curve is no longer suppressed below *P*/2; the fine grid is not folded |
| burst search, burst duration, count rates | **real** | they describe residence time and photons per real second; a folded duration would only be shorter by the tick scale |

Each tool has a **Fold ALEX alternation** setting (default on, no effect on PIE or TCSPC data —
those have no alternation phase in the micro time) and records the clock it ran on with its
result: `fold_alternation`, the period, slot starts, common window and `alternation_tick_scale`.

## Guardrail

`test/core/test_alternation_fold.py` simulates a µs-ALEX burst population of two static species
(no interconversion) in the 2026-11 BmrA window layout. On the default clock H2MM selects two
states without transitions; on the raw clock it selects four with rates of 4–6·10⁴ s⁻¹ — the
artefact above.

Separately, H2MM fits on simulated single-species data — with or without alternation, PIE-like
streams included — sometimes add a state with a sub-microsecond dwell and a tiny population
(about half of the seeds). That is a property of the EM/BIC selection on these simulations, not
of the fold, and is listed in the known issues.

## Related

- [µs-ALEX](us_alex.md) — the alternation and its conversion to micro time
- [H2MM](h2mm.md), [BVA](bva.md), [SVA](sva.md), [PDA2c](pda2c.md), [FCS](fcs_correlation.md)
- [Guide: folding the alternation](../guides/118_alternation_fold.md)
