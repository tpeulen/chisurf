"""Hidden Markov models for binned time traces — ChiSurf's shared HMM tool.

Fits a Gaussian HMM (:mod:`chisurf.core.math.hmm`) to one or more binned
traces and reports what a kinetic analysis needs: the emission of each state,
the decoded state path, dwell times, transition probabilities and rates, and an
AIC/BIC scan over the number of states.

The plugin is the seam, not a private analysis: the GUI-free core
(:mod:`.core.analysis`) is what other plugins call so that state ordering,
dwell-time definition and model selection are the same everywhere states are
reported, and the same code answers the ``hmm.fit`` / ``hmm.scan`` RPC methods
and the ``csc hmm`` command line.

For photon-by-photon kinetics without binning use the H2MM plugin; for an
empirical-Bayes treatment of many short FRET traces, ebFRET.
"""

# The command that the conda package installs (rattler-recipe/collect_entry_points.py reads this line).
cli_entrypoint = "hmm=chisurf.plugins.core.hmm.cli.main:cli"
