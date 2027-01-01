"""Contract checks for the automatic selector and its hand-off to B1."""

import numpy as np
import pytest

from nmrglue import proc_bl


@pytest.fixture
def trace():
    x = np.linspace(-1, 1, 513)
    background = 0.1 + 0.2 * x
    peaks = 0.25 * np.maximum(0, 1 - abs(x + 0.4) / 0.15)
    peaks -= 0.2 * np.maximum(0, 1 - abs(x - 0.4) / 0.12)
    return background + peaks + np.random.default_rng(42).normal(0, 0.009, x.size)


def test_returned_mask_replays_b1_without_mutation(trace):
    data = np.column_stack((trace, trace)).astype(np.float32).ravel()[::2]
    data.setflags(write=False)
    excluded = np.zeros(data.shape, dtype=bool)
    excluded[:30] = True
    excluded[228:285] = True
    excluded.setflags(write=False)
    before = data.copy()
    excluded_before = excluded.copy()
    corrected, baseline, mask = proc_bl.poly_fd_auto(
        data, degree=1, window=19, exclude_mask=excluded,
    )
    assert corrected.dtype == baseline.dtype == np.float64
    assert mask.dtype == bool
    assert corrected.shape == baseline.shape == mask.shape == data.shape
    assert 0 < np.count_nonzero(mask) < data.size
    assert not mask[excluded].any()
    assert not np.shares_memory(data, corrected)
    assert not np.shares_memory(excluded, mask)
    np.testing.assert_array_equal(data, before)
    np.testing.assert_array_equal(excluded, excluded_before)
    fixed = proc_bl.poly_fd(data, degree=1, baseline_mask=mask, return_baseline=True)
    np.testing.assert_array_equal(corrected, fixed[0])
    np.testing.assert_array_equal(baseline, fixed[1])


def test_exclusions_do_not_affect_selection_or_noise(trace):
    excluded = np.zeros(trace.shape, dtype=bool)
    excluded[223:292] = True
    excluded[:12] = True
    excluded[5:9] = False  # Too short to furnish a full window.
    modified = trace.copy()
    modified[excluded] = np.linspace(-1e250, 1e250, excluded.sum())
    params = dict(degree=1, window=19, exclude_mask=excluded.tolist())
    corrected, baseline, mask = proc_bl.poly_fd_auto(trace, **params)
    changed, same_baseline, same_mask = proc_bl.poly_fd_auto(modified, **params)
    np.testing.assert_array_equal(same_mask, mask)
    np.testing.assert_array_equal(same_baseline, baseline)
    np.testing.assert_array_equal(changed[~excluded], corrected[~excluded])
    assert not mask[:12].any()
    assert not mask[excluded].any()


@pytest.mark.parametrize("scale", [-1, 1e-10, 1e10])
def test_sign_and_intensity_scale(trace, scale):
    corrected, baseline, mask = proc_bl.poly_fd_auto(trace, degree=1, window=19)
    changed, scaled, same_mask = proc_bl.poly_fd_auto(trace * scale, degree=1, window=19)
    np.testing.assert_array_equal(same_mask, mask)
    np.testing.assert_allclose(scaled / scale, baseline, atol=1e-13, rtol=0)
    np.testing.assert_allclose(changed / scale, corrected, atol=1e-13, rtol=0)


def test_reversal_with_exclusions(trace):
    excluded = np.zeros_like(trace, dtype=bool)
    excluded[33:73] = True
    excluded[194:241] = True
    a = proc_bl.poly_fd_auto(trace, degree=1, window=19, exclude_mask=excluded)
    b = proc_bl.poly_fd_auto(trace[::-1], degree=1, window=19, exclude_mask=excluded[::-1])
    np.testing.assert_allclose(a[0], b[0][::-1], atol=1e-13, rtol=0)
    np.testing.assert_allclose(a[1], b[1][::-1], atol=1e-13, rtol=0)
    np.testing.assert_array_equal(a[2], b[2][::-1])


def test_explicit_noise_allows_constant_trace():
    data = np.full(32, np.finfo(float).max)
    with pytest.raises(ValueError, match="positive noise"):
        proc_bl.poly_fd_auto(data, degree=0, window=9)
    corrected, baseline, mask = proc_bl.poly_fd_auto(
        data, degree=0, window=9, noise_sigma=1e300,
    )
    np.testing.assert_array_equal(corrected, 0.0)
    np.testing.assert_array_equal(baseline, data)
    np.testing.assert_array_equal(mask, True)


@pytest.mark.parametrize("size", [7, 9])
def test_full_rank_interpolation_accepts_complete_support(size):
    data = np.ones(size)
    corrected, baseline, mask = proc_bl.poly_fd_auto(
        data, degree=size - 1, window=5, noise_sigma=0.1, background_fraction=1,
    )
    np.testing.assert_array_equal(corrected, 0)
    np.testing.assert_array_equal(baseline, data)
    np.testing.assert_array_equal(mask, True)


@pytest.mark.parametrize("kwargs, error, message", [
    ({"window": 2}, ValueError, "window"),
    ({"window": 8}, ValueError, "window"),
    ({"window": 515}, ValueError, "window"),
    ({"window": np.timedelta64(5, "ns")}, TypeError, "window"),
    ({"degree": True}, TypeError, "degree"),
    ({"degree": -1}, ValueError, "degree"),
    ({"noise_sigma": 0.0}, ValueError, "noise_sigma"),
    ({"noise_sigma": np.inf}, ValueError, "noise_sigma"),
    ({"threshold": False}, TypeError, "threshold"),
    ({"threshold": np.nan}, ValueError, "threshold"),
    ({"background_fraction": 0}, ValueError, "background_fraction"),
    ({"background_fraction": 1.01}, ValueError, "background_fraction"),
    ({"exclude_mask": [False]}, ValueError, "same shape"),
    ({"exclude_mask": [1]}, TypeError, "booleans"),
    ({"exclude_mask": np.ma.array(np.zeros(513, dtype=bool))}, TypeError, "masked"),
])
def test_invalid_parameters(trace, kwargs, error, message):
    params = {"degree": 1, "window": 19, **kwargs}
    with pytest.raises(error, match=message):
        proc_bl.poly_fd_auto(trace, **params)


@pytest.mark.parametrize("data, error, message", [
    (np.array([]), ValueError, "nonempty"),
    (np.zeros((2, 5)), ValueError, "one-dimensional"),
    (np.arange(12, dtype=complex), TypeError, "real"),
    (np.ma.array(np.arange(12)), TypeError, "masked"),
    (np.array([np.nan] + [0.0] * 11), ValueError, "finite"),
    (np.array([np.inf] + [0.0] * 11), ValueError, "finite"),
])
def test_invalid_data_even_at_excluded_points(data, error, message):
    excluded = np.zeros(data.shape, dtype=bool)
    if excluded.size:
        excluded.flat[0] = True
    with pytest.raises(error, match=message):
        proc_bl.poly_fd_auto(data, degree=1, window=5, exclude_mask=excluded)


def test_windows_do_not_bridge_exclusions():
    data = np.tile(np.arange(5, dtype=float), 9)
    excluded = data == 4
    with pytest.raises(ValueError, match="no complete baseline window"):
        proc_bl.poly_fd_auto(data, degree=0, window=5, exclude_mask=excluded)


@pytest.mark.parametrize("degree, support_length, message", [
    (30, 20, "insufficient initial"),
    (8, 12, "rank deficient"),
    (2, 154, "poorly distributed"),
])
def test_unsupported_geometry(degree, support_length, message):
    data = np.ones(4096)
    excluded = np.arange(data.size) >= support_length
    with pytest.raises(ValueError, match=message):
        proc_bl.poly_fd_auto(
            data, degree=degree, window=5, exclude_mask=excluded,
            noise_sigma=0.1, background_fraction=1,
        )
