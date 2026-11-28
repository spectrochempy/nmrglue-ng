import numpy as np
import pytest

from nmrglue.analysis import segmentation as seg


MODES = ["connected", "nconnected", "downward", "upward"]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("dtype", ["float32", "float64"])
@pytest.mark.parametrize("ndim", [1, 2])
@pytest.mark.parametrize("diagonal", [False, True])
@pytest.mark.parametrize("seed_value", ["threshold", "nan"])
def test_seed_must_satisfy_the_strict_threshold(mode, dtype, ndim, diagonal, seed_value):
    data = np.zeros((3,) * ndim, dtype=dtype)
    seed = (1,) * ndim
    neighbor = seed[:-1] + (2,)
    positive = mode in ("connected", "downward")
    threshold = 1. if positive else -1.
    data[seed] = threshold if seed_value == "threshold" else np.nan
    data[neighbor] = 2. if positive else -2.
    original = data.copy()

    actual = getattr(seg, "find_" + mode)(data, seed, threshold, diag=diagonal)

    assert actual == []
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("dtype", ["float32", "float64"])
@pytest.mark.parametrize("ndim", [1, 2])
@pytest.mark.parametrize("diagonal", [False, True])
def test_seed_just_past_threshold_remains_eligible(mode, dtype, ndim, diagonal):
    data = np.zeros((3,) * ndim, dtype=dtype)
    seed = (1,) * ndim
    neighbor = seed[:-1] + (2,)
    positive = mode in ("connected", "downward")
    threshold = 1. if positive else -1.
    value = np.nextafter(np.dtype(dtype).type(1.), np.dtype(dtype).type(2.))
    data[seed] = value if positive else -value
    data[neighbor] = 2. if positive else -2.

    actual = getattr(seg, "find_" + mode)(data, seed, threshold, diag=diagonal)

    expected = {seed, neighbor} if mode in ("connected", "nconnected") else {seed}
    assert set(actual) == expected


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("threshold_kind", ["nan", "infinite"])
def test_nonfinite_thresholds_do_not_admit_an_ineligible_seed(mode, threshold_kind):
    positive = mode in ("connected", "downward")
    sign = 1. if positive else -1.
    data = sign * np.array([0., 2., 3., 0.])
    threshold = np.nan if threshold_kind == "nan" else sign * np.inf
    if threshold_kind == "infinite":
        data[1] = threshold
    original = data.copy()

    assert getattr(seg, "find_" + mode)(data, (1,), threshold) == []
    assert getattr(seg, "find_all_" + mode)(data, threshold) == []
    np.testing.assert_array_equal(data, original)
