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
