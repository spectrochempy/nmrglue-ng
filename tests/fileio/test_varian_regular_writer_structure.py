"""Physical sizes follow OpenVnmrJ data.h (0f6b0a4664def0cdf2ee9eb37cb2df7369f38ca3)."""

import copy
import struct
import warnings

import numpy as np
import pytest

from nmrglue.fileio import varian


FORMATS = [('>i2', 0x11), ('>i4', 0x15), ('>f4', 0x19)]
NAMES = ('nblocks', 'ntraces', 'np', 'ebytes', 'tbytes', 'bbytes',
         'vers_id', 'status', 'nbheaders')


def _check_output(tmp_path, dtype, status, shape, mismatch, correct, count=1, flags=0, repack=False):
    dtype = np.dtype(dtype)
    nblocks = int(np.prod(shape[:-1]))
    nwords = 2 * shape[-1]
    tbytes = nwords * dtype.itemsize
    bbytes = 28 * count + tbytes
    if count >= 2:
        status |= 0x20
    expected = (nblocks, 1, nwords, dtype.itemsize, tbytes, bbytes, 3, status, flags | count)
    header = varian.fileheader2dic(expected)
    bad = {'nblocks': nblocks + 2, 'ntraces': 3, 'np': nwords + 2,
           'ebytes': dtype.itemsize * 2, 'tbytes': tbytes + 8, 'bbytes': bbytes + 12}
    for key in bad if mismatch == 'all' else [mismatch]:
        if key in bad:
            header[key] = bad[key]
    if mismatch == 'odd-np':
        header['np'] = nwords + 1
    blocks, binary_headers = [], []
    for block in range(nblocks):
        ordinary = (block, status, block + 1, 0, block + 3, block + .25, -block - .5, 0., 0.)
        local = varian.blockheader2dic(ordinary)
        raw = struct.pack('>4hi4f', *ordinary)
        if count >= 2:
            hyper = (7 + block, 2, 8, 9, 123, block + 1.25, -block - 2.5, .125, -.25)
            local['hyperhead'] = varian.hyperheader2dic(hyper)
            raw += struct.pack('>4hi4f', *hyper)
        raw += bytes(28 * max(count - 2, 0))
        blocks.append(local)
        binary_headers.append(raw)
    header['blockheader'] = blocks
    snapshot = copy.deepcopy(header)
    values = np.arange(np.prod(shape)).reshape(shape) - 7
    data = values + 1j * (2 * values + 1)
    if dtype.kind == 'f':
        data = data / 4
    original = data.copy()
    output = tmp_path / 'output.fid'
    with warnings.catch_warnings(record=True):
        warnings.simplefilter('always')
        varian.write_fid(output, header, data, correct=correct, repack=repack, torder='flat')
    raw = output.read_bytes()
    expected_fields = expected if correct else tuple(snapshot[key] for key in NAMES)
    assert struct.unpack('>6ihhi', raw[:32]) == expected_fields
    assert tuple(header[key] for key in NAMES) == expected_fields
    np.testing.assert_array_equal(data, original)
    flat = data.reshape(nblocks, shape[-1])
    for block in range(nblocks):
        start = 32 + block * bbytes
        assert raw[start:start + 28 * count] == binary_headers[block]
        words = np.frombuffer(raw[start + 28 * count:start + bbytes], dtype=dtype)
        np.testing.assert_array_equal(words[::2], flat[block].real)
        np.testing.assert_array_equal(words[1::2], flat[block].imag)
    assert len(raw) == 32 + nblocks * bbytes
    if correct:
        _, eager = varian.read_fid(output, as_2d=True)
        _, lazy = varian.read_fid_lowmem(output, shape=flat.shape, torder='flat')
        np.testing.assert_array_equal(eager, flat)
        np.testing.assert_array_equal(lazy[:], flat.squeeze())
        np.testing.assert_array_equal(lazy[::-1, ::2], flat[::-1, ::2].squeeze())
        np.testing.assert_array_equal(lazy.transpose()[...], flat.T.squeeze())
    else:
        assert header == snapshot


@pytest.mark.parametrize('dtype,status', FORMATS)
@pytest.mark.parametrize('shape', [(4,), (2, 3), (2, 2, 3)])
@pytest.mark.parametrize('mismatch', ['np', 'odd-np', 'nblocks', 'ntraces', 'ebytes', 'tbytes', 'bbytes', 'all', 'none'])
@pytest.mark.parametrize('correct', [False, True])
def test_regular_writer_physical_header(tmp_path, dtype, status, shape, mismatch, correct):
    _check_output(tmp_path, dtype, status, shape, mismatch, correct)


@pytest.mark.parametrize('dtype,status', FORMATS)
@pytest.mark.parametrize('count', [1, 2, 4])
@pytest.mark.parametrize('flags', [0, 0x10000])
def test_corrected_offsets_include_counted_headers(tmp_path, dtype, status, count, flags):
    _check_output(tmp_path, dtype, status, (3, 5), 'all', True, count, flags, repack=True)
