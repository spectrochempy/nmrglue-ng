import numpy as np
import pytest

import nmrglue as ng


CASES = [
    ("tm", {"t1": 3., "t2": 2.}, 4., [3., 2., 0.], [0., .5, 1., 1., 1., 1., 0.]),
    ("tri", {"loc": 3., "lHi": .25, "rHi": .5}, 6., [3., .25, .5], [.25, .625, 1., .875, .75, .625, .5]),
]


@pytest.mark.parametrize("name,parameters,code,saved,weights", CASES)
@pytest.mark.parametrize("dtype", ["float32", "float64", "complex64", "complex128"])
def test_integer_valued_float_window_counts(name, parameters, code, saved, weights, dtype):
    data = np.ones(7, dtype=dtype)
    if np.iscomplexobj(data):
        data *= 1 - 2j
    original = data.copy()

    actual = getattr(ng.proc_base, name)(data, **parameters)

    np.testing.assert_allclose(actual, original * weights, rtol=1e-7, atol=1e-7)
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("name,parameters,code,saved,weights", CASES)
@pytest.mark.parametrize("generic", [False, True])
def test_saved_point_counts_survive_actual_pipe_header(tmp_path, name, parameters, code, saved, weights, generic):
    udic = ng.fileiobase.create_blank_udic(1)
    udic[0].update(size=7, complex=True, time=True, freq=False,
                   sw=1000., obs=400., car=2000., label="1H")
    dic = ng.pipe.create_dic(udic)
    dic["FDF2APODCODE"] = code
    dic["FDF2C1"] = 0.
    for i, value in enumerate(saved, 1):
        dic["FDF2APODQ" + str(i)] = value
    source = tmp_path / "window.fid"
    ng.pipe.write(str(source), dic, np.ones(7, dtype="complex64"))
    dic, data = ng.pipe.read(str(source))

    _, actual = (ng.pipe_proc.apod if generic else getattr(ng.pipe_proc, name))(
        dic, data, hdr=True
    )

    np.testing.assert_allclose(actual, weights, rtol=1e-7, atol=1e-7)


def test_default_trapezoid_is_unity():
    data = np.array([1., 2., 3.])
    np.testing.assert_array_equal(ng.proc_base.tm(data), data)


@pytest.mark.parametrize("name,parameters", [
    ("tm", {"t1": 2.5}),
    ("tm", {"t2": 2.5}),
    ("tri", {"loc": 2.5}),
])
def test_fractional_point_counts_are_rejected(name, parameters):
    data = np.arange(7, dtype=float)
    original = data.copy()
    with pytest.raises(ValueError, match="integer"):
        getattr(ng.proc_base, name)(data, **parameters)
    np.testing.assert_array_equal(data, original)
