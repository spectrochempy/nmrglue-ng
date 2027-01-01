"""Autonomous tests for an explicit polynomial baseline in the original grid."""

import numpy as np
import pytest
from scipy.integrate import trapezoid

from nmrglue import proc_bl


@pytest.mark.parametrize("size", [256, 257])
@pytest.mark.parametrize("degree", [0, 1, 2, 3])
@pytest.mark.parametrize("scale", [1e-9, 1.0, 1e9])
def test_exact_background_and_signed_peak_areas(size, degree, scale):
    x = np.linspace(-1, 1, size)
    mask = ((abs(x) >= 0.65) & (abs(x) <= 0.9)) | (abs(x) <= 0.09)
    expected_baseline = scale * sum((-0.5 * x) ** power for power in range(degree + 1))
    windows = [(-0.36, 0.12, 1.0), (0.30, 0.10, -0.4), (0.54, 0.04, 0.01)]
    peaks = scale * sum(
        height * np.maximum(0, 1 - abs(x - center) / width) ** 2
        for center, width, height in windows
    )
    np.testing.assert_array_equal(peaks[mask], 0)
    data = expected_baseline + peaks
    corrected, baseline = proc_bl.poly_fd(
        data, degree=degree, baseline_mask=mask, return_baseline=True,
    )

    # The design has low prediction amplification on all of these grids.
    # This pointwise roundoff bound also bounds the trapezoidal area error.
    atol = 1e-12 * max(np.max(abs(data)), np.max(abs(expected_baseline)))
    np.testing.assert_allclose(baseline, expected_baseline, atol=atol, rtol=0)
    np.testing.assert_allclose(corrected, peaks, atol=atol, rtol=0)
    for center, width, height in windows:
        window = abs(x - center) <= width
        area = trapezoid(corrected[window], x=x[window])
        expected_area = trapezoid(peaks[window], x=x[window])
        assert np.sign(area) == np.sign(height)
        area_atol = atol * np.ptp(x[window])
        assert abs(area - expected_area) <= area_atol


def test_area_of_opposite_peaks_with_near_zero_net_integral():
    x = np.linspace(-1, 1, 257)
    mask = abs(x) > 0.75
    peaks = np.maximum(0, 1 - abs(x + 0.5) / 0.125)
    peaks -= np.maximum(0, 1 - abs(x - 0.5) / 0.125)
    data = 1.0 + 0.25 * x + peaks
    corrected = proc_bl.poly_fd(data, degree=1, baseline_mask=mask)
    np.testing.assert_allclose(trapezoid(corrected, x=x), 0, atol=2e-12 * max(abs(data)))


@pytest.mark.parametrize("dtype", [np.int16, np.float32, np.float64])
@pytest.mark.parametrize("size,seed", [(53, 117), (80, 119)])
def test_linear_fit_on_original_grid_with_unequal_regions(dtype, size, seed):
    rng = np.random.default_rng(seed)
    x = np.arange(size)
    data = (20 + 0.3 * x + rng.normal(0, 1, size)).astype(dtype)
    mask = (x >= 4) & (x < 9) | (x >= size // 2) & (x < size - 7)
    values = data[mask].astype(np.float64)
    centered_x = x[mask] - x[mask].mean()
    slope = np.sum(centered_x * (values - values.mean())) / np.sum(centered_x**2)
    expected = values.mean() + slope * (x - x[mask].mean())
    corrected, baseline = proc_bl.poly_fd(
        data, degree=1, baseline_mask=mask, return_baseline=True,
    )
    atol = 1e-12 * max(abs(expected))
    np.testing.assert_allclose(baseline, expected, atol=atol, rtol=0)
    np.testing.assert_allclose(corrected, data.astype(float) - expected, atol=atol, rtol=0)
    assert baseline.dtype == corrected.dtype == np.float64

    modified = data.astype(float)
    modified[~mask] += 1e8
    _, modified_baseline = proc_bl.poly_fd(
        modified, degree=1, baseline_mask=mask, return_baseline=True,
    )
    np.testing.assert_allclose(modified_baseline, expected, atol=atol, rtol=0)
    reversed_corrected = proc_bl.poly_fd(
        data[::-1], degree=1, baseline_mask=mask[::-1],
    )
    np.testing.assert_allclose(reversed_corrected[::-1], corrected, atol=atol, rtol=0)


def test_return_modes_with_read_only_strided_inputs():
    data = np.array([4, -11, 6, -12, 8, -13, 10, -14])[::2]
    mask = np.array([True, False, False, True, True, False, True, False])[::2]
    data.setflags(write=False)
    mask.setflags(write=False)
    corrected, baseline = proc_bl.poly_fd(
        data, degree=np.uint64(1), baseline_mask=mask, return_baseline=np.bool_(True),
    )
    corrected_only = proc_bl.poly_fd(data, degree=1, baseline_mask=mask)
    np.testing.assert_array_equal(corrected_only, corrected)
    np.testing.assert_allclose(baseline, data)
    np.testing.assert_array_equal(data, [4, 6, 8, 10])
    np.testing.assert_array_equal(mask, [True, False, True, True])
    for result in corrected, baseline, corrected_only:
        assert not np.shares_memory(data, result)
    assert not np.shares_memory(corrected, baseline)


def test_one_point_constant_fit():
    corrected, baseline = proc_bl.poly_fd(
        [7], degree=0, baseline_mask=[True], return_baseline=True,
    )
    np.testing.assert_array_equal(corrected, [0.0])
    np.testing.assert_array_equal(baseline, [7.0])


@pytest.mark.parametrize("data", [
    [1j, 2j], [1 + 0j, 2 + 0j], [True, False], ["1", "2"],
    np.array([1, 2], dtype=object), np.ma.array([1, 2], mask=False),
])
def test_unsupported_data_type(data):
    with pytest.raises(TypeError, match="data"):
        proc_bl.poly_fd(data, degree=0, baseline_mask=[True, False])


@pytest.mark.parametrize("data, message", [
    ([], "nonempty"), (1.0, "one-dimensional"), ([[1, 2]], "one-dimensional"),
    ([0, np.nan], "finite"), ([0, np.inf], "finite"), ([0, -np.inf], "finite"),
])
def test_invalid_data(data, message):
    with pytest.raises(ValueError, match=message):
        proc_bl.poly_fd(data, degree=0, baseline_mask=[True, False])


@pytest.mark.parametrize("degree", [
    True, np.bool_(False), 1.0, np.array(1), np.timedelta64(1, "ns"), None,
])
def test_noninteger_degree(degree):
    with pytest.raises(TypeError, match="degree"):
        proc_bl.poly_fd([1, 2], degree=degree, baseline_mask=[True, True])


@pytest.mark.parametrize("mask", [
    [1, 0], [1.0, 0.0], None, np.ma.array([True, False], mask=False),
])
def test_unsupported_mask_type(mask):
    with pytest.raises(TypeError, match="baseline_mask"):
        proc_bl.poly_fd([1, 2], degree=0, baseline_mask=mask)


@pytest.mark.parametrize("flag", [0, 1, np.array(False), None])
def test_boolean_return_flag(flag):
    with pytest.raises(TypeError, match="return_baseline"):
        proc_bl.poly_fd([1], degree=0, baseline_mask=[True], return_baseline=flag)


@pytest.mark.parametrize("degree,mask,message", [
    (-1, [True, True], "nonnegative"),
    (0, [[True, False]], "same shape"),
    (0, [True], "same shape"),
    (0, [False, False], "select at least"),
    (1, [True, False], "select at least"),
    (np.uint64(2**64 - 1), [True, True], "select at least"),
])
def test_degree_shape_and_support_errors(degree, mask, message):
    with pytest.raises(ValueError, match=message):
        proc_bl.poly_fd([1, 2], degree=degree, baseline_mask=mask)


def test_requires_degree_and_explicit_support():
    with pytest.raises(TypeError, match="baseline_mask"):
        proc_bl.poly_fd([1, 2], degree=0)
    with pytest.raises(TypeError, match="degree"):
        proc_bl.poly_fd([1, 2], baseline_mask=[True, True])


def test_support_can_have_insufficient_numerical_rank():
    data = np.ones(4096)
    mask = np.arange(data.size) < 12
    before = mask.copy()
    # For these original indices, the smallest singular value is more than
    # a factor of 1000 below the cutoff even though 12 samples support degree 8.
    with pytest.raises(ValueError, match="rank deficient"):
        proc_bl.poly_fd(data, degree=8, baseline_mask=mask)
    np.testing.assert_array_equal(data, 1)
    np.testing.assert_array_equal(mask, before)


@pytest.mark.parametrize("degree", [0, 1, 2])
@pytest.mark.parametrize("sign", [1, -1])
def test_constant_fit_at_float_limit(degree, sign):
    limit = sign * np.finfo(np.float64).max
    corrected, baseline = proc_bl.poly_fd(
        [limit] * 6, degree=degree, baseline_mask=[True] * 6, return_baseline=True,
    )
    np.testing.assert_array_equal(corrected, 0)
    np.testing.assert_array_equal(baseline, limit)


def test_constant_fit_cancels_opposite_float_limits():
    limit = np.finfo(np.float64).max
    data = np.array([limit, -limit])
    corrected, baseline = proc_bl.poly_fd(
        data, degree=0, baseline_mask=[True, True], return_baseline=True,
    )
    np.testing.assert_array_equal(corrected, data)
    np.testing.assert_array_equal(baseline, 0)


@pytest.mark.parametrize("over", ["raise", "warn"])
def test_nonfinite_subtraction_raises_value_error(over):
    limit = np.finfo(np.float64).max
    data = np.array([-limit, limit])
    with np.errstate(over=over), pytest.raises(ValueError, match="must be finite"):
        proc_bl.poly_fd(data, degree=0, baseline_mask=[True, False])
    np.testing.assert_array_equal(data, [-limit, limit])
