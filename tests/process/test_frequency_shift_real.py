import warnings

import numpy as np
import pytest

from nmrglue.process import proc_base


@pytest.mark.parametrize("shift, sign", [(proc_base.fsh, -1), (proc_base.fsh2, 1)])
@pytest.mark.parametrize("dtype", [np.float32, np.float64, np.int32,
                                  np.complex64, np.complex128])
@pytest.mark.parametrize("size", [5, 8])
@pytest.mark.parametrize("points", [0., 1., -2., .375, -1.25])
@pytest.mark.parametrize("ndim", [1, 2])
def test_frequency_shift_matches_explicit_dft(shift, sign, dtype, size, points, ndim):
    data = (np.arange(4 * size).reshape(2, 2 * size) % 7 - 3).astype(dtype)
    if np.iscomplexobj(data):
        data += 1j * np.arange(4 * size).reshape(data.shape) / 5
    data = data[:, ::2]
    if ndim == 1:
        data = data[0]
    original = data.copy()
    grid = np.arange(size)
    kernel = np.exp(sign * 2j * np.pi * np.outer(grid, grid) / size)
    time = np.roll(data, -(size // 2), axis=-1) @ kernel.conj() / size
    phased = time * np.exp(sign * 2j * np.pi * points * grid / size)
    expected = np.roll(phased @ kernel, size // 2, axis=-1)

    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter("always")
        actual = shift(data, points)

    assert not any(w.category.__name__ == "ComplexWarning" for w in recorded)
    assert actual.dtype == np.result_type(data.dtype, np.complex64)
    np.testing.assert_array_equal(data, original)
    np.testing.assert_allclose(actual, expected, rtol=3e-6, atol=3e-6)
    np.testing.assert_allclose(np.sum(np.abs(actual) ** 2, axis=-1),
                               np.sum(np.abs(data.astype(complex)) ** 2, axis=-1),
                               rtol=3e-6, atol=3e-6)
    np.testing.assert_allclose(shift(actual, -points), data, rtol=3e-6, atol=3e-6)
    if points.is_integer():
        np.testing.assert_allclose(actual, np.roll(data, -int(points), axis=-1),
                                   rtol=3e-6, atol=3e-6)
