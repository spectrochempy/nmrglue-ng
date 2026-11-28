import math

import numpy as np
import pytest

import nmrglue as ng


L = math.log(2)
WINDOWS = [
    (1, [0.25, 0.75, 2], [0.5, (2 + math.sqrt(2)) / 4, 1, (2 + math.sqrt(2)) / 4, 0.5]),
    (2, [1000 * L / math.pi, 0, 0], [1, 0.5, 0.25, 0.125, 0.0625]),
    (3, [1000 * L / math.pi, 1000 * math.sqrt(L) / (0.6 * math.pi), 0.5], [1 / 16, 1, 4, 4, 1]),
    (4, [0, 0, 0], [1] * 5),
    (6, [3, 0.25, 0.5], [0.25, 0.625, 1, 0.75, 0.5]),
    (7, [-500 * L / math.pi, 0.1, 0], [1, 1, 0.5, 0.125, 1 / 64]),
    (8, [0.5, 0, 1000 * L / math.pi], [1, 0.5, 0.25, 0.125, 0.0625]),
]


@pytest.mark.parametrize("code,parameters,weights", WINDOWS)
@pytest.mark.parametrize("code_type", [int, float])
@pytest.mark.parametrize("axis", [1, 2])
@pytest.mark.parametrize("dtype", ["float32", "float64", "complex64", "complex128"])
@pytest.mark.parametrize("inverse", [False, True])
def test_generic_apod_uses_saved_header_parameters(code, parameters, weights, code_type, axis, dtype, inverse):
    data = np.arange(1, 11, dtype=float).reshape(2, 5).astype(dtype)
    if np.iscomplexobj(data):
        data.imag = -data.real
    original = data.copy()
    dic = ng.pipe.create_empty_dic()
    dic["FDDIMORDER"] = [axis, 3 - axis, 3, 4]
    fn = "FDF" + str(axis)
    dic[fn + "SW"] = 1000.
    dic[fn + "APODCODE"] = code_type(code)
    dic[fn + "C1"] = 1.
    for i, value in enumerate(parameters, 1):
        dic[fn + "APODQ" + str(i)] = value
    window = np.array(weights)
    window[0] *= 2
    if inverse:
        window = 1 / window

    header, actual = ng.pipe_proc.apod(dic, data, hdr=True, inv=inverse)

    tolerance = 5e-6 if np.dtype(dtype).itemsize <= 8 and dtype != "float64" else 1e-12
    np.testing.assert_allclose(actual, original * window, rtol=tolerance, atol=tolerance)
    assert actual.dtype == original.dtype
    assert header[fn + "APODCODE"] == code
    assert header[fn + "C1"] == 1.
    np.testing.assert_allclose([header[fn + "APODQ" + str(i)] for i in (1, 2, 3)], parameters)


@pytest.mark.parametrize("code", [-1, 0, 2.5, 5, 9, np.nan])
def test_invalid_saved_window_code_is_rejected_without_mutation(code):
    dic = ng.pipe.create_empty_dic()
    dic["FDF2APODCODE"] = code
    dic["FDF2APODQ1"] = 0.25
    dic["FDF2APODQ2"] = 0.75
    dic["FDF2APODQ3"] = 2
    original = dict(dic)
    data = np.arange(5, dtype=float)
    expected = data.copy()
    with pytest.raises(ValueError, match="qName"):
        ng.pipe_proc.apod(dic, data, hdr=True)
    assert dic == original
    np.testing.assert_array_equal(data, expected)
