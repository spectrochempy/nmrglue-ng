"""Only NBMASK's low four bits count physical Varian block headers.

OpenVnmrJ data.h, 0f6b0a4664def0cdf2ee9eb37cb2df7369f38ca3, defines
NBMASK=0xf and stores S_NI3=0x10000 in nbheaders. Other bits remain metadata.
Synthetic bytes qualify this storage rule, not native 4D acquisition semantics.
"""

import io
import struct

import numpy as np
import pytest

from nmrglue.fileio import varian


FORMATS = [('>i2', 0x11), ('>i4', 0x15), ('>f4', 0x19)]
BLOCK = (0, 0x19, 1, 0, 3, .25, -.5, .125, -.75)
HYPER = (0, 2, 0, 0, 0, 1.25, -2.5, 0., 0.)


def _body(words, count, block):
    return (struct.pack('>4hi4f', *block)
            + (struct.pack('>4hi4f', *HYPER) if count >= 2 else b'')
            + bytes(28*max(count-2, 0)) + words.tobytes())


def _input(path, dtype, status, count, flags, ntraces):
    dtype = np.dtype(dtype)
    if count >= 2:
        status |= 0x20
    values = np.arange(4*ntraces*10).reshape(4, ntraces, 10)-11
    values[..., 1::2] *= -3
    if dtype.kind == 'f':
        values = values.astype(float)/4
    tbytes = 10*dtype.itemsize
    fields = (4, ntraces, 10, dtype.itemsize, tbytes,
              28*count+ntraces*tbytes, 0, status, flags | count)
    raw = struct.pack('>6ihhi', *fields)
    block_header = (BLOCK[0], status | 0x80, *BLOCK[2:])
    raw += b''.join(_body(block.astype(dtype), count, block_header) for block in values)
    path.write_bytes(raw)
    expected = values[..., ::2]+1j*values[..., 1::2]
    return expected.reshape(4*ntraces, 5), fields


@pytest.mark.parametrize('dtype,status', FORMATS)
@pytest.mark.parametrize('count', [1, 2, 4])
@pytest.mark.parametrize('flags', [0, 0x10, 0x10000])
@pytest.mark.parametrize('ntraces', [1, 3])
@pytest.mark.parametrize('read_headers', [False, True])
def test_readers_use_physical_count_and_preserve_raw_word(tmp_path, dtype, status, count, flags, ntraces, read_headers):
    path = tmp_path/'fid'
    expected, fields = _input(path, dtype, status, count, flags, ntraces)
    before = path.read_bytes()
    for reader in [varian.read_fid, varian.read_fid_ntraces]:
        header, output = reader(path, as_2d=True, read_blockhead=read_headers)
        assert header['nbheaders'] == flags | count
        assert header['bbytes'] == fields[5]
        np.testing.assert_array_equal(output, expected)
        if read_headers:
            assert len(header['blockheader']) == 4
            assert header['blockheader'][0]['index'] == 1
            assert ('hyperhead' in header['blockheader'][0]) == (count >= 2)
    if ntraces == 1:
        header, lazy = varian.read_fid_lowmem(path, shape=expected.shape)
        assert header['nbheaders'] == flags | count
        np.testing.assert_array_equal(lazy[1::2, ::-2], expected[1::2, ::-2])
        np.testing.assert_array_equal(lazy.transpose()[...], expected.T)
    assert path.read_bytes() == before


@pytest.mark.parametrize('dtype,status', FORMATS)
@pytest.mark.parametrize('count', [1, 2, 4])
@pytest.mark.parametrize('flags', [0, 0x10, 0x10000])
def test_put_block_writes_only_counted_headers(dtype, status, count, flags):
    words = np.arange(10).astype(dtype)
    output = io.BytesIO()
    block = (BLOCK[0], status | 0x80 | (0x20 if count >= 2 else 0), *BLOCK[2:])
    varian.put_block(output, words, count | flags, block, HYPER)
    assert output.getvalue() == _body(words, count, block)


@pytest.mark.parametrize('writer', [varian.write_fid, varian.write_fid_lowmem])
@pytest.mark.parametrize('dtype,status', FORMATS)
@pytest.mark.parametrize('flags', [0, 0x10, 0x10000])
def test_writers_keep_encoded_word_and_physical_byte_count(tmp_path, writer, dtype, status, flags):
    dtype = np.dtype(dtype)
    fields = (4, 1, 10, dtype.itemsize, 10*dtype.itemsize,
              28+10*dtype.itemsize, 0, status, flags | 1)
    header = varian.fileheader2dic(fields)
    values = np.arange(20).reshape(4, 5)
    data = (values-2+1j*(3*values+1)).astype('complex128')
    path = tmp_path/'written.fid'
    writer(path, header, data)
    raw = path.read_bytes()
    assert struct.unpack('>6ihhi', raw[:32]) == fields
    assert header['nbheaders'] == flags | 1
    assert header['bbytes'] == fields[5]
    assert len(raw) == 32+4*fields[5]
    for block in range(4):
        offset = 32+block*fields[5]+28
        samples = np.frombuffer(raw[offset:offset+fields[4]], dtype=dtype)
        np.testing.assert_array_equal(samples[::2], data[block].real)
        np.testing.assert_array_equal(samples[1::2], data[block].imag)
    parsed, result = varian.read_fid(path, shape=data.shape)
    assert parsed['nbheaders'] == flags | 1
    np.testing.assert_array_equal(result, data)
