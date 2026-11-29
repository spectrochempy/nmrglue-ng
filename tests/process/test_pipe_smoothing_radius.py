"""Validate wrapper radii without changing the historical edge convention."""

import copy

import numpy as np
import pytest

from nmrglue.process import pipe_proc


@pytest.mark.parametrize("size,radius", [(1, 0), (1, 1), (3, 1), (5, 3), (5, 5),
                                        (8, 4), (8, 7), (8, 8)])
@pytest.mark.parametrize("dtype", ["float32", "float64", "complex64", "complex128"])
@pytest.mark.parametrize("ndim", [1, 3])
@pytest.mark.parametrize("center", [False, True])
def test_valid_radius_preserves_historical_smoothing(size, radius, dtype, ndim, center):
    shape = (2,) * (ndim - 1) + (size * 2,)
    storage = (np.arange(np.prod(shape)).reshape(shape) % 17 - 7).astype(dtype)
    if np.iscomplexobj(storage):
        storage += 1j * storage[..., ::-1]
    data = storage[..., ::2]
    original = data.copy()
    values = []
    for j in range(size):
        if j < radius:
            value = original[..., :radius+j].sum(axis=-1) / (radius+1+j)
        else:
            value = original[..., max(0, j-radius):min(size, j+radius+1)].mean(axis=-1)
        values.append(value)
    smoothed = np.stack(values, axis=-1).astype(dtype)
    expected = original-smoothed if center else smoothed
    header = {"unrelated": 12.}
    returned, result = pipe_proc.smo(header, data, n=np.int64(radius), center=center)
    np.testing.assert_allclose(result, expected, rtol=3e-7, atol=2e-6)
    np.testing.assert_array_equal(data, original)
    assert result.shape == data.shape
    assert result.dtype == data.dtype
    assert returned is header
    assert header == {"unrelated": 12., "FDMAX": float(expected.max().real),
                      "FDMIN": float(expected.min().real),
                      "FDDISPMAX": float(expected.max().real),
                      "FDDISPMIN": float(expected.min().real), "FDSCALEFLAG": 1.}


@pytest.mark.parametrize("radius,error", [(9, ValueError), (12, ValueError),
                                         (10**30, ValueError), (-1, ValueError),
                                         (1., TypeError), (1.5, TypeError),
                                         (np.nan, TypeError), ("2", TypeError),
                                         (None, TypeError)])
@pytest.mark.parametrize("center", [False, True])
def test_invalid_radius_is_rejected_before_smoothing(radius, error, center, monkeypatch):
    data = np.arange(8., dtype=np.float32)
    original = data.copy()
    header = {"FDMAX": 100., "FDMIN": -2., "nested": {"value": 1}}
    before = copy.deepcopy(header)

    def unexpected_smoothing(*args, **kwargs):
        pytest.fail("invalid radius reached numerical smoothing")

    monkeypatch.setattr(pipe_proc.p, "smo", unexpected_smoothing)
    with pytest.raises(error, match="smoothing radius"):
        pipe_proc.smo(header, data, n=radius, center=center)
    assert header == before
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("radius", [9, 12, 10**30])
def test_oversized_radius_raises_value_error_instead_of_index_error(radius):
    data = np.arange(8., dtype=float)
    with pytest.raises(ValueError, match="smoothing radius"):
        pipe_proc.smo({}, data, n=radius)


@pytest.mark.parametrize("radius", [0, 2, 8])
@pytest.mark.parametrize("dtype", ["int32", "int64"])
def test_zero_dimensional_integer_radius_remains_accepted(radius, dtype):
    data = np.arange(8., dtype=float)
    scalar_header, scalar_result = pipe_proc.smo({}, data, n=radius)
    array_header, array_result = pipe_proc.smo({}, data, n=np.array(radius, dtype=dtype))
    np.testing.assert_array_equal(array_result, scalar_result)
    assert array_header == scalar_header
