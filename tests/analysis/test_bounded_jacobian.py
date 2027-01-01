import numpy as np
import pytest

from nmrglue.analysis.leastsqbound import leastsqbound


@pytest.mark.parametrize("col_deriv", [False, True])
@pytest.mark.parametrize("container", [np.asarray, np.asmatrix, list])
@pytest.mark.parametrize("bounds", [
    [(0., None), (0., None)],
    [(None, 10.), (None, 5.)],
    [(0., 10.), (0., 5.)],
    [(0., None), (None, 5.)],
    [(None, None), (None, None)],
])
def test_bounded_analytic_jacobian_recovers_known_parameters(bounds, col_deriv, container):
    matrix = np.array([[1., 2.], [2., -1.], [1., 3.], [4., .5]])
    truth = np.array([3., 1.])
    observed = matrix @ truth**2

    def residual(p, a, y):
        return a @ p**2 - y

    def jacobian(p, a, y):
        result = a * (2 * p)
        return container(result.T if col_deriv else result)

    result, ier = leastsqbound(
        residual, [2., .5], args=(matrix, observed), bounds=bounds,
        Dfun=jacobian, col_deriv=col_deriv,
    )
    numeric, numeric_ier = leastsqbound(
        residual, [2., .5], args=(matrix, observed), bounds=bounds,
    )

    assert ier in (1, 2, 3, 4)
    assert numeric_ier in (1, 2, 3, 4)
    np.testing.assert_allclose(result, truth, rtol=0, atol=1e-8)
    np.testing.assert_allclose(result, numeric, rtol=0, atol=1e-8)
    np.testing.assert_allclose(residual(result, matrix, observed), 0., atol=1e-7)


@pytest.mark.parametrize("col_deriv", [False, True])
@pytest.mark.parametrize("valid_first", [False, True])
def test_rejects_jacobian_missing_a_parameter_axis_before_broadcast(
    col_deriv, valid_first
):
    matrix = np.array([[.1, 3.], [.2, -1.], [.1, 5.], [.4, .5]])
    truth = np.array([3., 1.])
    calls = 0

    def jacobian(p):
        nonlocal calls
        calls += 1
        if calls == 1 and valid_first:
            return matrix.T if col_deriv else matrix
        return np.ones(4) if col_deriv else np.ones((4, 1))

    with pytest.raises(TypeError, match="one derivative vector per parameter"):
        leastsqbound(
            lambda p: matrix @ (p - truth), [2., .5],
            bounds=[(0., 10.), (-2., 5.)], Dfun=jacobian, col_deriv=col_deriv,
        )


@pytest.mark.parametrize("full_output", [False, True])
def test_bounded_numeric_jacobian_still_requires_numeric_epsfcn(full_output):
    with pytest.raises(TypeError, match="real number"):
        leastsqbound(
            lambda p: [p[0] - .5, 2 * (p[0] - .5)], [.2],
            bounds=[(0., 2.)], epsfcn=None, full_output=full_output,
        )


@pytest.mark.parametrize("dtype", [np.int64, np.float32])
def test_bounded_solver_checks_residual_in_double_precision(dtype):
    def residual(p):
        return [1 / float(p[0]) - 1 / 1.5]

    result, covariance, _, message, status = leastsqbound(
        residual, [dtype(1)], bounds=[(0., None)], full_output=True,
    )

    assert status in (1, 2, 3, 4), message
    np.testing.assert_allclose(result, [1.5], atol=1e-10)
    np.testing.assert_allclose(covariance, [[1.5**4]], rtol=2e-6)


@pytest.mark.parametrize("orientation", ["numeric", "row", "column"])
def test_scalar_residual_with_bounded_covariance(orientation):
    def residual(p):
        return p[0] - .75

    result, covariance, _, message, status = leastsqbound(
        residual, [.4], bounds=[(0., 2.)], full_output=True,
        Dfun=None if orientation == "numeric" else lambda p: 1.,
        col_deriv=orientation == "column",
    )

    assert status in (1, 2, 3, 4), message
    np.testing.assert_allclose(result, [.75], atol=1e-10)
    np.testing.assert_allclose(covariance, [[1.]], rtol=2e-6)


@pytest.mark.parametrize("dtype", [np.int64, np.uint64, np.bool_])
@pytest.mark.parametrize("orientation", ["numeric", "row", "column"])
@pytest.mark.parametrize(
    ("bounds", "start", "truth"),
    [
        ([(.8, None)], [1], [1.5]),
        ([(None, 1.2)], [1], [.4]),
        ([(.95, 1.2)], [1], [1.05]),
        ([(None, 1.2), (.8, None)], [1, 1], [.4, 1.5]),
        ([(-.2, None)], [0], [.4]),
    ],
)
def test_integral_start_matches_float_start_in_bounded_fit(
    bounds, start, truth, orientation, dtype,
):
    initial = np.asarray(start, dtype=dtype)
    identity = np.eye(len(start))
    matrix = np.vstack((identity, 2 * identity))

    def residual(p):
        return matrix @ (p - truth)

    def jacobian(p):
        return matrix.T if orientation == "column" else matrix

    options = dict(
        bounds=bounds, full_output=True, col_deriv=orientation == "column",
        Dfun=None if orientation == "numeric" else jacobian,
    )
    expected = leastsqbound(residual, initial.astype(float), **options)
    result = leastsqbound(residual, initial, **options)

    assert result[-1] in (1, 2, 3, 4), result[-2]
    np.testing.assert_allclose(result[0], truth, rtol=0, atol=1e-8)
    np.testing.assert_allclose(result[1], identity / 5, rtol=2e-6, atol=1e-12)
    np.testing.assert_equal(result, expected)
    np.testing.assert_array_equal(initial, start)


def test_integral_start_exactly_at_bound_has_no_covariance():
    result, covariance, _, message, status = leastsqbound(
        lambda p: [p[0] - .5], [1], bounds=[(1., None)],
        Dfun=lambda p: [[1.]], full_output=True,
    )

    assert status in (1, 2, 3, 4), message
    np.testing.assert_array_equal(result, [1.])
    assert covariance is None


@pytest.mark.parametrize("orientation", ["numeric", "row", "column"])
@pytest.mark.parametrize(
    ("bounds", "start", "target"),
    [
        ((1., None), 1., 1.5),
        ((None, 1.), 1., .5),
        ((1., 2.), 1., 1.5),
        ((1., 2.), 2., 1.5),
        ((1., None), 1., 1.000001),
        ((-.1, .1), .1, .099999),
        ((.1, None), .1, .8),
        ((.3, None), .3, .8),
        ((None, .2), .2, -.3),
        ((-100., .1), .1, -.3),
        ((1e8, None), 1e8, 1e8 + 1.),
        ((1e10, None), 1e10, np.nextafter(1e10, np.inf)),
    ],
)
def test_fit_leaves_starting_bound_for_interior_optimum(bounds, start, target, orientation):
    matrix = np.array([[1.], [2.]])
    lower, upper = bounds
    initial = np.array([start])

    def residual(p, truth):
        assert lower is None or p[0] >= lower
        assert upper is None or p[0] <= upper
        return matrix[:, 0] * (p[0] - truth)

    def jacobian(p, truth):
        return matrix.T if orientation == "column" else matrix

    options = dict(
        args=(target,), bounds=[bounds], col_deriv=orientation == "column",
        Dfun=None if orientation == "numeric" else jacobian,
    )
    result, covariance, info, message, status = leastsqbound(
        residual, initial, full_output=True, **options,
    )
    simple_result, simple_status = leastsqbound(residual, initial, **options)

    assert status in (1, 2, 3, 4), message
    assert simple_status == status
    np.testing.assert_array_equal(simple_result, result)
    atol = max(1e-10, abs(np.spacing(target)) / 2)
    np.testing.assert_allclose(result, [target], rtol=0, atol=atol)
    np.testing.assert_allclose(covariance, [[.2]], rtol=2e-6)
    np.testing.assert_array_equal(info["fvec"], residual(result, target))
    np.testing.assert_array_equal(initial, [start])


@pytest.mark.parametrize("orientation", ["numeric", "row", "column"])
@pytest.mark.parametrize("active", [False, True])
@pytest.mark.parametrize("upper", [None, 1.])
def test_bound_start_checks_descent_after_other_parameter_moves(orientation, active, upper):
    matrix = np.array([[1., -2.], [0., 1.], [0., 2.]])
    target = np.array([-.5 if active else .5, .4])
    initial = np.array([0., 0.])
    options = dict(
        bounds=[(0., upper), (None, None)], full_output=True,
        Dfun=None if orientation == "numeric" else
        lambda p: matrix.T if orientation == "column" else matrix,
        col_deriv=orientation == "column",
    )
    result, covariance, info, message, status = leastsqbound(
        lambda p: matrix @ (p - target), initial, **options,
    )

    assert status in (1, 2, 3, 4), message
    if active:
        expected = [0., .4 + 1. / 9.]
        assert covariance is None
    else:
        expected = target
        np.testing.assert_allclose(covariance, np.linalg.inv(matrix.T @ matrix), rtol=2e-6)
    np.testing.assert_allclose(result, expected, rtol=0, atol=1e-8)
    np.testing.assert_array_equal(info["fvec"], matrix @ (result - target))


def test_bound_start_counts_solver_runs_and_respects_residual_budget():
    calls = []
    jacobians = []

    def residual(p):
        calls.append(p[0])
        return p[0] - 1.5

    def jacobian(p):
        jacobians.append(p[0])
        return 1.

    options = dict(bounds=[(1., None)], Dfun=jacobian, full_output=True)
    result, covariance, info, message, status = leastsqbound(
        residual, [1.], maxfev=50, **options,
    )

    assert status in (1, 2, 3, 4), message
    np.testing.assert_allclose(result, [1.5], rtol=0, atol=1e-10)
    np.testing.assert_allclose(covariance, [[1.]], rtol=2e-6)
    assert info["nfev"] == len(calls) - 4  # two SciPy checks per solver run
    assert info["njev"] == len(jacobians) - 2  # one SciPy check per solver run

    calls.clear()
    result, covariance, info, message, status = leastsqbound(
        residual, [1.], maxfev=4, **options,
    )

    assert status == 5, message
    assert 1. < result[0] <= 1.5
    assert covariance is None
    assert info["nfev"] == 4 == len(calls) - 4


def test_rejected_bound_probes_preserve_solver_residual_with_reused_buffer():
    buffer = np.empty(1)

    def residual(p):
        buffer[:] = 1e12 * p + 1.
        return buffer

    result, covariance, info, message, status = leastsqbound(
        residual, [0.], bounds=[(0., None)], Dfun=lambda p: 1e12,
        full_output=True,
    )

    assert status in (1, 2, 3, 4), message
    np.testing.assert_array_equal(result, [0.])
    np.testing.assert_array_equal(info["fvec"], [1.])
    assert covariance is None



def test_restarted_numeric_solver_and_covariance_accept_reused_residual_buffer():
    buffer = np.empty(2)
    weights = np.array([1., 2.])

    def residual(p):
        buffer[:] = weights * (p[0] - 1.5)
        return buffer

    result, covariance, info, message, status = leastsqbound(
        residual, [1.], bounds=[(1., None)], full_output=True,
    )

    assert status in (1, 2, 3, 4), message
    np.testing.assert_allclose(result, [1.5], rtol=0, atol=1e-10)
    np.testing.assert_allclose(covariance, [[.2]], rtol=2e-6)
    np.testing.assert_array_equal(info["fvec"], residual(result))


@pytest.mark.parametrize("orientation", ["numeric", "row", "column"])
def test_coupled_bound_starts_preserve_active_endpoint_covariance(orientation):
    matrix = np.array([[1., 1.], [0., 1.]])
    target = np.array([-1., 2.])

    def residual(p):
        return matrix @ (p - target)

    def jacobian(p):
        return matrix.T if orientation == "column" else matrix

    result, covariance, info, message, status = leastsqbound(
        residual, [0., 0.], bounds=[(0., None)] * 2, full_output=True,
        Dfun=None if orientation == "numeric" else jacobian,
        col_deriv=orientation == "column",
    )

    assert status in (1, 2, 3, 4), message
    assert result[0] == 0.
    np.testing.assert_allclose(result[1], 1.5, rtol=0, atol=1e-8)
    np.testing.assert_allclose(info["fvec"], [.5, -.5], rtol=0, atol=1e-8)
    assert covariance is None


@pytest.mark.parametrize("col_deriv", [False, True])
def test_analytic_restart_covariance_uses_jacobian_at_final_solution(col_deriv):
    matrix = np.array([[1.], [0.]])

    def jacobian(p):
        return matrix.T if col_deriv else matrix

    result, covariance, _, message, status = leastsqbound(
        lambda p: [p[0] - .001, 1.], [0.], bounds=[(0., None)],
        Dfun=jacobian, col_deriv=col_deriv, full_output=True,
    )

    assert status in (1, 2, 3, 4), message
    np.testing.assert_allclose(result, [.001], rtol=0, atol=1e-5)
    np.testing.assert_allclose(covariance, [[1.]], rtol=2e-6)


@pytest.mark.parametrize("analytic", [False, True])
@pytest.mark.parametrize(
    ("bounds", "start", "target", "atol"),
    [
        ((0., 1e8), 0., 1e-6, 1e8 * np.finfo(float).eps),
        ((1., None), 1., np.nextafter(1., np.inf), 0.),
    ],
)
def test_inward_search_reaches_small_but_representable_steps(bounds, start, target, atol, analytic):
    result, covariance, _, message, status = leastsqbound(
        lambda p: p - target, [start], bounds=[bounds], full_output=True,
        Dfun=(lambda p: 1.) if analytic else None,
    )

    assert status in (1, 2, 3, 4), message
    np.testing.assert_allclose(result, [target], rtol=0, atol=atol)
    np.testing.assert_allclose(covariance, [[1.]], rtol=2e-6)


@pytest.mark.parametrize("maxfev", [6, 19])
def test_incomplete_endpoint_search_does_not_report_convergence(maxfev):
    result, covariance, info, message, status = leastsqbound(
        lambda p: p - [-1., 1.], [0., 0.], bounds=[(0., None)] * 2,
        maxfev=maxfev, full_output=True,
    )

    assert status == 5
    assert f"maxfev = {maxfev}" in message
    assert info["nfev"] <= maxfev
    np.testing.assert_array_equal(result, [0., 0.])
    assert covariance is None


def test_mixed_start_keeps_converged_interior_solution():
    matrix = np.array([[1., -2.], [-1., 1.]])
    target = np.array([.5, .25])
    result, covariance, _, message, status = leastsqbound(
        lambda p: matrix @ (p - target), [0., .5],
        bounds=[(0., 1.)] * 2, full_output=True,
    )

    assert status in (1, 2, 3, 4), message
    np.testing.assert_allclose(result, target, rtol=0, atol=1e-10)
    np.testing.assert_allclose(covariance, [[5., 3.], [3., 2.]], rtol=2e-6)


@pytest.mark.parametrize("orientation", ["numeric", "row", "column"])
def test_roundoff_in_inward_trial_does_not_release_active_endpoint(orientation):
    matrix = np.array([[1., -1.], [-1., -1.]])
    target = np.array([-.125, 2.])

    def jacobian(p):
        return matrix.T if orientation == "column" else matrix

    result, covariance, _, message, status = leastsqbound(
        lambda p: matrix @ (p - target), [0., 0.],
        bounds=[(0., None)] * 2, full_output=True,
        Dfun=None if orientation == "numeric" else jacobian,
        col_deriv=orientation == "column",
    )

    assert status in (1, 2, 3, 4), message
    assert result[0] == 0.
    np.testing.assert_allclose(result[1], 2., rtol=0, atol=1e-8)
    assert covariance is None


@pytest.mark.parametrize("analytic,maxfev", [(False, 7), (True, 3)])
def test_mixed_endpoint_and_free_start_reports_insufficient_budget(analytic, maxfev):
    options = dict(
        bounds=[(0., None), (None, None)], maxfev=maxfev,
        Dfun=(lambda p: np.eye(2)) if analytic else None,
    )

    def residual(p):
        return p - [1., 0.]

    result, covariance, info, message, status = leastsqbound(
        residual, [0., 0.], full_output=True, **options,
    )

    assert status == 5
    assert f"maxfev = {maxfev}" in message
    assert info["nfev"] <= maxfev
    np.testing.assert_array_equal(result, [0., 0.])
    np.testing.assert_array_equal(info["fvec"], [-1., 0.])
    assert covariance is None

    with pytest.warns(RuntimeWarning, match=f"maxfev = {maxfev}"):
        simple, simple_status = leastsqbound(residual, [0., 0.], **options)
    np.testing.assert_array_equal(simple, result)
    assert simple_status == status


@pytest.mark.parametrize("analytic", [False, True])
@pytest.mark.parametrize("free_start", [.5, .75 - 1e-9])
def test_partially_rounded_residual_change_cannot_release_active_bound(analytic, free_start):
    matrix = np.array([[2., 2.], [1., 0.]])
    offset = np.array([1.5, -1.])
    result, covariance, _, message, status = leastsqbound(
        lambda p: matrix @ p - offset, [0., free_start], bounds=[(0., 1.)] * 2,
        Dfun=(lambda p: matrix) if analytic else None, full_output=True,
    )

    assert status in (1, 2, 3, 4), message
    assert result[0] == 0.
    np.testing.assert_allclose(result[1], .75, rtol=0, atol=1e-8)
    assert covariance is None


def test_inward_search_detects_tiny_descent_with_an_unrelated_residual():
    target = np.nextafter(1., np.inf)
    result, covariance, _, message, status = leastsqbound(
        lambda p: [p[0] - target, 1.], [1.], bounds=[(1., None)], full_output=True,
    )

    assert status in (1, 2, 3, 4), message
    np.testing.assert_array_equal(result, [target])
    np.testing.assert_allclose(covariance, [[1.]], rtol=2e-6)


def test_restoring_better_initial_fit_does_not_hide_exhausted_retry_budget():
    def residual(p):
        return p - [.5, .5]

    result, covariance, info, message, status = leastsqbound(
        residual, [0., 0.], bounds=[(0., 1.), (0., None)],
        maxfev=85, full_output=True,
    )

    assert status == 5
    assert "maxfev = 85" in message
    assert info["nfev"] == 85
    np.testing.assert_allclose(result, [.5, 0.], rtol=0, atol=1e-10)
    np.testing.assert_array_equal(info["fvec"], residual(result))
    assert covariance is None


@pytest.mark.parametrize("orientation", ["numeric", "row", "column"])
def test_float32_residual_precision_does_not_create_spurious_descent(orientation):
    def residual(p):
        return np.array([p[0] + 1.3, 3.], dtype=np.float32)

    def jacobian(p):
        return [[1., 0.]] if orientation == "column" else [[1.], [0.]]

    result, covariance, info, message, status = leastsqbound(
        residual, [0.], bounds=[(0., None)], full_output=True,
        Dfun=None if orientation == "numeric" else jacobian,
        col_deriv=orientation == "column",
    )

    assert status in (1, 2, 3, 4), message
    assert info["nfev"] < 50
    np.testing.assert_array_equal(result, [0.])
    np.testing.assert_array_equal(info["fvec"], residual(result))
    assert covariance is None


@pytest.mark.parametrize("col_deriv", [False, True])
def test_rank_deficient_float32_jacobian_after_restart_has_no_covariance(col_deriv):
    matrix = np.ones((3, 2), dtype=np.float32)

    def jacobian(p):
        return matrix.T if col_deriv else matrix

    result, covariance, info, message, status = leastsqbound(
        lambda p: matrix @ (p - [.5, .5]), [0., 0.],
        bounds=[(0., None)] * 2, full_output=True,
        Dfun=jacobian, col_deriv=col_deriv,
    )

    assert status in (1, 2, 3, 4), message
    assert (result > 0).all()
    np.testing.assert_allclose(result.sum(), 1., rtol=0, atol=1e-10)
    np.testing.assert_allclose(info["fvec"], 0., rtol=0, atol=1e-10)
    assert covariance is None


@pytest.mark.parametrize("dtype", [np.float16, np.float32])
@pytest.mark.parametrize("analytic", [False, True])
def test_low_precision_start_is_exactly_on_fixed_two_sided_endpoint(dtype, analytic):
    result, covariance, info, message, status = leastsqbound(
        lambda p: p - [-.25, .5], np.zeros(2, dtype=dtype),
        bounds=[(0., 1.), (0., None)], full_output=True,
        Dfun=(lambda p: np.eye(2)) if analytic else None,
    )

    assert status in (1, 2, 3, 4), message
    assert result[0] == 0.
    np.testing.assert_allclose(result[1], .5, rtol=0, atol=1e-10)
    np.testing.assert_allclose(info["fvec"], [.25, 0.], rtol=0, atol=1e-10)
    assert covariance is None


@pytest.mark.parametrize("analytic", [False, True])
def test_representable_interior_point_adjacent_to_two_sided_upper_bound(analytic):
    target = np.nextafter(1., 0.)
    result, covariance, info, message, status = leastsqbound(
        lambda p: p - target, [1.], bounds=[(-1., 1.)], full_output=True,
        Dfun=(lambda p: 1.) if analytic else None,
    )

    assert status in (1, 2, 3, 4), message
    np.testing.assert_array_equal(result, [target])
    np.testing.assert_array_equal(info["fvec"], [0.])
    np.testing.assert_allclose(covariance, [[1.]], rtol=2e-6)


@pytest.mark.parametrize("orientation", ["numeric", "row", "column"])
def test_restart_returns_to_active_bound_when_projection_rounds_residuals(orientation):
    matrix = np.array([[0., 2.], [1., 2.]])
    offset = np.array([2., 1.])

    def jacobian(p):
        return matrix.T if orientation == "column" else matrix

    result, covariance, info, message, status = leastsqbound(
        lambda p: matrix @ p - offset, [0., 0.],
        bounds=[(0., None)] * 2, full_output=True,
        Dfun=None if orientation == "numeric" else jacobian,
        col_deriv=orientation == "column",
    )

    assert status in (1, 2, 3, 4), message
    assert result[0] == 0.
    np.testing.assert_allclose(result[1], .75, rtol=0, atol=1e-8)
    np.testing.assert_allclose(info["fvec"], [-.5, .5], rtol=0, atol=2e-8)
    assert covariance is None
