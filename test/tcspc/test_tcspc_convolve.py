import pathlib
import unittest

import numpy as np
import scipy.stats
import utils

TOPDIR = pathlib.Path(__file__).parent.parent

utils.set_search_paths(TOPDIR)

import chisurf.core.fluorescence
import chisurf.core.fluorescence.tcspc.convolve


def _channel_integral(irf, lifetime_spectrum, dt, period=None):
    """The light each channel collects: response and decay integrated over their channels."""
    lag = np.arange(irf.size)[:, None] - np.arange(irf.size)[None, :]
    out = np.zeros(irf.size)
    for amplitude, tau in zip(lifetime_spectrum[::2], lifetime_spectrum[1::2], strict=True):
        v = dt / tau
        law = np.where(lag > 0, np.expm1(-v) ** 2 * np.exp(v - np.maximum(lag, 1) * v), 0.0)
        law += (lag == 0) * (v + np.expm1(-v))
        out += amplitude * dt / v**2 * law @ irf
        if period:  # the light of the earlier pulses, from the response within one period
            law = np.expm1(-v) ** 2 * np.exp(v - lag * v - period / tau) / -np.expm1(-period / tau)
            one = np.where(np.arange(irf.size) < round(period / dt), irf, 0.0)
            out += amplitude * dt / v**2 * law @ one
    return out


class Tests(unittest.TestCase):
    def test_convolve_lifetime_spectrum(self):
        # normal convolution (not periodic)
        time_axis = np.linspace(0, 50, 64)
        irf_position = 5.0
        irf_width = 1.0
        irf = scipy.stats.norm.pdf(time_axis, loc=irf_position, scale=irf_width)
        lifetime_spectrum = np.array([0.8, 1.1, 0.2, 4.0])
        decay = np.zeros_like(time_axis)
        chisurf.core.fluorescence.tcspc.convolve.convolve_lifetime_spectrum(
            output_decay=decay,
            lifetime_spectrum=lifetime_spectrum,
            instrument_response_function=irf,
            time_axis=time_axis,
        )
        reference = _channel_integral(irf, lifetime_spectrum, time_axis[1])
        np.testing.assert_allclose(decay, reference, rtol=1e-12)

    def test_convolve_lifetime_spectrum_periodic(self):
        # normal convolution (not periodic)
        import scipy.stats

        time_axis = np.linspace(0, 16, 64)
        dt = time_axis[1] - time_axis[0]
        irf_position = 5.0
        irf_width = 1.0
        irf = scipy.stats.norm.pdf(time_axis, loc=irf_position, scale=irf_width)
        lifetime_spectrum = np.array([0.8, 1.1, 0.2, 4.0])
        decay = np.zeros_like(time_axis)
        n_decay = decay.shape[0]
        chisurf.core.fluorescence.tcspc.convolve.convolve_lifetime_spectrum_periodic(
            decay,
            lifetime_spectrum=lifetime_spectrum,
            irf=irf,
            start=0,
            stop=n_decay,
            n_points=n_decay,
            period=16,
            conv_stop=n_decay,
            dt=dt,
        )
        reference = _channel_integral(irf, lifetime_spectrum, dt, period=16.0)
        np.testing.assert_allclose(decay, reference, rtol=1e-12)

    def test_convolve_decay(self):
        """A decay curve and its lifetimes give the same light in every channel."""
        n_points = 256
        time_axis = np.linspace(0, 16, n_points)
        dt = time_axis[1] - time_axis[0]
        irf = scipy.stats.norm.pdf(time_axis, loc=5.0, scale=0.5)
        irf[0] = 0.1  # light in the first channel counts like that of any other
        module = chisurf.core.fluorescence.tcspc.convolve
        for spectrum, close in (((1.0, 4.1), 1e-6), ((0.3, 0.6, 0.7, 2.5), 1e-4)):
            spectrum = np.array(spectrum)
            decay = np.exp(-np.outer(time_axis, 1.0 / spectrum[1::2])) @ spectrum[0::2]
            expected = np.zeros(n_points)
            module.convolve_lifetime_spectrum(
                expected, spectrum, irf, n_points, time_axis=time_axis
            )
            np.testing.assert_allclose(
                module.convolve_decay(decay, irf=irf, dt=dt), expected, atol=close * expected.max()
            )


if __name__ == "__main__":
    unittest.main()
