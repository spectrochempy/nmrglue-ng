"""Changing the region's coordinate origin must not change standard errors."""

import numpy as np
import pytest

from nmrglue.analysis import linesh, lineshapes1d


def _gaussian_uncertainty(data, grids, parameters, amplitude):
    k = 4 * np.log(2)
    g = np.exp(-k * sum(((grid - center) / width)**2
                       for grid, (center, width) in zip(grids, parameters)))
    columns = [g.ravel()]
    for grid, (center, width) in zip(grids, parameters):
        columns.extend([(amplitude * g * 2 * k * (grid - center) / width**2).ravel(),
                        (amplitude * g * 2 * k * (grid - center)**2 / width**3).ravel()])
    jacobian = np.column_stack(columns)
    variance = np.sum((data - amplitude * g)**2) / (data.size - len(columns))
    return np.sqrt(np.diag(np.linalg.inv(jacobian.T @ jacobian)) * variance)


@pytest.mark.parametrize("shape,center,width,box", [
    ((64,), (29.,), (6.,), (12,)),
    ((48, 33), (22., 12.), (6., 4.), (12, 8)),
])
@pytest.mark.parametrize("offset", [0, 11, 50])
@pytest.mark.parametrize("bounded", [False, True])
@pytest.mark.parametrize("labels", [True, False])
def test_regional_fit_uncertainties_are_invariant_under_coordinate_translation(
        shape, center, width, box, offset, bounded, labels):
    ndim = len(shape)
    grids = np.indices(shape, dtype=float)
    base = 3 * np.exp(-4 * np.log(2) * sum(((grid - c) / w)**2
                                         for grid, c, w in zip(grids, center, width)))
    base += .01 * np.sin(sum(grid * (1.7 + .3 * axis) for axis, grid in enumerate(grids)))
    offsets = tuple(offset + 3 * axis for axis in range(ndim))
    data = np.zeros(tuple(length + shift for length, shift in zip(shape, offsets)))
    data[tuple(slice(shift, shift + length) for length, shift in zip(shape, offsets))] = base
    guess = [[(c + shift - 1, w - 1) for c, w, shift in zip(center, width, offsets)]]
    bounds = [[[(c + shift - 5, c + shift + 7), (1., w + 8)]
               for c, w, shift in zip(center, width, offsets)]] if bounded else [
                   [[(None, None), (None, None)] for _ in shape]]
    models = ["g"] * ndim if labels else [lineshapes1d.gauss_fwhm() for _ in shape]
    result = linesh.fit_spectrum(
        data, models, guess, [2.], bounds, [(0., None)] if bounded else [None],
        [tuple(c + shift for c, shift in zip(center, offsets))], [1], box, True, verb=False)
    fitted, amplitudes, parameter_errors, amplitude_errors, status = result
    assert status[0] in (1, 2, 3, 4)
    selection = tuple(slice(int(c - b), int(c + b + 1)) for c, b in zip(center, box))
    region = base[selection]
    global_grids = np.indices(region.shape, dtype=float)
    for axis, (c, b, shift) in enumerate(zip(center, box, offsets)):
        global_grids[axis] += c - b + shift
    expected = _gaussian_uncertainty(region, global_grids, fitted[0], amplitudes[0])
    actual = np.r_[amplitude_errors[0], np.ravel(parameter_errors[0])]
    np.testing.assert_allclose(actual, expected, rtol=3e-4, atol=1e-9)
    assert np.max(actual) < .1
