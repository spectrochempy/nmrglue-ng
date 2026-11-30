"""Separable profile ratios are invariant to a finite common intensity factor.

The scale model is (1, a1, a2, ...), independently of orthogonal peak mass.
"""
from decimal import DefaultContext, Inexact, ROUND_FLOOR, localcontext

import numpy as np
import pytest

from nmrglue.analysis import linesh


LAYOUTS = [((3,), 0), ((3, 4), 0), ((3, 4), 1),
           ((3, 4, 5), 0), ((3, 4, 5), 1), ((3, 4, 5), 2)]
FLOATS = [('float16', 15, -8), ('float32', 127, -140), ('float64', 1023, -1050),
          ('complex64', 127, -140), ('complex128', 1023, -1050)]


@pytest.mark.parametrize('shape,axis', LAYOUTS)
@pytest.mark.parametrize('dtype,large,tiny', FLOATS)
@pytest.mark.parametrize('intensity', ['ordinary', 'large', 'tiny'])
def test_separable_scale_ratios_keep_dtype_and_global_intensity_invariance(
        shape, axis, dtype, large, tiny, intensity):
    profile = np.exp2(-np.arange(shape[axis], dtype=float))
    base = np.ones(shape)
    for dim, length in enumerate(shape):
        view = [1] * len(shape)
        view[dim] = length
        base *= np.exp2(-np.arange(length, dtype=float)).reshape(view)
    factor = -1. if intensity == 'ordinary' else np.ldexp(1., large if intensity == 'large' else tiny)
    values = np.empty(shape, dtype=dtype)
    if np.dtype(dtype).kind == 'c':
        values.real = base * factor
        values.imag = base * factor
    else:
        values[:] = base * factor
    assert np.isfinite(values).all()
    backing = np.zeros(tuple(2 * length for length in shape), dtype=dtype)
    selection = tuple(slice(None, None, 2) for _ in shape)
    data = backing[selection]
    data[:] = values
    before = backing.copy()
    data.setflags(write=False)
    centers = [tuple(0 for _ in shape), tuple(length // 2 for length in shape),
               tuple(length - 1 for length in shape)]
    tolerance = 2e-3 if dtype == 'float16' else 3e-6 if dtype in ('float32', 'complex64') else 2e-14
    for actual_axis in [axis, axis - len(shape)]:
        with np.errstate(over='raise', invalid='raise', divide='raise'):
            actual = linesh.estimate_scales(data, centers, (1,) * len(shape), actual_axis)
        for center, result in zip(centers, actual):
            lo, hi = max(center[axis] - 1, 0), min(center[axis] + 2, shape[axis])
            expected = profile[lo + 1:hi] / profile[lo]
            assert result.dtype == np.dtype(dtype)
            assert np.isfinite(result).all()
            np.testing.assert_allclose(result, expected, rtol=0, atol=tolerance)
    np.testing.assert_array_equal(backing, before)


@pytest.mark.parametrize('dtype', ['int8', 'int16', 'int32', 'int64',
                                   'uint8', 'uint16', 'uint32', 'uint64'])
@pytest.mark.parametrize('axis', [0, 1])
@pytest.mark.parametrize('large', [False, True])
def test_integer_projection_does_not_overflow_before_ratio(dtype, axis, large):
    bits = np.iinfo(dtype).bits
    factor = 2 ** (bits - 3) if large else 1
    data = np.array([[2 * factor] * 8, [factor] * 8], dtype=dtype)
    if axis:
        data = data.T
    before = data.copy()
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        actual = linesh.estimate_scales(data, [(0, 0)], (10, 10), axis)
    assert actual[0].dtype == np.dtype('float64')
    np.testing.assert_array_equal(actual[0], [.5])
    np.testing.assert_array_equal(data, before)


@pytest.mark.parametrize('dtype,large', [('float32', 127), ('float64', 1023)])
def test_stable_scale_estimates_initialize_a_separable_gaussian_fit(dtype, large):
    x = np.arange(33, dtype=float)
    gaussian = np.exp(-4 * np.log(2) * ((x - 16.) / 4.)**2)
    profile = np.array([1., .5, .25])
    data = 3 * profile[:, None] * gaussian
    extreme = (profile[:, None] * gaussian * np.ldexp(1., large)).astype(dtype)
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        scale = linesh.estimate_scales(extreme, [(1, 16)], (5, 40), 0)[0]
    parameters, amplitudes, status = linesh.fit_NDregion(
        data, ['s', 'g'], [[scale, [15.8, 4.5]]], [2.8],
    )
    assert status in (1, 2, 3, 4)
    np.testing.assert_allclose(parameters, [[[.5, .25], [16., 4.]]], rtol=0, atol=2e-7)
    np.testing.assert_allclose(amplitudes, [3.], rtol=0, atol=2e-7)


@pytest.mark.parametrize('dtype,large,tiny', FLOATS)
def test_no_centers_returns_no_estimates(dtype, large, tiny):
    assert linesh.estimate_scales(np.ones((3, 4), dtype=dtype), [], (1, 1)) == []


@pytest.mark.parametrize('dtype', ['float32', 'float64', 'complex64', 'complex128'])
@pytest.mark.parametrize('axis', [0, 1])
def test_masked_orthogonal_points_do_not_enter_the_scale_projection(dtype, axis):
    data = np.array([[2., 1., 900., 3.], [1., .5, 700., 1.5],
                     [.5, .25, 500., .75]], dtype=dtype)
    mask = np.zeros(data.shape, dtype=bool)
    mask[:, 2] = True
    data = np.ma.array(data, mask=mask)
    if axis:
        data = data.T
    actual = linesh.estimate_scales(data, [(1, 1)], (10, 10), axis)[0]
    assert np.ma.isMaskedArray(actual)
    assert not np.ma.getmaskarray(actual).any()
    np.testing.assert_allclose(actual, [.5, .25], rtol=0, atol=2e-7)


@pytest.mark.parametrize('dtype', ['float64', 'complex128'])
def test_fully_masked_projection_retains_masked_parameters(dtype):
    data = np.ma.masked_all((3, 4), dtype=dtype)
    actual = linesh.estimate_scales(data, [(1, 1)], (10, 10), 0)[0]
    assert np.ma.isMaskedArray(actual)
    assert np.ma.getmaskarray(actual).all()


@pytest.mark.parametrize('dtype', ['>f2', '>f4', '>f8', '>c8', '>c16'])
@pytest.mark.parametrize('axis', [0, 1])
def test_explicit_byteorder_inputs_keep_native_ratio_dtype(dtype, axis):
    data = np.array([[2., 2.], [1., 1.]], dtype=dtype)
    if axis:
        data = data.T
    actual = linesh.estimate_scales(data, [(0, 0)], (4, 4), axis)[0]
    assert actual.dtype == np.dtype(dtype).newbyteorder('=')
    np.testing.assert_array_equal(actual, [.5])


@pytest.mark.parametrize('axis', [0, 1])
def test_integer_cancellation_is_exact_before_conversion(axis):
    data = np.array([[2**53, 1, -2**53], [0, 1, 1]], dtype='int64')
    if axis:
        data = data.T
    actual = linesh.estimate_scales(data, [(0, 0)], (10, 10), axis)[0]
    np.testing.assert_array_equal(actual, [2.])


@pytest.mark.parametrize('axis', [0, 1])
@pytest.mark.parametrize('overflow_intermediate', [False, True])
@pytest.mark.parametrize('complex_input', [False, True])
def test_small_cancellation_residuals_survive_large_floating_terms(
        axis, overflow_intermediate, complex_input):
    if overflow_intermediate:
        values = [[1e308, 1e308, -1e308, -1e308, 1e-100], [0, 0, 0, 0, 2e-100]]
    else:
        values = [[1e308, -1e308, 1e-100], [0, 0, 2e-100]]
    data = np.array(values, dtype='complex128' if complex_input else 'float64')
    if complex_input:
        data.imag = data.real
    if axis:
        data = data.T
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        actual = linesh.estimate_scales(data, [(0, 0)], (10, 10), axis)[0]
    np.testing.assert_array_equal(actual, [2.])


@pytest.mark.parametrize('dtype', [np.longdouble, np.clongdouble])
def test_extended_precision_projection_range_remains_available(dtype):
    real_dtype = np.empty((), dtype=dtype).real.dtype
    large = np.ldexp(real_dtype.type(1), np.finfo(real_dtype).maxexp - 1)
    data = np.empty((2, 4), dtype=dtype)
    data.real[0] = large
    data.real[1] = large / 2
    if np.iscomplexobj(data):
        data.imag = data.real
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        actual = linesh.estimate_scales(data, [(0, 0)], (10, 10), 0)[0]
    assert actual.dtype == np.dtype(dtype)
    np.testing.assert_array_equal(actual, [.5])


def test_zero_reference_retains_numpy_division_errors():
    with np.errstate(divide='raise', invalid='raise'):
        with pytest.raises(FloatingPointError):
            linesh.estimate_scales(np.zeros((2, 3)), [(0, 0)], (10, 10))


@pytest.mark.parametrize('complex_input', [False, True])
@pytest.mark.parametrize('masked_row', [False, True])
def test_precise_fallback_preserves_masked_projection_parameters(complex_input, masked_row):
    data = np.empty((3, 8), dtype='complex128' if complex_input else 'float64')
    data.real[:] = np.array([1., .5, .25])[:, None] * 1e308
    if complex_input:
        data.imag = data.real
    mask = np.zeros(data.shape, dtype=bool)
    mask[:, 1::2] = True
    if masked_row:
        mask[1] = True
    data = np.ma.array(data, mask=mask)
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        actual = linesh.estimate_scales(data, [(0, 0)], (10, 10), 0)[0]
    np.testing.assert_array_equal(np.ma.getmaskarray(actual), [masked_row, False])
    np.testing.assert_array_equal(actual.compressed(), [.25] if masked_row else [.5, .25])


def test_precise_fallback_is_independent_of_the_callers_decimal_context():
    data = np.array([[1e308] * 4, [1e308 / 3] * 4])
    with localcontext() as context:
        context.prec = 7
        context.traps[Inexact] = True
        before = context.copy()
        actual = linesh.estimate_scales(data, [(0, 0)], (10, 10), 0)[0]
        assert context.prec == before.prec
        assert context.traps == before.traps
        assert context.flags == before.flags
    np.testing.assert_allclose(actual, [1 / 3], rtol=0, atol=2e-16)


def test_precise_fallback_is_independent_of_global_decimal_defaults(monkeypatch):
    monkeypatch.setattr(DefaultContext, 'prec', 3)
    monkeypatch.setattr(DefaultContext, 'rounding', ROUND_FLOOR)
    monkeypatch.setattr(DefaultContext, 'Emax', 9)
    monkeypatch.setattr(DefaultContext, 'Emin', -9)
    monkeypatch.setattr(DefaultContext, 'clamp', 1)
    monkeypatch.setitem(DefaultContext.traps, Inexact, True)
    data = np.array([[1e308] * 4, [1e308 / 3] * 4])
    actual = linesh.estimate_scales(data, [(0, 0)], (10, 10), 0)[0]
    np.testing.assert_allclose(actual, [1 / 3], rtol=0, atol=2e-16)
    assert DefaultContext.Emax == 9
    assert DefaultContext.traps[Inexact]
