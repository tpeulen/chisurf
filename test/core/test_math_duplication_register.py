"""PRD-122: a row of the phase-4 duplication register that is closed.

Richardson-Lucy (``core/math/linalg`` + ``core/math/optimization``) had a
generic matrix-operator implementation with zero callers anywhere in the
tree and no faithful engine counterpart (``tttrlib.richardson_lucy_2d/3d``
assume a translation-invariant image/PSF pair, not an arbitrary dense
operator matrix) -- deleted rather than forwarded. This guards the deletion.
"""

from __future__ import annotations

import numpy as np
import pytest

import chisurf.core.math.linalg
import chisurf.core.math.optimization

# --------------------------------------------------------------- Richardson-Lucy


def test_the_generic_matrix_richardson_lucy_duplicate_is_gone():
    """``solve_richardson_lucy`` is deleted from both in-tree copies.

    Guards against the dead duplicate growing back: zero callers were found
    anywhere in the tree (only the two copies called each other), and the
    named engine owner, ``tttrlib.richardson_lucy_2d/3d``, does not accept
    an arbitrary dense operator matrix, so there is no version of this
    function that could be a faithful forward. The one Richardson-Lucy
    implementation left in the tree is
    :func:`chisurf.core.fluorescence.imaging.restoration.richardson_lucy`,
    already ``tttrlib``-backed (pinned against scikit-image in
    ``test/core/test_restoration.py``).
    """
    assert not hasattr(chisurf.core.math.linalg, "solve_richardson_lucy")
    assert not hasattr(chisurf.core.math.optimization, "solve_richardson_lucy")


def test_the_deleted_algorithm_is_reproducible_for_the_record():
    """Reproduce the deleted numpy algorithm's own reference case.

    Not a call into chisurf any more -- the function is gone -- but a
    provenance record: if a *matrix-operator* Richardson-Lucy is ever needed
    again (as opposed to the image/PSF form the engine already covers), this
    is the exact math that used to live at ``math/linalg.solve_richardson_lucy``
    plus ``math/optimization.solve_richardson_lucy``'s transpose-and-seed
    wrapper, so a reimplementation can be checked against it instead of
    against nothing.
    """
    n = 16
    # A banded row-stochastic (blur-like) operator -- the shape "point-spread
    # matrix" naming implies, and the shape Richardson-Lucy is designed to
    # invert. An arbitrary dense matrix (no blur structure) does not
    # necessarily converge in a few hundred iterations; this one does.
    kernel = np.array([0.1, 0.2, 0.4, 0.2, 0.1])
    half = kernel.size // 2
    p_op = np.zeros((n, n))
    for i in range(n):
        for j, kv in enumerate(kernel):
            idx = i + j - half
            if 0 <= idx < n:
                p_op[i, idx] = kv
    p_op /= p_op.sum(axis=1, keepdims=True)

    truth = np.full(n, 0.05)
    truth[6], truth[7], truth[9] = 1.05, 0.65, 0.35
    d = p_op @ truth

    # math/optimization.solve_richardson_lucy(A, d, x0, max_iter):
    #     A = A.T; u = ones(n_i) if x0 is None else copy(x0)
    #     u = math/linalg.solve_richardson_lucy(A, u, d, max_iter)
    # math/linalg.solve_richardson_lucy(p, u, d, max_iter):
    #     for _ in range(max_iter): c = p @ u; u = u * (d / c @ p)
    a = p_op.T
    u = np.ones(n)
    resid_before = np.linalg.norm(a @ u - d)
    for _ in range(500):
        c = a @ u
        u = u * (d / c @ a)
    resid_after = np.linalg.norm(a @ u - d)

    assert resid_after < 1e-2 * resid_before
    np.testing.assert_allclose(u, truth, atol=0.02)


# --------------------------------------------------------- convolution straggler
