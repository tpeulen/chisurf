"""GUI layer for the CLSM plugin.

``clsm.view.json`` declares the acquisition, brush and decay settings; ``app.py``
draws them and the parts a view spec has no section for: the image with its brush
and the ROI list. The headless ``core``/``api`` layers do not depend on this package.
"""
