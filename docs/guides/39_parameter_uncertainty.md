---
type: Guide
title: 'Parameter uncertainty: priors, sampling and convergence'
description: 'Theory: Parameter uncertainty · Code: chisurf.core.fitting.priors, chisurf.core.fitting.sample, chisurf.core.fitting.diagnostics'
tags: [guides, uncertainty, sampling, fitting]
---

# Parameter uncertainty: priors, sampling and convergence

**Theory:** [Parameter uncertainty](../concepts/parameter_uncertainty.md) ·
**Code:** `chisurf.core.fitting.priors`, `chisurf.core.fitting.sample`,
`chisurf.core.fitting.diagnostics`

This tutorial turns a converged fit into a defensible uncertainty: attach prior
knowledge, sample the posterior, and check whether the chain is worth quoting.
Everything here runs from a script, without a window.

## 1. Fit something

```python
import numpy as np
import chisurf.core.data
import chisurf.core.fitting.fit
import chisurf.core.models.parse

rng = np.random.default_rng(0)
x = np.linspace(1.0, 2.0, 96)
y = 1.0 + 2.0 * x + 0.5 * x**2 + rng.normal(0.0, 0.02, x.size)

data = chisurf.core.data.DataCurve(x=x, y=y, ey=np.full_like(y, 0.02))
fit = chisurf.core.fitting.fit.FitGroup(
    data=chisurf.core.data.DataGroup([data]),
    model_class=chisurf.core.models.parse.ParseModel,
)
fit.fit_range = 0, len(fit.model.y)
fit.model.func = 'c+a*x+b*x**2'
fit.model.find_parameters()
fit.run()

print(fit.chi2r)
```

Printing the fit shows the parameter table and, underneath it, the priors in
play and the interval for each parameter with the method that produced it.

## 2. Attach a prior

A prior is set on the parameter. Bounds *are* the uniform prior, so setting one
replaces the other rather than stacking with it.

```python
from chisurf.core.fitting.priors import NormalPrior, LogNormalPrior

params = fit.model.parameters_all_dict
params['c'].prior = NormalPrior(mu=1.0, sigma=0.05)   # independently measured
params['b'].prior = LogNormalPrior(mu=0.0, sigma=1.0)  # positive, order unity
fit.run()   # now maximum-a-posteriori rather than plain least squares
```

Available families: `UniformPrior` (a bound), `NormalPrior`,
`TruncatedNormalPrior`, `HalfNormalPrior`, `LogNormalPrior`,
`ExponentialPrior`, `GammaPrior`, `BetaPrior`, and `CallablePrior` for any
`logpdf(x)` you write yourself. Same-family priors combine in closed form:
`NormalPrior(1.0, 0.1) * NormalPrior(1.1, 0.2)` is one precision-weighted
Gaussian.

`fit.chi2r` still reports the **data** misfit — the prior never inflates or
deflates your goodness of fit.

## 3. Sample the posterior

```python
report = chisurf.core.fitting.fit.sample_fit(
    fit=fit,
    target_directory='./sampling',
    method='blocked',     # correlated proposal; see step 5
    steps=5000,
    thin=1,
    n_runs=4,             # independent runs -> a meaningful R-hat
)
```

This writes a timestamped directory containing the project, `parameters.json`,
a `chains/` folder with one tab-separated file per run, and `diagnostics.json`.
Each chain file has columns `chi2r`, `lnprior`, then one per parameter — the
data misfit and the prior stay separable, so a stored chain can be reweighted
under a different prior without resampling.

Use `n_runs` of at least 2. A single run cannot be compared with anything.

**Progress from the IMP.bff sampler.** A fit computed by IMP.bff can be sampled through
`chisurf.core.fitting.sampler_bff.sample_via_graph`, which reports progress once
per segment:

```python
from chisurf.core.fitting.sampler_bff import sample_via_graph

def progress(done, total):          # counters only: cheap
    print(f"{done}/{total}")

result = sample_via_graph(fit, fit.model, "metropolis", steps=600, seed=31, callback=progress)
```

A callback that accepts a `result` keyword — `def progress(done, total,
result=None)` — also receives the partial result dict (including
`parameter_values`) for live plots or intermediate saving; building it costs
more than counters. Exceptions raised inside the callback propagate. The final
return value is the complete result either way.

## 4. Read the diagnostics before the answer

```python
for e in report['parameters']:
    print(f"{e['name']:>4s}  {e['mean']:.4f} ± {e['sd']:.4f}   "
          f"ESS={e['ess']:.0f}  R-hat={e['rhat']:.4f}  tau={e['tau']:.1f}")

for w in report['warnings']:
    print('WARNING:', w)
```

```
   c  0.9757 ± 0.0379   ESS=2226  R-hat=1.0012  tau=9.0
   a  2.0302 ± 0.0525   ESS=2186  R-hat=1.0016  tau=9.1
   b  0.4919 ± 0.0179   ESS=2110  R-hat=1.0014  tau=9.4
```

No `WARNING:` line follows: the list is empty. The sampler is not seeded, so a
re-run gives slightly different ESS and τ; the means agree to the third
decimal.

(`c` sits slightly below the true 1.0 because the `NormalPrior(1.0, 0.05)` from
step 2 is pulling on it — that is the prior doing its job, and `a` and `b` shift
to compensate along the correlated direction.)

Reject the run and sample longer if any parameter has **R-hat > 1.01** or
**ESS < 400**. The warnings list says which parameter and by how much; it is
also written to the log and repeated in `print(fit)`.

An empty warnings list means *nothing detectably wrong* — not *correct*.

Once a chain passes, `fit.posterior_summary()` quotes credible intervals from
it, labelled `mcmc`. A chain that failed its checks is **not** quoted: you get
the profile or covariance interval instead, and the failure appears in the
report.

```python
for e in fit.posterior_summary(p_value=0.68):
    print(e['name'], e['low'], e['high'], e['method'])
```

## 5. Choosing a sampler

| `method` | Use when |
| --- | --- |
| `collapsed` | a **linked** global fit — integrates each dataset's private parameters out and samples only the shared ones |
| `blocked` | correlated parameters, unlinked groups, single decays |
| `ensemble` | many well-scaled parameters, or as an independent cross-check — walkers that stretch towards each other, no covariance needed |
| `slice` | same walkers, no accept/reject: every walker moves every step, at several model evaluations per step. Reach for it when the posterior is badly scaled and `ensemble` creeps |
| `mcmc` | only for an uncorrelated, well-conditioned posterior |

On a deliberately collinear three-parameter fit, effective samples per 1000
model evaluations: `blocked` 64, `ensemble` 26, `mcmc` 0.4. The diagonal
proposal of `mcmc` produced 4 effective samples out of 8000 draws — it is kept
for compatibility, not recommended. `emcee` is still accepted as the historical
name of `ensemble`; the sampler itself is in-tree (`chisurf.core.fitting.ensemble`)
and pulls in no external package.

## 6. Global fits

`FitGroup.model` is the **selected member's** model, so `sample_fit` on a group
samples that member. To sample the joint posterior of every dataset, ask for it:

```python
report = chisurf.core.fitting.fit.sample_fit(
    fit=group_fit,
    target_directory='./sampling',
    method='blocked',          # required for global_posterior
    steps=5000,
    n_runs=2,
    global_posterior=True,     # the joint posterior, not one member
)
```

Parameter names are then the group's prefixed ones (`1:c`, `1:a`, `2:c`, …).

With `method='blocked'` ChiSurf first checks whether the fit splits into
**independent components** — datasets sharing no parameter. If it does, each
component is sampled on its own and the results merged analytically (see the
[concept page](../concepts/parameter_uncertainty.md#dont-sample-what-doesnt-need-sampling-together)).
On 8 unlinked datasets this gave 7.8× the effective sample size for 40% fewer
model evaluations. If every dataset shares a parameter, there is one component
and one joint chain — nothing is lost, nothing is gained.

For finer control, drive the sampler directly:

```python
from chisurf.core.fitting import factorgraph
import chisurf.core.fitting.sample

joint = factorgraph.posterior_model(fit)   # the global model
joint.update()
r = chisurf.core.fitting.sample.walk_mcmc_blocked(
    fit=fit, steps=5000, step_size=0.02, thin=1, model=joint
)
print(r['parameter_names'], r['block_sizes'])
# ['1:c', '1:a', '2:c', '3:c', '4:c']   [1, 1, 1, 1, 1]
```

Blocks come from the fit's factor structure: each dataset's private parameters
form one block, the shared ones another. `r['block_acceptance']` reports the
acceptance of each, which is what tells you a particular block is badly scaled.

## 7. Linked global fits: use `collapsed`

Linking a parameter across datasets *reduces* the dimension but makes the
posterior **harder** to sample — the shared parameter is correlated with every
dataset's private ones. `collapsed` integrates the private parameters out
analytically and samples only the shared ones:

```python
report = chisurf.core.fitting.fit.sample_fit(
    fit=group_fit, target_directory='./sampling',
    method='collapsed', steps=3000, n_runs=2, global_posterior=True,
)
```

With three private parameters per dataset this gave 26× the effective samples
per model evaluation of `blocked` — and the `blocked` run's error bar on the
shared parameter was 5.6× too small, an under-sampled result that only the ESS
diagnostic exposed. Exact when the private parameters enter linearly
(amplitudes, offsets, scatter fractions); otherwise check against `blocked`.

With one private parameter per dataset the two are about even, so `blocked` is
fine there.

## 8. Inspecting the structure of a global fit

```python
print(joint.structure_report())
```

```
variables      : 5
likelihoods    : 4
treewidth      : 1
components     : 1
separators     : {1:a}
```

Read this as: five free parameters over four datasets, coupled only through
`1:a`. Fix that one parameter and the datasets become independent — which is
exactly the identifiability claim a global fit is making.

`components > 1` means the "global" fit is really several unrelated fits, and
nothing is being shared.

### The Dependence tab, and why it is not the correlation tab

The posterior graph's second tab draws how strongly each pair of parameters
constrains the other. Where the fit carries only a covariance that is `|r|`;
where it carries draws it is mutual information, measured from them.

```{figure} figures/39_posterior_dependence.png
:name: fig-39-posterior-dependence
:width: 100%

The **Dependence** tab for the sampled fit of §1–4. All three pairs sit above
|r| = 0.96: on x ∈ [1, 2] the constant, linear and quadratic terms trade off
against each other, and the notes under the plot say so pair by pair.
```

Look for **warm-coloured edges**, labelled with both numbers:

```
  edge a-c  kind=dependence  w=0.97  'r=+0.02  I=0.97'
  note: c and a constrain each other at 0.97 while their correlation is only
        +0.02 — coupled along a curve, so a correlation matrix and every error
        bar derived from one understate it
```

A correlation of `+0.02` is below any threshold you would set, so before this
existed **no edge was drawn at all** between two parameters that determine each
other almost completely. When you see one:

- Do not quote those two as independently measured, whatever the correlation
  matrix says.
- Prefer `mcmc` or `profile` intervals for both — a covariance error bar is a
  Gaussian statement about a posterior that demonstrably is not one.
- Consider whether the pair should be linked or one of them fixed.

Nothing is flagged for a Gaussian posterior, where `r_I` and `|r|` agree; a
diagnostic that fired there would be worthless. Two cases report *unmeasurable*
rather than guessing: a chain that failed its convergence checks (§4), and a
parameter that barely moved.

```python
from chisurf.core.fitting import graphview as gv
names, dep, nonlinear = gv.posterior_dependence(fit)   # None if no usable chain
```

## 9. Reusing a chain under a different prior

Sampling is the expensive part, and "what if I had assumed a tighter prior?" is
the question that usually follows it. You do not have to run it again: the
likelihood is identical under both priors and cancels, so the draws can be
*reweighted*. No model is evaluated.

```python
from chisurf.core.api import ChiSurfAPI

api = ChiSurfAPI()
r = api.reweight_prior(
    {'tau1': {'kind': 'normal', 'mu': 4.0, 'sigma': 0.2}},
    fit_index=0,
)
r['reliable']                    # True if the answer can be used
r['pareto_k']                    # the diagnostic; above 0.7 means it cannot
[e['mean'] for e in r['parameters']]
```

Only the parameters you name enter the ratio — every other prior cancels too.
Pass `None` to *remove* a prior and see the likelihood-only posterior.

**Always read `reliable` before the numbers.** If the new prior favours a region
the chain never explored, a handful of draws carry all the weight and the result
is noise wearing a confident face. That is what `pareto_k` detects:

| `pareto_k` | what to do |
| --- | --- |
| below 0.5 | use it |
| 0.5 – 0.7 | use it, but treat the tail quantiles with caution |
| above 0.7 | **discard it and sample again** under the new prior |

The same is available over RPC as `fit.reweight_prior`. It needs a stored chain,
so run a sampling job first; a fit that has never been sampled returns an error
rather than an invented answer.

## 10. Opening the chains in nDXplorer

A sampling run leaves a timestamped folder behind:

```
sampling/2026-07-28_13-53-19/
├── chains/           # one file per run: chi2r, lnprior, then the parameters
├── diagnostics.json  # R-hat, ESS, burn-in, warnings
└── parameters.json   # what was sampled
```

The chains are written as tab-separated text (`.er4`) or as an HDF5 table
(`.h5`, one dataset per column), chosen in the **Chains** field behind **Settings…** in the Fit box or with `chain_format` (`optimization.sampling.chain_format` for the
default). Text reads anywhere, which is why it is the default; HDF5 is about
**three times smaller**, which is what matters once a run is long enough to be
worth keeping — measured 0.60 MB against 0.20 MB for 3 × 2000 draws of a
two-parameter fit. The HDF5 file is uncompressed: gzip costs roughly thirty
times the write to save eight percent of the size, on files written once and
read repeatedly. Both open in nDXplorer, and both hold the same draws as
float64.

```python
report = chisurf.core.fitting.fit.sample_fit(
    fit=fit, target_directory='./sampling', steps=20000, n_runs=4,
    chain_format='hdf5',
)
```

In nDXplorer: **File → Import → ChiSurf-Sampling**, and pick the folder you gave
`sample_fit` — not the timestamped one inside it. A folder holding several runs
resolves to the most recent; separate timestamps are separate sessions and are
never pooled, because stacking two posteriors makes a cloud that looks bimodal
and never was.

Two columns are added to the parameters: `chain`, which run a draw came from,
and `draw`, its position in that run. Colour by `chain` to see whether the
independent runs agree — the same question `diagnostics.json` answers with
R-hat, in a form you can look at. `chi2r` and `lnprior` are separate columns, so
you can filter on the data misfit alone.

Ensemble-sampler chains stored in HDF5 (`mcmc/chain`) open the same way through
**File → Import → Analysis file (\*.zip, \*.hdf)**; there `chain` is the walker index and `draw` the step.

### The chain is part of the project

The draws a run leaves on the fit (after burn-in) and its `diagnostics.json`
report are saved **inside the `.cs.pto`**, beside the fit: a tab-separated table
`sampling/<fit uid>/chain.er4` (the parameters, then `chain` and `draw`) and
`sampling/<fit uid>/diagnostics.json`. Undo, redo, autosave and reopening the
project all keep them, so the Chain diagnostics page and a reweighting (§9) work
on a reopened project without the sampling folder.

nDXplorer opens a project directly: **File → Import → ChiSurf project
(\*.cs.pto)**, or drop the file on its window. A project with one stored chain
opens it; one with several (one per sampled fit) asks which. From ChiSurf, the
right-click menu of either Chain diagnostics panel has **Open in ndX**, which
opens the current project in ndX — saved first to a scratch file when it has
unsaved changes, so ndX shows the run you just made.

## 11. Looking at the posterior instead of reading about it

Every fit window carries three pages after the model's own: **Posterior graph**,
**What-if** and **Chain diagnostics**.

**Posterior graph** shows the structure — which datasets constrain which
parameters, whether the fit separates, and which parameters are really one
measurement.

![The structure tab of the posterior graph for a four-dataset global fit](../images/posterior_graph_structure.png)

Four datasets, each with its own private `c`, all sharing `a`. Node shade is
relative uncertainty: `a` is pale because four datasets constrain it, the `c`s
are red because one each does. The other two tabs show the posterior
*dependence* (§8; a pair at ±1 is one measurement, not two) and the *junction
tree*.

**What-if** answers the question a correlated fit provokes: *if this parameter
really were that value, what would the others have to be?* Pick a parameter,
drag the slider, and read the rest off in their own units. Dragging is free —
for a Gaussian posterior each answer is a matrix update, so the whole curve came
from one curvature evaluation and no model is evaluated at all.

The plot is drawn in standardised units, where **the slope of each line is the
correlation**: a line at 45° means the two parameters move one-for-one and the
data cannot tell them apart. The table underneath gives the real numbers, and
the last column is the useful one — how much narrower a parameter becomes once
the swept one is pinned down. A parameter that goes 90 % narrower was never
really measured independently.

Those straight lines are exact **only if the posterior is Gaussian**, and in
fluorescence it often is not: lifetimes, amplitudes, distances and FRET
efficiencies are all bounded below, and a weak component sits near its bound.
Press **🔍 Check (re-fit)** and the sweep is redone the honest way — hold the
parameter, re-optimise everything else, repeat — and the result is overlaid as
dots.

![What-if with the re-fit check on a weak second component](../images/whatif_non_gaussian.png)

The fit is `a*exp(-x/s)+b*exp(-x/t)` with a weak second amplitude `b`, the
long lifetime `t` held. Near the optimum the dots sit on the lines. Past the red
markers they do not, and the verdict says so: *breaks down beyond 1.5σ — quote a
profile or sampled interval, not ±σ*. Here the worst disagreement is 1.4σ (on
`a`), so an error bar taken from the curvature is already wrong by more than its
own width two standard deviations out, while looking perfectly respectable.

Read the verdict as a *range*, not a yes/no. A posterior is nearly always
Gaussian close enough to the optimum; what matters is whether that region covers
the interval you intend to quote.

Both sweeps are available from a script:

```python
from chisurf.core.fitting import engine

eng = engine.GaussianEngine(fit).add_all_targets().run()
approx = eng.conditional_scan('tau1', points=61, span=3.0)      # free
exact = eng.exact_conditional_scan('tau1', points=13, span=3.0)  # one fit/point
print(engine.gaussian_validity(approx, exact)['verdict'])

for t in approx['targets']:
    print(t['name'], t['correlation'], t['marginal_sd'], '->', t['sd'])
```

**Chain diagnostics** shows whether the chain can be believed.

```{figure} figures/39_chain_diagnostics.png
:name: fig-39-chain-diagnostics
:width: 100%

The **Rank** tab after the four-run `blocked` sampling of §3: one step line per
chain, the grey line at the flat expectation.
```

Every draw is ranked against all chains pooled, and each chain's ranks are
histogrammed — one step line per chain, the grey line at the count a flat
histogram would have. Lines scattered about the grey one mean the chains sample
the same distribution; a chain favouring one end of the range rises at that end
and sags at the other. The
verdict underneath is calibrated against what noise alone produces for a
histogram of that size *and* the chain's own autocorrelation — so "consistent
with noise" means it, and a warning is worth acting on. The second tab plots
effective sample size against draws, which should grow in a straight line; its
note gives the lowest ESS and the efficiency (1978 from 19920 draws, 9.9 %, for
the run above).

The page redraws itself when a sampling job finishes (or fails). When there is
nothing to draw it says why: *no chain stored* (nothing was sampled), *chain was
produced in another process* (only the report reached this fit — open the run's
folder in nDXplorer), or *chain has N draws; at least 8 are needed*.

Every symmetric interval carries this check automatically once a chain exists.
`posterior_summary()` rows, and the `diagnostics` of any `laplace` or `gaussian`
marginal, gain a `warning` when the chain shows the posterior is skewed:

```python
for row in fit.posterior_summary():
    if row.get('warning'):
        print(row['name'], row['warning'])
# b posterior is skewed (0.1447 +0.0329 -0.026); a symmetric interval
#   misstates both ends
```

No chain means no warning — which is *not* a claim that the posterior is
symmetric, only that nothing has checked.

## 12. In the GUI

The **Sample…** button in the Fit box of the **Analysis** dock runs the same code.
Everything that configures the run sits behind **Settings…** beside it — the sampler
(`optimization.sampling.method`, `blocked` by default) and its own settings, the
chain format, **Runs** and **Steps** (`n_runs`, `steps`; 10 and 1000 as shipped),
and the optimiser tolerances. They are written to your settings, because they
are shared by every fit; the controller itself keeps only what belongs to this
fit (dataset, range, stored result).

```{figure} figures/39_sampling_controls.png
:name: fig-39-sampling-controls
:width: 100%

Left: the Fit box on the §1 fit — **Sample…** starts the job. Right: the
form **Settings…** opens, with the sampler panel (which fields appear depends on the
sampler chosen), the run length, and the optimiser.
```

When the job finishes, its **convergence verdict is written to the log** — the
warnings if the chain is not usable, otherwise a one-line all-clear. A finished
job is not the same as a trustworthy one, so do not treat the progress bar
reaching 100 % as a result. The full report is in `diagnostics.json` in the
output folder either way.

Programmatically the same verdict comes back from the job status:

```python
status = api.sampling_status(job_id)   # api = ChiSurfAPI(), see section 14
status['status']      # 'completed'
status['converged']   # False if R-hat / ESS checks failed
status['warnings']    # what went wrong, per parameter
status['diagnostics'] # the full per-parameter report
```

## 13. Asking directly, without picking an estimator first

```python
from chisurf.core.fitting import engine

eng = engine.get_engine('auto', fit, use=('laplace', 'mcmc'))
eng.add_all_targets()
eng.run(steps=5000, n_runs=2)

for m in eng.marginals():
    lo, hi = m.interval(0.68)
    print(f"{m.name}: {m.value:.4f}  [{lo:.4f}, {hi:.4f}]  ({m.method})")
```

`auto` runs the estimators you allow and takes, per parameter, the best answer
that actually worked — labelled with which one that was. `laplace` costs
nothing, `profile` costs a re-fit per scan point, `mcmc` costs a sampling run;
`stored` costs nothing at all and reports only what is already there.

## 14. From a script, a macro or the server

The same query is part of the programming interface (`ChiSurfAPI`), so it works from the console, a
macro, a plugin, the CLI, and over RPC:

```python
from chisurf.core.api import ChiSurfAPI
api = ChiSurfAPI()

r = api.posterior(engine='stored')          # what is already known — free
for m in r['marginals']:
    print(m['name'], m['value'], m['low'], m['high'], m['method'])

r = api.posterior(engine='laplace', joint=['tau1', 'x1'])
print(r['joint']['correlation'])
print(r['log_evidence'])

# Hold a parameter, then ask about another. `laplace` answers in closed form
# when it can certify that a re-fit would agree, and re-fits otherwise.
r = api.posterior(engine='laplace', condition={'tau2': 4.0}, targets=['tau1'])
```

Over the wire it is the `fit.posterior` RPC with the same arguments. `stored`
and `laplace` return immediately; `profile` and `mcmc` block for as long as they
take, so use the `fit.sample.*` / `fit.parameter_scan.*` job endpoints when you
need to poll progress.

## 15. Error bars on the quantities you publish

The FRET efficiency, `<tau>x` and `<tau>F` are *derived*: computed from the
fitted parameters, never fitted themselves, and printed for years as bare
numbers. They now come with intervals, in the fit report:

```
  Derived quantities
    Name                              Value        Interval                     Method
    species_averaged_lifetime         2.7834       [2.7797, 2.7868]             posterior draws
    fluorescence_averaged_lifetime    3.3544       [3.3526, 3.3561]             posterior draws
    var_lifetime                      1.5892       [1.582, 1.597]               posterior draws
    steady_state_anisotropy           0            constant over the posterior  posterior draws
    (skewed, so the interval is not value ± σ: species_averaged_lifetime, ...)
```

and from a script:

```python
for q in api.derived_quantities()['quantities']:
    print(q['name'], q['median'], q['low'], q['high'], q['method'], q['warning'])
```

Read the `Method` column before the numbers:

| Method | What it is | Read the interval as |
| --- | --- | --- |
| `posterior draws` | the quantity evaluated at every draw | the real interval, arms may differ |
| `linear propagation` | $\nabla g^{\mathsf{T}}\Sigma\nabla g$ from the covariance | symmetric **by construction** — see below |
| `no estimate` | neither a chain nor a covariance | nothing |

`linear propagation` is what you get before you sample, and it cannot express a
skew. For a ratio such as the FRET efficiency that is a real problem rather than
a caveat: measured on a fit with a moderately determined denominator, the one
symmetric width was 60 % too wide above and 1.7× too narrow below at the same
time. **Sample the fit** and the row switches to `posterior draws` by itself.

If the chain did not converge it is not used — you will see `linear propagation`
together with *"the chain on this fit did not converge and was not used"*. Fix
the sampling (§4) rather than reading the fallback.

To report a quantity your model does not declare, name it:

```python
api.derived_quantities(names=['fret_efficiency'])
```

Anything reachable as an attribute returning a float qualifies, so a plugin or a
one-off script can ask about its own quantity without touching the model class.

## Checklist

- [ ] Priors reflect knowledge you actually have, not a convenience.
- [ ] `n_runs >= 2`.
- [ ] Every parameter R-hat < 1.01 and ESS > 400.
- [ ] `warnings` empty.
- [ ] Rank plot even, and ESS growing in a straight line.
- [ ] Intervals quoted with their `method`.
- [ ] Any reweighted answer checked for `reliable` / `pareto_k` before use.
- [ ] No parameter quoted as independently measured that **What-if** shows
      collapsing when another is fixed.
- [ ] For any interval wider than the re-fit check says the Gaussian holds:
      quote a `profile` or `mcmc` interval, not `±σ`.
- [ ] Every derived quantity you publish quoted from `posterior draws`, not
      `linear propagation` — especially any efficiency or other ratio.
- [ ] No warm edge on the **Dependence** tab left unexplained: a pair coupled
      along a curve is not two independent measurements, whatever `|r|` says.
