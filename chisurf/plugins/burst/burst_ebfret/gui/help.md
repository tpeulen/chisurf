# ebFRET

Find the FRET states of many short traces of single molecules, their dwell times and the rates between them, from all traces together.

The tool follows the program **ebFRET** (van de Meent, Bronson, Wiggins and Gonzalez) with the same panels and menus. A hidden Markov model describes each trace; what is common to all traces, the prior, is learned from all of them (empirical Bayes). This helps when a single trace is too short to show every state.

## What goes in

Traces of donor and acceptor counts of immobilized molecules in equal time steps. [Load example](chisurf:example/burst_ebfret) loads simulated traces with four states.

## The window

**Time Series** (top) shows the current series: the signal
`E = acceptor / (donor + acceptor)` above, donor (G|G) and acceptor (R|G)
below. Once analysed, the **Viterbi path** — the most likely state per frame —
is drawn over both, coloured by state. The dashed stretches are frames outside
the crop range.

**Select Series** picks the series (edit box or slider). **Crop** sets the
frames that enter the analysis (*Min*, *Max*); **Exclude** leaves the series
out entirely. Both reset that series' result.

**Ensemble** (middle) describes all included series for the model selected in
**Select States**:

- *Histograms* — the observed signal, split by Viterbi state;
- *Centers* — the distribution of state means `μ`;
- *Noise* — the distribution of state noise `σ`;
- *Dwell Time* — the distribution of state dwell times `τ` (log axis).

Dashed curves are the **prior**, solid curves the average **posterior** of the
series. *View → Normalize by Occupancy* scales each state's curve by how much
it is occupied; *View* also hides the Viterbi paths, the prior or the
posterior.

## Steps

1. Drop the files on the ChiSurf window. **File → Load** opens the dialog
   **Load time series** with the traces of the Datasets workspace: select the
   rows and press **Use selected**. The type follows from the file name: raw
   donor/acceptor `.dat` (stacked `[series donor acceptor]` or unstacked
   columns, first row of each series a label), SF-Tracer `.tsv`, SMD `.json`
   or `.json.gz`. For a `.mat` the window asks whether it is an *ebFRET
   session* or an *SMD time series*. Loading while data is loaded asks whether
   to *Keep* it (the new files become a new group) or *Replace* it.
2. **Analysis → Remove Photo-bleaching** crops every series where it bleaches
   (thresholds set *By hand* on donor, acceptor, their sum or FRET, with padding; or
   *Auto* detection). **Analysis → Clip Outliers** clips the signal to a range
   and excludes series with too many outliers. Both are non-destructive and
   offer to re-guess the priors afterwards.
3. **Analysis → Set Priors** sets the priors by hand: expected state centers
   (spread evenly from *Min* to *Max Center*), noise and dwell time, and how
   strongly the prior holds each (*Prior Strength*, in observations). A low
   *Center* strength leaves superfluous states empty.
4. **States → Min, Max** — the numbers of states to analyse.
5. **Analysis** — *States* **All** analyses every number from *Min* to *Max*,
   **Current** only the one in *Select States*. *Restarts* is the number of
   re-initialisations per series per iteration (0: continue from the last
   result; 1: plus an uninformative start; more: random starts drawn from the
   prior). *Precision* is the convergence threshold — `1e-3` for exploring,
   `1e-6` for results you publish. **Run** starts, **Stop** stops, **Reset**
   discards the result and re-guesses the prior.

The run happens on the backend; the window keeps redrawing while it works and
jumps to the series and state count being analysed.

## Results

Compare the **lower bound** of the analyses (File → Export → Analysis Summary,
*Lower_Bound*). It penalises superfluous states, so the model with the largest
bound is preferred — when two differ by less than the precision, run longer.

## Saving and exporting

- **File → Save** — the whole session (data, crops, exclusions, priors,
  posteriors, Viterbi paths) as a `.mat` ebFRET itself reads.
- **File → Export → Analysis Summary** — a `.csv` per number of states and per
  group: series statistics, lower bound, state occupancy and observation
  statistics, and the prior's centers, precisions, dwell times and transition
  matrix.
- **Export → Traces** — a `.dat`/`.mat` table of the chosen channels (donor,
  acceptor, FRET, Viterbi state, Viterbi mean) per included series.
- **Export → Single-molecule Dataset (SMD)** — the chosen model and traces as
  `.mat`, `.json` or `.json.gz`.

## Problems

- A state with almost no **Occupancy** is not needed: choose fewer states.
- One more state appears at *E* near 0 in every trace: bleaching. Remove it with **Analysis → Remove Photo-bleaching**.
- The result changes from run to run: use more **Restarts** and a smaller **Precision**.
- Dwell times near the length of a frame, or of a trace, are not reliable.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [ebFRET: variational-Bayes HMM of binned traces](docs/concepts/ebfret.md)
- Guide: [Hidden Markov analysis of binned FRET traces (ebFRET)](docs/guides/20_ebfret_binned_hmm.md)
- Literature: {cite}`vandemeent2014`; {cite}`bronson2009`
