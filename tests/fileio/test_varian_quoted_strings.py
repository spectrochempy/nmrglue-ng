"""Literal procpar strings checked against OpenVnmrJ's quoted-string scanner.

Reference: OpenVnmrJ/OpenVnmrJ e8700d2ae323341b152b6fd236e469f774a7bdbb,
src/vnmr/pvars.c, rscanf (3381-3408) and readfromdisk (2285-2319).
These are synthetic metadata contracts, not native acquisition fixtures.
"""

from copy import deepcopy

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


WRITER_STRINGS = [
    STRINGS[0], STRINGS[1],
    ("tail\\", bytes([34, 116, 97, 105, 108, 92, 92, 34])),
    ('a\\"b', bytes([34, 97, 92, 92, 92, 34, 98, 34])),
    STRINGS[5], STRINGS[6], STRINGS[7],
]


@pytest.mark.parametrize("expected,quoted", WRITER_STRINGS)
@pytest.mark.parametrize("location", ["values", "enumerables"])
def test_procpar_writer_escapes_strings_and_roundtrips(tmp_path, expected, quoted, location):
    if location == "values":
        raw = HEADER + b"1 " + quoted + b"\n0\n"
        values, enums = [expected], []
    else:
        raw = HEADER + b'1 "sentinel"\n1 ' + quoted + b"\n"
        values, enums = ["sentinel"], [expected]
    source = tmp_path / "source.procpar"
    source.write_bytes(raw)
    actual = varian.read_procpar(source)
    snapshot = deepcopy(actual)
    assert actual == {"label": _expected(values, enums)}
    output = tmp_path / "output.procpar"

    varian.write_procpar(output, actual)

    assert quoted in output.read_bytes()
    assert varian.read_procpar(output) == snapshot
    assert actual == snapshot
    assert source.read_bytes() == raw


def test_procpar_writer_preserves_mixed_string_arrays(tmp_path):
    values = [value for value, _ in WRITER_STRINGS]
    actual = {"label": _expected(values, list(reversed(values)))}
    snapshot = deepcopy(actual)
    output = tmp_path / "mixed.procpar"

    varian.write_procpar(output, actual)

    assert varian.read_procpar(output) == snapshot
    assert actual == snapshot
    for _, quoted in WRITER_STRINGS:
        assert quoted in output.read_bytes()
    with pytest.raises(OSError):
        varian.write_procpar(output, actual)
    varian.write_procpar(output, actual, overwrite=True)
    assert varian.read_procpar(output) == snapshot


@pytest.mark.parametrize("value", [3, -2.5])
@pytest.mark.parametrize("location", ["values", "enumerables"])
def test_procpar_string_writer_keeps_scalar_string_coercion(tmp_path, value, location):
    values = [value] if location == "values" else ["sentinel"]
    enums = [value] if location == "enumerables" else []
    actual = {"label": _expected(values, enums)}
    snapshot = deepcopy(actual)
    output = tmp_path / "scalar.procpar"

    varian.write_procpar(output, actual)

    expected_values = [str(value)] if location == "values" else ["sentinel"]
    expected_enums = [str(value)] if location == "enumerables" else []
    assert varian.read_procpar(output) == {"label": _expected(expected_values, expected_enums)}
    assert actual == snapshot


@pytest.fixture(params=["\r\n", "\n", ""])
def default_writer_newline(monkeypatch, request):
    original = varian.fileiobase.open_towrite
    streams = []

    def open_with_newline_default(*args, **kwargs):
        stream = original(*args, **kwargs)
        stream.reconfigure(newline=request.param)
        streams.append(stream)
        return stream

    monkeypatch.setattr(varian.fileiobase, "open_towrite", open_with_newline_default)
    yield request.param
    for stream in streams:
        stream.close()


NEWLINE_STRINGS = [
    STRINGS[2], STRINGS[3],
    ("first\rsecond", b'"first\rsecond"'),
    ("café\nδ13C", '"café\nδ13C"'.encode("utf-8")),
]


@pytest.mark.parametrize("text,quoted", NEWLINE_STRINGS)
@pytest.mark.parametrize("location", ["values", "enumerables"])
def test_procpar_writer_preserves_embedded_linebreaks(
        tmp_path, default_writer_newline, text, quoted, location):
    if location == "values":
        raw = HEADER + b"1 " + quoted + b"\n0\n"
        values, enums = [text], []
    else:
        raw = HEADER + b'1 "sentinel"\n1 ' + quoted + b"\n"
        values, enums = ["sentinel"], [text]
    source = tmp_path / "source.procpar"
    source.write_bytes(raw)
    parameters = varian.read_procpar(source)
    snapshot = deepcopy(parameters)
    assert parameters == {"label": _expected(values, enums)}
    output = tmp_path / "output.procpar"

    varian.write_procpar(output, parameters)

    assert quoted in output.read_bytes()
    assert varian.read_procpar(output) == snapshot
    assert parameters == snapshot
    assert source.read_bytes() == raw


@pytest.mark.parametrize("location", ["values", "enumerables"])
def test_procpar_writer_preserves_linebreak_arrays_on_native_platform(tmp_path, location):
    texts = [text for text, _ in NEWLINE_STRINGS]
    values = texts if location == "values" else ["sentinel"]
    enums = texts if location == "enumerables" else []
    parameters = {"label": _expected(values, enums)}
    snapshot = deepcopy(parameters)
    output = tmp_path / "native.procpar"

    varian.write_procpar(output, parameters)

    assert varian.read_procpar(output) == snapshot
    assert parameters == snapshot
