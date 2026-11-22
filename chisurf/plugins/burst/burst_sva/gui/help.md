# Stoichiometry variance analysis (SVA)

**Does a burst's stoichiometry change while it crosses the focus?** One doubly labelled
molecule keeps its S. A burst whose S changes *inside* the burst is something else: a
donor-only and an acceptor-only molecule in the focus at once, two labelled species, an
acceptor that bleaches or blinks slower than the window. SVA is burst variance analysis
with S in place of E.

## What it computes

Every burst is cut into abutting windows of a fixed **time**, aligned to its first photon:

- **µs-ALEX**: whole alternation periods (default 2 = 200 µs at 100 µs alternation), so every
  window samples both lasers equally. A photon-count window, as BVA uses, falls inside one
  laser half-period and makes S jump by the alternation alone.
- **PIE**: any fixed window (default 0.2 ms).

Per window `n_G` = donor-excitation photons of both detectors, `n_R` = acceptor-excitation
photons, `N = n_G + n_R`; windows below *Min photons per window* are dropped, a burst needs two.

    chi2 = Σ (n_G,i − N_i p)² / (N_i p (1 − p)),   p = Σ n_G / Σ N,   dof = k − 1

The plain binomial **over-flags** (focus mismatch of the two lasers, background, fast
blinking give every molecule some excess scatter: on real µs-ALEX data 7–13 % of the
donor-only bursts fall below p = 0.01). So the p-value is taken against the dispersion
the population shares, `φ₀ = median(chi2/dof) / median(chi2_dof)/dof` over the bursts inside
*S from … to*: `p = chi2.sf(chi2/φ₀, dof)`.

## Which bursts are flagged: the static region

As in BVA, a burst is held against a **static confidence region** rather than a p-value
threshold: it is simulated 300 times as a static molecule with its *own* window photon
numbers `N_i` and its *own* S (binomial), the window-S SD of the simulations is scaled by
`sqrt(φ₀)`, and its *Static region* quantile (default 95 %) is the burst's bound. Above it, the
stoichiometry changed inside the burst: flagged (red), and removed by the **Burst cleanup**.
The p-value is still computed and reported (*Report p below*).

## Reading the plots

- **S variance**: the SD of the window S against the burst's S. The orange curve is shot noise
  `sqrt(S(1−S)/⟨N⟩)` for the population's median window photon number, the dashed one φ₀
  times it. Red bursts are above their own static bound.
- **p-values**: flat for a population of constant-S molecules; the excess at small p is the
  bursts that are not.

On a real µs-ALEX measurement (BmrA C436A-L62C, φ₀ population 0.3 ≤ S ≤ 0.75, 99 % region) 2.0 % of the population is
outside the static region (309 of 15 256; 2.5 % have p < 0.01), and the flagged bursts have a
low median E (0.15 against 0.50): FRET bursts with a donor-only partner, not a different
conformation.

## Where the result goes

`<run>/sva` beside the bursts, one row per burst: **SD(Sapp)** (the scatter of the window
stoichiometry) and **SVA Class** (1 static, 0 dynamic: above the burst's static bound, -1
untested: fewer than two windows). The diagnostics (φ₀, the window settings, the quantile) are
stored with the operation, not as columns. The burst table and ndX show the two columns; ndX's
*static SVA* cut selects `SVA Class == 1`, and the **Burst cleanup** step removes the dynamic
bursts before PDA. The [Burst variance](docs/concepts/burst_variance.md) tool runs SVA together
with BVA on the same engine.

Headless: `csc sva run m.pto/<run>` (SVA only) or `csc variance run m.pto/<run>` (BVA and SVA).

## Further reading

- [Stoichiometry variance analysis](docs/concepts/sva.md)
- [Guide: SVA, burst cleanup and burst-wise PDA](docs/guides/117_burst_sva.md)
- [Burst variance analysis](docs/concepts/bva.md)
- Torella et al. 2011, BVA: [10.1016/j.bpj.2011.01.066](https://doi.org/10.1016/j.bpj.2011.01.066)
- Kapanidis et al. 2004, ALEX: [10.1073/pnas.0401690101](https://doi.org/10.1073/pnas.0401690101)
