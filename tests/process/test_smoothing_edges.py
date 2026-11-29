"""Moving means use each available sample once, including overlapping edges."""

import numpy as np
import pytest

from nmrglue.process import proc_base


@pytest.mark.parametrize("size,radius", [(1, 0), (1, 1), (3, 1), (5, 2), (5, 3), (5, 5),
                                        (5, 8), (8, 4), (8, 12)])
@pytest.mark.parametrize("dtype", ["float32", "float64", "complex64", "complex128"])
@pytest.mark.parametrize("ndim", [1, 2, 3])
@pytest.mark.parametrize("strided", [False, True])
def test_smoothing_and_centering_use_clipped_window_means(size, radius, dtype, ndim, strided):
    shape = (2,) * (ndim - 1) + (2 * size,)
    storage = (np.arange(np.prod(shape)).reshape(shape) % 13 + 1).astype(dtype)
    if np.issubdtype(np.dtype(dtype), np.complexfloating):
        storage += 1j * storage[..., ::-1]
    data = storage[..., ::2] if strided else storage[..., :size].copy()
    original = data.copy()
    expected = np.stack([original[..., max(0, j - radius):min(size, j + radius + 1)].mean(axis=-1)
                         for j in range(size)], axis=-1)
    smoothed = proc_base.smo(data, radius)
    centered = proc_base.center(data, radius)
    np.testing.assert_allclose(smoothed, expected, rtol=3e-7, atol=2e-6)
    np.testing.assert_allclose(centered, original - expected, rtol=3e-7, atol=2e-6)
    assert smoothed.dtype == centered.dtype == original.dtype
    assert smoothed.shape == centered.shape == original.shape
    np.testing.assert_array_equal(data, original)
