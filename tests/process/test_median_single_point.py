"""A singleton median is its only sample; Gaussian convolution stays scalar.

https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.median_filter.html
https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.windows.gaussian.html
"""
import math

import numpy as np
import pytest

from nmrglue.process import proc_bl


DTYPES = ['int16', 'uint16', 'bool', 'float32', 'float64']


def _center_weight(width):
    mid = width // 2
    return 1. / sum(math.exp(-.5 * ((i - mid) / 1.25)**2) for i in range(width))


@pytest.mark.parametrize('dtype', DTYPES)
@pytest.mark.parametrize('width', [1, 3, 5])
@pytest.mark.parametrize('mw', [0, 2])
def test_single_point_baseline_is_the_centered_convolution_of_its_only_value(dtype, width, mw):
    value = 1 if dtype == 'bool' else -3 if np.dtype(dtype).kind in 'if' else 3
    data = np.array([value], dtype=dtype)
    before = data.copy()
    actual = proc_bl.calc_bl_med(data, mw, width, 1.25)
    np.testing.assert_allclose(actual, [value * _center_weight(width)], rtol=0, atol=2e-14)
    np.testing.assert_array_equal(data, before)


@pytest.mark.parametrize('dtype', DTYPES)
@pytest.mark.parametrize('rows', [0, 1, 3])
@pytest.mark.parametrize('strided', [False, True])
@pytest.mark.parametrize('width', [1, 3, 5])
@pytest.mark.parametrize('mw', [0, 2])
def test_single_point_med_preserves_trace_arithmetic(dtype, rows, strided, width, mw):
    step = 2 if strided else 1
    shape = (step,) if not rows else (rows * step, step)
    storage = np.full(shape, 9, dtype=dtype)
    data = storage[::step] if not rows else storage[::step, ::step]
    levels = [1 if dtype == 'bool' else
              (-1 if np.dtype(dtype).kind in 'if' else 1) * (3 + 2 * i)
              for i in range(max(1, rows))]
    if rows:
        data[:, 0] = levels
    else:
        data[0] = levels[0]
    before = storage.copy()
    actual = proc_bl.med(data, mw, width, 1.25)
    expected = np.array(levels) * (1 - _center_weight(width))
    if rows:
        expected = expected[:, None]
    np.testing.assert_allclose(actual, expected, rtol=0,
                               atol=3e-6 if dtype == 'float32' else 2e-14)
    if not rows or np.dtype(dtype).kind in 'biu':
        np.testing.assert_array_equal(storage, before)
    else:
        assert actual is data
        if strided:
            np.testing.assert_array_equal(storage[1::2], before[1::2])
            np.testing.assert_array_equal(storage[:, 1::2], before[:, 1::2])


@pytest.mark.parametrize('mw', [-1, -2, 1.5, 2.0])
def test_single_point_does_not_bypass_invalid_median_window_errors(mw):
    with pytest.raises((RuntimeError, TypeError, ValueError)):
        proc_bl.calc_bl_med(np.ones(1), mw, 3, 1.25)
