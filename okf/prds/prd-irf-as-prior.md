---
type: PRD
prd: "irf-as-prior"
title: "PRD (irf-as-prior): the measured instrument response as a prior, not a fixed input, in lifetime analysis"
description: Treat the measured IRF of a TCSPC decay fit as a measurement with its own uncertainty and allow a bounded, prior-controlled correction of it, instead of convolving with the scatter histogram as-is; a general approach for ChiSurf's decay fits, first tested in UCFRET on PIE data.
status: proposed
phase: "unassigned"
resource: chisurf/core/fluorescence/decay_fit_model.py
tags: [prd, tcspc, irf, lifetime, fitting]
timestamp: '2026-11-13T16:40:00Z'
---

# Summary

Owner (2026-11-13, in the UCFRET session, verbatim): "probably the irf must be reconstructed from the
data the analysis, etc. can the experimental irf serve somehow as a prior?", "maybe measure similarity
btw used irf and the water irf and use that as a score in the sampling.", "using an experimentla irf as
a prior could be a general approch also for chisurf, write to okf. this could improve all analysis. irf
as prior not fixed in chisurf lifetime analysis."

Today a ChiSurf decay fit takes the measured IRF as data that is exact up to a shift and a background
(`decay_fit_model.py`: "A measured IRF is data, not a model"), or drops it for a generated skewed
Gaussian. This PRD proposes the middle: **the response used in the convolution is a fitted curve, and
the measured IRF is evidence about it.**

# Status

Proposed; nothing built in ChiSurf. A first form (a correction kernel with priors) is being tested in
UCFRET on CBM56 PIE data (`ucfret/engine/pie_forward.py: add_response_correction_variables`,
investigation `investigation/n_pulse_model/s16_red_response_correction.py`); its result decides the
shape of the steps below.

# Problem

* A scatter measurement is not the response of the sample's light: detector timing moves with count
  rate and colour (SPADs), a histogram can be the sum of several detectors whose mix differs between
  scatter and sample, and under PIE a detector's response after the *other* laser's pulse is not the
  scattered pulse of its own laser (`docs/concepts/irf_extraction.md` gives `R|G` the `R|R` response
  moved by the gate offset). Measured on CBM56 (UCFRET s15): the red detectors' scatter peak is
  0.58-0.70 ns wide after the red pulse and 0.77 ns with a slow tail after the green pulse; a fit that
  uses the former for both compensates with an unphysical cross-excitation (0.38 where spectra and
  acceptor-only bursts give 0.01-0.05).
* A weak scatter measurement (a peak two to three times a high floor) enters with the same authority
  as a clean one.
* Existing escapes are all-or-nothing: shift and background of the measured IRF, or no measured IRF at
  all (generated response; reference-dye deconvolution; blind estimation).

# Proposal

Two parts that work together; both reduce to today's behaviour in a limit.

1. **The scatter histogram as data of the same fit** ("similarity as a score"): the response r(t) is
   a model quantity; the scatter counts are Poisson-distributed around `A r(t - s) + floor`, and that
   log-likelihood is added to the decay's (optionally tempered by a trust weight <= 1, for a response
   known to differ between scatter and sample). A clean scatter measurement then pins r tightly, a
   weak one loosely, with no hand-set weight; the limit of infinite scatter counts is the fixed IRF.
2. **A correction between the measured response and the one used**, with priors centred on "no
   correction": a shift (exists); a Gaussian broadening; a slow exponential tail of small share; a
   second shifted copy with a free share (two detectors summed into one histogram); or, most freely,
   a smooth multiplicative deviation (P-spline of the log response) whose prior width sets how far the
   response may leave the measured one. Tight priors: the measured IRF as today.

Identifiability is the limit: a response and a fast decay component can stand in for each other.
Anchors: a reference dye with one known lifetime fitted jointly, one response per detector shared by
all decays of a set, and part 1. The fit must report when a correction is not identified (as
`irf_width_identified` does for the generated response).

# Requirements

* Qt-free core (BFF fit graph and/or `decay_fit_model`), selectable per decay in the decay fit UI
  beside "measured IRF" and "model the IRF"; default unchanged.
* Poisson deviance objective; analytic or checked derivatives.
* Every fit with a corrected response reports the correction's parameters with uncertainties, the
  scatter measurement's own fit statistic (deviance per dof, residuals), and whether the correction is
  identified.
* Validation on simulated decays with a known response distortion (the cases of
  `imp.bff/prototypes/irf_deconv_compare`: shift, colour-dependent shape change, two summed detectors,
  tail) -- lifetime bias and fit statistic against measured-IRF-as-is, free shift, blind estimation and
  reference convolution; and a case with no distortion, where the correction must stay at zero.

# Open questions

* Which correction family is the default (kernel with three parameters, or the spline deviation)?
* Trust weight of the scatter likelihood: fixed, or a fitted "difference between scatter and sample"?
* Home: BFF's `tcspc_*.json` model specifications (a response node with priors) or ChiSurf's
  `decay_fit_model`; the Bayesian decay model in imp.bff already fits background, shift and an optional
  tail of the measured response (PRD-144: the tail alone was not supported on CBM56 green).

# Non-goals

Replacing a good measured IRF; blind deconvolution without any measured response (exists: BIRFI,
reference-dye extraction).
