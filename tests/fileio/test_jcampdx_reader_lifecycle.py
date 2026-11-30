"""JCAMP-DX owns and closes its real input stream even on decoding errors."""

import builtins
from contextlib import nullcontext
import warnings

import numpy as np
import pytest

from nmrglue.fileio import jcampdx


@pytest.mark.parametrize('reader', ['read', 'read_blocks'])
@pytest.mark.parametrize('newline', [b'\n', b'\r\n', b'\r'])
@pytest.mark.parametrize('case', [
    'valid', 'invalid-start', 'invalid-comment', 'late-invalid',
    'incomplete-utf8', 'replace', 'ignore', 'warning-error',
])
def test_owned_jcampdx_stream_closes(tmp_path, monkeypatch, reader, newline, case):
    payload = ('##TITLE= café\n##JCAMP-DX=5.00\n##DATA TYPE= NMR SPECTRUM\n'
               '##XUNITS=HZ\n##YUNITS=ARBITRARYUNITS\n##FIRSTX=0\n'
               '##LASTX=2\n##NPOINTS=3\n##XFACTOR=1\n##YFACTOR=1\n'
               '##XYDATA=(X++(Y..Y))\n0 1 2 3\n##END=\n').encode('utf-8')
    error = None
    read_err = 'strict'
    if case == 'invalid-start':
        payload = b'\xff\n' + payload
        error = UnicodeDecodeError
    elif case in ('invalid-comment', 'replace', 'ignore'):
        payload = b'$$ broken: \xff\n' + payload
        if case == 'invalid-comment':
            error = UnicodeDecodeError
        else:
            read_err = case
    elif case == 'late-invalid':
        payload += b'$$ padding\n' * 4096 + b'$$ \xff\n'
        error = UnicodeDecodeError
    elif case == 'incomplete-utf8':
        payload += b'\xe2\x82'
        error = UnicodeDecodeError
    elif case == 'warning-error':
        payload = payload.replace(b'##XUNITS=HZ', b'##BROKEN\n##XUNITS=HZ')
        error = UserWarning
    original = payload.replace(b'\n', newline)
    source = tmp_path / 'input.jdx'
    source.write_bytes(original)
    opened = []

    def tracked_open(*args, **kwargs):
        stream = builtins.open(*args, **kwargs)
        opened.append(stream)
        return stream

    monkeypatch.setattr(jcampdx, 'open', tracked_open, raising=False)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            with pytest.raises(error) if error else nullcontext():
                result = getattr(jcampdx, reader)(source, read_err=read_err)
        assert len(opened) == 1
        assert opened[0].closed
        assert source.read_bytes() == original
        if error is None:
            if reader == 'read':
                dic, data = result
                np.testing.assert_array_equal(data, [1., 2., 3.])
                assert data.dtype == np.dtype('f8')
            else:
                assert len(result) == 1
                dic = result[0]
                assert dic['_parent'] is None
                assert dic['XYDATA'] == ['(X++(Y..Y))\n0 1 2 3']
            assert dic['TITLE'] == ['café']
            assert dic['XUNITS'] == ['HZ']
            assert dic['FIRSTX'] == ['0']
            assert dic['LASTX'] == ['2']
            assert dic['XFACTOR'] == ['1']
            assert dic['YFACTOR'] == ['1']
    finally:
        for stream in opened:
            stream.close()
