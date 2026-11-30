"""Zero-sized strings follow the count-based OpenVnmrJ procpar contract.

Reference: OpenVnmrJ/OpenVnmrJ commit e8700d2ae323341b152b6fd236e469f774a7bdbb,
source src/vnmr/pvars.c: storeOnDisk (2068-2115), readfromdisk (2285-2310).
No native acquisition corpus or external executable is used.
"""

import pytest

from nmrglue.fileio import varian


FIELDS = {
    "maxvalue": "0", "minvalue": "0", "stepsize": "0",
    "Ggroup": "0", "Dgroup": "0", "protection": "0", "active": "1", "intptr": "64",
}


def _expected(name, basictype, values, enums):
    result = dict(FIELDS, name=name, subtype=basictype, basictype=basictype, values=values,
                  enumerable=str(len(enums)))
    if enums:
        result["enumerables"] = enums
    return result


@pytest.mark.parametrize("layout", ["inline", "separate"])
@pytest.mark.parametrize("enums", [[], ["allowed"], ["", "two words"]])
@pytest.mark.parametrize("position", ["only", "first", "middle", "last"])
def test_read_empty_string_parameter_and_roundtrip(tmp_path, layout, enums, position):
    enum_line = str(len(enums)) + "".join(f' "{value}"' for value in enums) + "\n"
    empty = "empty 2 2 0 0 0 0 0 0 1 64\n0" + (
        " " if layout == "inline" else "\n") + enum_line
    before = "before 1 1 0 0 0 0 0 0 1 64\n2 1 -2.5\n2 -2.5 1\n"
    after = 'after 2 2 0 0 0 0 0 0 1 64\n1 "sentinel text"\n0\n'
    records = {
        "only": [empty], "first": [empty, after],
        "middle": [before, empty, after], "last": [before, empty],
    }[position]
    expected = {"empty": _expected("empty", "2", [], enums)}
    if position in ("middle", "last"):
        expected["before"] = _expected("before", "1", ["1", "-2.5"], ["-2.5", "1"])
    if position in ("first", "middle"):
        expected["after"] = _expected("after", "2", ["sentinel text"], [])
    source = tmp_path / "procpar"
    raw = "".join(records).encode("utf-8")
    source.write_bytes(raw)

    actual = varian.read_procpar(source)

    assert actual == expected
    output = tmp_path / "roundtrip.procpar"
    varian.write_procpar(output, actual)
    assert varian.read_procpar(output) == expected
    assert source.read_bytes() == raw
    with pytest.raises(OSError):
        varian.write_procpar(output, actual)
    varian.write_procpar(output, actual, overwrite=True)
    assert varian.read_procpar(output) == expected


@pytest.mark.parametrize("basictype,values,enums", [
    ("1", [], []), ("1", ["1", "-2.5"], ["-2.5", "1"]),
    ("2", [""], []), ("2", ["one", "two words"], ["one", "two words"]),
])
def test_existing_real_and_nonempty_string_arrays_roundtrip(tmp_path, basictype, values, enums):
    expected = {"control": _expected("control", basictype, values, enums)}
    path = tmp_path / "control.procpar"
    varian.write_procpar(path, expected)
    raw = path.read_bytes()

    assert varian.read_procpar(path) == expected
    assert path.read_bytes() == raw
