"""Repacking must preserve each block's metadata, not repeat the first block.

Binary field layout and bit constants: OpenVnmrJ data.h at commit
0f6b0a4664def0cdf2ee9eb37cb2df7369f38ca3. Files are generated under tmp_path.
"""

import struct

import numpy as np
import pytest

from nmrglue.fileio import varian


@pytest.mark.parametrize('writer', [varian.write_fid, varian.write_fid_lowmem])
@pytest.mark.parametrize('shape', [(3, 4), (2, 2, 4)])
@pytest.mark.parametrize('dtype,status', [('>i2', 0x11), ('>i4', 0x15), ('>f4', 0x19)])
@pytest.mark.parametrize('repack', [False, True])
def test_repacking_uses_each_current_block_and_preserves_samples(tmp_path, writer, shape, dtype, status, repack):
    dtype = np.dtype(dtype)
    nblocks = int(np.prod(shape[:-1]))
    np_words = shape[-1]*2
    byte_count = np_words*dtype.itemsize
    file_values = (nblocks, 1, np_words, dtype.itemsize, byte_count, 28+byte_count, 0, status, 1)
    header = varian.fileheader2dic(file_values)
    headers, expected = [], []
    for block in range(nblocks):
        block_status = status | 0x80 | (0x100 if block % 2 else 0)
        mode = 0x10 if block % 2 else 0x01
        fields = (block-1, block_status, block+1, mode, 10+block,
                  block+.25, -block-.5, 2*block+.125, -3*block-.75)
        local = varian.blockheader2dic(fields)
        if repack:
            local['status'] = 0
            local['mode'] = 0
        headers.append(local)
        expected.append(fields)
    header['blockheader'] = headers
    values = np.arange(np.prod(shape)).reshape(shape)
    data = (values-4 + 1j*(2*values+1)).astype('complex128')
    path = tmp_path/'blocks.fid'
    writer(path, header, data, repack=repack, torder='flat')
    raw = path.read_bytes()
    assert struct.unpack('>6ihhi', raw[:32]) == file_values
    traces = data.reshape(nblocks, shape[-1])
    for block, fields in enumerate(expected):
        offset = 32+block*(28+byte_count)
        assert struct.unpack('>4hi4f', raw[offset:offset+28]) == fields
        samples = np.frombuffer(raw[offset+28:offset+28+byte_count], dtype=dtype)
        np.testing.assert_array_equal(samples[::2], traces[block].real)
        np.testing.assert_array_equal(samples[1::2], traces[block].imag)
    parsed, result = varian.read_fid(path, shape=shape, torder='flat', read_blockhead=True)
    np.testing.assert_array_equal(result, data)
    for actual, fields in zip(parsed['blockheader'], expected):
        assert [actual[key] for key in ('scale', 'status', 'index', 'mode', 'ctcount',
                                       'lpval', 'rpval', 'lvl', 'tlt')] == list(fields)
