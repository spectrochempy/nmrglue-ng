"""Text-table readers close their owned streams on every exit."""

import builtins
from contextlib import nullcontext

import numpy as np
import pytest

from nmrglue.fileio import pipe, table


@pytest.mark.parametrize('kind', ['glue', 'pipe'])
@pytest.mark.parametrize('newline', [b'\n', b'\r\n', b'\r'])
@pytest.mark.parametrize('case', [
    'one-row', 'three-rows', 'missing-format', 'invalid-start',
    'invalid-comment', 'invalid-value', 'late-invalid', 'incomplete-utf8',
])
def test_owned_table_stream_closes(tmp_path, monkeypatch, kind, newline, case):
    module = table if kind == 'glue' else pipe
    read = table.read if kind == 'glue' else pipe.read_table
    comment = '# café 東京\n' if kind == 'glue' else 'REMARK café 東京\n'
    names = '# NAMES INDEX A#B\n' if kind == 'glue' else 'VARS INDEX A#B\n'
    formats = '# FORMATS i4 f8\n' if kind == 'glue' else 'FORMAT %d %f\n'
    rows = '1 -0.25\n2 1.5\n3 2.25\n' if case == 'three-rows' else '1 -0.25\n'
    payload = (comment + names + formats + rows).encode('utf-8')
    error = None
    if case == 'missing-format':
        payload = (comment + names + rows).encode('utf-8')
        error = OSError
    elif case.startswith('invalid') or case in ('late-invalid', 'incomplete-utf8'):
        error = UnicodeDecodeError
        if case == 'invalid-start':
            payload = b'\xff\n' + payload
        elif case == 'invalid-comment':
            payload = comment.encode('utf-8')[:-1] + b'\xff\n' + payload
        elif case == 'invalid-value':
            payload += b'2 \xff\n'
        elif case == 'late-invalid':
            payload += b'2 1.5\n' * 4096 + b'3 \xff\n'
        else:
            payload += b'\xe2\x82'
    original = payload.replace(b'\n', newline)
    source = tmp_path / 'input.tab'
    source.write_bytes(original)
    opened = []

    def tracked_open(*args, **kwargs):
        stream = builtins.open(*args, **kwargs)
        opened.append(stream)
        return stream

    monkeypatch.setattr(module, 'open', tracked_open, raising=False)
    try:
        with pytest.raises(error) if error else nullcontext():
            result = read(source)
        assert len(opened) == 1
        assert opened[0].closed
        assert source.read_bytes() == original
        if error is None:
            assert result[0] == [comment]
            if kind == 'pipe':
                assert result[1] == ['%d', '%f']
            rec = result[-1]
            assert rec.dtype.names == ('INDEX', 'A#B')
            assert rec.dtype['INDEX'] == np.dtype('i4')
            assert rec.dtype['A#B'] == np.dtype('f8')
            np.testing.assert_array_equal(rec['INDEX'], [1, 2, 3] if case == 'three-rows' else [1])
            np.testing.assert_array_equal(rec['A#B'], [-0.25, 1.5, 2.25] if case == 'three-rows' else [-0.25])
    finally:
        for stream in opened:
            stream.close()
