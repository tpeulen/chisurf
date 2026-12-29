"""Burst-wise FCS Correlator plugin.

Computes a correlation function for each burst of a burst run. The computation is in
:mod:`.core`, its RPC services in :mod:`.backend`; the window is the emtk app in
:mod:`.gui.app`, declared by ``burst_fcs_emtk.view.json``.
"""
