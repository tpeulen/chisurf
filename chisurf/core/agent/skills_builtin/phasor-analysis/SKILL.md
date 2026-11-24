---
name: phasor-analysis
description: Perform fit-free phasor analysis on fluorescence lifetime data (FLIM or TCSPC decays). Transforms time-domain decays into 2D (g, s) Fourier space for visual multi-component decomposition, unmixing, and FRET trajectory analysis. Use when analyzing FLIM images or complex decay mixtures without fitting multi-exponential models.
triggers: [phasor, phasor plot, universal circle, flim phasor, g s coordinates, lifetime phasor, unmix lifetimes, fit free lifetime]
experiments: [TCSPC, FLIM]
tools: [run_python, load_data, write_file]
---

# Phasor Analysis of Fluorescence Decays and FLIM

The phasor approach is a fit-free Fourier transform method that maps time-resolved fluorescence decays $I(t)$ to a point $(g, s)$ in a 2D Cartesian plane. It transforms complex non-linear deconvolution into simple linear vector algebra.

## 1. Mathematical Definition

For a decay $I(t)$ measured over repetition period $T$ ($0 \le t \le T$) with angular frequency $\omega = \frac{2\pi}{T}$ (or laser repetition frequency $\omega = 2\pi f$):

$$g = \frac{\int_0^T I(t) \cos(\omega t)\, dt}{\int_0^T I(t)\, dt}$$
$$s = \frac{\int_0^T I(t) \sin(\omega t)\, dt}{\int_0^T I(t)\, dt}$$

In discrete TCSPC bins $k = 0, \dots, N-1$ with bin width $\Delta t$:
$$g = \frac{\sum_k I_k \cos(\omega t_k)}{\sum_k I_k}, \quad s = \frac{\sum_k I_k \sin(\omega t_k)}{\sum_k I_k}$$

### 1.1 The Universal Circle (Mono-Exponentials)
For a single pure mono-exponential decay $I(t) = I_0 e^{-t/\tau}$:
$$g = \frac{1}{1 + (\omega \tau)^2}$$
$$s = \frac{\omega \tau}{1 + (\omega \tau)^2}$$

Rearranging yields the equation of the **Universal Semi-Circle**:
$$\left(g - \frac{1}{2}\right)^2 + s^2 = \left(\frac{1}{2}\right)^2$$
- Center: $(1/2, 0)$, Radius: $1/2$.
- $\tau \to 0$: $(g, s) = (1, 0)$ (infinite rate, zero lifetime).
- $\tau \to \infty$: $(g, s) = (0, 0)$ (infinitely long lifetime).
- Peak at $\omega \tau = 1 \implies (g, s) = (1/2, 1/2)$.

### 1.2 Multi-Component Linear Combinations
A mixture of $M$ species with fractional intensity contributions $f_i$ ($\sum f_i = 1$):
$$I(t) = \sum_{i=1}^M f_i I_i(t)$$
maps directly to the center-of-mass linear combination:
$$g = \sum_{i=1}^M f_i g_i, \quad s = \sum_{i=1}^M f_i s_i$$
- A two-component mixture falls strictly on the line connecting $(g_1, s_1)$ and $(g_2, s_2)$.
- The fractional distance along the segment gives the exact fractional intensity (lever rule).
- All multi-component mixtures lie strictly inside the universal semi-circle.

### 1.3 IRF Phase Calibration
An experimental IRF shifts the phase $\phi$ and demodulates the amplitude $m$:
$$z_{\text{raw}} = z_{\text{true}} \cdot z_{\text{irf}}$$
where $z = g + i s = m e^{i \phi}$.
Calibration is performed by measuring a mono-exponential reference dye with known lifetime $\tau_{\text{ref}}$ (e.g., Rhodamine 110: $\tau = 4.0$ ns, Fluorescein: $\tau = 4.0$ ns in pH 9, Rhodamine B: $\tau = 1.68$ ns):
$$z_{\text{irf}} = \frac{z_{\text{meas, ref}}}{z_{\text{theo, ref}}}$$
$$z_{\text{calibrated}} = \frac{z_{\text{meas}}}{z_{\text{irf}}}$$

## 2. Typical Applications

1. **FRET Trajectories**:
   As donor quenching increases from $E = 0 \to 1$, the quenched donor moves along a curved trajectory from the unquenched donor point towards the $(1, 0)$ origin.
2. **Autofluorescence Separation**:
   Cellular autofluorescence (e.g. NAD(P)H, FAD) forms a distinct cluster; labeled probes can be separated by linear unmixing without knowing exact decay models.
3. **Cluster Analysis & Segmentation**:
   Selecting regions on the phasor plot (using cursors or Gaussian mixture models) maps back to spatial regions of interest in the FLIM image.
