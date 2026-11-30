"""Floating table formats retain existing precision and handle special values."""

import warnings

import numpy as np
import pytest

from nmrglue.fileio import pipe, table


CASES = [
    ([0., -0.], "%6.3f", ["0.000", "-0.000"]),
    ([1.25, -2.5], "%6.3f", ["1.250", "-2.500"]),
    ([12.25, -23.5], "%7.3f", ["12.250", "-23.500"]),
    ([1e-5, -2e6], "%+e", ["+1.000000e-05", "-2.000000e+06"]),
    ([np.nan], "%+e", ["+nan"]),
    ([np.inf, -np.inf], "%+e", ["+inf", "-inf"]),
    ([1.25, np.nan], "%+e", ["+1.250000e+00", "+nan"]),
    ([0., np.inf], "%+e", ["+0.000000e+00", "+inf"]),
    ([3.4028234663852886e38], "%+e", ["+3.402823e+38"]),
]


@pytest.mark.parametrize("dtype", ["f4", "f8", ">f8"])
@pytest.mark.parametrize("layout", ["contiguous", "strided", "readonly"])
@pytest.mark.parametrize("values,expected_format,tokens", CASES)
def test_float_formats_and_exported_tokens(tmp_path, dtype, layout, values, expected_format, tokens):
    column = np.array(values, dtype=dtype)
    if layout == "strided":
        backing = np.zeros(column.size * 2, dtype=dtype)
        backing[::2] = column
        column = backing[::2]
    elif layout == "readonly":
        column.setflags(write=False)
    snapshot = column.copy()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        actual = table.guess_pformat(column)
    assert actual == expected_format
    assert [(actual % value).strip() for value in column] == tokens
    np.testing.assert_array_equal(column, snapshot)

    rec = np.empty(column.size, dtype=[("VALUE", dtype)])
    rec["VALUE"] = column
    original = rec.copy()
    source = tmp_path / "source.tab"
    table.write(source, [], rec)
    comments, restored = table.read(source)
    assert restored.dtype == rec.dtype
    np.testing.assert_array_equal(restored["VALUE"], original["VALUE"])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        pcomments, formats, converted = table.glue2pipe(comments, restored)
    assert formats == [expected_format]
    assert converted is restored
    output = tmp_path / "pipe.tab"
    pipe.write_table(output, pcomments, formats, converted)
    lines = output.read_text().splitlines()
    assert [line.strip() for line in lines if not line.startswith(("VARS", "FORMAT"))] == tokens
    _, returned_formats, returned = pipe.read_table(output)
    assert returned_formats == [expected_format]
    np.testing.assert_array_equal(returned["VALUE"], [float(token) for token in tokens])
    np.testing.assert_array_equal(restored["VALUE"], original["VALUE"])
    assert rec.tobytes() == original.tobytes()


@pytest.mark.parametrize("dtype", ["f4", "f8", ">f8"])
def test_empty_float_columns_have_a_default_format(dtype):
    column = np.array([], dtype=dtype)
    rec = np.empty(0, dtype=[("VALUE", dtype)])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert table.guess_pformat(column) == "%6.3f"
        _, formats, actual = table.glue2pipe([], rec)
    assert formats == ["%6.3f"]
    assert actual is rec
    assert column.size == 0


@pytest.mark.parametrize("column,expected", [
    (np.array(0., dtype="f8"), "%6.3f"),
    (np.array([[1.25, np.nan]], dtype=">f8"), "%+e"),
])
def test_shaped_float_columns_use_the_same_policy(column, expected):
    snapshot = column.copy()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert table.guess_pformat(column) == expected
    np.testing.assert_array_equal(column, snapshot)


@pytest.mark.parametrize("heights,expected_format,tokens", [
    ([1.25, -2.5], "%6.3f", ["1.250", "-2.500"]),
    ([1.25, np.nan], "%+e", ["+1.250000e+00", "+nan"]),
])
def test_mixed_peak_table_keeps_labels_and_integer_columns(tmp_path, heights, expected_format, tokens):
    rec = np.array([(1, b"H1", heights[0]), (2, b"C2", heights[1])],
                   dtype=[("INDEX", "i4"), ("LABEL", "S8"), ("HEIGHT", "f8")])
    original = rec.tobytes()
    comments = ["# peak heights\n"]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        pcomments, formats, actual = table.glue2pipe(comments, rec)
    assert formats == ["%2d", "%s", expected_format]
    assert actual is rec
    path = tmp_path / "peaks.tab"
    pipe.write_table(path, pcomments, formats, actual)
    lines = [line.split() for line in path.read_text().splitlines()
             if not line.startswith(("VARS", "FORMAT", "REMARK"))]
    assert lines == [["1", "H1", tokens[0]], ["2", "C2", tokens[1]]]
    _, returned_formats, restored = pipe.read_table(path)
    assert returned_formats == formats
    np.testing.assert_array_equal(restored["INDEX"], [1, 2])
    np.testing.assert_array_equal(restored["LABEL"], [b"H1", b"C2"])
    np.testing.assert_array_equal(restored["HEIGHT"], [float(token) for token in tokens])
    assert rec.tobytes() == original
    assert comments == ["# peak heights\n"]
