"""Integer shifts retain sample truncation and calibrate by that same count.

RS/LS/CS are integer shifts per NMRPipe's developer reference:
https://www.nmrscience.com/ref/nmrpipe/rs.html
https://www.nmrscience.com/ref/nmrpipe/cs.html
Legacy nmrglue sample conversion truncates toward zero, unlike NMRPipe's
nearest rounding. These tests preserve that API and check independent axes.
"""
from copy import deepcopy

import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize('operation', ['rs', 'ls', 'cs_rs', 'cs_ls'])
@pytest.mark.parametrize('points,integer', [(-2.7, -2), (-.9, 0), (0., 0), (.9, 0), (2.7, 2), (2., 2)])
@pytest.mark.parametrize('transposed', [False, True])
@pytest.mark.parametrize('dtype', ['float32', 'complex64'])
@pytest.mark.parametrize('frequency,sw', [(True, True), (True, False), (False, True)])
def test_shift_coordinates_use_actual_integer_sample_displacement(
        operation, points, integer, transposed, dtype, frequency, sw):
    udic = ng.fileiobase.create_blank_udic(2)
    for axis in range(2):
        udic[axis].update(size=8, complex=dtype == 'complex64', sw=800., obs=400.,
                          car=2000., time=not frequency, freq=frequency)
    header = ng.pipe.create_dic(udic)
    if transposed:
        header['FDDIMORDER'] = [1., 2., 3., 4.]
        header['FDDIMORDER1'], header['FDDIMORDER2'] = 1., 2.
        header['FDTRANSPOSED'] = 1.
    fn = 'FDF1' if transposed else 'FDF2'
    header[fn + 'CENTER'], header[fn + 'ORIG'] = 5., 1700.
    header[fn + 'APOD'], header[fn + 'TDSIZE'] = 5., 4.
    old = deepcopy(header)
    storage = np.arange(128, dtype='float32').reshape(8, 16) - 35
    if dtype == 'complex64':
        storage = storage + 1j * (2 - storage)
    data = storage.astype(dtype)[:, ::2]
    original = data.copy()
    circular = operation.startswith('cs_')
    direction = operation.split('_')[-1]
    signed = integer if direction == 'rs' else -integer
    expected = np.zeros_like(data)
    for row in range(8):
        for point in range(8):
            source = point - signed
            if circular or 0 <= source < 8:
                expected[row, point] = original[row, source % 8]
    if circular:
        returned, actual = ng.pipe_proc.cs(header, data, direction, pts=points, sw=sw)
    else:
        returned, actual = getattr(ng.pipe_proc, direction)(header, data, **{direction: points}, sw=sw)
    assert returned is header
    np.testing.assert_array_equal(actual, expected)
    np.testing.assert_array_equal(data, original)
    assert actual.dtype == original.dtype
    displacement = signed if frequency and sw else 0
    assert header[fn + 'CENTER'] == old[fn + 'CENTER'] + displacement
    assert header[fn + 'ORIG'] == old[fn + 'ORIG'] + 100 * displacement
    scale = ng.pipe.make_uc(header, actual).ppm_scale()
    before_scale = ng.pipe.make_uc(old, original).ppm_scale()
    np.testing.assert_allclose(scale, before_scale + displacement / 4, rtol=0, atol=2e-14)
    size = min(8, max(0, 5 + signed)) if sw and not frequency and not circular else 5.
    assert header[fn + 'APOD'] == size
    assert header[fn + 'TDSIZE'] == (size if sw and not frequency and not circular else 4.)
    changed = {fn + 'CENTER', fn + 'ORIG', fn + 'APOD', fn + 'TDSIZE',
               'FDMAX', 'FDMIN', 'FDDISPMAX', 'FDDISPMIN', 'FDSCALEFLAG'}
    for key in old:
        if key not in changed:
            assert header[key] == old[key]


@pytest.mark.parametrize('direction', ['rs', 'ls'])
@pytest.mark.parametrize('points', [-2.7, -.9, .9, 2.7])
def test_fractional_circular_counts_preserve_existing_wrapped_negation(direction, points):
    data = np.array([1., 2., 3., 4., 5., 6., 7., 8.])
    udic = ng.fileiobase.create_blank_udic(1)
    udic[0].update(size=8, complex=False, time=False, freq=True)
    header = ng.pipe.create_dic(udic)
    signed = int(points) * (1 if direction == 'rs' else -1)
    expected = np.array([data[(point - signed) % 8] for point in range(8)])
    for point in range(8):
        if signed > 0 and point < signed or signed < 0 and point >= 8 + signed:
            expected[point] *= -1
    before = deepcopy(header)
    _, actual = ng.pipe_proc.cs(header, data, direction, points, neg=True, sw=True)
    np.testing.assert_array_equal(actual, expected)
    assert header['FDF2CENTER'] == before['FDF2CENTER'] + signed
