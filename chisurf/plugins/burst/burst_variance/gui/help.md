# Burst variance analysis

A static molecule keeps its FRET efficiency, its stoichiometry and its anisotropy while it crosses
the focus. This tool tests them for every burst of a burst run: it cuts each burst into slices,
computes a photon statistic per slice and compares its scatter with the scatter shot noise alone
gives.

| Analysis | Ratio per slice | Excess scatter means |
|---|---|---|
| **BVA** (FRET variance) | proximity ratio n_A / (n_A + n_D) under donor excitation | FRET dynamics: the molecule changes conformation inside the burst |
| **SVA** (stoichiometry variance) | stoichiometry n_G / (n_G + n_R) | bleaching, blinking, two molecules in the focus |
| **AVA** (anisotropy variance), per detector G\|G, R\|G, R\|R | anisotropy (n_∥ − G n_⊥) / ((1 − 3l₂) n_∥ + (2 − 3l₁) G n_⊥) | a dye that sticks, unsticks or changes its environment |

## Slices

- **BVA** slices consecutive donor-excitation photons, `Photons per slice` at a time (the
  trailing partial slice is dropped), or fixed-length time slices (`Slice by photons` off).
- **SVA** uses windows of whole alternation periods under µs-ALEX, or of `Window length` under
  PIE, so every window samples both lasers equally. Windows with fewer than
  `Min photons per window` photons do not count.
- **AVA** slices the parallel and perpendicular photons of one detector, `Photons per slice`
  (default 10) at a time; it needs separate parallel and perpendicular channels.

A burst with fewer than two counted slices is *untested* (class -1).

## The static bound

Every tested burst is simulated as a static molecule: binomial slices with its own slice photon
numbers and its own ratio. The `Static bound` quantile (default 0.95) of the simulated scatter is
the burst's bound. For SVA it is scaled by √φ₀, the dispersion the population shares (φ₀ is
measured on the bursts inside `φ₀ from S`, default: every burst). A burst above its bound is
**dynamic** (class 0), one within it **static** (class 1). Because the bound uses the burst's own
slices, a static burst is classified static with probability equal to the quantile, whatever its
size. With **Background-aware bounds** the run's stored background rates are mixed into every
simulated slice (slices of different duration carry different background fractions).
The orange shot-noise line in the plots is the *mean* scatter of a static molecule, so about half
of all static bursts lie above it. It is shown for orientation only.

## Stored columns

Beside the bursts, one row per burst (untested ones included):

| Column | Run | Meaning |
|---|---|---|
| `Proximity Ratio Mean` | `<run>/bva` | mean slice proximity ratio (the BVA x axis) |
| `SD(Proximity Ratio)` | `<run>/bva` | scatter of the slice proximity ratio |
| `BVA Class` | `<run>/bva` | 1 static, 0 dynamic, -1 untested |
| `SD(Sapp)` | `<run>/sva` | scatter of the window stoichiometry |
| `SVA Class` | `<run>/sva` | 1 static, 0 dynamic, -1 untested |
| `SD(r G\|G)` … `SD(r R\|R)` | `<run>/ava` | scatter of the slice anisotropy per detector |
| `AVA Class G\|G` … `AVA Class R\|R` | `<run>/ava` | 1 static, 0 dynamic, -1 untested |

The diagnostics (dynamic fraction, φ₀, quantile, slice settings, engine) are stored with the
operations, not as columns. In ndX the *static BVA* and *static SVA* cut templates select
`BVA Class == 1` and `SVA Class == 1`.

## Plots

- **FRET variance (BVA)**: SD(Proximity Ratio) against the mean proximity ratio; red = dynamic.
- **Stoichiometry variance (SVA)**: SD(Sapp) against S, with the shot-noise curve and φ₀ times it.
- **Anisotropy variance (AVA)**: SD(r) against the burst's anisotropy, one colour per detector;
  the dynamic bursts highlighted.
- **Combined map**: SD(Sapp) against SD(Proximity Ratio). Bursts dynamic in E only (green) are
  conformational dynamics; bursts dynamic in S (purple, red) are photophysics or coincidences.

## Headless

```bash
csc variance run m.pto/<run> --setup setup.json --as-json
```

```python
from chisurf.plugins.burst.burst_variance.core import compute_variance
result = compute_variance("m.pto/<run>")          # stores <run>/bva and <run>/sva
result.summary()                                    # tested / static / dynamic per analysis
```

## Further reading

- [Burst variance analysis](docs/concepts/burst_variance.md)
- [Stoichiometry variance analysis](docs/concepts/sva.md)
- Torella et al., Biophys. J. 100, 1568 (2011): [10.1016/j.bpj.2011.01.066](https://doi.org/10.1016/j.bpj.2011.01.066)
