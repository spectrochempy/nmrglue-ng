"""Unicode fields must remain single tokens in the unquoted table format."""

import numpy as np
import pytest

from nmrglue.fileio import table


INVALID_LABELS = [
    "", "α β", " α", "α ", "α\tβ", "α\rβ", "α\nβ",
    "α\u00a0β", "α\u2028β", "#α", "α#β", "α#",
]


def _records(labels, layout):
    if layout == "single":
        return np.array([(s,) for s in labels], dtype=[("LABEL", "U32")])
    if layout == "first":
        return np.array([(s, i) for i, s in enumerate(labels)],
                        dtype=[("LABEL", "U32"), ("INDEX", "i4")])
    return np.array([(i, s) for i, s in enumerate(labels)],
                    dtype=[("INDEX", "i4"), ("LABEL", "U32")])


@pytest.mark.parametrize("label", INVALID_LABELS)
@pytest.mark.parametrize("layout", ["single", "first", "last"])
@pytest.mark.parametrize("existing", [False, True])
def test_invalid_unicode_tokens_preserve_destination(tmp_path, label, layout, existing):
    output = tmp_path / "new-directory" / "table.tab"
    sentinel = b"existing table must remain intact\n"
    if existing:
        output.parent.mkdir()
        output.write_bytes(sentinel)
    data = _records(["valid", label], layout)
    original = data.copy()
    comments = ["# original comment α\n"]

    with pytest.raises(ValueError, match="Unicode table fields"):
        table.write(output, comments, data, overwrite=True)

    if existing:
        assert output.read_bytes() == sentinel
    else:
        assert not output.exists()
        assert not output.parent.exists()
    np.testing.assert_array_equal(data, original)
    assert comments == ["# original comment α\n"]


@pytest.mark.parametrize("labels", [
    ["α", "β"], ["café", "e\u0301"], ["漢字", "🙂"],
    ["'quoted'", '"double"'], ["a\\b", "a:b"],
])
@pytest.mark.parametrize("layout", ["single", "first", "last"])
@pytest.mark.parametrize("rows", [1, 2])
def test_valid_unicode_tokens_read_write_read(tmp_path, labels, layout, rows):
    expected = _records(labels[:rows], layout)
    comments = ["# independently constructed UTF-8 table\n"]
    source = tmp_path / "source.tab"
    names = expected.dtype.names
    formats = ["U32" if n == "LABEL" else "i4" for n in names]
    lines = comments + ["# NAMES " + " ".join(names) + "\n",
                        "# FORMATS " + " ".join(formats) + "\n"]
    lines += [" ".join(str(value) for value in row) + "\n" for row in expected]
    source.write_text("".join(lines), encoding="utf-8")
    read_comments, data = table.read(source)
    assert read_comments == comments
    assert data.dtype == expected.dtype
    np.testing.assert_array_equal(data, expected)
    original = data.copy()
    output = tmp_path / "roundtrip.tab"

    table.write(output, read_comments, data)

    restored_comments, restored = table.read(output)
    assert restored_comments == comments
    assert restored.dtype == expected.dtype
    np.testing.assert_array_equal(restored, expected)
    np.testing.assert_array_equal(data, original)
    assert source.read_text(encoding="utf-8") == "".join(lines)
