"""Real FT packing checked by a dense trigonometric transform and native probes."""

from pathlib import Path
import shutil
import subprocess

import numpy as np
import pytest

from nmrglue.fileio import fileiobase, pipe
from nmrglue.process import pipe_proc, proc_base


def _matrix(size):
    modes = (size//2 - np.arange(size)) % size
    transform = np.empty((size, size))
    transform[:, 0] = 1.
    transform[:, -1] = (-1.)**modes
    for j in range(1, size//2):
        angle = 2*np.pi*modes*j/size
        transform[:, 2*j-1] = 2*np.cos(angle)
        transform[:, 2*j] = 2*np.sin(angle)
    return transform


def _header(shape, direct_complex, indirect_complex=False, transposed=False, inv=False):
    universal = fileiobase.create_blank_udic(len(shape))
    for axis, size in enumerate(shape):
        direct = axis == len(shape)-1
        universal[axis].update(size=size, complex=direct_complex if direct else indirect_complex,
                               sw=1000., obs=400., car=1800.,
                               time=not inv if direct else True, freq=inv if direct else False)
    header = pipe.create_dic(universal)
    if len(shape) == 2:
        header['FDSPECNUM'] = shape[0] / (2 if indirect_complex and not direct_complex else 1)
        header['FDSLICECOUNT'] = shape[0]
    if transposed:
        suffixes = {key[4:] for key in header if key.startswith('FDF1')}
        suffixes &= {key[4:] for key in header if key.startswith('FDF2')}
        for suffix in suffixes:
            a, b = 'FDF1'+suffix, 'FDF2'+suffix
            header[a], header[b] = header[b], header[a]
        header['FDDIMORDER'][:2] = [1., 2.]
        header['FDDIMORDER1'], header['FDDIMORDER2'] = 1., 2.
        header['FDTRANSPOSED'] = 1.
    return header


@pytest.mark.parametrize('size', [2, 4, 8, 12])
@pytest.mark.parametrize('leading', [(), (3,), (2, 3)])
@pytest.mark.parametrize('dtype', ['float32', 'float64'])
@pytest.mark.parametrize('strided', [False, True])
def test_real_transform_and_inverse_match_dense_trigonometric_oracle(size, leading, dtype, strided):
    shape = leading + (2*size,)
    points = np.arange(np.prod(shape)).reshape(shape)
    storage = (np.sin(points) + .1*np.cos(1.7*points)).astype(dtype)
    data = storage[..., ::2] if strided else storage[..., :size].copy()
    original = data.copy()
    transform = _matrix(size)
    forward = proc_base.rft(data)
    inverse = proc_base.irft(data)
    np.testing.assert_allclose(forward, data @ transform.T, rtol=2e-6, atol=2e-6)
    expected_inverse = np.linalg.solve(transform, data.reshape(-1, size).T).T.reshape(data.shape)
    np.testing.assert_allclose(inverse, expected_inverse, rtol=2e-6, atol=2e-6)
    np.testing.assert_allclose(proc_base.irft(forward), original, rtol=2e-6, atol=2e-6)
    np.testing.assert_array_equal(data, original)
    assert forward.shape == inverse.shape == data.shape
    assert forward.dtype == inverse.dtype == np.dtype('float32')


@pytest.mark.parametrize('size', [2, 4, 8, 12])
@pytest.mark.parametrize('leading', [(), (3,), (2, 3)])
def test_spectral_reorder_helpers_have_known_sample_permutations(size, leading):
    data = np.arange(np.prod(leading+(size,))).reshape(leading+(size,))
    original = data.copy()
    reordered = np.stack([data[..., (size//2-k) % size] for k in range(size)], axis=-1)
    swapped = np.stack([data[..., (k+size//2) % size] for k in range(size)], axis=-1)
    np.testing.assert_array_equal(proc_base.nmr_reorder(data), reordered)
    np.testing.assert_array_equal(proc_base.swap_halves(data), swapped)
    np.testing.assert_array_equal(data, original)


LAYOUTS = [(1, False, False), (1, True, False),
           (2, False, False), (2, False, True), (2, True, False), (2, True, True)]


@pytest.mark.parametrize('ndim,direct_complex,indirect_complex', LAYOUTS)
@pytest.mark.parametrize('size', [4, 8, 12])
@pytest.mark.parametrize('inv', [False, True])
@pytest.mark.parametrize('strided', [False, True])
def test_pipe_real_transform_projection_quadrature_and_flags(ndim, direct_complex, indirect_complex,
                                                            size, inv, strided):
    shape = (4, 2*size) if ndim == 2 else (2*size,)
    storage = (np.sin(np.arange(np.prod(shape)).reshape(shape))+.1).astype('float32')
    if direct_complex:
        storage = storage + 1j*(storage+.5)
    data = storage[..., ::2] if strided else storage[..., :size].copy()
    original = data.copy()
    header = _header(data.shape, direct_complex, indirect_complex, inv=inv)
    selected = data[::2].real if ndim == 2 and indirect_complex and not direct_complex else data.real
    matrix = _matrix(size)
    if inv:
        expected = np.linalg.solve(matrix, selected.reshape(-1, size).T).T.reshape(selected.shape)
    else:
        expected = selected @ matrix.T
    updated, result = pipe_proc.rft(header, data, inv=inv)
    np.testing.assert_allclose(result, expected, rtol=2e-6, atol=2e-6)
    np.testing.assert_array_equal(data, original)
    assert result.dtype == np.dtype('float32')
    assert updated['FDF2FTFLAG'] == (0. if inv else 1.)
    assert updated['FDF2QUADFLAG'] == updated['FDQUADFLAG'] == 1.
    assert updated['FDMAX'] == float(result.max())
    assert updated['FDMIN'] == float(result.min())


@pytest.mark.external_software
@pytest.mark.parametrize('direct_complex', [False, True])
@pytest.mark.parametrize('indirect_complex', [False, True])
@pytest.mark.parametrize('transposed', [False, True])
@pytest.mark.parametrize('inv', [False, True])
def test_synthetic_real_transform_matches_native_nmrpipe(tmp_path, direct_complex,
                                                        indirect_complex, transposed, inv):
    executable = shutil.which('nmrPipe')
    if executable is None or not Path('/bin/csh').is_file():
        pytest.skip('native RFT comparison requires nmrPipe and /bin/csh')
    data = np.arange(32, dtype='float32').reshape(4, 8)
    if direct_complex:
        data = data + 1j*(data+.5)
    header = _header(data.shape, direct_complex, indirect_complex, transposed, inv)
    source, target = tmp_path/'input.fid', tmp_path/'native.ft2'
    pipe.write(str(source), header, data)
    command = [executable, '-in', str(source), '-fn', 'RFT']
    if inv:
        command.append('-inv')
    command += ['-out', str(target)]
    subprocess.run(command, check=True, capture_output=True, timeout=20)
    native_header, native_data = pipe.read(target)
    actual_header, actual_data = pipe_proc.rft(header, data, inv=inv)
    np.testing.assert_allclose(actual_data, native_data, rtol=5e-6, atol=1e-5)
    for key in ['FDF1QUADFLAG', 'FDF2QUADFLAG', 'FDQUADFLAG', 'FDF1FTFLAG',
                'FDF2FTFLAG', 'FDSPECNUM', 'FDSLICECOUNT', 'FDSIZE']:
        assert actual_header[key] == native_header[key], key
