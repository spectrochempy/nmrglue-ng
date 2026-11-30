"""Trace-wise MED arithmetic with a constant-trace Gaussian convolution oracle.

Gaussian definition: https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.windows.gaussian.html
These controls qualify dtype/trace behavior, not the full Friedrichs algorithm.
"""
import math

import numpy as np
import pytest

from nmrglue.process import proc_bl


DTYPES = ['int8', 'int16', 'int32', 'int64', 'uint8', 'uint16', 'uint32',
          'uint64', 'bool', 'float32', 'float64']


def _constant_residual(size, width, level):
    mid = width // 2
    weights = [math.exp(-.5 * ((i - mid) / 1.25)**2) for i in range(width)]
    total = sum(weights)
    return [level * (1 - sum(weight for i, weight in enumerate(weights)
                            if 0 <= point + mid - i < size) / total)
            for point in range(size)]


@pytest.mark.parametrize('dtype', DTYPES)
@pytest.mark.parametrize('rows', [0, 1, 3])
@pytest.mark.parametrize('size', [2, 8, 17])
@pytest.mark.parametrize('width', [3, 5])
@pytest.mark.parametrize('strided', [False, True])
def test_integer_med_matches_floating_trace_arithmetic(dtype, rows, size, width, strided):
    step = 2 if strided else 1
    shape = (size * step,) if rows == 0 else (rows * step, size * step)
    storage = np.full(shape, 9, dtype=dtype)
    data = storage[::step] if rows == 0 else storage[::step, ::step]
    levels = [1 if dtype == 'bool' else
              (-1 if np.dtype(dtype).kind in 'if' else 1) * (3 + 2 * row)
              for row in range(max(rows, 1))]
    if rows == 0:
        data[:] = levels[0]
    else:
        for row, level in zip(data, levels):
            row[:] = level
    before = storage.copy()
    expected = np.array([_constant_residual(size, width, level) for level in levels])
    if rows == 0:
        expected = expected[0]

    result = proc_bl.med(data, mw=2, sf=width, sigma=1.25)

    target = (np.dtype(dtype) if rows and np.dtype(dtype).kind == 'f'
              else np.dtype('float64'))
    assert result.dtype == target
    assert result.shape == data.shape
    np.testing.assert_allclose(result, expected, rtol=0,
                               atol=3e-6 if dtype == 'float32' else 2e-14)
    if rows == 0 or np.dtype(dtype).kind in 'biu':
        np.testing.assert_array_equal(storage, before)
    else:
        assert result is data
        if strided:
            np.testing.assert_array_equal(storage[1::2], before[1::2])
            np.testing.assert_array_equal(storage[:, 1::2], before[:, 1::2])
