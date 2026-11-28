from contextlib import nullcontext

import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("width", [0, 1, 3])
@pytest.mark.parametrize("rows", [1, 2])
@pytest.mark.parametrize("columns", [2, 3])
def test_single_unicode_schema_rejects_excess_columns(tmp_path, width, rows, columns):
    source = tmp_path / "invalid.tab"
    text = f"# NAMES LABEL\n# FORMATS U{width}\n"
    text += (" ".join(["abc", "def", "ghi"][:columns]) + "\n") * rows
    source.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        ng.table.read(str(source))


@pytest.mark.parametrize("rows", [0, 1, 2])
@pytest.mark.parametrize("label", ["abc", "αβγ"])
def test_zero_width_unicode_read_retains_existing_empty_values(tmp_path, rows, label):
    source = tmp_path / "zero_width.tab"
    source.write_text("# NAMES LABEL\n# FORMATS U0\n" + (label + "\n") * rows, encoding="utf-8")
    with pytest.warns(UserWarning, match="Empty input") if rows == 0 else nullcontext():
        comments, actual = ng.table.read(str(source))
    assert comments == []
    assert actual.shape == (rows,)
    assert actual.dtype == np.dtype([("LABEL", "U0")])
    assert actual["LABEL"].tolist() == [""] * rows
