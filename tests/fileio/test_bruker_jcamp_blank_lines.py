"""Blank parameter-file records are distinct from an actual end of file."""

from copy import deepcopy
import io

import pytest

from nmrglue.fileio import bruker


@pytest.mark.parametrize("position", [0, 1, 3, 4, 5])
@pytest.mark.parametrize("blank", [[""], [" \t"], ["", ""]])
@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("api", ["read", "parse"])
def test_blank_lines_do_not_hide_later_parameters(tmp_path, position, blank, newline, api):
    records = ["##TITLE=synthetic", "$$ original comment", "##$FIRST= 11",
               "##$LAST= 22", "##END=", "##$IGNORED= 999"]
    records[position:position] = blank
    text = newline.join(records) + newline
    source = tmp_path / "acqus"
    source.write_bytes(text.encode("ascii"))
    if api == "read":
        actual = bruker.read_jcamp(source)
    else:
        actual = {"_coreheader": [], "_comments": []}
        returned = bruker.parse_jcamp_file(io.StringIO(text, newline=None), actual)
        assert returned is actual
    assert actual == {
        "_coreheader": ["##TITLE=synthetic"], "_comments": ["$$ original comment"],
        "FIRST": 11, "LAST": 22,
    }
    assert source.read_bytes() == text.encode("ascii")


@pytest.mark.parametrize("empty_count", [1, 2])
@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_empty_arrays_and_multiline_strings_read_write_read(tmp_path, empty_count, newline):
    records = ["##TITLE=synthetic", "$$ original comment"]
    expected = {"_coreheader": [records[0]], "_comments": [records[1]],
                "VALUES": [1, 2, 3], "TEXT": "first\n\nsecond", "ZAFTER": 42}
    for number in range(empty_count):
        records += [f"##$AEMPTY{number}= (0..-1)", ""]
        expected[f"AEMPTY{number}"] = []
    records += ["##$VALUES= (0..2)", "1", "", "2 3", "",
                "##$TEXT= <first", "", "second>", "", "##$ZAFTER= 42", "##END="]
    source = tmp_path / "source"
    original = (newline.join(records) + newline).encode("ascii")
    source.write_bytes(original)
    actual = bruker.read_jcamp(source)
    assert actual == expected
    snapshot = deepcopy(actual)
    output = tmp_path / "roundtrip"

    bruker.write_jcamp(actual, output)

    assert bruker.read_jcamp(output) == expected
    assert actual == snapshot
    assert source.read_bytes() == original
