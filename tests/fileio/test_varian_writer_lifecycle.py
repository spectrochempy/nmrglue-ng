"""Varian binary writers close owned output streams on every exit."""

import copy
from contextlib import nullcontext
import struct

import numpy as np
import pytest

from nmrglue.fileio import varian


@pytest.mark.parametrize('writer', [varian.write_fid, varian.write_fid_lowmem])
@pytest.mark.parametrize('dtype,status', [('>i2', 0x11), ('>i4', 0x15), ('>f4', 0x19)])
@pytest.mark.parametrize('repack', [False, True])
@pytest.mark.parametrize('case', [
    'valid-single', 'valid-three', 'missing-hyper', 'missing-block',
    'header-error', 'write-error-first', 'write-error-second', 'overflow-hyper',
])
def test_owned_binary_output_closes(tmp_path, monkeypatch, writer, dtype, status, repack, case):
    nblocks = 1 if case == 'valid-single' else 3
    dtype = np.dtype(dtype)
    status |= 0x20
    npoints = 4
    tbytes = npoints * 2 * dtype.itemsize
    fields = (nblocks, 1, npoints * 2, dtype.itemsize, tbytes, 56 + tbytes, 0, status, 2)
    header = varian.fileheader2dic(fields)
    header['blockheader'] = []
    for i in range(nblocks):
        block = varian.blockheader2dic((0, status, i + 1, 0, i + 3, .25, -.5, .125, -.75))
        block['hyperhead'] = varian.hyperheader2dic((0, 2, 0, 0, 0, i + 1.25, -i - 2.5, 0., 0.))
        header['blockheader'].append(block)
    expected_error = None
    message = None
    if case == 'missing-hyper':
        del header['blockheader'][1]['hyperhead']
        expected_error, message = Exception, 'Hyperheader required'
    elif case == 'missing-block':
        del header['blockheader'][1]['ctcount']
        expected_error, message = KeyError, 'ctcount'
    elif case == 'overflow-hyper':
        header['blockheader'][1]['hyperhead']['s_spare1'] = 40000
        expected_error = struct.error
    elif case == 'header-error':
        put_header = varian.put_fileheader

        def faulty_header(stream, fields):
            put_header(stream, fields)
            raise ValueError('injected header error')

        monkeypatch.setattr(varian, 'put_fileheader', faulty_header)
        expected_error, message = ValueError, 'injected header error'
    elif case.startswith('write-error'):
        put_trace = varian.put_trace
        written = []
        fail_at = 1 if case == 'write-error-first' else 2

        def faulty_trace(stream, trace):
            put_trace(stream, trace)
            written.append(True)
            if len(written) == fail_at:
                raise OSError('injected trace error')

        monkeypatch.setattr(varian, 'put_trace', faulty_trace)
        expected_error, message = OSError, 'injected trace error'
    values = np.arange(nblocks * npoints).reshape(nblocks, npoints) - 7
    data = values + 1j * (2 * values + 1)
    if dtype.kind == 'f':
        data = data / 4
    original = data.copy()
    snapshot = copy.deepcopy(header)
    open_towrite = varian.fileiobase.open_towrite
    opened = []

    def tracked_open(*args, **kwargs):
        stream = open_towrite(*args, **kwargs)
        opened.append(stream)
        return stream

    monkeypatch.setattr(varian.fileiobase, 'open_towrite', tracked_open)
    output = tmp_path / 'output.fid'
    try:
        with pytest.raises(expected_error, match=message) if expected_error else nullcontext():
            writer(output, header, data, repack=repack)
        assert len(opened) == 1
        assert opened[0].closed
        assert header == snapshot
        np.testing.assert_array_equal(data, original)
        if expected_error is None:
            raw = output.read_bytes()
            assert struct.unpack('>6ihhi', raw[:32]) == fields
            assert len(raw) == 32 + nblocks * fields[5]
            reread, restored = varian.read_fid(output, as_2d=True, read_blockhead=True)
            np.testing.assert_array_equal(restored, original)
            assert restored.dtype == np.dtype('complex128' if dtype == '>i4' else 'complex64')
            assert reread['blockheader'] == snapshot['blockheader']
            second = tmp_path / 'second.fid'
            writer(second, reread, restored, repack=repack)
            assert len(opened) == 2
            assert opened[1].closed
            assert second.read_bytes() == raw
    finally:
        for stream in opened:
            stream.close()
