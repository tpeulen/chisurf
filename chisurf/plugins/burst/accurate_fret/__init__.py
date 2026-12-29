"""Accurate FRET — automatic Hellenkamp calibration of a burst measurement.

Determines the correction factors (alpha leakage, delta direct excitation, gamma
detection/quantum-yield ratio, beta excitation-flux ratio) from the measurement
itself: the burst populations are found by a Gaussian mixture over the
stoichiometry, the light path supplies the priors, and the static FRET line adds
the lifetime route that identifies gamma even for a single-population sample.
The window is the native emtk app in :mod:`.gui.app`, declared by ``accurate_fret.view.json``.
"""
