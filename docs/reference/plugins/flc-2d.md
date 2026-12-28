---
type: Plugin Reference
title: 2D-FLCS
description: 'Two-dimensional fluorescence lifetime correlation spectroscopy (2D-FLCS): build 2D fluorescence-decay correlation maps from TTTR photon streams and resolve lifetime species and exchange dynamics.'
resource: chisurf/plugins/fcs/flc_2d/
tags: [reference, plugins, flc-2d, spectroscopy, fluorescence-correlation-spectroscopy, correlation]
anchor: plugin-flc-2d
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-flc-2d)=
# 2D-FLCS

**In ChiSurf:** [Spectroscopy → Correlation → 2D-FLCS](chisurf:tool/flc-2d) · [load the example](chisurf:example/flc-2d) · [guided tour](chisurf:guide/flc-2d)

Find out whether molecules switch between states with different fluorescence lifetimes, and how fast, from one photon stream and without knowing the lifetimes beforehand.

## What goes in

A photon stream (TTTR) with many photons and, if possible, a measured instrument response (IRF). [Load example](chisurf:example/flc-2d) simulates a stream with two states of 1 and 3 ns.

## Steps

1. Pick the stream in the tab **Data**, or load the example.
2. Set the [lag](chisurf:tool/flc-2d#dT_ms) and its window (ms).
3. Choose the [IRF](chisurf:tool/flc-2d#irf_mode).
4. Choose the [method](chisurf:tool/flc-2d#fit_mode) of the inversion and leave **log₁₀ λ** at 0, which means automatic.
5. Press [Run](chisurf:tool/flc-2d#Run).
6. Read the [map](chisurf:tool/flc-2d#2D-FLCS%20map), check the residuals, and repeat with other lags.

## The method

Ordinary FCS correlates the *total* intensity, so two species that diffuse at the
same rate are one curve. Filtered FCS separates them — but only if you already
know their decay patterns.

**2D-FLCS** (Ishii & Tahara 2013, [doi:10.1021/jp406861u](https://doi.org/10.1021/jp406861u)
and [doi:10.1021/jp406864e](https://doi.org/10.1021/jp406864e); the original MATLAB this
tool ports was written for Kondo et al. 2019,
[doi:10.1073/pnas.1821207116](https://doi.org/10.1073/pnas.1821207116)) drops that
requirement. At a chosen macro-time
lag it measures the **joint distribution of the micro-time of the first photon
and the micro-time of the second**, then inverts that 2-D decay-correlation
matrix into a map over *pairs* of lifetimes. Nothing has to be known in advance,
and no second detector, colour or polarisation is needed.

## Results

- **Diagonal peaks** (τ₁ = τ₂) — a species that still had the same lifetime one
  lag later. Static heterogeneity.
- **Off-diagonal peaks** — a molecule that **changed** lifetime state during the
  lag. Dynamic exchange.

The diagonal is essentially the ordinary lifetime distribution. The information
that is *only* in this map is off the diagonal, and how it grows with the lag is
the kinetics.

## The lag

**Lag (ms)** and **Lag window (ms)** (the full width of the window around it) select which
photon pairs are histogrammed: from the lag less half the window to the lag plus half the window, with the defaults
(1 ms and 2 ms) from 0 to 2 ms. **A lag far below the exchange time shows no cross-peaks**, because
almost nothing has interconverted yet; a lag far above it shows the cross-peaks
saturated, since the pair has forgotten which state it started in. One lag alone says nothing about the
kinetics. **Build the map at several lags and watch the cross-peaks grow.**

A wider window buys photon pairs at the cost of lag resolution. On a real
measurement that trade is usually worth taking; the map is starved of pairs long
before it is starved of resolution.

## The inversion

Recovering a lifetime distribution from a decay is an inverse Laplace transform:
many quite different distributions fit the data about equally well, and noise
decides between them. Everything under *Lifetime inversion* is about how that is
constrained.

**Method.** *Tikhonov* is closed-form and fastest. *NNLS* enforces strict
non-negativity and is the default. *MEM* (maximum entropy) is the most faithful
to what the data actually support — it will not sharpen a peak the data do not
justify — and the slowest.

**log₁₀ λ** is the regularisation weight. Leave it at **0** to have it chosen
automatically from the **L-curve**: plot residual against solution norm on log-log
axes and take the corner, the point past which buying a smaller residual costs a
disproportionate amount of structure. Look at that panel. If there is no clear
corner, the data do not determine the answer and a hand-picked λ is a decision
you are making, not one the data made.

**Peak width is not a measurement.** A regularised inversion controls how sharp a
peak may be, so the *width* of a lifetime peak reports the regularisation at
least as much as the sample. Read positions and areas; do not read widths.

## The IRF decides the short lifetimes

Below roughly a nanosecond, most of what you are fitting **is** the instrument
response. A wrong IRF does not produce a bad fit — it produces a good fit to the
wrong lifetime.

*Synthetic* builds a Gaussian pulse from the centre, FWHM and skew you give it;
*Detect* places one at the decay's own prompt rise; *File* uses a measured IRF
(a photon stream of the instrument response, picked in the **IRF** Input section from the
Datasets workspace); *None* fits the tail without one, which is right only if every lifetime
of interest is much longer than the pulse. **Scan the rise position** scans the IRF
position during the 1D-MEM and averages around the optimum, which trades a little
resolution for a much smaller timing systematic.

## The example

**Load example** generates a two-state exchanging stream with the values of the
*Simulator* panel: τ₁ and τ₂, the two rates, the brightness and the duration (10 s unless you change it). With the defaults —
τ = 1 and 3 ns, k₁₂ = 30 s⁻¹, k₂₁ = 10 s⁻¹ — the answers are fixed before you
press anything:

- equilibrium populations **0.25 / 0.75** (p₁ = k₂₁/(k₁₂+k₂₁)),
- relaxation time **1/(k₁₂+k₂₁) = 25 ms**.

So a map built at the default 1 ms lag *should* be almost pure diagonal — 1 ms is
1/25 of the exchange time. Raise the lag toward 25 ms and the cross-peaks appear.

## Problems

- **The residual map must be structureless noise.** Structure in it means the
  model did not describe the data, and every peak position in the map is then
  suspect.
- **Equal-brightness states are ill-conditioned.** The inversion separates states
  by decay shape; two states of the same brightness and similar lifetime are close
  to degenerate, and **Invert several lags together** is therefore an advanced option.
- **A single lag says nothing about kinetics.** See above.
- **The species correlation is the cross-check.** Once the lifetimes are
  resolved, the filtered species auto- and cross-correlations must show the
  two-state signature: autocorrelations decaying and the cross-correlation
  *anti*-correlated, both with the same relaxation rate k = k₁₂ + k₂₁. If they do
  not, the map's peaks are not two exchanging states.

## Many molecules and errors

These steps are available on the command line and in scripts only.

- **Per-molecule data with bootstrap errors.** With one file per molecule,
  `flc-2d bootstrap mol_*.ptu --dt … --ddt … --tmin … --tmax … -o out.npz` (or
  `api.separate_data_2d_fdc` + `api.bootstrap_2d_fdc`) sums the molecules without
  ever pairing photons across two of them, subtracts the longest lag as the
  uncorrelated background, and redraws the molecules to give every matrix element
  a standard deviation. A cross-peak pattern smaller than a few of those is not a
  finding.
- **Reproduce a fit.** `flc-2d reproduce params.json` (or `api.reproduce_2d_fdc`,
  `api.reproduce_fit`) rebuilds the 2D-FLC map `A G Aᵀ` and the 2D-FDC it predicts
  from fitted parameters, on any axis — fit on the linear matrix, reproduce the
  log one and compare, as the original code does.
- **The original fit, IRF scan and average.** `flc-2d rise-search-2d` fits the
  matrices at a series of IRF placements and reports chi2 for each; `flc-2d
  average-2d` averages the fit over the placements around the best one (or
  `api.search_irf_rise_2d`, `api.average_2d_mem`). A log-binned matrix needs the
  basis summed over each bin, `api.exp_curves`.

## Learn more

- Introduction: [Introduction to fluorescence correlation spectroscopy](/getting_started/intro_fcs.md)
- Theory: [Filtered FCS (fFCS/FLCS) and 2D-FLCS](/concepts/filtered_fcs.md)
- Theory: [FCS: the correlation curve and its models](/concepts/fcs_correlation.md)
- Theory: [TCSPC: fluorescence-lifetime fitting](/concepts/tcspc_lifetime.md)
- Guide: [Filtered FCS (fFCS / 2D-FLCS)](/guides/17_filtered_fcs.md)
- Literature: {cite}`ishii2013`; {cite}`boehmer2002`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `flc-2d` |
| Menu path | Spectroscopy → Correlation → **2D-FLCS** |
| Categories | Spectroscopy, Fluorescence Correlation Spectroscopy, Correlation |
| Version | 1.1.0 |
| Surfaces | cli, emtk, services |
| State namespace | `flc_2d` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### 2D-FDC

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Lag (ms) | `dT_ms` | float | 0.0 … 1000000.0 (step 0.1) | Macro-time lag dT at which the 2D fluorescence-decay correlation is built. Pick a value within the dynamics timescale to see lifetime cross-peaks. |
| Lag window (ms) | `ddT_ms` | float | 0.0 … 1000000.0 (step 0.1) | Full width of the macro-time lag window (ddT): pairs from lag - win/2 to lag + win/2 count. Wider = more photon pairs but coarser lag resolution. |
| Micro time from (ns) | `tmin_ns` | float | 0.0 … 1000.0 | Lower micro-time gate (ns) for the decay axis. |
| Micro time to (ns) | `tmax_ns` | float | 0.0 … 1000.0 | Upper micro-time gate (ns) for the decay axis. |
| Bins | `max_bins` | int | 16 … 256 | Block-rebin the 2D-FDC down to this many bins before inversion (speed vs resolution). |

### Lifetime inversion

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Method | `fit_mode` | choice | choices: Tikhonov (`tikhonov`), NNLS (`nnls`), MEM (`mem`) | Inverse-Laplace solver: Tikhonov (closed-form, fastest), NNLS (strict non-negativity, default), or maximum-entropy (faithful, slower). The map is solved with maximum entropy or, for the two others, with Tikhonov cut at zero, on at most 32 trial lifetimes. |
| Trial lifetimes | `n_components` | int | 4 … 80 | Number of log-spaced trial lifetimes in the inversion basis. |
| τ from (ns) | `tau_min_ns` | float | 0.01 … 100.0 (step 0.1) | Smallest trial lifetime (ns). |
| τ to (ns) | `tau_max_ns` | float | 0.1 … 1000.0 (step 0.5) | Largest trial lifetime (ns). |
| log₁₀ λ (0: automatic) | `log10_reg` | float | -12.0 … 6.0 (step 0.5) | Regularisation as log10(reg); 0 selects it automatically by L-curve. |

### IRF

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Source | `irf_mode` | choice | choices: Synthetic (`synthetic`), Detect (`detect`), File (`file`), None (`none`) | How the IRF used for lifetime deconvolution is obtained. Synthetic = Gaussian pulse; Detect = place a synthetic pulse at the decay's prompt rise; File = the photon stream picked under IRF in the Data tab; None = tail-fit without an IRF. |
| Centre (ns) | `irf_center_ns` | float | 0.0 … 100.0 (step 0.05) | Centre (prompt position) of the synthetic IRF in ns. Ignored for Detect/File/None. |
| FWHM (ns) | `irf_fwhm_ns` | float | 0.001 … 10.0 (step 0.02) | Full width at half maximum of the synthetic IRF (ns). |
| Skew | `irf_shape` | float | -2.0 … 2.0 (step 0.1) | Skewness of the synthetic IRF pulse (0 = symmetric Gaussian). |
| Scan the rise position | `irf_rise_scan` | bool |  | When running the 1D-MEM, scan the IRF rise position and average the distributions around the optimum; this reduces the systematic error from the timing of the IRF. |

### Dynamics

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Species correlation | `compute_dynamics` | bool |  | After resolving the lifetimes, compute the species-resolved (lifetime-filtered) correlation and fit the interconversion relaxation time + rate matrix. |
| Cascades | `n_casc` | int | 1 … 40 | Multi-tau cascades for the filtered correlation. |

### Kinetics (advanced)

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Invert several lags together | `run_global_mem` | bool |  | Build 2D-FDCs at several lags and jointly invert them with one shared lifetime distribution (global multi-lag 2D-MEM). Advanced; state separation is ill-conditioned for equal-brightness data. |
| Number of lags | `n_lags` | int | 2 … 24 | Number of macro-time lags for the global multi-lag MEM / kinetics scan. |

### 1D-MEM + Gaussian

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Fit the zero-lag decay | `run_1d_mem` | bool |  | Also build the 1D-FDC (zero-lag decay coincidence) and fit it with the explicit maximum-entropy method ported from the MATLAB toolbox, then decompose the distribution into Gaussian lifetime components. |
| Start λ | `mem_reg` | float | 0.1 … 100000.0 (step 5.0) | Initial MEM regulator. Larger = smoother; the schedule relaxes it over outer iterations. |
| Prior | `mem_mi_type` | choice | choices: flat (`0`), self (`1`), blend (`2`), Gaussian (`3`) | Entropy prior model: flat (weighted by the resolution), self (the current distribution), blend, or Gaussian. |
| Gaussians | `gaussian_components` | int | 1 … 6 | Number of Gaussian lifetime components to fit to the MEM distribution. |

### Simulator

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| τ₁ (ns) | `sim_tau1_ns` | float | 0.01 … 100.0 (step 0.1) | Fluorescence lifetime of state 1 (ns). |
| τ₂ (ns) | `sim_tau2_ns` | float | 0.01 … 100.0 (step 0.1) | Fluorescence lifetime of state 2 (ns). |
| k₁₂ (1/s) | `sim_k12` | float | 0.0 … 1000000.0 (step 1.0) | Transition rate state 1 → 2 (1/s). |
| k₂₁ (1/s) | `sim_k21` | float | 0.0 … 1000000.0 (step 1.0) | Transition rate state 2 → 1 (1/s). |
| Brightness (counts/s) | `sim_intensity_cps` | float | 1.0 … 100000000.0 (step 1000.0) | Per-state brightness in counts per second (equal for both states). |
| Duration (s) | `sim_time_s` | float | 0.1 … 100000.0 (step 10.0) | Acquisition time of the stream that Load example simulates (s). A longer one has more photons and takes longer. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `flc2d.load_tttr` | yes | Load TTTR metadata and optionally photon arrays. |
| `flc2d.correlate` | yes | Build a 2D-FDC matrix from TTTR macro/micro times. |
| `flc2d.fit` | yes | Fit a 2D-FDC matrix to lifetime species. |
| `flc2d.lifetime_spectrum` | yes | Resolve a 1D lifetime spectrum from microtimes. |
| `flc2d.lifetime_lcurve` | yes | Compute 1D lifetime inversion L-curve diagnostics. |
| `flc2d.contract.describe` | no | Describe the 2D-FLCS RPC namespace. |

## Source

- Plugin package: `chisurf/plugins/fcs/flc_2d/`
- Manifest: {src}`chisurf/plugins/fcs/flc_2d/manifest.json`
- UI spec: {src}`chisurf/plugins/fcs/flc_2d/gui/flc_2d.view.json`
- UI spec: {src}`chisurf/plugins/fcs/flc_2d/gui/flc_2d_emtk.view.json`
