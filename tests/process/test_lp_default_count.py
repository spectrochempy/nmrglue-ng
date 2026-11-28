import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("method", ["svd", "qr", "cholesky", "tls"])
@pytest.mark.parametrize("mode", ["f", "b", "fb"])
@pytest.mark.parametrize("append", ["before", "after"])
@pytest.mark.parametrize("ndim", [1, 2])
@pytest.mark.parametrize("dtype", ["complex64", "complex128"])
def test_default_prediction_count_follows_append_location(method, mode, append, ndim, dtype):
    pole = 0.9 + 0.1j
    data = ((1.5 - 0.3j) * pole ** np.arange(16)).astype(dtype)
    size = 32 if append == "after" else 16
    expected = (1.5 - 0.3j) * pole ** np.arange(size)
    if ndim == 2:
        data = np.stack([data, -0.5j * data])
        expected = np.stack([expected, -0.5j * expected])
    if append == "before":
        data[..., 0] = 0
    original = data.copy()
    dic = ng.pipe.create_empty_dic()
    dic["FDF2QUADFLAG"] = 0
    dic["FDF2SW"] = 1000.0
    dic["FDF2OBS"] = 400.0
    dic["FDF2CAR"] = 5.0

    header, actual = ng.pipe_proc.lp(
        dic, data, ord=1, mode=mode, append=append, method=method
    )

    assert actual.shape == expected.shape
    assert actual.dtype == data.dtype
    tolerance = 3e-5 if dtype == "complex64" else 1e-11
    np.testing.assert_allclose(actual, expected, rtol=tolerance, atol=tolerance)
    np.testing.assert_array_equal(data, original)
    assert header["FDSIZE"] == size
    assert header["FDF2TDSIZE"] == size
    assert header["FDF2APOD"] == size
    assert header["FDF2CENTER"] == size / 2 + 1
    assert header["FDF2ORIG"] == 2000 - 1000 * (size / 2 - 1) / size
