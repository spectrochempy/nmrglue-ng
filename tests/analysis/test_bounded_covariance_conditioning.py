"""Covariance is determined by the physical model, not its bound coordinates."""

import numpy as np
import pytest

from nmrglue.analysis import linesh
from nmrglue.analysis.leastsqbound import leastsqbound


@pytest.mark.parametrize("truth", [[0., 0.], [3., 1.], [-10., 12.]])
@pytest.mark.parametrize("span", [1., .001, 100.])
def test_midpoint_covariance_matches_linear_information_and_qr(truth, span):
    matrix = np.array([[1., 0.], [0., 1.], [1., 1.], [1., -1.]]) / span
    truth = np.array(truth)
    noise = .001 * np.array([-2., 0., 1., 1.])

    def residual(parameters):
        return matrix @ (parameters - truth) - noise

    bounds = [(v - span, v + span) for v in truth]
    baseline, baseline_status = leastsqbound(residual, truth - .2 * span, bounds=bounds)
    result, covariance, info, message, status = leastsqbound(
        residual, truth - .2 * span, bounds=bounds,
        full_output=True)
    assert status in (1, 2, 3, 4), message
    np.testing.assert_array_equal(result, baseline)
    assert status == baseline_status
    assert covariance is not None
    expected = np.linalg.inv(matrix.T @ matrix)
    np.testing.assert_allclose(covariance, expected, rtol=2e-6, atol=span**2 * 1e-10)
    pivots = info["ipvt"].copy()
    if pivots.min() == 1:
        pivots -= 1
    permutation = np.eye(2)[pivots]
    triangular = np.triu(info["fjac"].T[:2, :])
    unpermuted = triangular @ permutation
    np.testing.assert_allclose(unpermuted.T @ unpermuted, matrix.T @ matrix,
                               rtol=2e-6, atol=1e-9 / span**2)
    np.testing.assert_allclose(permutation.T @ triangular.T @ info["qtf"],
                               matrix.T @ info["fvec"], rtol=2e-5, atol=1e-8 / span)


@pytest.mark.parametrize("shape", [(64,), (25, 19)])
@pytest.mark.parametrize("scale", [1., .001])
def test_gaussian_midpoint_uncertainties_match_analytic_jacobian(shape, scale):
    grids = np.indices(shape, dtype=float)
    centers = np.array(shape) / 2
    widths = [6. - axis for axis in range(len(shape))]
    k = 4 * np.log(2)
    data = scale * (3 * np.exp(-k * sum(((x-c)/w)**2
                                      for x, c, w in zip(grids, centers, widths)))
                    + .01 * np.sin(sum((1.7 + .3*i) * x for i, x in enumerate(grids))))
    grid_centers = centers
    fitted, amplitudes, errors, amplitude_errors, status = linesh.fit_NDregion(
        data, ["g"] * len(shape), [[(c-1, w-1) for c, w in zip(grid_centers, widths)]],
        [2 * scale], bounds=[[[(c-5, c+5), (1., w+5)] for c, w in zip(grid_centers, widths)]],
        ampbounds=[(0., None)], error_flag=True)
    assert status in (1, 2, 3, 4)
    local_grid = grids
    g = np.exp(-k * sum(((x-c)/w)**2 for x, (c, w) in zip(local_grid, fitted[0])))
    columns = [g.ravel()]
    for x, (c, w) in zip(local_grid, fitted[0]):
        columns.extend([(amplitudes[0] * g * 2*k*(x-c)/w**2).ravel(),
                        (amplitudes[0] * g * 2*k*(x-c)**2/w**3).ravel()])
    jacobian = np.column_stack(columns)
    variance = np.sum((data - amplitudes[0]*g)**2) / (data.size-len(columns))
    expected = np.sqrt(np.diag(np.linalg.inv(jacobian.T @ jacobian)) * variance)
    np.testing.assert_allclose(np.r_[amplitude_errors, np.ravel(errors)], expected,
                               rtol=2e-5, atol=1e-10)


@pytest.mark.parametrize("bounds,truth", [
    ([(0., 2.), (-1., 1.)], [1e-8, 0.]),
    ([(None, 2.), (-1., None)], [2.-1e-8, 0.]),
])
def test_covariance_probes_stay_within_the_physical_bounds(bounds, truth):
    matrix = np.array([[1., 0.], [0., 1.], [1., 1.], [1., -1.]])
    truth = np.array(truth)
    calls = []

    def residual(parameters):
        for value, (lower, upper) in zip(parameters, bounds):
            assert lower is None or value >= lower
            assert upper is None or value <= upper
        calls.append(parameters.copy())
        return matrix @ (parameters-truth)

    numeric, simple_status = leastsqbound(residual, truth, bounds=bounds)
    result, covariance, info, message, status = leastsqbound(
        residual, truth, bounds=bounds, full_output=True)
    np.testing.assert_array_equal(result, numeric)
    assert status == simple_status
    assert covariance is not None
    np.testing.assert_allclose(covariance, np.linalg.inv(matrix.T @ matrix), rtol=2e-6, atol=1e-9)
    assert calls


@pytest.mark.parametrize("derivative", [False, True])
@pytest.mark.parametrize("success", [False, True])
def test_evaluation_counts_include_only_actual_covariance_probes(derivative, success):
    calls = []
    matrix = np.array([[1., 0.], [0., 1.], [1., 1.]])

    def residual(x, target):
        calls.append(x.copy())
        return matrix @ (x - target)

    kwargs = dict(bounds=[(-2., 2.), (-3., 3.)], args=(np.array([.2, .4]),),
                  Dfun=(lambda x, target: matrix) if derivative else None,
                  maxfev=0 if success else 1, full_output=True)
    result, covariance, info, message, status = leastsqbound(residual, [1., 1.], **kwargs)
    assert (status in (1, 2, 3, 4)) == success
    assert len(calls) == info["nfev"] + 2
    if success:
        np.testing.assert_allclose(covariance, np.linalg.inv(matrix.T @ matrix), rtol=2e-6)
    else:
        assert covariance is None


@pytest.mark.parametrize("matrix", [np.zeros((4, 2)),
                                    np.array([[1., 0.], [2., 0.], [3., 0.], [4., 0.]]),
                                    np.array([[1., 1.], [2., 2.], [3., 3.], [4., 4.]])])
def test_rank_deficient_physical_model_has_no_covariance(matrix):
    result, covariance, info, message, status = leastsqbound(
        lambda x: matrix @ x, [0., 0.], bounds=[(-1., 1.), (-1., 1.)], full_output=True)
    assert status in (1, 2, 3, 4)
    assert covariance is None


def test_single_residual_single_parameter_covariance():
    result, covariance, info, message, status = leastsqbound(
        lambda x: [x[0]-1.], [.2], bounds=[(-2., 2.)], full_output=True)
    assert status in (1, 2, 3, 4)
    np.testing.assert_allclose(result, [1.], atol=1e-8)
    np.testing.assert_allclose(covariance, [[1.]], rtol=2e-6)
    assert info["fjac"].shape == (1, 1)
