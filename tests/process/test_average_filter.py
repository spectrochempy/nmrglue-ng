import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize('dtype', [np.int32, np.float32, np.float64, np.complex64, np.complex128])
def test_average_callback_is_arithmetic_mean(dtype):
    data = np.array([1, 2, 4], dtype=dtype)
    expected = 7 / 3
    if np.iscomplexobj(data):
        data += np.array([0, 2, 4]) * 1j
        expected += 2j
    np.testing.assert_allclose(ng.proc_base.avg_flt(data), expected, rtol=1e-7)


@pytest.mark.parametrize('dtype', [np.complex64, np.complex128])
@pytest.mark.parametrize('shape', [(1, 1), (1, 3), (3, 3)])
def test_complex_average_filter_has_independent_channels(dtype, shape):
    data = np.arange(9).reshape(3, 3).astype(dtype)
    data.imag = np.array([[1, 1, 1], [1, 10, 1], [1, 1, 1]])
    data = data.T
    original = data.copy()
    if shape == (1, 1):
        expected = original
    elif shape == (3, 3):
        expected = np.full((3, 3), 4 + 2j)
    else:
        expected = (np.roll(original, 1, axis=-1) + original + np.roll(original, -1, axis=-1)) / 3
    result = ng.proc_base.filter_avg(data, s=shape, m='wrap')
    np.testing.assert_allclose(result, expected, rtol=1e-7, atol=1e-7)


@pytest.mark.parametrize('dtype', [np.complex64, np.complex128])
def test_average_constant_boundary_counts_only_four_nonzero_values(dtype):
    data = np.full((2, 2), 1 + 2j, dtype=dtype)
    result = ng.proc_base.filter_avg(data, s=(3, 3), m='constant', c=0)
    np.testing.assert_allclose(result, np.full((2, 2), (4 + 8j) / 9), rtol=1e-7)


def test_pipe_average_filter_updates_extrema():
    data = np.arange(9).reshape(3, 3).astype(np.complex64)
    data.imag = 2
    header, result = ng.pipe_proc.img(ng.pipe.create_empty_dic(), data, 'avg', dx=1, dy=1)
    np.testing.assert_allclose(result, np.full((3, 3), 4 + 2j), rtol=1e-7)
    assert header['FDMIN'] == 4
    assert header['FDMAX'] == 4
