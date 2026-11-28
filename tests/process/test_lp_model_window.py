import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("method", ["svd", "qr", "cholesky", "tls"])
@pytest.mark.parametrize("mode", ["f", "b", "fb"])
@pytest.mark.parametrize("append", ["before", "after"])
@pytest.mark.parametrize("window", [(4, 11), (10, 11)])
@pytest.mark.parametrize("ndim", [1, 2])
def test_lp_fits_inclusive_original_coordinates(method, mode, append, window, ndim):
    pole = 0.9 + 0.1j
    signal = (1.5 - 0.3j) * pole ** np.arange(20)
    data = signal[:16].copy()
    data[11] = 1000 + 500j
    if append == "before":
        data[:3] = 0
        expected = data.copy()
        expected[:3] = signal[:3]
    else:
        expected = np.concatenate([data, signal[16:]])
    if ndim == 2:
        data = np.stack([data, -0.5j * data])
        expected = np.stack([expected, -0.5j * expected])
    original = data.copy()

    _, actual = ng.pipe_proc.lp(
        ng.pipe.create_empty_dic(), data, pred=4 if append == "after" else 3,
        x1=window[0], xn=window[1], ord=1, mode=mode, append=append,
        bad_roots=None, method=method,
    )

    assert actual.shape == expected.shape
    np.testing.assert_allclose(actual, expected, rtol=1e-11, atol=1e-11)
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("append,window", [
    ("after", (0, 6)), ("after", (5, 4)), ("after", (1, 17)),
    ("before", (1, 11)), ("before", (4, 3)), ("before", (4, 17)),
])
def test_lp_rejects_windows_outside_retained_input(append, window):
    data = (.9 + .1j) ** np.arange(16)
    original = data.copy()
    dic = ng.pipe.create_empty_dic()
    with pytest.raises(ValueError, match="LP fitting window"):
        ng.pipe_proc.lp(
            dic, data, pred=3, ord=1, append=append,
            x1=window[0], xn=window[1], method="svd"
        )
    np.testing.assert_array_equal(data, original)
