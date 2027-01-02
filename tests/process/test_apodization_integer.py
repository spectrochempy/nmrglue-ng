import math

import numpy as np
import pytest

from nmrglue import pipe_proc, proc_base
from nmrglue.fileio import fileiobase, pipe


def test_integer_exponential_window():
    data = np.array([1000, 900, 800], dtype="int32")
    np.testing.assert_allclose(proc_base.em(data, lb=math.log(2) / math.pi),
                               [1000, 450, 200])


def test_integer_partial_pipe_window():
    udic = fileiobase.create_blank_udic(1)
    udic[0].update(size=4, sw=1000, time=True, freq=False, complex=False)
    data = np.array([5, 9, 7, 5], dtype="int32")
    _, actual = pipe_proc.em(pipe.create_dic(udic), data,
                             lb=1000 * math.log(2) / math.pi,
                             start=2, size=2, one=True)
    np.testing.assert_allclose(actual, [5, 9, 3.5, 5])


@pytest.mark.parametrize("dtype,value", [(np.int64, 2**53 + 1),
                                       (np.uint64, 2**64 - 1)])
def test_partial_window_preserves_wide_integer_samples_outside_slice(dtype, value):
    udic = fileiobase.create_blank_udic(1)
    udic[0].update(size=4, sw=1000, time=True, freq=False, complex=False)
    data = np.array([5, 9, 7, value], dtype=dtype)
    dic = pipe.create_dic(udic)
    params = dict(lb=1000 * math.log(2) / math.pi, start=2, size=2, one=True)
    if np.finfo(np.longdouble).nmant < 63:
        with pytest.raises(ValueError, match="exact precision"):
            pipe_proc.em(dic, data, **params)
    else:
        _, actual = pipe_proc.em(dic, data, **params)
        assert int(actual[-1]) == value
        np.testing.assert_array_equal(actual[:-1], [5, 9, 3.5])
    assert int(data[-1]) == value


def test_float64_apodization_accepts_exact_wide_integers(monkeypatch):
    monkeypatch.setattr(np, "longdouble", np.float64)
    data = np.array([-(2**63), 2**53 + 2], dtype="int64")

    result = proc_base.em(data)

    assert [int(value) for value in result] == data.tolist()


def test_partial_window_can_zero_unrepresentable_samples(monkeypatch):
    monkeypatch.setattr(np, "longdouble", np.float64)
    udic = fileiobase.create_blank_udic(1)
    udic[0].update(size=4, sw=1000, time=True, freq=False, complex=False)
    data = np.array([-(2**63) + 1, 9, 7, 2**53 + 1], dtype="int64")
    dic = pipe.create_dic(udic)

    _, actual = pipe_proc.em(dic, data, lb=1000 * math.log(2) / math.pi,
                             start=2, size=2, one=False)

    np.testing.assert_array_equal(actual, [0, 9, 3.5, 0])
    assert int(data[-1]) == 2**53 + 1


@pytest.mark.parametrize("one", [False, True])
def test_partial_window_keeps_integer_masks(one):
    udic = fileiobase.create_blank_udic(1)
    udic[0].update(size=4, sw=1000, time=True, freq=False, complex=False)
    data = np.ma.array([5, 9, 700, 5], mask=[False, False, True, False], dtype="int32")
    dic = pipe.create_dic(udic)

    updated, actual = pipe_proc.em(dic, data, start=2, size=2, one=one)

    assert np.ma.isMaskedArray(actual)
    np.testing.assert_array_equal(actual.mask, data.mask)
    np.testing.assert_array_equal(actual.filled(0), [5 if one else 0, 9, 0, 5 if one else 0])
    assert updated["FDMAX"] == 9.0


def test_apodization_precision_check_ignores_masked_values(monkeypatch):
    monkeypatch.setattr(np, "longdouble", np.float64)
    data = np.ma.array([9, 2**64 - 1, 7], mask=[False, True, False], dtype="uint64")

    result = proc_base.em(data)

    np.testing.assert_array_equal(result.mask, data.mask)
    np.testing.assert_array_equal(result.compressed(), [9, 7])


def test_zero_weight_does_not_require_an_exact_integer_sample(monkeypatch):
    monkeypatch.setattr(np, "longdouble", np.float64)
    data = np.array([3, 2**53 + 1, 7, 5], dtype="uint64")
    udic = fileiobase.create_blank_udic(1)
    udic[0].update(size=4, sw=1000, time=True, freq=False, complex=False)

    _, result = pipe_proc.tm(pipe.create_dic(udic), data,
                             start=2, size=2, one=False, t1=2)

    np.testing.assert_array_equal(result, [0, 0, 7, 0])
    np.testing.assert_array_equal(proc_base.tm(data[1:3], t1=2), [0, 7])


def test_inverse_trapezoid_does_not_remove_existing_mask():
    data = np.ma.array([1, 0, 7, 10000000], mask=[False, False, False, True],
                       dtype="uint64")
    udic = fileiobase.create_blank_udic(1)
    udic[0].update(size=4, sw=1000, time=True, freq=False, complex=False)

    with np.errstate(divide="ignore", invalid="ignore"):
        dic, result = pipe_proc.tm(pipe.create_dic(udic), data,
                                   start=2, size=2, one=True, inv=True, t1=2)

    assert np.ma.isMaskedArray(result)
    np.testing.assert_array_equal(result.mask, [False, False, False, True])
    assert dic["FDMAX"] == 7


@pytest.mark.parametrize("parameters", [{}, {"start": 2, "size": 1, "one": True},
                                        {"start": 1, "size": 2, "one": True}])
def test_zero_first_point_scale_does_not_require_exact_sample(monkeypatch, parameters):
    monkeypatch.setattr(np, "longdouble", np.float64)
    data = np.array([2**53 + 1, 2, 3], dtype="int64")
    udic = fileiobase.create_blank_udic(1)
    udic[0].update(size=3, sw=1000, time=True, freq=False, complex=False)

    dic, result = pipe_proc.em(pipe.create_dic(udic), data, c=0.0, **parameters)

    np.testing.assert_array_equal(result, [0, 2, 3])
    assert dic["FDMAX"] == 3
    assert int(data[0]) == 2**53 + 1
