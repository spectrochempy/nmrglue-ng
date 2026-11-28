import struct

import numpy as np
import pytest

import nmrglue as ng
from test_rnmrtk_generated import _write_independent_fixture


def _packed_values(data, endian):
    return b"".join(struct.pack(endian + "ff", float(v.real), float(v.imag)) for v in data.flat)


@pytest.mark.parametrize("ndim", [1, 2, 3])
@pytest.mark.parametrize("endian", ["<", ">"])
@pytest.mark.parametrize("reader", ["read", "read_lowmem"])
def test_complex_rnmrtk_reader_respects_declared_byteorder(tmp_path, ndim, endian, reader):
    source, expected, metadata = _write_independent_fixture(
        tmp_path, "source", tuple(f"T{i + 1}" for i in range(ndim)),
        (3,) * (ndim - 1) + (7,), ("R",) * (ndim - 1) + ("C",), endian=endian,
    )
    original = source.read_bytes()
    assert original == _packed_values(expected, endian)

    dic, actual = getattr(ng.rnmrtk, reader)(str(source))

    assert dic["format"] == metadata["format"]
    assert actual.shape == expected.shape
    assert actual.dtype == np.dtype("complex64")
    for selection in [(slice(None),) * ndim,
                      (slice(None, None, -1),) * ndim,
                      (slice(1, None, 2),) * ndim]:
        selected = expected[selection]
        if reader == "read_lowmem":
            selected = np.squeeze(selected)
        np.testing.assert_array_equal(actual[selection], selected)
    assert source.read_bytes() == original


@pytest.mark.parametrize("ndim", [1, 2, 3])
@pytest.mark.parametrize("file_endian", ["<", ">"])
@pytest.mark.parametrize("input_dtype", ["<c8", ">c8", "<c16", ">c16"])
def test_complex_rnmrtk_writer_converts_values_before_packing(tmp_path, ndim, file_endian, input_dtype):
    source, expected, _ = _write_independent_fixture(
        tmp_path, "source", tuple(f"T{i + 1}" for i in range(ndim)),
        (3,) * (ndim - 1) + (7,), ("R",) * (ndim - 1) + ("C",), endian=file_endian,
    )
    dic = ng.rnmrtk.read_par(str(source.with_suffix(".par")))
    data = expected.astype(input_dtype)
    original = data.copy()
    output = tmp_path / "written.sec"

    ng.rnmrtk.write(str(output), dic, data)

    assert output.read_bytes() == _packed_values(expected, file_endian)
    restored_dic, restored = ng.rnmrtk.read(str(output))
    assert restored_dic["format"] == dic["format"]
    np.testing.assert_array_equal(restored, expected)
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("endian", ["<", ">"])
def test_complex_packing_helpers_use_numeric_values(endian):
    expected = np.array([1.25 - 2.5j, -3.75 + 4.5j], dtype="complex64")
    raw = np.frombuffer(_packed_values(expected, endian), dtype=endian + "f4")
    unpacked = ng.rnmrtk.uninterleave_data(raw)
    np.testing.assert_array_equal(unpacked, expected)
    for dtype in [endian + "c8", endian + "c16"]:
        packed = ng.rnmrtk.interleave_data(expected.astype(dtype))
        assert packed.dtype == np.dtype("float32")
        assert packed.tobytes() == _packed_values(expected, "=")


@pytest.mark.parametrize("endian", ["<", ">"])
@pytest.mark.parametrize("reverse_last", [False, True])
def test_packing_strided_channels_preserves_pairing(endian, reverse_last):
    expected = np.array([[1.25 - 2.5j, -3.75 + 4.5j], [5.5 + 6.25j, -7.5 - 8.25j]])
    data = expected.astype(endian + "c8")
    if reverse_last:
        data = data[:, ::-1]
        expected = expected[:, ::-1]
    else:
        data = data[::-1]
        expected = expected[::-1]
    packed = ng.rnmrtk.interleave_data(data)
    assert packed.tobytes() == _packed_values(expected, "=")
    raw = np.frombuffer(_packed_values(expected, endian), dtype=endian + "f4").reshape(2, 4)
    restored = ng.rnmrtk.uninterleave_data(raw[::-1])
    np.testing.assert_array_equal(restored, expected[::-1])


def test_native_contiguous_packing_retains_shared_storage():
    raw = np.arange(8, dtype=np.float32)
    unpacked = ng.rnmrtk.uninterleave_data(raw)
    assert np.shares_memory(raw, unpacked)
    packed = ng.rnmrtk.interleave_data(unpacked)
    assert np.shares_memory(raw, packed)
    np.testing.assert_array_equal(packed, raw)
