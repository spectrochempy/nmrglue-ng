"""Scientific and API checks for tracewise polynomial baseline correction."""

import gc
import warnings
import weakref

import numpy as np
import pytest
from scipy.integrate import trapezoid

from nmrglue import proc_bl


@pytest.fixture
def spectra():
    x = np.linspace(-1, 1, 513)
    baseline = (
        np.array([0.15, 0.32, 0.08])[:, None]
        + np.array([0.06, -0.07, 0.09])[:, None] * x
        + np.array([0.03, 0.01, -0.04])[:, None] * x**2
    )
    centers = np.array([-0.42, 0.32, 0.11])
    widths = np.array([0.12, 0.16, 0.08])
    regions = np.abs(x - centers[:, None]) / widths[:, None]
    peaks = np.array([0.15, -0.19, 0.05])[:, None] * np.maximum(0, 1 - regions)**2
    return x, baseline, peaks, regions <= 1


@pytest.fixture
def noisy_spectra(spectra):
    _, baseline, peaks, _ = spectra
    rng = np.random.default_rng(42)
    noise = rng.normal(size=baseline.shape) * np.array([0.006, 0.012, 0.02])[:, None]
    return baseline + peaks + noise


@pytest.mark.parametrize("axis", [0, -2, 1, -1])
@pytest.mark.parametrize("shared", [True, False])
def test_manual_known_backgrounds_and_signed_areas(spectra, axis, shared):
    x, expected_baseline, peaks, windows = spectra
    supports = abs(x) > np.array([0.72, 0.65, 0.60])[:, None]
    if shared:
        supports = abs(x) > 0.72
    data = expected_baseline + peaks
    # The same spectra are rows for axis 1 and columns for axis 0.
    columns = axis % 2 == 0
    matrix = data.T if columns else data
    mask = supports.T if columns else supports
    corrected, baseline = proc_bl.poly_fd(
        matrix, degree=2, baseline_mask=mask, return_baseline=True, axis=axis,
    )
    assert corrected.shape == baseline.shape == matrix.shape
    assert corrected.dtype == baseline.dtype == np.float64
    for i in range(len(data)):
        row_mask = supports if shared else supports[i]
        ref, ref_baseline = proc_bl.poly_fd(
            data[i], degree=2, baseline_mask=row_mask, return_baseline=True,
        )
        np.testing.assert_array_equal((corrected.T if columns else corrected)[i], ref)
        np.testing.assert_array_equal((baseline.T if columns else baseline)[i], ref_baseline)
    tol = 1e-12 * max(np.max(abs(data)), np.max(abs(expected_baseline)))
    np.testing.assert_allclose(
        baseline.T if columns else baseline, expected_baseline, atol=tol, rtol=0,
    )
    for trace, peak, interval in zip(corrected.T if columns else corrected, peaks, windows):
        area = trapezoid(trace[interval], x=x[interval])
        true_area = trapezoid(peak[interval], x=x[interval])
        assert np.sign(area) == np.sign(true_area)
        assert abs(area - true_area) <= tol * np.ptp(x[interval])


def test_manual_square_matrix_does_not_infer_axis_from_mask_length():
    matrix = [[1, 4, 8], [2, 9, 16], [3, 12, 24]]
    mask = [True, False, True]
    _, row_baseline = proc_bl.poly_fd(
        matrix, degree=0, baseline_mask=mask, return_baseline=True, axis=1,
    )
    _, column_baseline = proc_bl.poly_fd(
        matrix, degree=0, baseline_mask=mask, return_baseline=True, axis=0,
    )
    np.testing.assert_allclose(row_baseline, [[4.5]*3, [9]*3, [13.5]*3], atol=1e-14)
    np.testing.assert_allclose(column_baseline, [[2, 8, 16]]*3, atol=1e-14)


@pytest.mark.parametrize("axis", [0, -2, 1, -1])
@pytest.mark.parametrize("mask_kind", ["none", "shared", "per_trace"])
@pytest.mark.parametrize("noise_sigma", [None, 0.012])
def test_automatic_replays_each_trace(noisy_spectra, axis, mask_kind, noise_sigma):
    excluded = np.zeros_like(noisy_spectra, dtype=bool)
    excluded[:, 239:274] = True
    if mask_kind == "none":
        excluded = None
    elif mask_kind == "shared":
        excluded = excluded[0]
    else:
        excluded[0, :20] = True
        excluded[2, -22:] = True
    columns = axis % 2 == 0
    matrix = noisy_spectra.T if columns else noisy_spectra
    mask = excluded.T if columns and excluded is not None else excluded
    params = dict(degree=2, window=19, noise_sigma=noise_sigma)
    corrected, baseline, support = proc_bl.poly_fd_auto(
        matrix, axis=axis, exclude_mask=mask, **params,
    )
    assert corrected.shape == baseline.shape == support.shape == matrix.shape
    assert corrected.dtype == baseline.dtype == np.float64 and support.dtype == bool
    if mask is not None:
        assert not np.any((support.T if columns else support) & excluded)
    expected = []
    for i, trace in enumerate(noisy_spectra):
        excluded_trace = excluded[i] if mask_kind == "per_trace" else excluded
        expected.append(proc_bl.poly_fd_auto(trace, exclude_mask=excluded_trace, **params))
    for matrix_output, traces in zip((corrected, baseline, support), zip(*expected)):
        np.testing.assert_array_equal(matrix_output.T if columns else matrix_output, traces)


@pytest.mark.parametrize("automatic", [False, True])
def test_transpose_and_read_only_strided_reversed_inputs(noisy_spectra, automatic):
    storage = np.repeat(noisy_spectra, 2, axis=1)
    data = storage[:, ::-2]
    masked_storage = np.repeat(np.zeros_like(noisy_spectra, dtype=bool), 2, axis=1)
    masked_storage[:, 470:552] = True
    mask = (masked_storage if automatic else ~masked_storage)[:, ::-2]
    data.setflags(write=False)
    mask.setflags(write=False)
    data_before, mask_before = data.copy(), mask.copy()
    if automatic:
        a = proc_bl.poly_fd_auto(data, degree=2, window=19, exclude_mask=mask, axis=1)
        b = proc_bl.poly_fd_auto(data.T, degree=2, window=19, exclude_mask=mask.T, axis=0)
    else:
        a = proc_bl.poly_fd(data, degree=2, baseline_mask=mask, return_baseline=True, axis=1)
        b = proc_bl.poly_fd(data.T, degree=2, baseline_mask=mask.T, return_baseline=True, axis=0)
    for result, transposed in zip(a, b):
        np.testing.assert_array_equal(result, transposed.T)
        assert not np.shares_memory(data, result)
        assert not np.shares_memory(mask, result)
    np.testing.assert_array_equal(data, data_before)
    np.testing.assert_array_equal(mask, mask_before)


def test_changes_to_other_traces_or_excluded_values_do_not_change_support(noisy_spectra):
    excluded = np.zeros_like(noisy_spectra, dtype=bool)
    excluded[:, 228:280] = True
    params = dict(degree=2, window=19, axis=1)
    original = proc_bl.poly_fd_auto(noisy_spectra, exclude_mask=excluded, **params)
    changed = noisy_spectra.copy()
    changed[0] *= 100
    changed[1, excluded[1]] = 1e250
    order = [2, 0, 1]
    result = proc_bl.poly_fd_auto(changed[order], exclude_mask=excluded[order], **params)
    for new, old in zip(result, original):
        np.testing.assert_array_equal(new[0], old[2])
    np.testing.assert_array_equal(result[0][2, ~excluded[1]], original[0][1, ~excluded[1]])
    np.testing.assert_array_equal(result[1][2], original[1][1])
    np.testing.assert_array_equal(result[2][2], original[2][1])


@pytest.mark.parametrize("axis", [0, -1])
def test_explicit_1d_axis_preserves_workflows(noisy_spectra, axis):
    trace = noisy_spectra[0]
    for function, params in (
        (proc_bl.poly_fd, dict(degree=1, baseline_mask=np.ones(trace.shape, dtype=bool),
                               return_baseline=True)),
        (proc_bl.poly_fd_auto, dict(degree=1, window=19)),
    ):
        for result, ref in zip(function(trace, axis=axis, **params), function(trace, **params)):
            np.testing.assert_array_equal(result, ref)


def test_manual_singleton_sample_and_automatic_singleton_trace(noisy_spectra):
    manual = proc_bl.poly_fd([[3], [5], [7]], degree=0, baseline_mask=[True], axis=1)
    np.testing.assert_array_equal(manual, [[0], [0], [0]])
    trace = noisy_spectra[0]
    actual = proc_bl.poly_fd_auto(trace[:, None], degree=1, window=19, axis=0)
    expected = proc_bl.poly_fd_auto(trace, degree=1, window=19)
    for matrix, row in zip(actual, expected):
        np.testing.assert_array_equal(matrix[:, 0], row)


def test_manual_only_corrected_array(noisy_spectra):
    mask = np.ones(noisy_spectra.shape[1], dtype=bool)
    corrected = proc_bl.poly_fd(
        noisy_spectra, degree=2, baseline_mask=mask, axis=np.int64(1),
    )
    expected, _ = proc_bl.poly_fd(
        noisy_spectra, degree=2, baseline_mask=mask, axis=1, return_baseline=True,
    )
    assert isinstance(corrected, np.ndarray)
    np.testing.assert_array_equal(corrected, expected)


@pytest.mark.parametrize("axis,error,message", [
    (None, ValueError, "axis is required"),
    (2, ValueError, "axis"),
    (-3, ValueError, "axis"),
    (True, TypeError, "axis"),
    (1.0, TypeError, "axis"),
    (np.timedelta64(1, "ns"), TypeError, "axis"),
])
@pytest.mark.parametrize("automatic", [False, True])
def test_invalid_matrix_axes(axis, error, message, automatic):
    data = np.ones((3, 7))
    with pytest.raises(error, match=message):
        if automatic:
            proc_bl.poly_fd_auto(data, degree=0, window=5, noise_sigma=1, axis=axis)
        else:
            proc_bl.poly_fd(data, degree=0, baseline_mask=[True]*7, axis=axis)


@pytest.mark.parametrize("shape", [(0, 7), (7, 0), (3, 7, 2)])
def test_empty_or_higher_rank_input(shape):
    with pytest.raises(ValueError, match="nonempty"):
        proc_bl.poly_fd_auto(np.ones(shape), degree=0, window=5, axis=1)
    with pytest.raises(ValueError, match="nonempty"):
        proc_bl.poly_fd(np.ones(shape), degree=0, baseline_mask=[True]*7, axis=1)


@pytest.mark.parametrize("mask", [
    np.ones((3, 1), dtype=bool), np.ones((1, 7), dtype=bool), [True]*3,
])
def test_mismatched_mask_is_rejected_before_traces(mask):
    data = np.full((3, 7), np.nan)
    with pytest.raises(ValueError, match="baseline_mask.*axis length"):
        proc_bl.poly_fd(data, degree=0, baseline_mask=mask, axis=1)
    with pytest.raises(ValueError, match="exclude_mask.*axis length"):
        proc_bl.poly_fd_auto(data, degree=0, window=5, exclude_mask=mask, axis=1)


def test_auto_window_is_validated_on_the_selected_axis(noisy_spectra):
    with pytest.raises(ValueError, match="window"):
        proc_bl.poly_fd_auto(noisy_spectra, degree=0, window=19, axis=0)


def test_manual_middle_trace_failure_is_atomic(noisy_spectra):
    data = noisy_spectra[:, ::2]
    mask = np.ones_like(data, dtype=bool)
    mask[1:] = False
    data_before, mask_before = data.copy(), mask.copy()
    with pytest.raises(ValueError, match=r"axis 1, trace 1: baseline_mask must select"):
        proc_bl.poly_fd(data, degree=2, baseline_mask=mask, axis=-1)
    np.testing.assert_array_equal(data, data_before)
    np.testing.assert_array_equal(mask, mask_before)


@pytest.mark.parametrize("failure,reason", [
    ("empty", "no complete baseline window"),
    ("concentrated", "poorly distributed"),
    ("nonfinite", "data must be finite"),
])
def test_automatic_middle_trace_failure_is_atomic(noisy_spectra, failure, reason):
    storage = np.repeat(noisy_spectra, 2, axis=1)
    data = storage[:, ::2].T
    excluded = np.zeros_like(data, dtype=bool)
    if failure == "empty":
        excluded[:, 1] = True
    elif failure == "concentrated":
        excluded[50:, 1] = True
    else:
        excluded[130, 1] = True
        data[130, 1] = np.nan
    data.setflags(write=False)
    excluded.setflags(write=False)
    data_before, mask_before = data.copy(), excluded.copy()
    with pytest.raises(ValueError, match=rf"axis 0, trace 1: .*{reason}") as error:
        proc_bl.poly_fd_auto(data, degree=2, window=19, exclude_mask=excluded, axis=-2)
    assert isinstance(error.value.__cause__, ValueError)
    np.testing.assert_array_equal(data, data_before)
    np.testing.assert_array_equal(excluded, mask_before)


def test_solver_failure_preserves_numpy_exception_class(monkeypatch, noisy_spectra):
    solve = np.linalg.lstsq
    calls = 0

    def fail_on_second_trace(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise np.linalg.LinAlgError("test solver failure")
        return solve(*args, **kwargs)

    monkeypatch.setattr(np.linalg, "lstsq", fail_on_second_trace)
    with pytest.raises(np.linalg.LinAlgError, match="axis 1, trace 1: test solver failure") as error:
        proc_bl.poly_fd(
            noisy_spectra, degree=2, baseline_mask=np.ones(513, dtype=bool), axis=1,
        )
    assert isinstance(error.value.__cause__, np.linalg.LinAlgError)
    assert calls == 3


def test_automatic_reports_strict_numpy_errors_by_trace():
    data = np.ones((3, 5))
    data[1] *= 1e308
    options = dict(degree=0, window=5, noise_sigma=0.001)
    with np.errstate(under="raise"):
        proc_bl.poly_fd_auto(data[0], **options)
        with pytest.raises(FloatingPointError, match="underflow") as single:
            proc_bl.poly_fd_auto(data[1], **options)
        assert single.value.__cause__ is None
        with pytest.raises(FloatingPointError, match="axis 1, trace 1: .*underflow") as batch:
            proc_bl.poly_fd_auto(data, axis=1, **options)
    assert isinstance(batch.value.__cause__, FloatingPointError)
    assert str(batch.value.__cause__) == str(single.value)


def _partly_refused(noisy_spectra, axis):
    data = noisy_spectra.copy()
    data[0, 7] = np.nan
    data[2] = 0
    return data.T if axis == 0 else data


@pytest.mark.parametrize("axis", [0, 1])
def test_error_lists_every_failing_trace(noisy_spectra, axis):
    data = _partly_refused(noisy_spectra, axis)
    match = rf"axis {axis}, trace 0: data must be finite.*2 traces failed: 0, 2\)"
    with pytest.raises(ValueError, match=match):
        proc_bl.poly_fd_auto(data, degree=2, window=19, axis=axis)


@pytest.mark.parametrize("axis", [0, 1])
def test_nan_policy_keeps_the_other_traces(noisy_spectra, axis):
    data = _partly_refused(noisy_spectra, axis)
    before = data.copy()
    with pytest.warns(RuntimeWarning, match=r"2 traces failed: 0, 2") as record:
        outputs = proc_bl.poly_fd_auto(
            data, degree=2, window=19, axis=axis, on_error="nan",
        )
    assert record[0].filename == __file__
    expected = proc_bl.poly_fd_auto(noisy_spectra[1], degree=2, window=19)
    corrected, baseline, support = (np.moveaxis(out, axis, -1) for out in outputs)
    for actual, reference in zip((corrected, baseline, support), expected):
        np.testing.assert_array_equal(actual[1], reference)
    assert np.isnan(corrected[[0, 2]]).all() and np.isnan(baseline[[0, 2]]).all()
    assert support.dtype == bool and not support[[0, 2]].any()
    np.testing.assert_array_equal(data, before)


@pytest.mark.parametrize("return_baseline", [False, True])
def test_nan_policy_for_manual_fit(noisy_spectra, return_baseline):
    mask = np.ones_like(noisy_spectra, dtype=bool)
    mask[1] = False
    with pytest.warns(RuntimeWarning, match="axis 1, trace 1"):
        result = proc_bl.poly_fd(
            noisy_spectra, degree=2, baseline_mask=mask, axis=1,
            return_baseline=return_baseline, on_error="nan",
        )
    for output in result if return_baseline else (result,):
        assert np.isnan(output[1]).all()
        assert np.isfinite(output[[0, 2]]).all()


def test_nan_policy_for_a_single_spectrum():
    with pytest.warns(RuntimeWarning, match="axis 0, trace 0"):
        corrected, baseline, support = proc_bl.poly_fd_auto(
            np.zeros(64), degree=1, window=9, on_error="nan",
        )
    assert corrected.shape == baseline.shape == support.shape == (64,)
    assert np.isnan(corrected).all() and not support.any()


@pytest.mark.parametrize("on_error", ["skip", None, True])
def test_invalid_error_policy(on_error):
    data = np.ones((3, 9))
    with pytest.raises(ValueError, match="on_error"):
        proc_bl.poly_fd_auto(data, degree=0, window=5, axis=1, on_error=on_error)
    with pytest.raises(ValueError, match="on_error"):
        proc_bl.poly_fd(
            data, degree=0, baseline_mask=[True]*9, axis=1, on_error=on_error,
        )


@pytest.mark.parametrize("on_error", ["raise", "nan"])
def test_trace_failure_does_not_retain_the_matrix(noisy_spectra, on_error):
    data = _partly_refused(noisy_spectra, axis=1)
    reference = weakref.ref(data)
    enabled = gc.isenabled()
    gc.disable()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            try:
                proc_bl.poly_fd_auto(
                    data, degree=2, window=19, axis=1, on_error=on_error,
                )
            except ValueError:
                pass
        del data
        assert reference() is None
    finally:
        if enabled:
            gc.enable()


def test_nan_policy_for_a_shared_mask_without_enough_points(noisy_spectra):
    with pytest.warns(RuntimeWarning, match="3 traces failed: 0, 1, 2"):
        corrected = proc_bl.poly_fd(
            noisy_spectra, degree=2, baseline_mask=np.zeros(513, dtype=bool),
            axis=1, on_error="nan",
        )
    assert np.isnan(corrected).all()
