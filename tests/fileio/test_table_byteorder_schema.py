import sys

import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("code,values", [
    ("i2", [-2, 3]), ("u4", [2, 3]), ("f4", [1.25, -2.5]),
    ("f8", [1.25, -2.5]), ("c8", [1.25 - 2.5j, 3.75 + 4.5j]),
    ("U3", ["αβγ", "δ"]),
])
@pytest.mark.parametrize("nonnative", [False, True])
@pytest.mark.parametrize("rows", [0, 2])
def test_table_roundtrip_preserves_explicit_nonnative_dtype(tmp_path, code, values, nonnative, rows):
    endian = (">" if sys.byteorder == "little" else "<") if nonnative else ""
    format_code = endian + code
    source = tmp_path / "source.tab"
    text = f"# NAMES INDEX VALUE\n# FORMATS i4 {format_code}\n"
    text += "".join(f"{i} {value}\n" for i, value in enumerate(values[:rows]))
    source.write_text(text, encoding="utf-8")
    if rows == 0:
        with pytest.warns(UserWarning, match="Empty input"):
            comments, data = ng.table.read(str(source))
    else:
        comments, data = ng.table.read(str(source))
    expected = np.array(list(enumerate(values[:rows])), dtype=[("INDEX", "i4"), ("VALUE", format_code)])
    assert data.dtype == expected.dtype
    np.testing.assert_array_equal(data, expected)
    output = tmp_path / "roundtrip.tab"

    ng.table.write(str(output), comments, data)

    assert f"# FORMATS i4 {format_code}\n" in output.read_text(encoding="utf-8")
    if rows == 0:
        with pytest.warns(UserWarning, match="Empty input"):
            restored_comments, restored = ng.table.read(str(output))
    else:
        restored_comments, restored = ng.table.read(str(output))
    assert restored_comments == comments
    assert restored.dtype == expected.dtype
    np.testing.assert_array_equal(restored, expected)
