"""Reciprocal modulus reduction remains finite near gradual underflow."""

import numpy as np
import pytest

from nmrglue.process import proc_lp


CASES = []
for dtype in ['float32', 'float64', 'complex64', 'complex128']:
    real_dtype = np.empty((), dtype=dtype).real.dtype
    exponents = [0, -128, -135] if real_dtype == np.dtype('float32') else [0, -1024, -1040]
    directions = [1., -1., 1j, -1j, 1.+.5j, -.25+1j] if 'complex' in dtype else [1., -1.]
    CASES.extend((dtype, exponent, direction) for exponent in exponents for direction in directions)


@pytest.mark.parametrize('dtype,exponent,direction', CASES)
@pytest.mark.parametrize('mirror', ['0', '180'])
@pytest.mark.parametrize('fix', [False, True])
def test_small_signal_stabilization_has_finite_components(dtype, exponent, direction, mirror, fix):
    scale = float(np.ldexp(1., exponent))
    data = np.full((3, 2), scale*direction, dtype=dtype)
    original = data.copy()
    real_dtype = data.real.dtype
    ulp = float(np.nextafter(real_dtype.type(0), real_dtype.type(1)))
    tolerance = 16*(np.finfo(real_dtype).eps + ulp/scale)
    with np.errstate(over='raise', invalid='raise', divide='raise', under='ignore'):
        result = proc_lp.extrapolate_2d(data, np.array([[1.5]]), 1, fix, mirror)
    assert np.isfinite(result).all()
    multiplier = 1/1.5 if fix else 1.5
    np.testing.assert_allclose(result[:, -1].real/scale, np.real(direction)*multiplier,
                               rtol=0, atol=tolerance)
    np.testing.assert_allclose(result[:, -1].imag/scale, np.imag(direction)*multiplier,
                               rtol=0, atol=tolerance)
    np.testing.assert_array_equal(data, original)
    np.testing.assert_array_equal(result[:, :2], original)
    assert result.dtype == data.dtype


@pytest.mark.parametrize('mirror', ['0', '180'])
def test_recorded_complex128_subnormal_reproduction(mirror):
    data = np.full((2, 2), 1e-310j)
    with np.errstate(over='raise', invalid='raise', divide='raise', under='ignore'):
        result = proc_lp.extrapolate_2d(data, np.array([[1.5]]), 1, True, mirror)
    np.testing.assert_array_equal(result[:, -1].real, [0., 0.])
    np.testing.assert_allclose(result[:, -1].imag/1e-310, [2/3, 2/3], rtol=0, atol=2e-13)
