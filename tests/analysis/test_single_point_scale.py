"""A one-point scale shape has no shape parameters and only an amplitude."""

import copy

import numpy as np
import pytest
from scipy.optimize import least_squares

from nmrglue.analysis import linesh


@pytest.mark.parametrize('ndim', [1, 2, 3])
@pytest.mark.parametrize('amps', [[2.5], [-3.], [0.], [2.5, -1.2, .3]])
def test_single_point_scale_simulation(ndim, amps):
    params = [[[] for _ in range(ndim)] for _ in amps]
    before = copy.deepcopy((params, amps))
    result = linesh.sim_NDregion((1,)*ndim, ['s']*ndim, params, amps)
    np.testing.assert_allclose(result, np.full((1,)*ndim, sum(amps)), rtol=0, atol=1e-15)
    assert (params, amps) == before


@pytest.mark.parametrize('ndim', [1, 2, 3])
@pytest.mark.parametrize('amplitude', [2.5, -3., 0.])
@pytest.mark.parametrize('errors', [False, True])
@pytest.mark.parametrize('bounded', [False, True])
def test_single_point_scale_fit_returns_empty_shape_parameters(ndim, amplitude, errors, bounded):
    data = np.full((1,)*ndim, amplitude)
    params = [[[] for _ in range(ndim)]]
    bounds = [[[] for _ in range(ndim)]] if bounded else None
    ampbounds = [(amplitude-2., amplitude+2.)] if bounded else None
    before = copy.deepcopy((params, bounds, ampbounds))
    result = linesh.fit_NDregion(data, ['s']*ndim, params, [amplitude+.4],
                                bounds, ampbounds, error_flag=errors)
    assert result[0] == params
    np.testing.assert_allclose(result[1], [amplitude], rtol=0, atol=1e-8)
    assert result[-1] in (1, 2, 3, 4)
    if errors:
        assert result[2] == params
        assert list(result[3]) == [None]
    assert (params, bounds, ampbounds) == before
    np.testing.assert_array_equal(data, np.full((1,)*ndim, amplitude))


@pytest.mark.parametrize('errors', [False, True])
@pytest.mark.parametrize('bounds', [None, [None], [[None]], [[[]]]])
def test_single_point_spectrum_fit(errors, bounds):
    data = np.zeros(9)
    data[4] = 3.5
    result = linesh.fit_spectrum(data, ['s'], [[[]]], [2.], bounds, None,
                                [(4,)], [9], (0,), errors, verb=False)
    assert result[0] == [[[]]]
    np.testing.assert_allclose(result[1], [3.5], rtol=0, atol=1e-8)
    assert result[-1][0] in (1, 2, 3, 4)
    if errors:
        assert result[2] == [[[]]]
        assert result[3] == [None]


@pytest.mark.parametrize('transpose', [False, True])
@pytest.mark.parametrize('errors', [False, True])
def test_zero_parameter_axis_can_mix_with_gaussian_fit(transpose, errors):
    x = np.arange(31.)
    data = (2.5*np.exp(-4*np.log(2)*((x-14.2)/4.3)**2)+1e-4*np.sin(x))[None, :]
    shapes, params = ['s', 'g'], [[[], [13.8, 4.]]]
    if transpose:
        data, shapes, params = data.T, shapes[::-1], [params[0][::-1]]
    result = linesh.fit_NDregion(data, shapes, params, [2.], error_flag=errors)
    reference = least_squares(lambda p: (data.ravel()-p[0]*np.exp(
        -4*np.log(2)*((x-p[1])/p[2])**2)), [2., 13.8, 4.],
        ftol=1e-13, xtol=1e-13, gtol=1e-13).x
    zero_axis = 1 if transpose else 0
    assert result[0][0][zero_axis] == []
    np.testing.assert_allclose(result[0][0][1-zero_axis], reference[1:], rtol=0, atol=1e-7)
    np.testing.assert_allclose(result[1], reference[:1], rtol=0, atol=1e-7)
    if errors:
        assert result[2][0][zero_axis] == []
        assert np.isfinite(result[3]).all()


def test_empty_parameter_groups_are_distinct_and_nonempty_splitting_is_unchanged():
    groups = linesh.split_list([], 3)
    assert groups == [[], [], []]
    groups[0].append(1.)
    assert groups[1:] == [[], []]
    assert linesh.split_list(list(range(6)), 3) == [[0, 1], [2, 3], [4, 5]]
