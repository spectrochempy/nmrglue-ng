"""Analytical anchors and convolution oracles for 1D lineshape models."""

import math

import numpy as np
import pytest
from scipy.integrate import quad

from nmrglue.analysis import lineshapes1d as ls


GAUSSIAN = [1 / 512, 1 / 16, .5, 1., .5, 1 / 16, 1 / 512]
LORENTZIAN = [.1, .2, .5, 1., .5, .2, .1]


@pytest.mark.parametrize("model,function,parameters,expected", [
    (ls.gauss_sigma, ls.sim_gauss_sigma, (3., 1.),
     [math.exp(-4.5), math.exp(-2), math.exp(-.5), 1.,
      math.exp(-.5), math.exp(-2), math.exp(-4.5)]),
    (ls.gauss_fwhm, ls.sim_gauss_fwhm, (3., 2.), GAUSSIAN),
    (ls.lorentz_gamma, ls.sim_lorentz_gamma, (3., 1.), LORENTZIAN),
    (ls.lorentz_fwhm, ls.sim_lorentz_fwhm, (3., 2.), LORENTZIAN),
    (ls.pvoigt_fwhm, ls.sim_pvoigt_fwhm, (3., 2., .25),
     .75 * np.array(GAUSSIAN) + .25 * np.array(LORENTZIAN)),
])
def test_models_and_functions_match_analytical_samples(
        model, function, parameters, expected):
    x = np.arange(7.)
    np.testing.assert_allclose(function(x, *parameters), expected, rtol=2e-14, atol=1e-15)
    np.testing.assert_allclose(model().sim(7, parameters), expected, rtol=2e-14, atol=1e-15)


@pytest.mark.parametrize("sigma,gamma", [(.75, 1.25), (2., .5)])
def test_voigt_parameterizations_match_direct_distribution_convolution(sigma, gamma):
    center = 3.25

    def convolution(displacement):
        value, error = quad(
            lambda t: (math.exp(-.5 * (t / sigma)**2) / (sigma * math.sqrt(2 * math.pi))
                       * gamma / (math.pi * ((displacement - t)**2 + gamma**2))),
            -np.inf, np.inf, epsabs=1e-12, epsrel=1e-12,
        )
        assert error < 2e-12
        return value

    expected = np.array([convolution(x - center) for x in range(7)]) / convolution(0.)
    fwhm_g = sigma * math.sqrt(8 * math.log(2))
    for model, function, parameters in [
        (ls.voigt_sigmagamma, ls.sim_voigt_sigmagamma, (center, sigma, gamma)),
        (ls.voigt_fwhm, ls.sim_voigt_fwhm, (center, fwhm_g, 2 * gamma)),
    ]:
        np.testing.assert_allclose(function(np.arange(7), *parameters), expected,
                                   rtol=2e-11, atol=2e-12)
        np.testing.assert_allclose(model().sim(7, parameters), expected,
                                   rtol=2e-11, atol=2e-12)


@pytest.mark.parametrize("model,names,widths", [
    (ls.gauss_sigma, ("x0", "sigma"), (1.5 / 2.35482004503,)),
    (ls.gauss_fwhm, ("x0", "fwhm"), (1.5,)),
    (ls.lorentz_gamma, ("x0", "gamma"), (.75,)),
    (ls.lorentz_fwhm, ("x0", "fwhm"), (1.5,)),
    (ls.voigt_sigmagamma, ("x0", "sigma", "gamma"),
     (.75 / 2.35482004503, .375)),
    (ls.voigt_fwhm, ("x0", "fwhm_gauss", "fwhm_lorentz"), (.75, .75)),
    (ls.pvoigt_fwhm, ("x0", "fwhm", "eta"), (1.5, .5)),
])
@pytest.mark.parametrize("polarity", [1., -1.])
def test_model_initial_guesses_and_parameter_metadata(model, names, widths, polarity):
    shape = model()
    signal = polarity * np.array([0., 1., 3., 1., 0.])
    original = signal.copy()
    assert shape.guessp(signal) == pytest.approx((2., *widths), rel=0, abs=1e-14)
    assert shape.pnames(signal.size) == names
    assert shape.nparam(signal.size) == len(names)
    np.testing.assert_array_equal(signal, original)


@pytest.mark.parametrize("model,scales", [
    (ls.gauss_sigma, (2.,)), (ls.gauss_fwhm, (2.,)),
    (ls.lorentz_gamma, (2.,)), (ls.lorentz_fwhm, (2.,)),
    (ls.voigt_sigmagamma, (2., 1.)), (ls.voigt_fwhm, (2., 1.)),
    (ls.pvoigt_fwhm, (2., .25)),
])
@pytest.mark.parametrize("center", [None, 13.5])
def test_region_translation_changes_only_location(model, scales, center):
    shape = model()
    parameters = (center, *scales)
    shifted = (None if center is None else 3.5, *scales)
    assert shape.add_edge(parameters, (10, 24)) == shifted
    assert shape.remove_edge(shifted, (10, 24)) == parameters
    assert shape.remove_edge(parameters, (10, 24)) == (
        None if center is None else 23.5, *scales)


@pytest.mark.parametrize("size", [1, 2, 6])
def test_scale_model_normalizes_the_first_sample(size):
    shape = ls.scale()
    signal = -3. * np.arange(1., size + 1)
    parameters = np.arange(2., size + 1)
    np.testing.assert_allclose(shape.guessp(signal), parameters, rtol=0, atol=0)
    np.testing.assert_array_equal(shape.sim(size, parameters), np.arange(1., size + 1))
    assert shape.nparam(size) == size - 1
    assert shape.pnames(size) == tuple(f"a{i}" for i in range(1, size))
    assert shape.add_edge(parameters, (3, 9)) is parameters
    assert shape.remove_edge(parameters, (3, 9)) is parameters


@pytest.mark.parametrize("name,model", [
    ("gauss", ls.gauss_fwhm), ("g", ls.gauss_fwhm),
    ("lorentz", ls.lorentz_fwhm), ("l", ls.lorentz_fwhm),
    ("voigt", ls.voigt_fwhm), ("v", ls.voigt_fwhm),
    ("pvoigt", ls.pvoigt_fwhm), ("pv", ls.pvoigt_fwhm),
    ("scale", ls.scale), ("s", ls.scale),
])
def test_lineshape_router(name, model):
    assert type(ls.ls_str2class(name)) is model


def test_unknown_lineshape_is_rejected():
    with pytest.raises(ValueError, match="Unknown lineshape"):
        ls.ls_str2class("unknown")


@pytest.mark.parametrize("signal,expected", [
    ([0., 1., 3., 1., 0.], (2, 1.5)),
    ([4., 2., 0.], (0, 1.)), ([0., 2., 4.], (2, 1.)),
    ([1., 1., 1.], (0, 2.)), ([2.], (0, 0.)),
])
@pytest.mark.parametrize("polarity", [1., -1.])
def test_half_height_interpolation_and_boundary_clipping(signal, expected, polarity):
    data = polarity * np.array(signal)
    original = data.copy()
    assert ls.center_fwhm(data) == pytest.approx(expected, rel=0, abs=1e-14)
    np.testing.assert_array_equal(data, original)
