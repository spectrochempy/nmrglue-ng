import math

import numpy as np
import pytest

import nmrglue as ng


L = math.log(2)
WINDOWS = [
    ("em", {"lb": L / math.pi}, [1, 0.5, 0.25, 0.125, 0.0625]),
    (
        "gm",
        {"g1": L / math.pi, "g2": math.sqrt(L) / (0.6 * math.pi), "g3": 0.5},
        [1 / 16, 1, 4, 4, 1],
    ),
    ("gmb", {"a": -L / 2, "b": L / 2}, [1, 1, 0.5, 0.125, 1 / 64]),
    ("jmod", {"e": L, "off": 0.5, "end": 0.5}, [1, 0.5, 0.25, 0.125, 0.0625]),
    (
        "sp",
        {"off": 0.25, "end": 0.75, "pow": 2},
        [0.5, (2 + math.sqrt(2)) / 4, 1, (2 + math.sqrt(2)) / 4, 0.5],
    ),
    ("tri", {"loc": 3, "lHi": 0.25, "rHi": 0.5}, [0.25, 0.625, 1, 0.75, 0.5]),
    ("tri", {"lHi": 0.25, "rHi": 0.5}, [0.25, 1, 5 / 6, 2 / 3, 0.5]),
    ("tm", {"t1": 0, "t2": 0}, [1] * 5),
]


def _signal(dtype, size=5, ndim=2):
    data = np.arange(1, 3 * size + 1, dtype=float).reshape(3, size).astype(dtype)
    if np.iscomplexobj(data):
        data.imag = -data.real[::-1]
    return data[0, ::-1] if ndim == 1 else data[::-1, ::-1]


def _tol(dtype):
    return (
        4e-6
        if np.dtype(dtype) in [np.dtype("float32"), np.dtype("complex64")]
        else 1e-12
    )


@pytest.mark.parametrize("name,parameters,weights", WINDOWS)
@pytest.mark.parametrize("dtype", ["float32", "float64", "complex64", "complex128", "int32"])
@pytest.mark.parametrize("ndim", [1, 2])
@pytest.mark.parametrize(
    "reverse,inverse", [(False, False), (True, False), (False, True), (True, True)]
)
def test_lowlevel_windows_have_known_weights(
    name, parameters, weights, dtype, ndim, reverse, inverse
):
    data = _signal(dtype, ndim=ndim)
    original = data.copy()
    window = np.array(weights)
    if reverse:
        window = window[::-1]
    if inverse:
        window = 1 / window
    actual = getattr(ng.proc_base, name)(data, rev=reverse, inv=inverse, **parameters)
    expected_dtype = np.dtype("float64") if dtype == "int32" else data.dtype
    assert actual.dtype == expected_dtype
    np.testing.assert_allclose(
        actual, original * window, rtol=_tol(dtype), atol=_tol(dtype)
    )
    np.testing.assert_array_equal(data, original)
    restored = getattr(ng.proc_base, name)(
        actual, rev=reverse, inv=not inverse, **parameters
    )
    np.testing.assert_allclose(restored, original, rtol=_tol(dtype), atol=_tol(dtype))


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("dtype", ["float32", "complex128", "int32"])
def test_trapezoid_ramps_and_plateau(dtype, reverse):
    data = _signal(dtype, size=7)
    weights = np.array([0, 0.5, 1, 1, 1, 1, 0])
    if reverse:
        weights = weights[::-1]
    np.testing.assert_allclose(
        ng.proc_base.tm(data, t1=3, t2=2, rev=reverse), data * weights
    )


PIPE_WINDOWS = [
    (
        "em",
        2,
        {"lb": 1000 * L / math.pi},
        [1000 * L / math.pi, 0, 0],
        [1, 0.5, 0.25, 0.125, 0.0625],
    ),
    (
        "gm",
        3,
        {
            "g1": 1000 * L / math.pi,
            "g2": 1000 * math.sqrt(L) / (0.6 * math.pi),
            "g3": 0.5,
        },
        [1000 * L / math.pi, 1000 * math.sqrt(L) / (0.6 * math.pi), 0.5],
        [1 / 16, 1, 4, 4, 1],
    ),
    (
        "gmb",
        7,
        {"lb": -500 * L / math.pi, "gb": 0.1},
        [-500 * L / math.pi, 0.1, 0],
        [1, 1, 0.5, 0.125, 1 / 64],
    ),
    (
        "jmod",
        8,
        {"off": 0.5, "j": 0, "lb": 1000 * L / math.pi},
        [0.5, 0, 1000 * L / math.pi],
        [1, 0.5, 0.25, 0.125, 0.0625],
    ),
    (
        "sp",
        1,
        {"off": 0.25, "end": 0.75, "pow": 2},
        [0.25, 0.75, 2],
        [0.5, (2 + math.sqrt(2)) / 4, 1, (2 + math.sqrt(2)) / 4, 0.5],
    ),
    (
        "tri",
        6,
        {"loc": 3, "lHi": 0.25, "rHi": 0.5},
        [3, 0.25, 0.5],
        [0.25, 0.625, 1, 0.75, 0.5],
    ),
    ("tm", 4, {"t1": 0, "t2": 0}, [0, 0, 0], [1] * 5),
]


def _header(axis=2):
    dic = ng.pipe.create_empty_dic()
    dic["FDDIMORDER"] = [axis, 1 if axis == 2 else 2, 3, 4]
    fn = "FDF" + str(axis)
    dic[fn + "SW"] = 1000.0
    return dic, fn


@pytest.mark.parametrize("name,code,parameters,stored,weights", PIPE_WINDOWS)
@pytest.mark.parametrize("dtype", ["float32", "complex64", "float64", "complex128"])
@pytest.mark.parametrize("inverse", [False, True])
@pytest.mark.parametrize("axis", [1, 2])
@pytest.mark.parametrize("from_header", [False, True])
def test_pipe_windows_scale_and_record_parameters(
    name, code, parameters, stored, weights, dtype, inverse, axis, from_header
):
    dic, fn = _header(axis)
    data = _signal(dtype)
    original = data.copy()
    c = 2.0
    args = dict(parameters, c=c)
    if from_header:
        dic[fn + "C1"] = c - 1
        for k, value in enumerate(stored, 1):
            dic[fn + "APODQ" + str(k)] = value
        args = {"hdr": True}
    window = np.array(weights)
    window[0] *= c
    if inverse:
        window = 1 / window
    header, actual = getattr(ng.pipe_proc, name)(dic, data, inv=inverse, **args)
    np.testing.assert_allclose(
        actual, original * window, rtol=_tol(dtype), atol=_tol(dtype)
    )
    assert actual.dtype == original.dtype
    assert header[fn + "APODCODE"] == code
    assert header[fn + "C1"] == c - 1
    np.testing.assert_allclose(
        [header[fn + "APODQ" + str(k)] for k in [1, 2, 3]], stored
    )
    assert header["FDMAX"] == pytest.approx(
        (original * window).real.max(), rel=_tol(dtype)
    )
    assert header["FDMIN"] == pytest.approx(
        (original * window).real.min(), rel=_tol(dtype)
    )


PARTIAL_WINDOWS = [
    ("em", {"lb": 1000 * L / math.pi}, [1, 0.5, 0.25, 0.125, 0.0625]),
    ("gm", {"g1": 1000 * L / math.pi, "g2": 0, "g3": 0}, [1, 2, 4, 8, 16]),
    ("gmb", {"lb": -500 * L / math.pi, "gb": 1 / 14}, [1, 1, 0.5, 0.125, 1 / 64]),
    (
        "jmod",
        {"off": 0.5, "j": 0, "lb": 1000 * L / math.pi},
        [1, 0.5, 0.25, 0.125, 0.0625],
    ),
    (
        "sp",
        {"off": 0.25, "end": 0.75, "pow": 2},
        [0.5, (2 + math.sqrt(2)) / 4, 1, (2 + math.sqrt(2)) / 4, 0.5],
    ),
    ("tri", {"loc": 3, "lHi": 0.25, "rHi": 0.5}, [0.25, 0.625, 1, 0.75, 0.5]),
    ("tm", {"t1": 0, "t2": 0}, [1] * 5),
]


@pytest.mark.parametrize("name,parameters,weights", PARTIAL_WINDOWS)
@pytest.mark.parametrize("keep_outside", [False, True])
@pytest.mark.parametrize("inverse", [False, True])
@pytest.mark.parametrize("dtype", ["float64", "complex128", "int32"])
@pytest.mark.parametrize("implicit_size", [False, True])
def test_partial_pipe_windows(
    name, parameters, weights, keep_outside, inverse, dtype, implicit_size
):
    dic, _ = _header()
    size = 6 if implicit_size else 7
    if name == "gmb":
        parameters = dict(parameters, gb=1 / (2 * size))
    data = _signal(dtype, size=size)
    original = data.copy()
    window = np.array(weights)
    if inverse:
        window = 1 / window
    expected_dtype = np.dtype("float64") if dtype == "int32" else data.dtype
    expected = (original.astype(expected_dtype) if keep_outside
                else np.zeros_like(original, dtype=expected_dtype))
    expected[..., 1:6] = original[..., 1:6] * window
    expected[..., 0] /= 2 if inverse else 0.5
    _, actual = getattr(ng.pipe_proc, name)(
        dic,
        data,
        start=2,
        size="default" if implicit_size else 5,
        one=keep_outside,
        inv=inverse,
        c=2,
        **parameters,
    )
    np.testing.assert_allclose(actual, expected, rtol=_tol(dtype), atol=_tol(dtype))


@pytest.mark.parametrize("name,code,parameters,stored,weights", PIPE_WINDOWS)
@pytest.mark.parametrize("inverse", [False, True])
def test_generic_apod_dispatch_preserves_literal_window(
    name, code, parameters, stored, weights, inverse
):
    data = _signal("complex128")
    original = data.copy()
    dic, fn = _header()
    window = np.array(weights)
    if inverse:
        window = 1 / window
    header, actual = ng.pipe_proc.apod(
        dic,
        data,
        qName=name.upper(),
        q1=stored[0],
        q2=stored[1],
        q3=stored[2],
        inv=inverse,
    )
    np.testing.assert_allclose(actual, original * window, rtol=1e-12, atol=1e-12)
    assert header[fn + "APODCODE"] == code
