"""Solvent subtraction against scalar, zero-extended convolution sums."""

import math

import numpy as np
import pytest

from nmrglue.process import proc_bl


def _expected(data, weights):
    result = np.empty_like(data, dtype=np.result_type(data.dtype, float))
    radius = (len(weights) - 1) // 2
    for trace in np.ndindex(data.shape[:-1]):
        for point in range(data.shape[-1]):
            total = sum(weight * data[trace + (point + radius - j,)]
                        for j, weight in enumerate(weights)
                        if 0 <= point + radius - j < data.shape[-1])
            result[trace + (point,)] = data[trace + (point,)] - total / sum(weights)
    return result


def _weights(kind, width):
    if kind == "boxcar":
        return [1.] * width
    if kind in ("sine", "sine2"):
        values = [math.cos(math.pi * (-.5 + j / (width - 1))) for j in range(width)]
        return [value**2 for value in values] if kind == "sine2" else values
    return [math.exp(-.5 * ((j - (width - 1) / 2) / (width / 2))**2)
            for j in range(width)]


@pytest.mark.parametrize("kind", ["boxcar", "sine", "sine2", "gaussian"])
@pytest.mark.parametrize("width", [3, 4, 9, 16])
@pytest.mark.parametrize("ndim", [1, 2])
@pytest.mark.parametrize("complex_data", [False, True])
@pytest.mark.parametrize("strided", [False, True])
def test_solvent_filter_windows_match_scalar_convolution(kind, width, ndim, complex_data, strided):
    storage = np.arange(20., dtype=float).reshape(2, 10)
    if complex_data:
        storage = storage + 1j * (storage[:, ::-1] + 1)
    data = storage[:, ::2] if strided else storage[:, :5].copy()
    if ndim == 1:
        data = data[0]
    original = data.copy()
    function = getattr(proc_bl, f"sol_{kind}")
    result = function(data, w=width)
    np.testing.assert_allclose(result, _expected(original, _weights(kind, width)),
                               rtol=2e-14, atol=2e-13)
    assert result.shape == data.shape
    np.testing.assert_array_equal(data, original)
    if width == 16:
        np.testing.assert_array_equal(function(data), result)


@pytest.mark.parametrize("weights", [[1., 2., 4., 3.], [1., 3., 1., 2., 4., 1., 2.]])
@pytest.mark.parametrize("complex_data", [False, True])
def test_generic_solvent_filter_preserves_kernel_direction_and_trace_separation(weights, complex_data):
    data = np.array([[1., 3., 2., 5., 4.], [0., 0., 0., 0., 0.]])
    if complex_data:
        data = data + 1j * data[:, ::-1]
    kernel = np.array(weights)
    original = data.copy()
    result = proc_bl.sol_general(data, kernel)
    np.testing.assert_allclose(result, _expected(original, weights), rtol=2e-14, atol=2e-14)
    np.testing.assert_array_equal(result[1], np.zeros(5))
    np.testing.assert_array_equal(data, original)
    np.testing.assert_array_equal(kernel, weights)
