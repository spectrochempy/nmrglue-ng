import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("method", ["svd", "qr", "cholesky", "tls"])
@pytest.mark.parametrize("mode", ["fb", "bf"])
def test_averaged_filter_has_two_coefficients(method, mode):
    poles = np.array([0.9 + 0.1j, 0.6 - 0.2j])
    data = (1 + 0.2j) * poles[0] ** np.arange(24) + 0.4j * poles[1] ** np.arange(24)
    actual = getattr(ng.proc_lp, "find_lpc_" + mode)(data, 2, None, "on", method)
    roots = poles if mode == "fb" else 1 / poles
    expected = np.array([-roots.prod(), roots.sum()])
    if mode == "bf":
        expected = expected[::-1]
    assert actual.size == 2
    np.testing.assert_allclose(np.asarray(actual).reshape(-1), expected, rtol=1e-11, atol=1e-12)


@pytest.mark.parametrize("method", ["svd", "qr", "cholesky", "tls"])
@pytest.mark.parametrize("mode", ["fb", "bf"])
@pytest.mark.parametrize("append", ["before", "after"])
@pytest.mark.parametrize("ndim", [1, 2])
def test_unstabilized_averaged_prediction_recovers_two_poles(method, mode, append, ndim):
    def signal(points):
        return (1 + 0.2j) * (0.9 + 0.1j) ** points + 0.4j * (0.6 - 0.2j) ** points

    data = signal(np.arange(24))
    expected = signal(np.arange(-3, 24) if append == "before" else np.arange(27))
    if ndim == 2:
        data = np.stack([data, -0.5j * data])
        expected = np.stack([expected, -0.5j * expected])
    original = data.copy()
    actual = ng.proc_lp.lp(
        data, pred=3, order=2, mode=mode, append=append, bad_roots=None, method=method
    )
    assert actual.shape == expected.shape
    assert actual.dtype == data.dtype
    np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=1e-11)
    np.testing.assert_array_equal(data, original)
