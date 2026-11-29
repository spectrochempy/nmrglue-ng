"""Time sizes follow integer zero-padded shifts, not allocated vector length.

NMRPipe RS/LS manuals specify NDAPOD/NDTDSIZE updates with -sw:
https://www.nmrscience.com/ref/nmrpipe/rs.html
https://www.nmrscience.com/ref/nmrpipe/ls.html
NMRPipe 13.0 executable probes establish APOD precedence, zero-APOD fallback
and clipping. Fractional point rounding compatibility is a separate topic.
"""
from copy import deepcopy
import shutil
import subprocess

import numpy as np
import pytest

import nmrglue as ng


def _input(apod, complex_data, ndim=1, transposed=False):
    udic = ng.fileiobase.create_blank_udic(ndim)
    for axis in range(ndim):
        udic[axis].update(size=8, complex=complex_data, sw=800., obs=400., car=2000.)
    header = ng.pipe.create_dic(udic)
    if transposed:
        header['FDDIMORDER'] = [1., 2., 3., 4.]
        header['FDDIMORDER1'], header['FDDIMORDER2'] = 1., 2.
        header['FDTRANSPOSED'] = 1.
    fn = 'FDF1' if transposed else 'FDF2'
    header[fn + 'APOD'] = apod
    header[fn + 'TDSIZE'] = 4.
    data = np.arange(8 ** ndim, dtype='float32').reshape((8,) * ndim) - 3
    if complex_data:
        data = (data + 1j * (2 - data)).astype('complex64')
    return header, data, fn


def _shifted(data, signed_right):
    expected = np.zeros_like(data)
    for index in np.ndindex(data.shape):
        source = index[-1] - signed_right
        if 0 <= source < data.shape[-1]:
            expected[index] = data[index[:-1] + (source,)]
    return expected


@pytest.mark.parametrize('operation', ['rs', 'ls'])
@pytest.mark.parametrize('count', [-12, -2, 0, 2, 12])
@pytest.mark.parametrize('apod', [0., 3., 8.])
@pytest.mark.parametrize('complex_data', [False, True])
@pytest.mark.parametrize('ndim,transposed', [(1, False), (2, False), (2, True)])
def test_time_sizes_follow_apod_signed_shift_and_storage_bounds(
        operation, count, apod, complex_data, ndim, transposed):
    header, data, fn = _input(apod, complex_data, ndim, transposed)
    before_header, before = deepcopy(header), data.copy()
    signed = count if operation == 'rs' else -count
    returned, actual = getattr(ng.pipe_proc, operation)(
        header, data, **{operation: float(count)}, sw=True)
    expected = _shifted(before, signed)
    expected_size = min(8, max(0, (apod or 8) + signed))
    assert returned is header
    assert header[fn + 'APOD'] == expected_size
    assert header[fn + 'TDSIZE'] == expected_size
    np.testing.assert_array_equal(actual, expected)
    np.testing.assert_array_equal(data, before)
    for key, value in before_header.items():
        if key not in {fn + 'APOD', fn + 'TDSIZE', 'FDMAX', 'FDMIN',
                       'FDDISPMAX', 'FDDISPMIN', 'FDSCALEFLAG'}:
            assert header[key] == value
    assert header['FDMAX'] == expected.real.max()
    assert header['FDMIN'] == expected.real.min()


@pytest.mark.parametrize('operation', ['rs', 'ls'])
@pytest.mark.parametrize('count', [-2, 0, 2])
@pytest.mark.parametrize('frequency,sw', [(False, False), (True, False), (True, True)])
@pytest.mark.parametrize('complex_data', [False, True])
def test_shift_time_size_fix_preserves_frequency_and_no_sw_controls(
        operation, count, frequency, sw, complex_data):
    header, data, fn = _input(3., complex_data)
    header[fn + 'FTFLAG'] = float(frequency)
    old = deepcopy(header)
    signed = count if operation == 'rs' else -count
    _, actual = getattr(ng.pipe_proc, operation)(header, data, **{operation: count}, sw=sw)
    np.testing.assert_array_equal(actual, _shifted(data, signed))
    assert header[fn + 'APOD'] == 3.
    assert header[fn + 'TDSIZE'] == 4.
    assert header[fn + 'CENTER'] == old[fn + 'CENTER'] + (signed if frequency and sw else 0)
    assert header[fn + 'ORIG'] == old[fn + 'ORIG'] + (100 * signed if frequency and sw else 0)


@pytest.mark.external_software
@pytest.mark.parametrize('operation', ['rs', 'ls'])
@pytest.mark.parametrize('count', [-12, -2, 0, 2, 12])
@pytest.mark.parametrize('apod', [0., 3., 8.])
@pytest.mark.parametrize('complex_data', [False, True])
def test_integer_time_shift_matches_nmrpipe(tmp_path, operation, count, apod, complex_data):
    executable = shutil.which('nmrPipe')
    if executable is None:
        pytest.skip('nmrPipe executable not available on PATH')
    header, data, fn = _input(apod, complex_data)
    original = tmp_path / 'input.fid'
    reference = tmp_path / 'reference.fid'
    ng.pipe.write(str(original), header, data)
    subprocess.run([executable, '-in', str(original), '-fn', operation.upper(),
                    '-' + operation, str(count), '-sw', '-out', str(reference)],
                   check=True, capture_output=True, timeout=30)
    expected_header, expected = ng.pipe.read(str(reference))
    actual_header, actual = getattr(ng.pipe_proc, operation)(
        header, data, **{operation: count}, sw=True)
    np.testing.assert_array_equal(actual, expected)
    for suffix in ['APOD', 'TDSIZE', 'CENTER', 'ORIG', 'CAR', 'SW']:
        assert actual_header[fn + suffix] == expected_header[fn + suffix]
