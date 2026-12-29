"""Optimisation support shared by the fitting stack.

The bounded Levenberg-Marquardt itself is IMP.bff's ``FitMinimizer``, reached
through :mod:`chisurf.core.fitting.minimizer`; scipy-shaped solvers are in
:mod:`chisurf.core.math.numerics`. What is left here is the exception a
progress callback raises to stop a fit.
"""


class OptimizationCancelled(Exception):
    """Signal that an optimisation was cancelled by the caller.

    Raised from a user-provided ``progress_callback`` (for example when a GUI
    progress dialog's Cancel button is pressed). The minimiser propagates it
    to the caller instead of swallowing it together with other callback
    errors.
    """
