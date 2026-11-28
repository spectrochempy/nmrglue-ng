import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize(
    "shape,budget,expected",
    [
        ((1, 17), 0.01, (1, 2)),
        ((17, 1), 0.01, (2, 1)),
        ((1, 1, 17), 0.01, (1, 1, 2)),
        ((1, 17, 1), 0.01, (1, 2, 1)),
        ((17, 1, 1), 0.01, (2, 1, 1)),
        ((1, 65536), 128, (1, 32768)),
        ((65536, 1), 128, (32768, 1)),
        ((512, 1024), 128, (128, 256)),
        ((1, 1), 4 / 1024, (1, 1)),
    ],
)
def test_tile_budget_preserves_positive_dimensions(shape, budget, expected):
    actual = ng.sparky.calc_tshape(shape, kbyte_max=budget)
    assert actual == expected
    assert all(1 <= tile <= size for tile, size in zip(actual, shape))
    assert 4 * np.prod(actual) <= 1024 * budget


@pytest.mark.parametrize("budget", [0, 1 / 1024])
def test_unrealizable_tile_budget_is_rejected(budget):
    with pytest.raises(ValueError, match="one float32"):
        ng.sparky.calc_tshape((1, 17), kbyte_max=budget)


@pytest.mark.parametrize("shape", [(1, 65536), (65536, 1)])
def test_created_sparky_header_respects_budget_and_roundtrips(tmp_path, shape):
    udic = ng.fileiobase.create_blank_udic(2)
    for axis, size in enumerate(shape):
        udic[axis].update(size=size, complex=False, time=False, freq=True,
                          label="1H", obs=400.0, sw=8000.0, car=2000.0)
    dic = ng.sparky.create_dic(udic)
    tiles = tuple(dic["w" + str(i + 1)]["bsize"] for i in range(2))
    assert 4 * np.prod(tiles) <= 128 * 1024
    expected = (np.arange(np.prod(shape), dtype=np.float32) / 4).reshape(shape)
    output = tmp_path / "unit-axis.ucsf"

    ng.sparky.write(str(output), dic, expected)

    assert output.stat().st_size == dic["seek_pos"]
    assert output.read_bytes()[436:] == expected.astype(">f4").tobytes()
    header, actual = ng.sparky.read(str(output))
    assert tuple(header["w" + str(i + 1)]["bsize"] for i in range(2)) == tiles
    assert actual.shape == shape
    np.testing.assert_array_equal(actual, expected)
