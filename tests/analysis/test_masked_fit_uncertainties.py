"""Only observations selected for fitting contribute residual degrees of freedom."""

import numpy as np
import pytest

from nmrglue.analysis import linesh
from nmrglue.analysis.lineshapes1d import gauss_fwhm


@pytest.mark.parametrize("shape", [(64,), (25, 19)])
@pytest.mark.parametrize("masked", [False, True])
@pytest.mark.parametrize("bounded", [False, True])
@pytest.mark.parametrize("strided", [False, True])
def test_masked_fit_uncertainties_match_observed_sample_jacobian(shape, masked, bounded, strided):
    grids = np.indices(shape, dtype=float)
    centers = np.array(shape) / 2
    widths = [6. - axis for axis in range(len(shape))]
    k = 4 * np.log(2)
    data = 3 * np.exp(-k * sum(((grid - c) / w)**2
                              for grid, c, w in zip(grids, centers, widths)))
    data += .01 * np.sin(sum((1.7 + .3 * axis) * grid for axis, grid in enumerate(grids)))
    mask = np.ones(shape, dtype=bool)
    if masked:
        mask &= np.all(np.abs(grids - centers.reshape((-1,) + (1,) * len(shape))) <= 8, axis=0)
        mask &= np.sum(grids, axis=0) % 7 != 0
    if strided:
        storage = np.empty((*shape[:-1], 2 * shape[-1]))
        storage[..., ::2] = data
        data = storage[..., ::2]
        mask_storage = np.zeros(storage.shape, dtype=bool)
        mask_storage[..., ::2] = mask
        mask = mask_storage[..., ::2]
    original = data.copy()
    guesses = [[(c - 1, w - 1) for c, w in zip(centers, widths)]]
    bounds = [[[(c - 5, c + 7), (1., w + 8)] for c, w in zip(centers, widths)]] if bounded else None
    fitted, amplitudes, errors, amplitude_errors, status = linesh.fit_NDregion(
        data, ["g"] * len(shape), guesses, [2.], bounds=bounds,
        ampbounds=[(0., None)] if bounded else None, wmask=mask, error_flag=True)
    assert status in (1, 2, 3, 4)
    g = np.exp(-k * sum(((grid - c) / w)**2 for grid, (c, w) in zip(grids, fitted[0])))
    columns = [g[mask]]
    for grid, (c, w) in zip(grids, fitted[0]):
        columns.extend([(amplitudes[0] * g * 2 * k * (grid - c) / w**2)[mask],
                        (amplitudes[0] * g * 2 * k * (grid - c)**2 / w**3)[mask]])
    jacobian = np.column_stack(columns)
    variance = np.sum((data[mask] - amplitudes[0] * g[mask])**2) / (mask.sum() - len(columns))
    expected = np.sqrt(np.diag(np.linalg.inv(jacobian.T @ jacobian)) * variance)
    np.testing.assert_allclose(np.r_[amplitude_errors, np.ravel(errors)], expected,
                               rtol=4e-4, atol=1e-9)
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("observations", [0, 1, 2, 3])
@pytest.mark.parametrize("covariance", [None, np.eye(3)])
def test_uncertainty_is_unavailable_without_residual_degrees_of_freedom(observations, covariance):
    x = np.arange(5.)
    data = np.exp(-4 * np.log(2) * (x - 2)**2)
    mask = x < observations
    with np.errstate(all="raise"):
        errors = linesh.calc_errors(data, [gauss_fwhm()], np.array([1., 2., 1.]),
                                    covariance, 1, mask)
    assert isinstance(errors, list)
    assert errors == [None, None, None]
