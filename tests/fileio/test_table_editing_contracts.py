"""Record editing preserves literal values, schemas and caller ownership."""

import numpy as np
import pytest

from nmrglue.fileio import table


DTYPES = [
    [("INDEX", "i4"), ("LABEL", "U8"), ("HEIGHT", "f8")],
    [("INDEX", ">i4"), ("LABEL", ">U8"), ("HEIGHT", ">f8")],
    [("INDEX", "i4"), ("LABEL", "S8"), ("HEIGHT", "f4")],
]
ROWS = [(1, "A", 1.25), (2, "B", -2.5), (3, "C", 0.0)]
ADDED = (4, "D", 8.5)


def _source(dtype, layout):
    data = np.array(ROWS, dtype=dtype)
    if layout == "strided":
        backing = np.zeros(6, dtype=dtype)
        backing[::2] = data
        data = backing[::2]
    elif layout == "readonly":
        data.setflags(write=False)
    return data


def _check_result(tmp_path, data, original, actual, expected):
    assert actual.shape == expected.shape
    assert actual.dtype == expected.dtype
    np.testing.assert_array_equal(actual, expected)
    np.testing.assert_array_equal(data, original)
    assert not np.shares_memory(actual, data)
    output = tmp_path / "edited.tab"
    table.write(output, ["# edited table\n"], actual)
    comments, restored = table.read(output)
    assert comments == ["# edited table\n"]
    assert restored.dtype == expected.dtype
    np.testing.assert_array_equal(restored, expected)
    if actual.size and actual.dtype.names:
        name = actual.dtype.names[0]
        actual[name][0] = 99
        np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("dtype", DTYPES)
@pytest.mark.parametrize("layout", ["contiguous", "strided", "readonly"])
@pytest.mark.parametrize("operation,argument,expected_rows", [
    ("insert", 0, [ADDED, *ROWS]),
    ("insert", 1, [ROWS[0], ADDED, ROWS[1], ROWS[2]]),
    ("insert", -1, [ROWS[0], ROWS[1], ADDED, ROWS[2]]),
    ("append", None, [*ROWS, ADDED]),
    ("delete", 0, [ROWS[1], ROWS[2]]),
    ("delete", -1, [ROWS[0], ROWS[1]]),
    ("reorder", [2, 1, 0], [ROWS[2], ROWS[1], ROWS[0]]),
    ("reorder", [2, 0, 2], [ROWS[2], ROWS[0], ROWS[2]]),
])
def test_row_edits_preserve_records(tmp_path, dtype, layout, operation, argument, expected_rows):
    data = _source(dtype, layout)
    original = data.copy()
    if operation == "insert":
        actual = table.insert_row(data, argument, ADDED)
    elif operation == "append":
        actual = table.append_row(data, ADDED)
    elif operation == "delete":
        actual = table.delete_row(data, argument)
    else:
        actual = table.reorder_rows(data, argument)
    expected = np.array(expected_rows, dtype=dtype)
    _check_result(tmp_path, data, original, actual, expected)


@pytest.mark.parametrize("dtype", DTYPES)
@pytest.mark.parametrize("layout", ["contiguous", "strided", "readonly"])
@pytest.mark.parametrize("operation,argument,fields,values", [
    ("delete", 0, ["LABEL", "HEIGHT"], [("A", 1.25), ("B", -2.5), ("C", 0.0)]),
    ("delete", 1, ["INDEX", "HEIGHT"], [(1, 1.25), (2, -2.5), (3, 0.0)]),
    ("delete", -1, ["INDEX", "LABEL"], [(1, "A"), (2, "B"), (3, "C")]),
    ("reorder", [2, 1, 0], ["HEIGHT", "LABEL", "INDEX"],
     [(1.25, "A", 1), (-2.5, "B", 2), (0.0, "C", 3)]),
    ("reorder", [2, 0], ["HEIGHT", "INDEX"], [(1.25, 1), (-2.5, 2), (0.0, 3)]),
])
def test_column_edits_preserve_fields(tmp_path, dtype, layout, operation, argument, fields, values):
    data = _source(dtype, layout)
    original = data.copy()
    if operation == "delete":
        actual = table.delete_column(data, argument)
    else:
        actual = table.reorder_columns(data, argument)
    expected_dtype = [(name, np.dtype(dtype)[name]) for name in fields]
    expected = np.array(values, dtype=expected_dtype)
    _check_result(tmp_path, data, original, actual, expected)


@pytest.mark.parametrize("dtype", DTYPES)
@pytest.mark.parametrize("operation", ["insert", "append"])
def test_row_insertion_into_empty_table(tmp_path, dtype, operation):
    data = np.empty(0, dtype=dtype)
    original = data.copy()
    if operation == "insert":
        actual = table.insert_row(data, 0, ADDED)
    else:
        actual = table.append_row(data, ADDED)
    expected = np.array([ADDED], dtype=dtype)
    _check_result(tmp_path, data, original, actual, expected)


@pytest.mark.parametrize("dtype", DTYPES)
def test_reorder_rows_can_drop_every_row(dtype):
    data = np.array(ROWS, dtype=dtype)
    original = data.copy()
    actual = table.reorder_rows(data, [])
    assert actual.shape == (0,)
    assert actual.dtype == data.dtype
    np.testing.assert_array_equal(data, original)
    assert not np.shares_memory(actual, data)
