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
