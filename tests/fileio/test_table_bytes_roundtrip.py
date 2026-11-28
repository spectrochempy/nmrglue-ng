import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("width,labels", [
    (1, [b"a", b"Z"]), (3, [b"abc", b"xyz"]),
    (12, [b"alpha", b"longerlabel"]), (6, [b"b'abc'", b'"xyz"']),
])
@pytest.mark.parametrize("rows", [1, 2])
def test_byte_tokens_roundtrip_without_python_repr(tmp_path, width, labels, rows):
    source = tmp_path / "source.tab"
    comments = ["# synthetic ASCII tokens\n"]
    text = "".join(comments) + f"# NAMES INDEX LABEL\n# FORMATS i4 S{width}\n"
    text += "".join(f"{i} {label.decode('ascii')}\n" for i, label in enumerate(labels[:rows]))
    source.write_text(text, encoding="ascii")
    actual_comments, data = ng.table.read(str(source))
    expected = np.array(list(enumerate(labels[:rows])), dtype=[("INDEX", "i4"), ("LABEL", f"S{width}")])
    assert actual_comments == comments
    assert data.dtype == expected.dtype
    np.testing.assert_array_equal(data, expected)
    original = data.copy()
    output = tmp_path / "roundtrip.tab"

    ng.table.write(str(output), actual_comments, data)

    lines = output.read_text(encoding="ascii").splitlines()
    assert lines[2] == f"# FORMATS i4 S{width}"
    assert [line.split()[1] for line in lines[3:]] == [v.decode("ascii") for v in labels[:rows]]
    restored_comments, restored = ng.table.read(str(output))
    assert restored_comments == comments
    assert restored.dtype == expected.dtype
    np.testing.assert_array_equal(restored, expected)
    np.testing.assert_array_equal(data, original)
    written = output.read_bytes()
    with pytest.raises(OSError):
        ng.table.write(str(output), actual_comments, data)
    assert output.read_bytes() == written


@pytest.mark.parametrize("value", [b"", b"a b", b"a\tb", b"a\nb", b"a#b", b"\xff", b"a\x00b"])
@pytest.mark.parametrize("existing", [False, True])
def test_invalid_byte_tokens_do_not_create_or_truncate_output(tmp_path, value, existing):
    output = tmp_path / "invalid.tab"
    sentinel = b"existing table must remain intact\n"
    if existing:
        output.write_bytes(sentinel)
    data = np.array([(1, value)], dtype=[("INDEX", "i4"), ("LABEL", "S8")])

    with pytest.raises(ValueError):
        ng.table.write(str(output), [], data, overwrite=True)

    if existing:
        assert output.read_bytes() == sentinel
    else:
        assert not output.exists()
