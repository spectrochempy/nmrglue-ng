"""Declared table labels must survive NumPy's internal name sanitization."""

from contextlib import nullcontext

import numpy as np
import pytest

from nmrglue.fileio import pipe, table


NAME_SETS = [
    ('A#B', 'AB', 'file', 'file_'),
    ('x.y', 'xy', 'print', 'return'),
    ('A"B', 'AB', '!!!', 'f0'),
    ('café', 'δ-ppm', '1H:ppm', 'safe'),
    ('INDEX', 'HEIGHT', 'width', 'label'),
]


@pytest.mark.parametrize('names', NAME_SETS)
@pytest.mark.parametrize('code', ['>i4', '<f8'])
@pytest.mark.parametrize('rows', [0, 1, 3])
@pytest.mark.parametrize('api', ['glue', 'pipe'])
def test_declared_names_keep_field_order_and_values(tmp_path, names, code, rows, api):
    values = np.arange(rows * 4).reshape(rows, 4) - 7
    if code.endswith('f8'):
        values = values / 8
    expected = np.empty(rows, dtype=[(name, code) for name in names])
    for index, name in enumerate(names):
        expected[name] = values[:, index]
    formats = ['%d' if code.endswith('i4') else '%.17e'] * 4
    if api == 'glue':
        comments = ['# original comment\n']
        header = '# NAMES ' + ' '.join(names) + '\n# FORMATS ' + ' '.join([code] * 4) + '\n'
        text = ''.join(comments) + header
    else:
        comments = ['REMARK original comment\n']
        text = 'VARS ' + ' '.join(names) + '\nFORMAT ' + ' '.join(formats) + '\n' + ''.join(comments)
    text += ''.join(' '.join(str(value) for value in row) + '\n' for row in values)
    source = tmp_path / 'source.tab'
    source.write_text(text, encoding='utf-8')
    original = source.read_bytes()
    warning = pytest.warns(UserWarning, match='Empty input file') if not rows else nullcontext()
    with warning:
        if api == 'glue':
            actual_comments, actual = table.read(source)
        else:
            actual_comments, actual_formats, actual = pipe.read_table(source)
            assert actual_formats == formats
    assert actual_comments == comments
    assert actual.shape == (rows,)
    assert actual.dtype.names == names
    for index, name in enumerate(names):
        np.testing.assert_array_equal(actual[name], values[:, index])
        if api == 'glue':
            assert actual.dtype[name] == expected.dtype[name]
    assert source.read_bytes() == original

    if rows or api == 'glue':
        output = tmp_path / 'roundtrip.tab'
        if api == 'glue':
            table.write(output, actual_comments, actual)
        else:
            pipe.write_table(output, actual_comments, actual_formats, actual)
        with pytest.warns(UserWarning, match='Empty input file') if not rows else nullcontext():
            restored = (table.read(output) if api == 'glue' else pipe.read_table(output))[-1]
        assert restored.dtype == actual.dtype
        np.testing.assert_array_equal(restored, actual)
        assert source.read_bytes() == original


@pytest.mark.parametrize('name', ['file', 'A#B', '"', 'étiquette'])
@pytest.mark.parametrize('rows', [0, 1, 3])
def test_single_unicode_field_retains_its_declared_name(tmp_path, name, rows):
    values = np.array([('α',), ('β',), ('γ',)][:rows], dtype=[(name, 'U4')])
    path = tmp_path / 'unicode.tab'
    table.write(path, [], values)
    with pytest.warns(UserWarning, match='Empty input file') if not rows else nullcontext():
        comments, actual = table.read(path)
    assert comments == []
    assert actual.dtype == values.dtype
    np.testing.assert_array_equal(actual, values)
