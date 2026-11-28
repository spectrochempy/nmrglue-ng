import math

import numpy as np
import pytest

import nmrglue as ng


KINDS = ["median", "min", "max", "amin", "amax", "range", "avg", "dev"]


def _reduce(values, kind):
    if not values:
        return 0.
    if kind == "median":
        return sorted(values)[len(values) // 2]
    if kind in ("min", "max"):
        return (min if kind == "min" else max)(values)
    if kind in ("amin", "amax"):
        return (min if kind == "amin" else max)(values, key=abs)
    if kind == "range":
        return max(values) - min(values)
    mean = sum(values) / len(values)
    if kind == "avg":
        return mean
    return math.sqrt(sum((v - mean) ** 2 for v in values) / len(values))


def _expected_channel(data, cutoff, radius, kind):
    result = np.empty(data.shape)
    for y, x in np.ndindex(data.shape):
        values = [
            float(data[(y + dy) % data.shape[0], (x + dx) % data.shape[1]])
            for dy in range(-radius, radius + 1)
            for dx in range(-radius, radius + 1)
        ]
        result[y, x] = _reduce([v for v in values if v > cutoff], kind)
    return result


def _data(dtype):
    data = np.arange(-5, 7, dtype=float).reshape(3, 4).astype(dtype)
    if np.iscomplexobj(data):
        data.imag = -data.real[::-1] / 2
    return data[:, ::-1]


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("dtype", ["float32", "float64", "complex64", "complex128"])
@pytest.mark.parametrize("threshold,cutoff", [(True, 0.), (2.5, 2.5), (-2., -2.)])
@pytest.mark.parametrize("radius", [0, 1])
def test_thresholded_img_uses_only_selected_neighbors(kind, dtype, threshold, cutoff, radius):
    data = _data(dtype)
    original = data.copy()
    expected = _expected_channel(original.real, cutoff, radius, kind)
    if np.iscomplexobj(data):
        expected = expected + 1j * _expected_channel(original.imag, cutoff, radius, kind)

    header, actual = ng.pipe_proc.img(
        ng.pipe.create_empty_dic(), data, kind, dx=radius, dy=radius, thres=threshold
    )

    assert type(actual) is np.ndarray
    assert actual.dtype == original.dtype
    tolerance = 4e-6 if dtype in ("float32", "complex64") else 1e-12
    np.testing.assert_allclose(actual, expected, rtol=tolerance, atol=tolerance)
    np.testing.assert_array_equal(data, original)
    assert header["FDMIN"] == pytest.approx(expected.real.min(), abs=tolerance)
    assert header["FDMAX"] == pytest.approx(expected.real.max(), abs=tolerance)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("dtype", ["float32", "float64", "complex64", "complex128"])
def test_empty_selected_neighborhood_is_zero(kind, dtype):
    data = np.ones((3, 4), dtype=dtype)
    _, actual = ng.pipe_proc.img(
        ng.pipe.create_empty_dic(), data, kind, thres=1.
    )
    np.testing.assert_array_equal(actual, np.zeros_like(data))


@pytest.mark.parametrize("dtype", ["float32", "float64", "complex64", "complex128"])
@pytest.mark.parametrize("threshold,cutoff", [(True, 0.), (2.5, 2.5), (-2., -2.)])
def test_thresholded_convolution_uses_only_selected_components(dtype, threshold, cutoff):
    data = _data(dtype)
    original = data.copy()
    kernel = np.array([[0, 1, 2], [3, -2, 1], [0, 2, 0]])
    def channel_expected(channel):
        result = np.zeros(channel.shape)
        for y, x in np.ndindex(channel.shape):
            for ky, kx in np.ndindex(kernel.shape):
                value = channel[(y + 1 - ky) % channel.shape[0], (x + 1 - kx) % channel.shape[1]]
                if value > cutoff:
                    result[y, x] += value * kernel[ky, kx]
        return result
    expected = channel_expected(original.real)
    if np.iscomplexobj(data):
        expected = expected + 1j * channel_expected(original.imag)

    _, actual = ng.pipe_proc.img(
        ng.pipe.create_empty_dic(), data, "unused", conv=True, kern=kernel, thres=threshold
    )

    assert actual.dtype == data.dtype
    np.testing.assert_allclose(actual, expected, rtol=1e-6, atol=1e-6)
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("dtype", ["float32", "float64", "complex64", "complex128"])
def test_selecting_every_sample_matches_unthresholded_filter(kind, dtype):
    data = _data(dtype)
    _, expected = ng.pipe_proc.img(ng.pipe.create_empty_dic(), data.copy(), kind)
    _, actual = ng.pipe_proc.img(ng.pipe.create_empty_dic(), data, kind, thres=-100.)
    np.testing.assert_array_equal(actual, expected)


def test_thresholded_invalid_filter_preserves_input():
    data = _data("complex128")
    original = data.copy()
    with pytest.raises(ValueError, match="Invalid filter"):
        ng.pipe_proc.img(ng.pipe.create_empty_dic(), data, "unknown", thres=True)
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("dtype", ["complex64", "complex128"])
@pytest.mark.parametrize("real,imag", [(5., np.inf), (np.inf, 5.), (np.inf, np.inf),
                                      (5., -np.inf), (-np.inf, 5.)])
def test_thresholded_identity_convolution_keeps_nonfinite_channels_independent(dtype, real, imag):
    data = np.empty((1, 1), dtype=dtype)
    data.real = real
    data.imag = imag
    original = data.copy()
    expected = np.empty_like(data)
    expected.real = real if real > 0 else 0
    expected.imag = imag if imag > 0 else 0

    with np.errstate(invalid="raise"):
        _, actual = ng.pipe_proc.img(
            ng.pipe.create_empty_dic(), data, "unused", conv=True, kern=[[1]], thres=True
        )

    np.testing.assert_array_equal(actual.real, expected.real)
    np.testing.assert_array_equal(actual.imag, expected.imag)
    np.testing.assert_array_equal(data.real, original.real)
    np.testing.assert_array_equal(data.imag, original.imag)
