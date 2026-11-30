"""NMRPipe input strings are not limited by their FORMAT output width."""

import numpy as np
import pytest

from nmrglue.fileio import pipe


@pytest.mark.parametrize('label', [
    'A' * 255, 'A' * 256, 'A' * 257, 'A' * 300, 'A' * 999,
    'A' * 255 + 'é', 'é' * 150, '東京' * 50,
])
@pytest.mark.parametrize('fmt', ['%s', '%4s', '%-8s'])
@pytest.mark.parametrize('newline', [b'\n', b'\r\n', b'\r'])
@pytest.mark.parametrize('nrows', [1, 3])
def test_text_width_preserves_values(tmp_path, label, fmt, newline, nrows):
    source = tmp_path / 'input.tab'
    comments = ['REMARK café 東京\n', 'DATA FIRST_RESID 1\n']
    labels = [label] if nrows == 1 else ['0007', label, '0012']
    rows = [f'{i} {value} -0.125 short\n' for i, value in enumerate(labels, 1)]
    payload = (''.join(comments) + 'VARS INDEX A#B VALUE SHORT\n'
               + f'FORMAT %d {fmt} %.3f %s\n' + ''.join(rows)).encode('utf-8')
    original = payload.replace(b'\n', newline)
    source.write_bytes(original)

    pcomments, pformats, rec = pipe.read_table(source)

    assert source.read_bytes() == original
    assert pcomments == comments
    assert pformats == ['%d', fmt, '%.3f', '%s']
    assert rec.shape == (nrows,)
    assert rec.dtype.names == ('INDEX', 'A#B', 'VALUE', 'SHORT')
    assert rec.dtype['INDEX'] == np.dtype('i4')
    assert rec.dtype['VALUE'] == np.dtype('f8')
    assert rec.dtype['SHORT'] == np.dtype('S256')
    assert rec.dtype['A#B'] == np.dtype(f'S{max(256, len(label.encode("utf-8")))}')
    np.testing.assert_array_equal(rec['INDEX'], np.arange(1, nrows + 1))
    np.testing.assert_array_equal(rec['VALUE'], [-0.125] * nrows)
    np.testing.assert_array_equal(rec['SHORT'], [b'short'] * nrows)
    assert list(rec['A#B']) == [value.encode('utf-8') for value in labels]

    output = tmp_path / 'output.tab'
    pipe.write_table(output, pcomments, pformats, rec)
    second_comments, second_formats, second = pipe.read_table(output)
    assert second_comments == pcomments
    assert second_formats == pformats
    assert second.dtype == rec.dtype
    np.testing.assert_array_equal(second, rec)


@pytest.mark.parametrize('lengths', [(257, 513), (300, 255), (256, 256)])
def test_text_columns_have_independent_widths(tmp_path, lengths):
    source = tmp_path / 'columns.tab'
    left, right = ['A' * lengths[0], 'B' * lengths[1]]
    source.write_text('VARS LEFT RIGHT INDEX\nFORMAT %s %s %d\n'
                      + f'{left} short 1\n0007 {right} 2\n', encoding='utf-8')
    _, _, rec = pipe.read_table(source)
    assert rec.dtype['LEFT'] == np.dtype(f'S{max(256, lengths[0])}')
    assert rec.dtype['RIGHT'] == np.dtype(f'S{max(256, lengths[1])}')
    assert list(rec['LEFT']) == [left.encode(), b'0007']
    assert list(rec['RIGHT']) == [b'short', right.encode()]
    np.testing.assert_array_equal(rec['INDEX'], [1, 2])


@pytest.mark.parametrize('with_text', [False, True])
def test_long_numeric_token_does_not_widen_short_text(tmp_path, with_text):
    source = tmp_path / 'numeric.tab'
    names = 'VALUE LABEL' if with_text else 'VALUE'
    formats = '%f %s' if with_text else '%f'
    row = '1.5' + '0' * 300 + (' 0007' if with_text else '')
    source.write_text(f'VARS {names}\nFORMAT {formats}\n{row}\n', encoding='utf-8')
    _, _, rec = pipe.read_table(source)
    assert rec.shape == (1,)
    assert rec.dtype['VALUE'] == np.dtype('f8')
    np.testing.assert_array_equal(rec['VALUE'], [1.5])
    if with_text:
        assert rec.dtype['LABEL'] == np.dtype('S256')
        assert rec['LABEL'][0] == b'0007'


@pytest.mark.parametrize('length', [4, 300])
def test_single_text_column_retains_numeric_looking_tokens(tmp_path, length):
    source = tmp_path / 'text.tab'
    token = '0' * (length - 1) + '7'
    source.write_text(f'VARS LABEL\nFORMAT %s\n{token}\n', encoding='utf-8')
    _, _, rec = pipe.read_table(source)
    assert rec.shape == (1,)
    assert rec.dtype == np.dtype([('LABEL', f'S{max(256, length)}')])
    assert rec['LABEL'][0] == token.encode()
