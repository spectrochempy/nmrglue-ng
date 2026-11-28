"""Direction and calibration; integer reference: NMRPipe 13.0 Rev 2026.072.12.03."""

import numpy as np
import pytest

import nmrglue as ng


def _header(data, frequency=True):
    udic = ng.fileiobase.create_blank_udic(data.ndim)
    for axis, size in enumerate(data.shape):
        udic[axis].update(size=size, obs=400., sw=8000., car=1800.,
                          complex=np.iscomplexobj(data), time=not frequency,
                          freq=frequency)
    return ng.pipe.create_dic(udic)


@pytest.mark.parametrize('dtype', [np.float32, np.float64, np.complex64, np.complex128])
@pytest.mark.parametrize('ndim', [1, 2])
@pytest.mark.parametrize('direction', ['rs', 'ls'])
@pytest.mark.parametrize('points', [1., -2.])
@pytest.mark.parametrize('sw', [False, True])
@pytest.mark.parametrize('frequency', [False, True])
def test_integer_direction_matches_roll(dtype, ndim, direction, points, sw, frequency):
    data = np.zeros((2, 16), dtype=dtype)
    data[0, 6] = 1
    data[1, 8] = 2
    if ndim == 1:
        data = data[0]
    original = data.copy()
    signed = points if direction == 'rs' else -points
    _, result = ng.pipe_proc.fsh(_header(data, frequency), data, direction, points, sw=sw)
    np.testing.assert_allclose(result, np.roll(original, int(signed), axis=-1), atol=3e-6)
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize('direction', ['rs', 'ls'])
@pytest.mark.parametrize('points', [1., -.75])
@pytest.mark.parametrize('sw', [False, True])
@pytest.mark.parametrize('frequency', [False, True])
def test_shift_calibration(direction, points, sw, frequency):
    data = np.zeros(16, np.complex64)
    data[6] = 1
    dic = _header(data, frequency)
    before = dic.copy()
    signed = points if direction == 'rs' else -points
    updated, result = ng.pipe_proc.fsh(dic, data, direction, points, sw=sw)
    delta = signed if frequency and sw else 0
    assert updated['FDF2CENTER'] == before['FDF2CENTER'] + delta
    assert updated['FDF2ORIG'] == before['FDF2ORIG'] + delta * 500
    old_axis = ng.pipe.make_uc(before, data)
    new_axis = ng.pipe.make_uc(updated, result)
    assert new_axis.ppm(6 + delta) == pytest.approx(old_axis.ppm(6), abs=1e-12)


@pytest.mark.parametrize('dtype', [np.complex64, np.complex128])
@pytest.mark.parametrize('size', [5, 8])
@pytest.mark.parametrize('direction', ['rs', 'ls'])
@pytest.mark.parametrize('points', [.5, -.75, 1.25])
@pytest.mark.parametrize('sw', [False, True])
def test_fractional_direction_matches_finite_dft(dtype, size, direction, points, sw):
    data = np.arange(4 * size).reshape(2, 2 * size).astype(dtype)
    data += 1j * (data.real % 7)
    data = data[:, ::-2]
    original = data.copy()
    signed = points if direction == 'rs' else -points
    grid = np.arange(size)
    offsets = grid[None, :] - grid[:, None] + signed
    weights = np.exp(2j * np.pi * offsets[..., None] * grid / size).mean(axis=-1)
    expected = data @ weights.T
    _, result = ng.pipe_proc.fsh(_header(data), data, direction, points, sw=sw)
    tolerance = 5e-6 if dtype == np.complex64 else 1e-12
    np.testing.assert_allclose(result, expected, rtol=tolerance, atol=tolerance)
    np.testing.assert_array_equal(data, original)
