import math

import numpy as np
import pytest

from nmrglue.analysis.lineshapes1d import center_fwhm_bymoments


@pytest.mark.parametrize("weights,mean,variance", [
    ([1., 2., 1.], 1., .5), ([1., 3., 0., 2.], 1.5, 1.25),
])
@pytest.mark.parametrize("amplitude", [.125, 1., 4., -.125, -1., -4.])
@pytest.mark.parametrize("offset", [0, 3, 9])
@pytest.mark.parametrize("dtype", ["float32", "float64"])
@pytest.mark.parametrize("strided", [False, True])
def test_moment_width_is_independent_of_amplitude_and_position(
        weights, mean, variance, amplitude, offset, dtype, strided):
    size = offset + len(weights) + 2
    storage = np.zeros(size * (2 if strided else 1), dtype=dtype)
    signal = storage[::2] if strided else storage
    signal[offset:offset + len(weights)] = amplitude * np.array(weights)
    original = signal.copy()

    with np.errstate(all="raise"):
        center, width = center_fwhm_bymoments(signal)

    assert center == pytest.approx(offset + mean, rel=0, abs=1e-12)
    assert width == pytest.approx(2.3548 * math.sqrt(variance), rel=0, abs=1e-12)
    np.testing.assert_array_equal(signal, original)
