"""Insert a single structured field as a typed table column, not a void blob.

NumPy structured-array field names identify the field's values and dtype:
https://numpy.org/doc/stable/user/basics.rec.html
"""
import numpy as np
import pytest

from nmrglue.fileio import table


CASES = [
    ('>i2', '<i8', [-2, 0, 7]),
    ('>f4', '<f8', [1.25, -2.5, 3.75]),
    ('<c16', '>c16', [1.25 + 2j, -2.5j, 3.75 - 4j]),
    ('U5', 'U8', ['αβ', 'width', 'γ']),
    ('S5', 'S8', [b'one', b'two', b'three']),
    ('?', '?', [True, False, True]),
]


def _table(rows):
    rec = np.zeros(rows, dtype=[('id', '>i2'), ('amp', '<f8'), ('label', 'U3')])
    rec['id'] = np.arange(rows) + 1
    rec['amp'] = np.arange(rows) + .5
    rec['label'] = ['p' + str(i) for i in range(rows)]
    return rec.view(np.recarray)


def _insert(rec, col, operation, **kwargs):
    if operation == 'append':
        return table.append_column(rec, col, **kwargs), len(rec.dtype.names)
    position = {'first': 0, 'middle': 1, 'last': 3}[operation]
    return table.insert_column(rec, position, col, **kwargs), position


@pytest.mark.parametrize('code,converted,values', CASES)
@pytest.mark.parametrize('rows', [0, 1, 3])
@pytest.mark.parametrize('operation', ['first', 'middle', 'last', 'append'])
@pytest.mark.parametrize('rename', [False, True])
@pytest.mark.parametrize('convert', [False, True])
def test_single_structured_field_preserves_values_and_infers_field_schema(
        code, converted, values, rows, operation, rename, convert):
    rec = _table(rows)
    before = rec.copy()
    dtype = np.dtype({'names': ['width'], 'formats': [code],
                      'offsets': [8], 'itemsize': 32})
    backing = np.zeros(rows * 2, dtype=dtype)
    col = backing[::2]
    col['width'] = values[:rows]
    col.setflags(write=False)
    original_bytes = backing.tobytes()
    name = 'fitted_width' if rename else 'width'
    target = converted if convert else code
    kwargs = {'name': name} if rename else {}
    if convert:
        kwargs['format'] = converted

    actual, position = _insert(rec, col, operation, **kwargs)

    expected_names = ['id', 'amp', 'label']
    expected_names.insert(position, name)
    assert actual.dtype.names == tuple(expected_names)
    assert actual.dtype[name] == np.dtype(target)
    np.testing.assert_array_equal(actual[name], np.array(values[:rows], dtype=target))
    for field in before.dtype.names:
        assert actual.dtype[field] == before.dtype[field]
        np.testing.assert_array_equal(actual[field], before[field])
    assert actual.shape == (rows,)
    assert isinstance(actual, np.recarray)
    reordered = table.reorder_columns(
        actual, [position] + [i for i in range(4) if i != position],
    )
    assert reordered.dtype.names == (name, 'id', 'amp', 'label')
    np.testing.assert_array_equal(reordered[name], np.array(values[:rows], dtype=target))
    restored = table.delete_column(reordered, 0)
    assert restored.dtype == before.dtype
    np.testing.assert_array_equal(restored, before)
    np.testing.assert_array_equal(rec, before)
    assert backing.tobytes() == original_bytes


@pytest.mark.parametrize('code,converted,values', CASES)
@pytest.mark.parametrize('rows', [0, 1, 3])
@pytest.mark.parametrize('operation', ['first', 'middle', 'last', 'append'])
def test_plain_column_inference_keeps_existing_values_and_type(
        code, converted, values, rows, operation):
    rec = _table(rows)
    before = rec.copy()
    col = np.array(values[:rows], dtype=code)
    col.setflags(write=False)
    actual, position = _insert(rec, col, operation, name='width')
    assert actual.dtype.names[position] == 'width'
    assert actual.dtype['width'] == np.dtype(code)
    np.testing.assert_array_equal(actual['width'], np.array(values[:rows], dtype=code))
    np.testing.assert_array_equal(rec, before)


@pytest.mark.parametrize('shape', [(2,), (2, 3)])
@pytest.mark.parametrize('rows', [0, 1, 3])
@pytest.mark.parametrize('operation', ['first', 'append'])
@pytest.mark.parametrize('format_kind', ['inferred', 'field', 'record'])
def test_subarray_field_inference_and_explicit_formats_preserve_row_shape(
        shape, rows, operation, format_kind):
    rec = _table(rows)
    before = rec.copy()
    col = np.zeros(rows, dtype=[('width', '>f8', shape)])
    values = np.arange(rows * np.prod(shape), dtype=float).reshape((rows,) + shape) + .25
    col['width'] = values
    original = col.copy()
    kwargs = {'name': 'renamed'}
    if format_kind != 'inferred':
        kwargs['format'] = col.dtype if format_kind == 'record' else col.dtype['width']
    actual, _ = _insert(rec, col, operation, **kwargs)
    assert actual.shape == (rows,)
    if format_kind == 'record':
        assert actual.dtype['renamed'] == col.dtype
        np.testing.assert_array_equal(actual['renamed']['width'], values)
    else:
        assert actual.dtype['renamed'] == col.dtype['width']
        np.testing.assert_array_equal(actual['renamed'], values)
    np.testing.assert_array_equal(rec, before)
    np.testing.assert_array_equal(col, original)


@pytest.mark.parametrize('rows', [0, 1, 3])
@pytest.mark.parametrize('operation', ['first', 'append'])
@pytest.mark.parametrize('format_kind', ['inferred', 'record'])
def test_nested_field_inference_and_explicit_record_format_keep_schema(
        rows, operation, format_kind):
    rec = _table(rows)
    col = np.zeros(rows, dtype=[('width', [('x', '>i2'), ('y', '<f4')])])
    col['width']['x'] = np.arange(rows) - 1
    col['width']['y'] = np.arange(rows) + .5
    kwargs = {'name': 'renamed'}
    if format_kind == 'record':
        kwargs['format'] = col.dtype
    actual, _ = _insert(rec, col, operation, **kwargs)
    if format_kind == 'record':
        assert actual.dtype['renamed'] == col.dtype
        np.testing.assert_array_equal(actual['renamed']['width'], col['width'])
    else:
        assert actual.dtype['renamed'] == col.dtype['width']
        np.testing.assert_array_equal(actual['renamed'], col['width'])
