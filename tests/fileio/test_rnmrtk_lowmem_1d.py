import sys

import numpy as np
import pytest

import nmrglue as ng
from test_rnmrtk_generated import _write_independent_fixture


@pytest.mark.parametrize("shape", [(), (3,), (2, 3), (2, 3, 4)])
@pytest.mark.parametrize("index_type", [tuple, list, np.asarray])
def test_trace_index_matches_row_major_ordinal(shape, index_type):
    for ordinal, index in enumerate(np.ndindex(shape)):
        assert ng.fileiobase.index2trace_flat(shape, index_type(index)) == ordinal


NATIVE_ENDIAN = "<" if sys.byteorder == "little" else ">"


@pytest.mark.parametrize("kind,endian", [("R", "<"), ("R", ">"), ("C", NATIVE_ENDIAN)])
@pytest.mark.parametrize("size", [7, 8])
@pytest.mark.parametrize("domain", ["T1", "F1"])
def test_one_dimensional_rnmrtk_lowmem_slices(tmp_path, kind, endian, size, domain):
    path, expected, metadata = _write_independent_fixture(
        tmp_path, "independent1d", (domain,), (size,), (kind,), endian=endian
    )
    original = path.read_bytes()

    dic, actual = ng.rnmrtk.read_lowmem(str(path))

    assert actual.shape == expected.shape
    assert actual.dtype == expected.dtype
    for selection in [slice(None), slice(None, None, -1), slice(1, None, 2),
                      slice(1, 2), slice(0, 0), 2, -1]:
        np.testing.assert_array_equal(actual[selection], np.squeeze(expected[selection]))
    assert dic["layout"] == metadata["layout"]
    assert path.read_bytes() == original


@pytest.mark.parametrize("kind", ["R", "C"])
def test_one_dimensional_lowmem_reader_can_be_written(tmp_path, kind):
    source, expected, _ = _write_independent_fixture(
        tmp_path, "source1d", ("T1",), (7,), (kind,), endian=NATIVE_ENDIAN
    )
    dic, lazy = ng.rnmrtk.read_lowmem(str(source))
    output = tmp_path / "roundtrip.sec"

    ng.rnmrtk.write_lowmem(str(output), dic, lazy)

    assert output.read_bytes() == source.read_bytes()
    _, restored = ng.rnmrtk.read(str(output))
    np.testing.assert_array_equal(restored, expected)
