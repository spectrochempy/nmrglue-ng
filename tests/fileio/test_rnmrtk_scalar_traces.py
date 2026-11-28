import struct

import numpy as np
import pytest

import nmrglue as ng
from test_rnmrtk_generated import _write_independent_fixture


class _ScalarTraces:
    def __init__(self, values):
        self.values = values
        self.shape = values.shape

    def __getitem__(self, index):
        return self.values[index].reshape(-1)[0]


@pytest.mark.parametrize("ndim", [1, 2, 3])
@pytest.mark.parametrize("dtype", ["float32", "float64", "complex64", "complex128"])
@pytest.mark.parametrize("endian", ["<", ">"])
def test_lowmem_writer_converts_scalar_trace_values_to_declared_byteorder(tmp_path, ndim, dtype, endian):
    complex_data = np.dtype(dtype).kind == "c"
    source, expected, _ = _write_independent_fixture(
        tmp_path, "source", tuple(f"T{i + 1}" for i in range(ndim)),
        (3,) * (ndim - 1) + (1,),
        ("R",) * (ndim - 1) + ("C" if complex_data else "R",), endian=endian,
    )
    dic = ng.rnmrtk.read_par(str(source.with_suffix(".par")))
    values = expected.astype(dtype)
    original = values.copy()
    proxy = _ScalarTraces(values)
    components = []
    for value in expected.flat:
        components.append(float(value.real))
        if complex_data:
            components.append(float(value.imag))
    raw = struct.pack(endian + "f" * len(components), *components)
    output = tmp_path / "scalar_traces.sec"

    ng.rnmrtk.write_lowmem(str(output), dic, proxy)

    assert output.read_bytes() == raw
    restored_dic, restored = ng.rnmrtk.read(str(output))
    assert restored_dic["format"] == dic["format"]
    np.testing.assert_array_equal(restored, expected)
    np.testing.assert_array_equal(values, original)
