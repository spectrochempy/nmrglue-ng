"""Literal procpar strings checked against OpenVnmrJ's quoted-string scanner.

Reference: OpenVnmrJ/OpenVnmrJ e8700d2ae323341b152b6fd236e469f774a7bdbb,
src/vnmr/pvars.c, rscanf (3381-3408) and readfromdisk (2285-2319).
These are synthetic metadata contracts, not native acquisition fixtures.
"""

import pytest

from nmrglue.fileio import varian


STRINGS = [
    ('a"b', b'"a\\"b"'),
    ("a\\b", b'"a\\\\b"'),
    ("first\nsecond", b'"first\nsecond"'),
    ("first\r\nsecond", b'"first\r\nsecond"'),
    ("aqb", b'"a\\qb"'),
    ("", b'""'),
    (" two words\t ", b'" two words\t "'),
    ("café", '"café"'.encode("utf-8")),
]
HEADER = b"label 2 2 0 0 0 0 0 0 1 64\n"
AFTER = b"after 1 1 0 0 0 0 0 0 1 64\n2 1 -2.5\n0\n"
FIELDS = {
    "maxvalue": "0", "minvalue": "0", "stepsize": "0",
    "Ggroup": "0", "Dgroup": "0", "protection": "0", "active": "1", "intptr": "64",
}


def _expected(values, enums):
    result = dict(FIELDS, name="label", subtype="2", basictype="2", values=values,
                  enumerable=str(len(enums)))
    if enums:
        result["enumerables"] = enums
    return result


def _check_read(tmp_path, raw, values, enums):
    path = tmp_path / "procpar"
    path.write_bytes(raw + AFTER)

    actual = varian.read_procpar(path)

    assert actual == {
        "label": _expected(values, enums),
        "after": dict(FIELDS, name="after", subtype="1", basictype="1",
                      values=["1", "-2.5"], enumerable="0"),
    }
    assert path.read_bytes() == raw + AFTER


@pytest.mark.parametrize("expected,quoted", STRINGS)
@pytest.mark.parametrize("location", ["values", "enumerables"])
def test_read_quoted_string_values_and_enumerations(tmp_path, expected, quoted, location):
    if location == "values":
        raw = HEADER + b'2 "sentinel"\n' + quoted + b"\n0\n"
        values, enums = ["sentinel", expected], []
    else:
        raw = HEADER + b'1 "sentinel"\n2 "allowed" ' + quoted + b"\n"
        values, enums = ["sentinel"], ["allowed", expected]
    _check_read(tmp_path, raw, values, enums)


@pytest.mark.parametrize("layout", ["native", "one_line", "combined"])
def test_read_string_groups_by_count_and_preserve_next_parameter(tmp_path, layout):
    expected = [value for value, _ in STRINGS]
    literals = [quoted for _, quoted in STRINGS]
    separator = b"\n" if layout == "native" else b" "
    values = b"8 " + separator.join(literals)
    enums = b"8 " + b" ".join(literals)
    raw = HEADER + values + (b" " if layout == "combined" else b"\n") + enums + b"\n"

    _check_read(tmp_path, raw, expected, expected)


@pytest.mark.parametrize("body", [
    b'1 "unterminated\n0\n',
    b'1 "trailing escape\\',
    b'1 "valid"\n1 "unterminated\n',
])
def test_unterminated_procpar_strings_raise_at_eof(tmp_path, body):
    path = tmp_path / "procpar"
    raw = HEADER + body
    path.write_bytes(raw)

    with pytest.raises(ValueError, match="quoted procpar string"):
        varian.read_procpar(path)

    assert path.read_bytes() == raw
