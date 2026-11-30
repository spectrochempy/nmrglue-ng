"""Integer format inference uses exact decimal widths, including extrema."""

import warnings

import numpy as np
import pytest

from nmrglue.fileio import pipe, table


INTEGER_DTYPES = ["i1", "i2", "i4", "i8", "u1", "u2", "u4", "u8"]
CASES = [
    ("i1", [-128], "%4d"), ("i2", [-32768], "%6d"),
    ("i4", [-2147483648], "%11d"),
    ("i8", [-9223372036854775808], "%20d"),
    ("i1", [-128, -1, 0, 127], "%4d"),
    ("i2", [-32768, -1, 0, 32767], "%6d"),
    ("i4", [-2147483648, -1, 0, 2147483647], "%11d"),
    ("i8", [-9223372036854775808, -1, 0, 9223372036854775807], "%20d"),
    ("u1", [0, 255], "%4d"), ("u2", [0, 65535], "%6d"),
    ("u4", [0, 4294967295], "%11d"),
    ("u8", [0, 18446744073709551615], "%21d"),
    ("i8", [-1, 0, 1], "%2d"), ("i8", [-10, 9, 0], "%3d"),
    ("i8", [100, -99, 0], "%4d"),
    ("i8", [999999999999999999], "%19d"),
    ("i8", [1000000000000000000, 1000000000000000001], "%20d"),
]


@pytest.mark.parametrize("dtype,values,expected", CASES)
@pytest.mark.parametrize("layout", ["contiguous", "strided", "readonly"])
def test_integer_formats_preserve_exact_values(tmp_path, dtype, values, expected, layout):
    column = np.array(values, dtype=dtype)
    if layout == "strided":
        backing = np.zeros(column.size * 2, dtype=dtype)
        backing[::2] = column
        column = backing[::2]
    elif layout == "readonly":
        column.setflags(write=False)
    original = column.copy()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        actual = table.guess_pformat(column)
    assert actual == expected
    assert [int(actual % value) for value in column] == values
    np.testing.assert_array_equal(column, original)

    rec = np.empty(len(values), dtype=[("VALUE", dtype)])
    rec["VALUE"] = column
    snapshot = rec.copy()
    source = tmp_path / "source.tab"
    table.write(source, ["# integers\n"], rec)
    comments, restored = table.read(source)
    assert restored.dtype == rec.dtype
    np.testing.assert_array_equal(restored, snapshot)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        pcomments, formats, converted = table.glue2pipe(comments, restored)
    assert formats == [expected]
    assert converted is restored
    output = tmp_path / "pipe.tab"
    pipe.write_table(output, pcomments, formats, converted)
    records = [line for line in output.read_text().splitlines()
               if not line.startswith(("VARS", "FORMAT", "REMARK"))]
    assert [int(line) for line in records] == values
    assert all(len(line) == int(expected[1:-1]) for line in records)
    np.testing.assert_array_equal(rec, snapshot)
    np.testing.assert_array_equal(restored, snapshot)


@pytest.mark.parametrize("dtype", INTEGER_DTYPES)
@pytest.mark.parametrize("values", [[], [0], [0, 0]])
def test_empty_and_zero_integer_columns_have_a_default_format(dtype, values):
    column = np.array(values, dtype=dtype)
    snapshot = column.copy()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert table.guess_pformat(column) == "%2d"
        rec = np.empty(column.size, dtype=[("VALUE", dtype)])
        rec["VALUE"] = column
        _, formats, converted = table.glue2pipe([], rec)
    assert formats == ["%2d"]
    assert converted is rec
    np.testing.assert_array_equal(column, snapshot)


@pytest.mark.parametrize("column,expected", [
    (np.array(-128, dtype="i1"), "%4d"),
    (np.array([[-32768, 1], [2, 3]], dtype=">i2"), "%6d"),
    (np.array([[0, 255]], dtype="u1")[:, ::-1], "%4d"),
])
def test_integer_widths_accept_scalar_and_shaped_arrays(column, expected):
    original = column.copy()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert table.guess_pformat(column) == expected
    np.testing.assert_array_equal(column, original)
