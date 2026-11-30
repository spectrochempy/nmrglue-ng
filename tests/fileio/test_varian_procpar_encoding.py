"""The UTF-8 reader must be able to read procpar exports on every locale."""

from copy import deepcopy
import os

import pytest

from nmrglue.fileio import varian


@pytest.fixture(params=["ascii", "cp1252", "utf-8"])
def default_encoding(monkeypatch, request):
    original = varian.fileiobase.open_towrite
    streams = []

    def open_with_locale_default(*args, **kwargs):
        stream = original(*args, **kwargs)
        stream.reconfigure(encoding=request.param)
        streams.append(stream)
        return stream

    monkeypatch.setattr(varian.fileiobase, "open_towrite", open_with_locale_default)
    yield request.param
    for stream in streams:
        stream.close()


@pytest.mark.parametrize("text", ["routine", "café", "δ13C"])
@pytest.mark.parametrize("location", ["values", "enumerations"])
def test_procpar_export_is_utf8_despite_locale_default(tmp_path, default_encoding, text, location):
    header = b"note 2 2 0 0 0 0 0 0 1 64\n"
    literal = b'"' + text.encode("utf-8") + b'"'
    if location == "values":
        raw = header + b"1 " + literal + b"\n0\n"
        values, enums = [text], None
    else:
        raw = header + b'1 "sentinel"\n1 ' + literal + b"\n"
        values, enums = ["sentinel"], [text]
    source = tmp_path / "source.procpar"
    source.write_bytes(raw)
    parameters = varian.read_procpar(source)
    snapshot = deepcopy(parameters)
    assert parameters["note"]["values"] == values
    if enums is not None:
        assert parameters["note"]["enumerables"] == enums
    output = tmp_path / "nested" / "output.procpar"

    varian.write_procpar(output, parameters)

    assert literal in output.read_bytes()
    assert varian.read_procpar(output) == snapshot
    assert parameters == snapshot
    assert source.read_bytes() == raw
    with pytest.raises(OSError):
        varian.write_procpar(output, parameters)
    varian.write_procpar(output, parameters, overwrite=True)
    assert varian.read_procpar(output) == snapshot


def test_ascii_numeric_procpar_bytes_remain_unchanged(tmp_path, default_encoding):
    raw = b"points 1 1 10 -10 0 0 0 0 1 64\n2 1 -2.5\n2 -2.5 1\n"
    source = tmp_path / "source.procpar"
    source.write_bytes(raw)
    parameters = varian.read_procpar(source)
    snapshot = deepcopy(parameters)
    output = tmp_path / "numeric.procpar"

    varian.write_procpar(output, parameters)

    expected = "points 1 1 10 -10 0 0 0 0 1 64\n2 1 -2.5 \n2 -2.5 1 \n"
    assert output.read_bytes() == expected.replace("\n", os.linesep).encode("ascii")
    assert varian.read_procpar(output) == snapshot
    assert parameters == snapshot
    assert source.read_bytes() == raw
