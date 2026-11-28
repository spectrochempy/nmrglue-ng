import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("names,formats", [
    (["INDEX"], ["i4"]),
    (["INDEX", "PPM"], ["i4", "f8"]),
    (["INDEX", "LABEL"], ["i4", "S3"]),
])
@pytest.mark.parametrize("comments", [[], ["# synthetic empty table\n"]])
def test_empty_table_preserves_named_schema_and_comments(tmp_path, names, formats, comments):
    source = tmp_path / "empty.tab"
    text = "".join(comments) + "# NAMES " + " ".join(names) + "\n# FORMATS " + " ".join(formats) + "\n"
    source.write_text(text)
    with pytest.warns(UserWarning, match="Empty input"):
        actual_comments, data = ng.table.read(str(source))
    expected = np.empty(0, dtype=list(zip(names, formats)))
    assert data.shape == (0,)
    assert data.dtype == expected.dtype
    output = tmp_path / "roundtrip.tab"

    ng.table.write(str(output), actual_comments, data)

    assert output.read_text() == text
    with pytest.warns(UserWarning, match="Empty input"):
        restored_comments, restored = ng.table.read(str(output))
    assert restored_comments == comments
    assert restored.dtype == expected.dtype
    np.testing.assert_array_equal(restored, expected)
    with pytest.raises(OSError):
        ng.table.write(str(output), comments, data)
    assert output.read_text() == text
