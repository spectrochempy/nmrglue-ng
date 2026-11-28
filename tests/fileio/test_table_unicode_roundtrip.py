import os
import subprocess
import sys

import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize("width,labels", [
    (1, ["a", "Z"]), (3, ["abc", "xyz"]), (12, ["alpha", "longerlabel"]),
    (1, ["α", "β"]), (3, ["αβγ", "δ"]), (12, ["Αλανίνη", "Γλυκίνη"]),
])
def test_unicode_table_roundtrip_preserves_character_width(tmp_path, width, labels):
    names = ["INDEX", "LABEL"]
    source = tmp_path / "source.tab"
    comments = ["# synthetic Unicode peak labels αβγ\n"]
    text = "".join(comments) + f"# NAMES INDEX LABEL\n# FORMATS i4 U{width}\n"
    text += "".join(f"{i} {label}\n" for i, label in enumerate(labels))
    source.write_text(text, encoding="utf-8")
    actual_comments, data = ng.table.read(str(source))
    expected = np.array(list(enumerate(labels)), dtype=list(zip(names, ["i4", f"U{width}"])))
    assert actual_comments == comments
    np.testing.assert_array_equal(data, expected)
    assert data.dtype == expected.dtype
    output = tmp_path / "roundtrip.tab"

    ng.table.write(str(output), actual_comments, data)

    written = output.read_text(encoding="utf-8")
    assert f"# FORMATS i4 U{width}\n" in written
    restored_comments, restored = ng.table.read(str(output))
    assert restored_comments == comments
    assert restored.dtype == expected.dtype
    np.testing.assert_array_equal(restored, expected)
    with pytest.raises(OSError):
        ng.table.write(str(output), comments, data)
    assert output.read_text(encoding="utf-8") == written


def test_unicode_table_does_not_depend_on_the_process_locale(tmp_path):
    source = tmp_path / "source.tab"
    source.write_text("# NAMES INDEX LABEL\n# FORMATS i4 U1\n0 α\n", encoding="utf-8")
    output = tmp_path / "roundtrip.tab"
    script = r'''
import sys
import nmrglue as ng
comments, data = ng.table.read(sys.argv[1])
assert data["LABEL"][0] == "\u03b1"
ng.table.write(sys.argv[2], comments, data)
'''
    env = dict(os.environ, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
    result = subprocess.run(
        [sys.executable, "-X", "utf8=0", "-c", script, str(source), str(output)],
        env=env, capture_output=True,
    )
    assert result.returncode == 0, result.stderr.decode("ascii", errors="backslashreplace")
    assert output.read_bytes() == source.read_bytes()
