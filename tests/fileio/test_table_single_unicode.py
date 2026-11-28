from contextlib import nullcontext

import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("width,labels", [
    (1, ["α", "β"]), (3, ["αβγ", "δ"]), (12, ["Αλανίνη", "Γλυκίνη"]),
    (1, ["\U0001d49c", "\U0001d49e"]),
])
@pytest.mark.parametrize("rows", [0, 1, 2])
@pytest.mark.parametrize("comments", [[], ["# independent single column\n"]])
def test_single_unicode_field_preserves_values(tmp_path, width, labels, rows, comments):
    source = tmp_path / "source.tab"
    text = "".join(comments) + f"# NAMES LABEL\n# FORMATS U{width}\n"
    text += "".join(label + "\n" for label in labels[:rows])
    source.write_text(text, encoding="utf-8")
    expected = np.array([(label,) for label in labels[:rows]], dtype=[("LABEL", f"U{width}")])
    with pytest.warns(UserWarning, match="Empty input") if rows == 0 else nullcontext():
        actual_comments, actual = ng.table.read(str(source))
    assert actual_comments == comments
    assert actual.shape == (rows,)
    assert actual.dtype == expected.dtype
    np.testing.assert_array_equal(actual, expected)
    output = tmp_path / "roundtrip.tab"

    ng.table.write(str(output), actual_comments, actual)

    assert [line.rstrip() for line in output.read_text(encoding="utf-8").splitlines()] == text.splitlines()
    with pytest.warns(UserWarning, match="Empty input") if rows == 0 else nullcontext():
        restored_comments, restored = ng.table.read(str(output))
    assert restored_comments == comments
    assert restored.dtype == expected.dtype
    np.testing.assert_array_equal(restored, expected)


@pytest.mark.parametrize("code,values", [
    ("U3", ["abc", "xyz"]), ("S3", [b"abc", b"xyz"]),
    ("i4", [2, -3]), ("f8", [1.25, -2.5]), ("c16", [1.25 - 2.5j, 3.75 + 4.5j]),
])
@pytest.mark.parametrize("rows", [1, 2])
def test_other_single_field_tables_remain_supported(tmp_path, code, values, rows):
    source = tmp_path / "source.tab"
    tokens = [v.decode("ascii") if isinstance(v, bytes) else str(v) for v in values[:rows]]
    source.write_text(f"# NAMES VALUE\n# FORMATS {code}\n" + "\n".join(tokens) + "\n", encoding="utf-8")
    expected = np.array([(v,) for v in values[:rows]], dtype=[("VALUE", code)])
    _, actual = ng.table.read(str(source))
    assert actual.shape == expected.shape
    assert actual.dtype == expected.dtype
    np.testing.assert_array_equal(actual, expected)
