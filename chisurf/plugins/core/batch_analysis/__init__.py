"""Batch-Analysis plugin.

Apply one pre-optimised *template* fit to many datasets/files at once. The
plugin is split into a GUI-free :mod:`.core` (the batch runner + exporters, driven
by both the GUI and the CLI), a native emtk app in :mod:`.gui.app` over the view model in
:mod:`.gui.view_model`, and a :mod:`.cli`.
"""
