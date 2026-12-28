import chisurf.core.fluorescence.anisotropy.decay
import chisurf.core.fluorescence.anisotropy.integrals


def r_scatter(
    signal_vertical,
    signal_parallel,
    Gfactor: float = 1.0,
    l1: float = 0.0,
    l2: float = 0.0,
    Bp: float = 0.0,
    Bs: float = 0.0,
):
    """Anisotropy of the signals above their background.

    ``F_p = (S_p - Bp) G``, ``F_s = S_s - Bs`` and
    ``r = (F_p - F_s) / (F_p (1 - 3 l2) + F_s (2 - 3 l1))``. *Gfactor* multiplies the VV
    signal here: it is the VH/VV sensitivity ratio, the reciprocal of the one in
    :mod:`~chisurf.core.fluorescence.anisotropy.integrals`.

    Parameters
    ----------
    signal_vertical, signal_parallel : float
        VH and VV signal.
    Gfactor : float
        VH/VV sensitivity ratio.
    l1, l2 : float
        Mixing factors of the objective.
    Bp, Bs : float
        Background of the VV and the VH signal.

    Returns
    -------
    float
        The anisotropy.

    Examples
    --------
    F_p = (150 - 10) 1.2 = 168, F_s = 100 - 5 = 95, r = 73 / (168 * 0.4 + 95 * 1.7):

    >>> round(r_scatter(100, 150, Gfactor=1.2, l1=0.1, l2=0.2, Bp=10, Bs=5), 4)
    0.3192
    """
    return r_exp(signal_parallel - Bp, signal_vertical - Bs, Gfactor, l1, l2)


def r_exp(
    signal_parallel, signal_vertical, Gfactor: float = 1.0, l1: float = 0.0, l2: float = 0.0
) -> float:
    """Anisotropy of the measured signals, ``Bp = Bs = 0`` in :func:`r_scatter`.

    Examples
    --------
    F_p = 150 * 1.2 = 180, r = (180 - 100) / (180 * 0.4 + 100 * 1.7):

    >>> round(r_exp(signal_parallel=150, signal_vertical=100, Gfactor=1.2, l1=0.1, l2=0.2), 4)
    0.3306
    """
    Fp = signal_parallel * Gfactor
    return (Fp - signal_vertical) / (Fp * (1.0 - 3.0 * l2) + signal_vertical * (2.0 - 3.0 * l1))
