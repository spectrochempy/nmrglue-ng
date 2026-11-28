import math

import numpy as np
import pytest

import nmrglue as ng


_FILTERS = ['median', 'min', 'max', 'percentile', 'rank', 'amin', 'amax',
            'range', 'avg', 'dev', 'sum', 'generic', 'conv', 'corr']


def _data(dtype, ndim=2):
    values = np.array([[1, -3, 5, -7, 11], [-13, 17, -19, 23, -29],
                       [31, -37, 41, -43, 47]], dtype=dtype)
    if np.iscomplexobj(values):
        values.imag = values.real[::-1, ::-1] / 2
    return values[0, ::-1] if ndim == 1 else values[:, ::-1]


def _kernel(ndim):
    return np.array([1., 2., 0.]) if ndim == 1 else np.array([[0., 1., 0.], [0., 2., 0.], [0., 0., 0.]])


def _reduce(samples, kind, ndim):
    ordered = sorted(samples)
    mean = sum(samples) / len(samples)
    if kind in ['median', 'percentile']:
        return ordered[len(samples) // 2]
    if kind == 'min':
        return ordered[0]
    if kind == 'max':
        return ordered[-1]
    if kind == 'rank':
        return ordered[1]
    if kind == 'amin':
        return min(samples, key=abs)
    if kind == 'amax':
        return max(samples, key=abs)
    if kind == 'range':
        return ordered[-1] - ordered[0]
    if kind == 'avg':
        return mean
    if kind == 'dev':
        return math.sqrt(sum((x - mean) ** 2 for x in samples) / len(samples))
    if kind == 'sum':
        return sum(samples)
    if kind == 'generic':
        return mean + max(samples)
    weights = _kernel(ndim).ravel()
    if kind == 'conv':
        weights = weights[::-1]
    return sum(value * weight for value, weight in zip(samples, weights))


def _expected_channel(channel, kind, mode, constant):
    modes = {'wrap': 'wrap', 'constant': 'constant', 'nearest': 'edge', 'reflect': 'symmetric'}
    kwargs = {'constant_values': constant} if mode == 'constant' else {}
    padded = np.pad(channel.astype(float), 1, mode=modes[mode], **kwargs)
    out = np.empty(channel.shape)
    for index in np.ndindex(channel.shape):
        window = tuple(slice(i, i + 3) for i in index)
        out[index] = _reduce(list(padded[window].ravel()), kind, channel.ndim)
    return out


def _expected(data, kind, mode='wrap', constant=-2.):
    out = _expected_channel(data.real, kind, mode, constant)
    if np.iscomplexobj(data):
        out = out + 1j * _expected_channel(data.imag, kind, mode, constant)
    return out


def _call(kind, data, mode, constant):
    if kind in ['conv', 'corr']:
        return getattr(ng.proc_base, kind)(data, kern=_kernel(data.ndim), m=mode, c=constant)
    args = {'percentile': (50,), 'rank': (1,),
            'generic': (lambda values: sum(values) / len(values) + max(values),)}.get(kind, ())
    return getattr(ng.proc_base, 'filter_' + kind)(data, *args, s=(3,) * data.ndim,
                                                 m=mode, c=constant)


@pytest.mark.parametrize('kind', _FILTERS)
@pytest.mark.parametrize('dtype', [np.float32, np.float64, np.complex64, np.complex128])
@pytest.mark.parametrize('ndim', [1, 2])
@pytest.mark.parametrize('mode', ['wrap', 'constant', 'nearest', 'reflect'])
def test_filter_channels_match_finite_neighborhoods(kind, dtype, ndim, mode):
    data = _data(dtype, ndim)
    expected = _expected(data, kind, mode)
    actual = _call(kind, data, mode, -2.)
    assert actual.shape == expected.shape
    assert actual.dtype == np.dtype(dtype)
    tol = 3e-6 if np.dtype(dtype) in [np.dtype('float32'), np.dtype('complex64')] else 1e-12
    np.testing.assert_allclose(actual, expected, rtol=tol, atol=tol)


@pytest.mark.parametrize('operation', ['abs', 'sign', 'neg_imag'])
@pytest.mark.parametrize('dtype', [np.float32, np.float64, np.complex64, np.complex128])
@pytest.mark.parametrize('ndim', [1, 2])
def test_channelwise_utilities_accept_a_missing_imaginary_channel(operation, dtype, ndim):
    data = _data(dtype, ndim)
    if operation == 'neg_imag':
        expected = data.conj()
    elif operation == 'abs':
        expected = np.abs(data.real)
        if np.iscomplexobj(data):
            expected = expected + 1j * np.abs(data.imag)
    else:
        expected = np.where(data.real > 0, 1., -1.)
        if np.iscomplexobj(data):
            expected = expected + 1j * np.where(data.imag > 0, 1., -1.)
    actual = getattr(ng.proc_base, operation)(data)
    assert actual.dtype == np.dtype(dtype)
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.parametrize('kind', ['median', 'min', 'max', 'amin', 'amax', 'range', 'avg', 'dev'])
@pytest.mark.parametrize('dtype', [np.float32, np.float64, np.complex64, np.complex128])
def test_pipe_image_filter_matches_neighborhood_oracle(kind, dtype):
    data = _data(dtype)
    expected = _expected(data, kind)
    header, actual = ng.pipe_proc.img(ng.pipe.create_empty_dic(), data, kind, dx=1, dy=1)
    np.testing.assert_allclose(actual, expected, rtol=3e-6, atol=3e-6)
    assert header['FDMIN'] == pytest.approx(expected.real.min(), rel=3e-6)
    assert header['FDMAX'] == pytest.approx(expected.real.max(), rel=3e-6)


@pytest.mark.parametrize('dtype', [np.float32, np.float64, np.complex64, np.complex128])
def test_pipe_image_convolution_matches_weighted_neighbors(dtype):
    data = _data(dtype)
    expected = _expected(data, 'conv')
    _, actual = ng.pipe_proc.img(ng.pipe.create_empty_dic(), data, 'median',
                               kern=_kernel(2), conv=True)
    np.testing.assert_allclose(actual, expected, rtol=3e-6, atol=3e-6)


@pytest.mark.parametrize('dtype', [np.float32, np.float64, np.complex64, np.complex128])
def test_unknown_image_filter_is_rejected_without_mutation(dtype):
    data = _data(dtype)
    original = data.copy()
    with pytest.raises(ValueError, match='Invalid filter'):
        ng.pipe_proc.img(ng.pipe.create_empty_dic(), data, 'unknown', dx=1, dy=1)
    np.testing.assert_array_equal(data, original)
