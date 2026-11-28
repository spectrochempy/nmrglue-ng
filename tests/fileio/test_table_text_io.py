import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
@pytest.mark.parametrize("rows", [1, 2])
def test_read_independent_numeric_table(tmp_path, newline, rows):
    path = tmp_path / "reference.tab"
    lines = [
        "# synthetic peak positions",
        "# NAMES INDEX PPM VOL",
        "# FORMATS i4 f8 f8",
        "1 4.25 125.5",
        "2 -0.75 -2.125",
    ][:3 + rows]
    path.write_bytes((newline.join(lines) + newline).encode("ascii"))

    comments, actual = ng.table.read(str(path))

    assert comments == ["# synthetic peak positions\n"]
    assert actual.shape == (rows,)
    assert actual.dtype == np.dtype([("INDEX", "i4"), ("PPM", "f8"), ("VOL", "f8")])
    expected = np.array(
        [(1, 4.25, 125.5), (2, -0.75, -2.125)][:rows], dtype=actual.dtype
    )
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.parametrize("rows", [1, 2])
@pytest.mark.parametrize("comments", [[], ["# synthetic peak positions\n"]])
def test_numeric_table_write_read_roundtrip(tmp_path, rows, comments):
    expected = np.array(
        [(1, 4.25, 125.5), (2, -0.75, -2.125)][:rows],
        dtype=[("INDEX", "i4"), ("PPM", "f8"), ("VOL", "f8")],
    )
    original = expected.copy()
    original_comments = list(comments)
    path = tmp_path / "roundtrip.tab"

    ng.table.write(str(path), comments, expected)

    text = path.read_text()
    assert "# NAMES INDEX PPM VOL\n" in text
    assert "# FORMATS i4 f8 f8\n" in text
    values = np.loadtxt(path)
    np.testing.assert_array_equal(
        np.atleast_2d(values), [[1, 4.25, 125.5], [2, -0.75, -2.125]][:rows]
    )
    read_comments, actual = ng.table.read(str(path))
    assert read_comments == comments
    np.testing.assert_array_equal(actual, expected)
    np.testing.assert_array_equal(expected, original)
    assert comments == original_comments
    with pytest.raises(OSError):
        ng.table.write(str(path), comments, expected)
    ng.table.write(str(path), comments, expected, overwrite=True)
    np.testing.assert_array_equal(ng.table.read(str(path))[1], expected)


@pytest.mark.parametrize(
    "headers,missing",
    [
        (["# FORMATS i4"], "# NAMES"),
        (["# NAMES INDEX"], "# FORMATS"),
        (["# NAMES INDEX", "# NAMES INDEX", "# FORMATS i4"], "# NAMES"),
        (["# NAMES INDEX", "# FORMATS i4", "# FORMATS i4"], "# FORMATS"),
    ],
)
def test_table_requires_unique_schema_headers(tmp_path, headers, missing):
    path = tmp_path / "invalid.tab"
    path.write_text("\n".join(headers) + "\n1\n")
    with pytest.raises(OSError, match=missing):
        ng.table.read(str(path))
