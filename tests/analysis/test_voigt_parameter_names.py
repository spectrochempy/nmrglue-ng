"""Parameter labels must describe the scale values consumed by simulation."""

import numpy as np
import pytest
from scipy.special import voigt_profile

from nmrglue.analysis.lineshapes1d import voigt_fwhm, voigt_sigmagamma


@pytest.mark.parametrize("size,center", [(17, 8.), (20, 6.25)])
@pytest.mark.parametrize("sigma,gamma", [(1., .5), (.75, 2.), (3., 0.)])
def test_voigt_sigma_gamma_names_select_physical_scale_parameters(
        size, center, sigma, gamma):
    model = voigt_sigmagamma()
    values = {"x0": center, "sigma": sigma, "gamma": gamma}
    parameters = tuple(values[name] for name in model.pnames(size))
    expected = voigt_profile(np.arange(size) - center, sigma, gamma)
    expected /= voigt_profile(0., sigma, gamma)
    np.testing.assert_allclose(model.sim(size, parameters), expected,
                               rtol=2e-14, atol=2e-15)
    assert parameters == (center, sigma, gamma)


@pytest.mark.parametrize("size", [1, 20])
def test_voigt_fwhm_keeps_its_distinct_parameter_labels(size):
    assert voigt_fwhm().pnames(size) == ("x0", "fwhm_gauss", "fwhm_lorentz")
    assert voigt_sigmagamma().pnames(size) == ("x0", "sigma", "gamma")
