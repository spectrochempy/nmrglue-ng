import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("mode", ["f", "b"])
@pytest.mark.parametrize(
    "poles,forward,backward",
    [
        ([0.8 + 0.2j], [0.8 + 0.2j], [0.8 + 0.2j]),
        ([0.5, 0.25], [-0.125, 0.75], [0.75, -0.125]),
    ],
)
def test_find_coeff_returns_filter_vector(mode, poles, forward, backward):
    actual = ng.proc_lp.find_coeff(poles, mode)
    assert actual.shape == (len(poles),)
    np.testing.assert_allclose(
        actual, forward if mode == "f" else backward, rtol=1e-14, atol=1e-14
    )


@pytest.mark.parametrize("method", ["svd", "qr", "cholesky", "tls"])
@pytest.mark.parametrize("mode", ["f", "b", "fb", "bf"])
@pytest.mark.parametrize("append", ["before", "after"])
@pytest.mark.parametrize("ndim", [1, 2])
def test_single_pole_prediction_recovers_geometric_signal(method, mode, append, ndim):
    pole = 0.8 + 0.2j
    amplitude = 1.5 - 0.3j
    data = amplitude * pole ** np.arange(16)
    points = np.arange(-3, 16) if append == "before" else np.arange(19)
    expected = amplitude * pole ** points
    if ndim == 2:
        data = np.stack([data, -0.5j * data])
        expected = np.stack([expected, -0.5j * expected])
    original = data.copy()

    actual = ng.proc_lp.lp(
        data, pred=3, order=1, mode=mode, append=append, method=method
    )

    assert actual.shape == expected.shape
    assert actual.dtype == data.dtype
    np.testing.assert_allclose(actual, expected, rtol=1e-11, atol=1e-12)
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("alias", ["lp_svd", "lp_qr", "lp_cho", "lp_tls"])
def test_single_pole_prediction_method_aliases(alias):
    pole = 0.8 + 0.2j
    actual = getattr(ng.proc_lp, alias)(pole ** np.arange(16), pred=3, order=1)
    np.testing.assert_allclose(actual, pole ** np.arange(19), rtol=1e-11, atol=1e-12)
