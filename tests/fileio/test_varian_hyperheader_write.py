"""Preserve supplied hyperheaders using OpenVnmrJ's binary structures.

Reference: OpenVnmrJ data.h, 0f6b0a4664def0cdf2ee9eb37cb2df7369f38ca3,
hypercmplxbhead and NBMASK. This qualifies storage, not native processing.
"""

import copy
import struct

import numpy as np
import pytest

from nmrglue.fileio import varian


@pytest.fixture(autouse=True)
def close_failed_outputs(monkeypatch):
    open_towrite = varian.fileiobase.open_towrite
    opened = []

    def tracked_open(*args, **kwargs):
        stream = open_towrite(*args, **kwargs)
        opened.append(stream)
        return stream

    monkeypatch.setattr(varian.fileiobase, 'open_towrite', tracked_open)
    yield
    for stream in opened:
        stream.close()


@pytest.mark.parametrize('writer', [varian.write_fid, varian.write_fid_lowmem])
@pytest.mark.parametrize('dtype,status', [('>i2', 0x11), ('>i4', 0x15), ('>f4', 0x19)])
@pytest.mark.parametrize('shape', [(5,), (3, 5), (2, 2, 5)])
@pytest.mark.parametrize('count', [1, 2, 4])
@pytest.mark.parametrize('flags', [0, 0x10000])
@pytest.mark.parametrize('repack', [False, True])
def test_supplied_hyperheaders_roundtrip(tmp_path, writer, dtype, status, shape, count, flags, repack):
    dtype = np.dtype(dtype)
    nblocks = int(np.prod(shape[:-1]))
    nwords = 2 * shape[-1]
    tbytes = nwords * dtype.itemsize
    bbytes = 28 * count + tbytes
    if count >= 2:
        status |= 0x20
    fields = (nblocks, 1, nwords, dtype.itemsize, tbytes, bbytes, 0, status, flags | count)
    raw = bytearray(struct.pack('>6ihhi', *fields))
    words = np.arange(nblocks * nwords).reshape(nblocks, nwords) - 13
    words[:, 1::2] *= -3
    if dtype.kind == 'f':
        words = words.astype(float) / 4
    hyperheaders = []
    for block in range(nblocks):
        ordinary = (block - 1, status, block + 1, 0, block + 3,
                    block + .25, -block - .5, block + .125, -block - .75)
        raw.extend(struct.pack('>4hi4f', *ordinary))
        if count >= 2:
            hyper = (7 + block, 2 if repack else 0x4002, 8 + block, 9 + block, 123 + block,
                     block + 1.25, -block - 2.5, .125, -.25)
            hyperheaders.append(hyper)
            raw.extend(struct.pack('>4hi4f', *hyper))
        raw.extend(bytes(28 * max(count - 2, 0)))
        raw.extend(words[block].astype(dtype).tobytes())
    original = bytes(raw)
    source = tmp_path / 'source.fid'
    source.write_bytes(original)
    header, data = varian.read_fid(source, as_2d=True, read_blockhead=True)
    expected = words[:, ::2] + 1j * words[:, 1::2]
    np.testing.assert_array_equal(data, expected)
    if repack:
        header['status'] = 0
        for block in header['blockheader']:
            block['status'] = 0
            if count >= 2:
                block['hyperhead']['status'] = 0
    output = tmp_path / 'output.fid'

    writer(output, header, data.reshape(shape), torder='flat', repack=repack)

    assert source.read_bytes() == original
    assert output.read_bytes() == original
    assert header['nbheaders'] == flags | count
    reread, restored = varian.read_fid(output, as_2d=True, read_blockhead=True)
    np.testing.assert_array_equal(restored, expected)
    assert restored.dtype == data.dtype
    if count >= 2:
        keys = ('s_spare1', 'status', 's_spare2', 's_spare3', 'l_spare1',
                'lpval1', 'rpval1', 'f_spare1', 'f_spare2')
        assert [tuple(block['hyperhead'][key] for key in keys)
                for block in reread['blockheader']] == hyperheaders
    snapshot = copy.deepcopy(reread)
    second = tmp_path / 'second.fid'
    writer(second, reread, restored.reshape(shape), torder='flat', repack=repack)
    assert reread == snapshot
    assert second.read_bytes() == original


@pytest.mark.parametrize('writer', [varian.write_fid, varian.write_fid_lowmem])
@pytest.mark.parametrize('repack', [False, True])
@pytest.mark.parametrize('count', [1, 2])
def test_missing_or_unused_hyperheader_retains_existing_behavior(tmp_path, writer, repack, count):
    status = 0x19 | (0x20 if count == 2 else 0)
    header = varian.fileheader2dic((1, 1, 6, 4, 24, 28 * count + 24, 0, status, count))
    header['blockheader'] = [varian.blockheader2dic((0, status, 1, 0, 3, 0., 0., 0., 0.))]
    data = np.array([[1 + 2j, 3 + 4j, 5 + 6j]], dtype='complex64')
    output = tmp_path / 'output.fid'
    if count == 2:
        with pytest.raises(Exception, match='^Hyperheader required$'):
            writer(output, header, data, repack=repack)
    else:
        header['blockheader'][0]['hyperhead'] = {'unused': True}
        writer(output, header, data, repack=repack)
        _, reread = varian.read_fid(output, as_2d=True)
        np.testing.assert_array_equal(reread, data)
        assert header['blockheader'][0]['hyperhead'] == {'unused': True}
