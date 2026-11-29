"""LP2D stabilizes magnitudes independently of the global signal phase."""

import numpy as np
import pytest

from nmrglue.process import pipe_proc, proc_lp
from nmrglue.fileio import pipe


SIGNALS = [(dtype, amplitude) for dtype in ['float32', 'float64'] for amplitude in [1., -1.]]
SIGNALS += [(dtype, np.exp(1j * phase)) for dtype in ['complex64', 'complex128']
            for phase in [0., .7, 2.2, 3.5, 4.8]]


@pytest.mark.parametrize('dtype,amplitude', SIGNALS)
@pytest.mark.parametrize('mirror', ['0', '180'])
@pytest.mark.parametrize('fix', [False, True])
def test_point_stabilization_preserves_phase_and_bounds_magnitude(dtype, amplitude, mirror, fix):
    data = np.full((3, 2), amplitude, dtype=dtype)
    original = data.copy()
    result = proc_lp.extrapolate_2d(data, np.array([[2.]]), 3, fix, mirror)
    multipliers = [.5, 1., .5] if fix else [2., 4., 8.]
    expected = np.column_stack([original, np.array(multipliers)[None, :] * original[:, -1:]])
    np.testing.assert_allclose(result, expected, rtol=8e-7, atol=1e-7)
    np.testing.assert_array_equal(data, original)
    np.testing.assert_array_equal(result[:, :2], original)
    assert result.dtype == data.dtype


@pytest.mark.parametrize('amplitude', [1e200, 1e-200, -1e200, -1e-200, 1e200j, -1e-200j])
def test_point_stabilization_avoids_squaring_the_signal_scale(amplitude):
    data = np.full((2, 2), amplitude)
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        result = proc_lp.extrapolate_2d(data, np.array([[2.]]), 1, True, '0')
    np.testing.assert_allclose(result[:, -1] / amplitude, [.5, .5], rtol=1e-14, atol=0)


@pytest.mark.parametrize('mirror', ['0', '180'])
def test_global_bound_uses_largest_modulus_not_largest_real_part(mirror):
    data = np.array([[1.+1j, -3.+4j], [-2.-1j, 1.+2j]])
    coefficient = 2.-1j
    predicted = coefficient * data[:, -1]
    limit = 5.
    expected = np.array([np.exp(1j*np.angle(z)) * limit**2 / abs(z)
                         if abs(z) > limit else z for z in predicted])
    result = proc_lp.extrapolate_2d(data, np.array([[coefficient]]), 1, True, mirror)
    np.testing.assert_allclose(result[:, -1], expected, rtol=1e-13, atol=1e-13)


@pytest.mark.parametrize('dtype,amplitude', SIGNALS)
@pytest.mark.parametrize('mirror', ['0', '180'])
@pytest.mark.parametrize('method', ['svd', 'qr', 'cholesky', 'tls'])
def test_public_lp2d_stabilizes_growing_exponential(dtype, amplitude, mirror, method):
    data = np.tile(amplitude * 2.**np.arange(6), (4, 1)).astype(dtype)
    result = proc_lp.lp2d(data, pred=3, P=1, M=1, fix_points=True,
                          mirror=mirror, method=method)
    expected = np.tile(amplitude * np.array([1., 2., 4., 8., 16., 32., 16., 32., 16.]), (4, 1))
    np.testing.assert_allclose(result, expected, rtol=3e-6, atol=2e-6)


@pytest.mark.parametrize('phase', [0., 2.3, 4.1])
def test_pipe_wrapper_preserves_global_phase_during_stabilization(phase):
    amplitude = np.exp(1j*phase)
    data = np.tile(amplitude * 2.**np.arange(6), (4, 1))
    header = pipe.create_empty_dic()
    header['FDSPECNUM'] = 4.
    header['FDF1QUADFLAG'] = 1.
    header['FDF2QUADFLAG'] = 0.
    updated, result = pipe_proc.lp2d(header, data, xOrd=1, yOrd=1,
                                    xSize=9, ySize=4, fix_pts=True)
    expected = np.tile(amplitude * np.array([1., 2., 4., 8., 16., 32., 16., 32., 16.]), (4, 1))
    np.testing.assert_allclose(result, expected, rtol=1e-12, atol=1e-12)
    assert updated['FDSIZE'] == 9
    assert updated['FDSPECNUM'] == 4
