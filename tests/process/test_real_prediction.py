import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
@pytest.mark.parametrize("mode,coefficients", [("f", [-0.54, 1.5]), ("b", [1.5, -0.54])])
def test_real_filter_roots(dtype, mode, coefficients):
    coefficients = np.array(coefficients, dtype=dtype)
    actual = np.sort(ng.proc_lp.find_roots(coefficients, mode))
    tolerance = 2e-6 if dtype is np.float32 else 1e-13
    np.testing.assert_allclose(actual, [0.6, 0.9], rtol=tolerance, atol=tolerance)


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
@pytest.mark.parametrize("method", ["svd", "qr", "cholesky", "tls"])
@pytest.mark.parametrize("mode", ["f", "b", "fb", "bf"])
@pytest.mark.parametrize("append", ["before", "after"])
@pytest.mark.parametrize("roots", [None, "auto"])
def test_real_prediction_recovers_two_geometric_components(dtype, method, mode, append, roots):
    def signal(points):
        return 1.5 * 0.9 ** points + 0.4 * (-0.6) ** points

    data = signal(np.arange(24)).astype(dtype)
    original = data.copy()
    expected = signal(np.arange(-3, 24) if append == "before" else np.arange(27))
    result = ng.proc_lp.lp(
        data, pred=3, order=2, mode=mode, append=append, bad_roots=roots, method=method
    )
    tolerance = 1e-4 if dtype is np.float32 else 1e-10
    assert result.shape == expected.shape
    assert result.dtype == data.dtype
    np.testing.assert_allclose(result, expected, rtol=tolerance, atol=tolerance)
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
@pytest.mark.parametrize("mode", ["f", "b"])
def test_real_filter_can_have_complex_conjugate_roots(dtype, mode):
    coefficients = [-(0.95 ** 2), 2 * 0.95 * np.cos(0.4)]
    if mode == "b":
        coefficients = coefficients[::-1]
    expected = 0.95 * np.exp(1j * np.array([-0.4, 0.4]))
    actual = ng.proc_lp.find_roots(np.array(coefficients, dtype=dtype), mode)
    tolerance = 2e-6 if dtype is np.float32 else 1e-13
    np.testing.assert_allclose(
        actual[np.argsort(np.angle(actual))], expected, rtol=tolerance, atol=tolerance
    )


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
@pytest.mark.parametrize("method", ["svd", "qr", "cholesky", "tls"])
@pytest.mark.parametrize("append", ["before", "after"])
def test_real_prediction_recovers_damped_cosine(dtype, method, append):
    def signal(points):
        return 1.4 * 0.95 ** points * np.cos(0.4 * points + 0.2)

    data = signal(np.arange(24)).astype(dtype)
    original = data.copy()
    expected = signal(np.arange(-3, 24) if append == "before" else np.arange(27))
    actual = ng.proc_lp.lp(data, pred=3, order=2, mode="fb", append=append, method=method)
    tolerance = 1e-4 if dtype is np.float32 else 1e-10
    assert actual.dtype == data.dtype
    np.testing.assert_allclose(actual, expected, rtol=tolerance, atol=tolerance)
    np.testing.assert_array_equal(data, original)
