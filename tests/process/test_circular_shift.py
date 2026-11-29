"""Signed circular shifts; NMRPipe CS 13.0 Rev 2026.072.12.03 anchors."""

import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("dtype", ["int16", "float32", "float64", "complex64", "complex128"])
@pytest.mark.parametrize("shape", [(8,), (2, 8), (2, 3, 8)])
@pytest.mark.parametrize("points", [0, 0., -0.])
@pytest.mark.parametrize("function", [ng.proc_base.roll, ng.proc_base.cs])
def test_zero_shift_with_negation_preserves_all_samples(dtype, shape, points, function):
    storage = np.arange(2 * np.prod(shape), dtype=float).reshape(*shape[:-1], 16)
    if np.issubdtype(np.dtype(dtype), np.complexfloating):
        storage = storage + 1j * (storage + .5)
    data = storage.astype(dtype)[..., ::2]
    original = data.copy()
    result = function(data, pts=points, neg=True)
    np.testing.assert_array_equal(result, original)
    np.testing.assert_array_equal(data, original)
    assert result.dtype == data.dtype


@pytest.mark.parametrize("points,expected", [
    (0, [1, 2, 3, 4, 5, 6, 7, 8]),
    (2, [-7, -8, 1, 2, 3, 4, 5, 6]),
    (-2, [3, 4, 5, 6, 7, 8, -1, -2]),
])
@pytest.mark.parametrize("direction", ["rs", "ls"])
@pytest.mark.parametrize("frequency", [False, True])
@pytest.mark.parametrize("sw", [False, True])
@pytest.mark.parametrize("complex_data", [False, True])
def test_pipe_signed_circular_shift_matches_native_anchors(
        points, expected, direction, frequency, sw, complex_data):
    data = np.arange(1, 9, dtype="float32")
    if complex_data:
        data = (1 + 2j) * data
    data = np.stack((data, 3 * data))
    original = data.copy()
    udic = ng.fileiobase.create_blank_udic(2)
    for axis, size in enumerate(data.shape):
        udic[axis].update(size=size, obs=400., sw=8000., car=1800.,
                          complex=np.iscomplexobj(data), time=not frequency,
                          freq=frequency)
    header = ng.pipe.create_dic(udic)
    center = header["FDF2CENTER"]
    origin = header["FDF2ORIG"]
    requested = points if direction == "rs" else -points
    result_header, result = ng.pipe_proc.cs(header, data, direction, pts=requested,
                                          neg=True, sw=sw)
    reference = np.array(expected, dtype=data.dtype)
    if complex_data:
        reference *= 1 + 2j
    reference = np.stack((reference, 3 * reference))
    np.testing.assert_array_equal(result, reference)
    np.testing.assert_array_equal(data, original)
    assert result.dtype == data.dtype
    if sw and frequency:
        assert result_header["FDF2CENTER"] == center + points
        assert result_header["FDF2ORIG"] == pytest.approx(origin + 1000 * points)
    else:
        assert result_header["FDF2CENTER"] == center
        assert result_header["FDF2ORIG"] == origin
