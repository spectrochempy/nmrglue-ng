"""Pipeline baseline and solvent contracts with scalar numerical oracles.

CBF uses the documented slice and historical trailing-percentage conventions.
SOL subtracts a normalized zero-extended low-pass convolution after `head`;
only the implemented low mode is qualified, not NMRPipe's complete SOL.
"""
from copy import deepcopy
import math

import numpy as np
import pytest

import nmrglue as ng


def _input(ndim, complex_data, strided=False):
    storage = (np.arange(64, dtype='float64').reshape(4, 16) ** 2 / 16) - 20
    if complex_data:
        storage = storage + 1j * (3 - storage / 4)
    data = storage[:, ::2] if strided else storage[:, :8].copy()
    if ndim == 1:
        data = data[0]
    udic = ng.fileiobase.create_blank_udic(ndim)
    for axis in range(ndim):
        udic[axis].update(size=data.shape[axis], complex=complex_data)
    return ng.pipe.create_dic(udic), data


def _assert_header(header, old, expected):
    changed = {'FDMIN', 'FDMAX', 'FDDISPMIN', 'FDDISPMAX', 'FDSCALEFLAG'}
    for key, value in old.items():
        if key not in changed:
            assert header[key] == value
    assert header['FDMIN'] == pytest.approx(expected.real.min())
    assert header['FDMAX'] == pytest.approx(expected.real.max())
    assert header['FDDISPMIN'] == header['FDMIN']
    assert header['FDDISPMAX'] == header['FDMAX']
    assert header['FDSCALEFLAG'] == 1.


@pytest.mark.parametrize('ndim', [1, 2])
@pytest.mark.parametrize('complex_data', [False, True])
@pytest.mark.parametrize('region', [slice(1, 6, 2), slice(None, None, -2), slice(None)])
@pytest.mark.parametrize('apply', [slice(None), slice(1, 3), slice(None, None, -2)])
def test_explicit_constant_baseline_uses_calculation_region_and_selected_traces(
        ndim, complex_data, region, apply):
    header, data = _input(ndim, complex_data)
    old = deepcopy(header)
    original = data.copy()
    expected = original.copy()
    selected_rows = list(range(4)[apply]) if ndim == 2 else [0]
    for row in selected_rows:
        source = original[row] if ndim == 2 else original
        output = expected[row] if ndim == 2 else expected
        samples = [source[index] for index in range(8)[region]]
        correction = sum(samples) / len(samples)
        for point in range(8):
            output[point] -= correction
    returned, actual = ng.pipe_proc.cbf(header, data, reg=region, slice=apply)
    assert returned is header
    np.testing.assert_allclose(actual, expected, rtol=1e-14, atol=1e-13)
    _assert_header(header, old, expected)


@pytest.mark.parametrize('ndim', [1, 2])
@pytest.mark.parametrize('complex_data', [False, True])
@pytest.mark.parametrize('percentage,indices', [(0., [7]), (25., [5, 6, 7]), (100., list(range(8)))])
@pytest.mark.parametrize('apply', [slice(None), slice(1, 3), slice(None, None, -2)])
def test_percentage_baseline_retains_trailing_sample_convention(
        ndim, complex_data, percentage, indices, apply):
    header, data = _input(ndim, complex_data)
    old = deepcopy(header)
    original = data.copy()
    expected = original.copy()
    selected_rows = list(range(4)[apply]) if ndim == 2 else [0]
    for row in selected_rows:
        source = original[row] if ndim == 2 else original
        output = expected[row] if ndim == 2 else expected
        correction = sum(source[index] for index in indices) / len(indices)
        for point in range(8):
            output[point] -= correction
    returned, actual = ng.pipe_proc.cbf(header, data, last=percentage, slice=apply)
    assert returned is header
    np.testing.assert_allclose(actual, expected, rtol=1e-14, atol=1e-13)
    _assert_header(header, old, expected)


@pytest.mark.parametrize('ndim', [1, 2])
@pytest.mark.parametrize('complex_data', [False, True])
@pytest.mark.parametrize('strided', [False, True])
@pytest.mark.parametrize('shape', [1, 2, 3])
@pytest.mark.parametrize('radius', [1, 3, 8])
@pytest.mark.parametrize('head', [0, 3, 7])
def test_solvent_wrapper_preserves_head_and_filters_each_trace_independently(
        ndim, complex_data, strided, shape, radius, head):
    header, data = _input(ndim, complex_data, strided)
    old = deepcopy(header)
    original = data.copy()
    expected = original.copy()
    weights = [1.] * (2 * radius + 1) if shape == 1 else [
        math.cos(math.pi * (index / (2 * radius) - .5)) ** (shape - 1)
        for index in range(2 * radius + 1)]
    for trace in np.ndindex(data.shape[:-1]):
        for point in range(head, 8):
            convolution = sum(weight * original[trace + (point + radius - index,)]
                              for index, weight in enumerate(weights)
                              if head <= point + radius - index < 8)
            expected[trace + (point,)] -= convolution / sum(weights)
    returned, actual = ng.pipe_proc.sol(header, data, fl=radius, fs=shape, head=head)
    assert returned is header
    assert actual is data
    assert actual.shape == original.shape
    assert actual.dtype == original.dtype
    np.testing.assert_allclose(actual, expected, rtol=3e-14, atol=2e-12)
    np.testing.assert_array_equal(actual[..., :head], original[..., :head])
    _assert_header(header, old, expected)


@pytest.mark.parametrize('shape', [0, 4])
def test_solvent_invalid_shape_does_not_modify_input_or_header(shape):
    header, data = _input(2, True)
    old, original = deepcopy(header), data.copy()
    with pytest.raises(ValueError, match='fs must be 1, 2 or 3'):
        ng.pipe_proc.sol(header, data, fs=shape)
    assert header == old
    np.testing.assert_array_equal(data, original)
