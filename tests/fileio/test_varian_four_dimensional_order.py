"""Cartesian phase/evolution loops qualify storage ordering, not native acquisition."""

from copy import deepcopy
from itertools import product

import numpy as np
import pytest

from nmrglue.fileio import varian
from test_varian_binary_contracts import FORMATS, _binary_fid


def _coordinates(shape, order):
    if order == "flat":
        return list(np.ndindex(shape))
    result = []
    for evolution in product(*(range(size // 2) for size in shape)):
        for phase in product((0, 1), repeat=len(shape)):
            if order == "opposite":
                phase = phase[::-1]
            result.append(tuple(2 * time + branch for time, branch in zip(evolution, phase, strict=True)))
    return result


@pytest.mark.parametrize("shape", [(2, 4, 6, 5), (4, 2, 4, 3)])
@pytest.mark.parametrize("order", ["flat", "regular", "opposite"])
@pytest.mark.parametrize("dtype,status", FORMATS)
@pytest.mark.parametrize("nbheaders", [1, 2])
def test_four_dimensional_rows_have_independent_loop_oracle(tmp_path, shape, order, dtype, status, nbheaders):
    parameters = {"np": {"values": [str(2 * shape[-1])]}}
    for axis, size in enumerate(reversed(shape[:-1]), start=1):
        suffix = "" if axis == 1 else str(axis)
        parameters["ni" + suffix] = {"values": [str(size // 2)]}
        parameters["phase" + suffix] = {"values": ["1", "2"]}
    before_parameters = deepcopy(parameters)
    assert varian.find_shape(parameters) == shape
    assert parameters == before_parameters
    path = tmp_path / "fid"
    raw, _, _, _ = _binary_fid(path, nblocks=int(np.prod(shape[:-1])), ntraces=1,
                              npoints=shape[-1], dtype=dtype, status=status, nbheaders=nbheaders)
    original = path.read_bytes()
    expected = np.empty(shape, dtype=raw.dtype)
    for row, coordinate in zip(raw, _coordinates(shape[:-1], order), strict=True):
        expected[coordinate] = row
    header, eager = varian.read_fid(path, shape=shape, torder=order, read_blockhead=True)
    _, lazy = varian.read_fid_lowmem(path, shape=shape, torder=order)
    expected_dtype = np.dtype("complex128" if dtype == ">i4" else "complex64")
    assert eager.dtype == lazy.dtype == expected_dtype
    np.testing.assert_array_equal(eager, expected)
    for selection in [Ellipsis, (slice(None, None, -1),) * 4,
                      (slice(None, None, 2),) * 4, (1, slice(None), 0, slice(None))]:
        np.testing.assert_array_equal(lazy[selection], np.squeeze(expected[selection]))
    np.testing.assert_array_equal(lazy.transpose(3, 1, 0, 2)[...], expected.transpose(3, 1, 0, 2))
    np.testing.assert_array_equal(lazy.swapaxes(0, 2)[...], expected.swapaxes(0, 2))
    for name, writer, data in [("eager", varian.write_fid, eager),
                                ("lazy", varian.write_fid_lowmem, lazy)]:
        output = tmp_path / name
        writer(output, deepcopy(header), data, torder=order, repack=False)
        assert output.read_bytes() == original
    assert path.read_bytes() == original


@pytest.mark.parametrize("array,shape,expected,warning", [
    ("phase3,phase2,phase", (2, 4, 6, 5), "r", None),
    ("phase,phase2,phase3", (2, 4, 6, 5), "o", None),
    ("phase2,phase,phase3", (2, 4, 6, 5), "r", "bad phase order"),
    ("phase,phase3", (2, 4, 6, 5), "r", "missing phase order"),
    (None, (2, 4, 6, 5), "r", "no array"),
    ("phase3,phase2,phase,temperature", (3, 2, 4, 6, 5), "r", None),
    ("phase,phase2,phase3,temperature", (3, 2, 4, 6, 5), "o", None),
    ("phase,temperature", (3, 4, 5), "f", None),
    ("phase", (2, 4, 6, 8, 5), "r", "No trace ordering"),
])
def test_phase_array_selects_order_or_documented_warning(array, shape, expected, warning):
    parameters = {} if array is None else {"array": {"values": [array]}}
    before = deepcopy(parameters)
    if warning is None:
        assert varian.find_torder(parameters, shape) == expected
    else:
        with pytest.warns(UserWarning, match=warning):
            assert varian.find_torder(parameters, shape) == expected
    assert parameters == before
