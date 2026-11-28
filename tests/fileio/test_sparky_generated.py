"""Autonomous UCSF cases generated from the Sparky file-format specification.

Reference: https://www.cgl.ucsf.edu/home/sparky/manual/files.html
All bytes and expected sample positions are generated without Sparky helpers.
"""

from itertools import permutations, product
import struct

import numpy as np
import pytest

import nmrglue as ng


LAYOUTS = [
    ((5, 7), (2, 3)),
    ((4, 6), (2, 3)),
    ((3, 5, 7), (2, 3, 4)),
    ((4, 6, 8), (2, 3, 4)),
    ((3, 4, 5, 7), (2, 3, 2, 4)),
]


def _ucsf_bytes(shape, tiles):
    values = (np.arange(np.prod(shape), dtype=np.float32).reshape(shape) - 17) / 4
    counts = [(n + t - 1) // t for n, t in zip(shape, tiles)]
    samples = []
    for block in product(*(range(n) for n in counts)):
        for local in product(*(range(t) for t in tiles)):
            index = tuple(b * t + k for b, t, k in zip(block, tiles, local))
            samples.append(values[index] if all(i < n for i, n in zip(index, shape)) else 0)
    header = bytearray(180 + 128 * len(shape))
    header[:8] = b"UCSF NMR"
    header[10] = len(shape)
    header[11] = 1
    header[13] = 2
    struct.pack_into(">i", header, 132, len(header) + 4 * len(samples))
    for axis, (size, tile) in enumerate(zip(shape, tiles)):
        offset = 180 + 128 * axis
        nucleus = [b"15N", b"13C", b"1H", b"31P"][axis]
        header[offset:offset + len(nucleus)] = nucleus
        struct.pack_into(">IIIfff", header, offset + 8,
                         size, size, tile, 100.0 + 50 * axis,
                         1000.0 + 500 * axis, 4.0 + axis)
    return bytes(header) + np.asarray(samples, dtype=">f4").tobytes(), values


@pytest.mark.parametrize("shape,tiles", LAYOUTS)
def test_read_independent_ucsf_tiles_and_axes(tmp_path, shape, tiles):
    payload, expected = _ucsf_bytes(shape, tiles)
    path = tmp_path / "independent.ucsf"
    path.write_bytes(payload)

    dic, actual = ng.sparky.read(str(path))

    assert actual.shape == shape
    assert actual.dtype == np.dtype("float32")
    np.testing.assert_array_equal(actual, expected)
    assert dic["ident"] == "UCSF NMR"
    assert dic["naxis"] == len(shape)
    assert dic["seek_pos"] == len(payload)
    udic = ng.sparky.guess_udic(dic, actual)
    for axis, (size, tile) in enumerate(zip(shape, tiles)):
        adic = dic["w" + str(axis + 1)]
        assert adic["npoints"] == size
        assert adic["bsize"] == tile
        obs, sw, center = 100.0 + 50 * axis, 1000.0 + 500 * axis, 4.0 + axis
        scale = center + sw / (2 * obs) - np.arange(size) * sw / (size * obs)
        np.testing.assert_allclose(ng.sparky.make_uc(dic, actual, axis).ppm_scale(),
                                   scale, rtol=1e-14, atol=1e-14)
        assert udic[axis]["size"] == size
        assert udic[axis]["sw"] == sw
        assert udic[axis]["obs"] == obs
        assert udic[axis]["car"] == center * obs


@pytest.mark.parametrize("shape,tiles", LAYOUTS[:4])
@pytest.mark.parametrize("selection", ["full", "reverse", "stride", "empty", "point"])
def test_lowmem_ucsf_selection_and_transposition(tmp_path, shape, tiles, selection):
    payload, expected = _ucsf_bytes(shape, tiles)
    path = tmp_path / "independent.ucsf"
    path.write_bytes(payload)
    _, actual = ng.sparky.read_lowmem(str(path))
    index = {
        "full": (slice(None),) * len(shape),
        "reverse": (slice(None, None, -1),) * len(shape),
        "stride": (slice(1, None, 2),) * len(shape),
        "empty": (slice(0, 0),) + (slice(None),) * (len(shape) - 1),
        "point": (1,) * len(shape),
    }[selection]

    assert actual.shape == shape
    assert actual.dtype == np.dtype("float32")
    np.testing.assert_array_equal(actual[index], np.squeeze(expected[index]))
    for order in permutations(range(len(shape))):
        transposed = actual.transpose(order)
        np.testing.assert_array_equal(
            transposed[(slice(None, None, -1),) * len(shape)],
            expected.transpose(order)[(slice(None, None, -1),) * len(shape)],
        )
    np.testing.assert_array_equal(actual.swapaxes(0, -1)[:], expected.swapaxes(0, -1))
    assert path.read_bytes() == payload


@pytest.mark.parametrize("shape,tiles", LAYOUTS[:4])
@pytest.mark.parametrize("writer", ["write", "write_lowmem"])
def test_ucsf_writers_preserve_independent_bytes(tmp_path, shape, tiles, writer):
    payload, expected = _ucsf_bytes(shape, tiles)
    source = tmp_path / "source.ucsf"
    source.write_bytes(payload)
    dic, data = ng.sparky.read(str(source))
    output = tmp_path / "roundtrip.ucsf"

    getattr(ng.sparky, writer)(str(output), dic, data)

    assert output.read_bytes() == payload
    _, readback = ng.sparky.read(str(output))
    np.testing.assert_array_equal(readback, expected)
    assert source.read_bytes() == payload
    with pytest.raises(OSError):
        getattr(ng.sparky, writer)(str(output), dic, data)
    getattr(ng.sparky, writer)(str(output), dic, data, overwrite=True)
    assert output.read_bytes() == payload


@pytest.mark.parametrize("shape,tiles", LAYOUTS[:4])
def test_ucsf_tiling_helpers_match_specification_order(shape, tiles):
    payload, expected = _ucsf_bytes(shape, tiles)
    raw = np.frombuffer(payload, dtype=">f4", offset=180 + 128 * len(shape))
    tile = ng.sparky.tile_data2d if len(shape) == 2 else ng.sparky.tile_data3d
    untile = ng.sparky.untile_data2D if len(shape) == 2 else ng.sparky.untile_data3D
    np.testing.assert_array_equal(tile(expected, tiles), raw)
    np.testing.assert_array_equal(untile(raw, tiles, shape), expected)


@pytest.mark.parametrize("shape,tiles", LAYOUTS[:4])
def test_create_ucsf_header_and_data_from_universal_dictionary(tmp_path, shape, tiles):
    _, expected = _ucsf_bytes(shape, tiles)
    udic = ng.fileiobase.create_blank_udic(len(shape))
    for axis, size in enumerate(shape):
        udic[axis].update(
            size=size, label="1H", obs=100.0 + 50 * axis,
            sw=1000.0 + 500 * axis, car=(4.0 + axis) * (100.0 + 50 * axis),
            complex=False, time=False, freq=True,
        )
    dic = ng.sparky.create_dic(udic)
    assert ng.sparky.dic2datetime(dic).ctime() == dic["date"]
    output = tmp_path / "created.ucsf"

    ng.sparky.write(str(output), dic, ng.sparky.create_data(expected))

    assert output.stat().st_size == dic["seek_pos"]
    actual_dic, actual = ng.sparky.read(str(output))
    np.testing.assert_array_equal(actual, expected)
    assert ng.sparky.guess_udic(actual_dic, actual) == udic


def test_ucsf_tile_size_budget():
    assert ng.sparky.calc_tshape((512, 1024)) == (128, 256)
