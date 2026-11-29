"""Regional fitting accepts the same unbounded sentinels as its region fitter."""

import copy

import numpy as np
import pytest

from nmrglue.analysis import linesh


FORMS = [None, [None], [[None]], [[[None, None]]], [[[(None, None), (None, None)]]]]
AMPLITUDE_FORMS = [None, [None], [(None, None)]]


@pytest.mark.parametrize('bounds', FORMS)
@pytest.mark.parametrize('ampbounds', AMPLITUDE_FORMS)
@pytest.mark.parametrize('center', [19.3, 40.3])
@pytest.mark.parametrize('errors', [False, True])
def test_optional_bounds_match_explicit_unbounded_fit(bounds, ampbounds, center, errors):
    x = np.arange(80.)
    data = 2.5*np.exp(-4*np.log(2)*((x-center)/4.2)**2) + .0001*np.sin(1.7*x)
    original = data.copy()
    params, amps = [[(center-.5, 3.8)]], [2.]
    before = copy.deepcopy((params, amps, bounds, ampbounds))
    kwargs = dict(centers=[(round(center),)], rIDs=[7], box_width=(9,), error_flag=errors, verb=False)
    reference = linesh.fit_spectrum(data, ['g'], params, amps,
                                   [[[(None, None), (None, None)]]], [(None, None)], **kwargs)
    result = linesh.fit_spectrum(data, ['g'], params, amps, bounds, ampbounds, **kwargs)
    for actual, expected in zip(result, reference):
        np.testing.assert_allclose(actual, expected, rtol=1e-11, atol=1e-14)
    np.testing.assert_allclose(result[0][0][0], [center, 4.2], rtol=0, atol=.0005)
    np.testing.assert_allclose(result[1], [2.5], rtol=0, atol=.0001)
    assert result[-1][0] in (1, 2, 3, 4)
    assert (params, amps, bounds, ampbounds) == before
    np.testing.assert_array_equal(data, original)
    if errors:
        selected = x[max(0, round(center)-9):min(80, round(center)+10)]
        c, width = result[0][0][0]
        amp = result[1][0]
        k = 4*np.log(2)
        g = np.exp(-k*((selected-c)/width)**2)
        jacobian = np.column_stack([g, amp*g*2*k*(selected-c)/width**2,
                                   amp*g*2*k*(selected-c)**2/width**3])
        residual = original[selected.astype(int)] - amp*g
        variance = residual@residual/(len(selected)-3)
        expected = np.sqrt(np.diag(np.linalg.inv(jacobian.T@jacobian))*variance)
        np.testing.assert_allclose(np.r_[result[3][0], result[2][0][0]], expected, rtol=2e-5, atol=1e-12)


@pytest.mark.parametrize('errors', [False, True])
def test_mixed_none_and_one_sided_bounds_translate_without_losing_zero(errors, monkeypatch):
    data = np.zeros((24, 28))
    params = [[(10.5, 3.), (12.5, 4., .3)]]
    bounds = [[[(0., None), None], [(None, 20.), None, (0., 1.)]]]
    before = copy.deepcopy((params, bounds))

    def fit(region, shapes, local_params, amps, local_bounds, ampbounds, mask, error_flag, **kw):
        assert region.shape == (11, 13)
        assert mask.all()
        assert local_params == [[(5.5, 3.), (6.5, 4., .3)]]
        assert local_bounds == [[[(-5., None), (None, None)],
                                 [(None, 14.), (None, None), (0., 1.)]]]
        if error_flag:
            return local_params, amps, [[(.1, .2), (.3, .4, .05)]], [.01], 1
        return local_params, amps, 1

    monkeypatch.setattr(linesh, 'fit_NDregion', fit)
    result = linesh.fit_spectrum(data, ['g', 'pv'], params, [2.], bounds, [None],
                                [(10, 12)], [3], (5, 6), errors, verb=False)
    assert result[0] == params
    assert (params, bounds) == before
    if errors:
        assert result[2] == [[(.1, .2), (.3, .4, .05)]]


@pytest.mark.parametrize('bounds', [None, [None], [[None]], [[[None]*4]]])
def test_scale_lineshape_uses_its_region_dependent_parameter_count(bounds):
    data = np.zeros(12)
    data[3:8] = 2*np.array([1., .8, .6, .4, .2])
    result = linesh.fit_spectrum(data, ['s'], [[(.75, .55, .35, .15)]], [1.7],
                                bounds, None, [(5,)], [2], (2,), False, verb=False)
    np.testing.assert_allclose(result[0], [[(.8, .6, .4, .2)]], rtol=1e-8, atol=1e-9)
    np.testing.assert_allclose(result[1], [2.], rtol=1e-8, atol=1e-9)


@pytest.mark.parametrize('grouped', [False, True])
@pytest.mark.parametrize('errors', [False, True])
def test_optional_bounds_preserve_peak_order_and_region_grouping(grouped, errors):
    centers = [32.2, 39.3] if grouped else [20.2, 70.3]
    widths, amps = [4., 5.], [2., 3.]
    x = np.arange(96.)
    data = sum(a*np.exp(-4*np.log(2)*((x-c)/w)**2) for a,c,w in zip(amps, centers, widths))
    params = [[(c-.4, w-.3)] for c,w in zip(centers, widths)]
    result = linesh.fit_spectrum(data, ['g'], params, [1.8, 2.8],
                                [None, [[None, (1., None)]]], [None, (0., None)],
                                [(round(c),) for c in centers], [9, 9] if grouped else [9, 2],
                                (10,), errors, verb=False)
    np.testing.assert_allclose(result[0], [[(c,w)] for c,w in zip(centers, widths)], rtol=1e-7, atol=1e-7)
    np.testing.assert_allclose(result[1], amps, rtol=1e-7, atol=1e-7)
    assert all(status in (1,2,3,4) for status in result[-1])
