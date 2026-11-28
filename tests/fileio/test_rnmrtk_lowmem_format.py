import struct

import numpy as np
import pytest

import nmrglue as ng
from test_rnmrtk_generated import _write_independent_fixture


def _expected_bytes(data, endian):
    values = []
    for value in data.flat:
        values.append(float(value.real))
        if np.iscomplexobj(data):
            values.append(float(value.imag))
    return struct.pack(endian + "f" * len(values), *values)


@pytest.mark.parametrize("ndim", [1, 2, 3])
@pytest.mark.parametrize("kind", ["R", "C"])
@pytest.mark.parametrize("file_endian", ["<", ">"])
@pytest.mark.parametrize("input_endian", ["<", ">"])
@pytest.mark.parametrize("double", [False, True])
def test_lowmem_writer_matches_declared_ieee_float_format(
        tmp_path, ndim, kind, file_endian, input_endian, double):
    source, expected, _ = _write_independent_fixture(
        tmp_path, "source", tuple(f"T{i + 1}" for i in range(ndim)),
        (3,) * (ndim - 1) + (7,), ("R",) * (ndim - 1) + (kind,), endian=file_endian,
    )
    dic = ng.rnmrtk.read_par(str(source.with_suffix(".par")))
    code = ("c16" if double else "c8") if kind == "C" else ("f8" if double else "f4")
    data = expected.astype(input_endian + code)
    original = data.copy()
    output = tmp_path / "written.sec"

    ng.rnmrtk.write_lowmem(str(output), dic, data)

    assert output.read_bytes() == _expected_bytes(expected, file_endian)
    par_text = output.with_suffix(".par").read_text()
    assert ("Little-endian" if file_endian == "<" else "Big-endian") in par_text
    restored_dic, restored = ng.rnmrtk.read(str(output))
    assert restored_dic["format"] == dic["format"]
    np.testing.assert_array_equal(restored, expected)
    np.testing.assert_array_equal(data, original)
    with pytest.raises(OSError):
        ng.rnmrtk.write_lowmem(str(output), dic, data)
    assert output.read_bytes() == _expected_bytes(expected, file_endian)


@pytest.mark.parametrize("ndim", [1, 2, 3])
@pytest.mark.parametrize("kind", ["R", "C"])
@pytest.mark.parametrize("file_endian", ["<", ">"])
@pytest.mark.parametrize("size", [1, 7])
def test_lowmem_reader_writer_roundtrip_preserves_declared_format(tmp_path, ndim, kind, file_endian, size):
    source, expected, _ = _write_independent_fixture(
        tmp_path, "source", tuple(f"T{i + 1}" for i in range(ndim)),
        (3,) * (ndim - 1) + (size,), ("R",) * (ndim - 1) + (kind,), endian=file_endian,
    )
    dic, lazy = ng.rnmrtk.read_lowmem(str(source))
    output = tmp_path / "roundtrip.sec"

    ng.rnmrtk.write_lowmem(str(output), dic, lazy)

    assert output.read_bytes() == _expected_bytes(expected, file_endian)
    restored_dic, restored = ng.rnmrtk.read(str(output))
    assert restored_dic["format"] == dic["format"]
    np.testing.assert_array_equal(restored, expected)
