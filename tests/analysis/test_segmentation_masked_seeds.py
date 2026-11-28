import numpy as np
import numpy.ma as ma
import pytest

from nmrglue.analysis import segmentation as seg


def _structure(ndim, diagonal):
    return np.array([
        diagonal or sum(abs(i - 1) for i in point) <= 1
        for point in np.ndindex((3,) * ndim)
    ]).reshape((3,) * ndim)


@pytest.mark.parametrize("mode,sign", [("dseg", 1), ("useg", -1)])
@pytest.mark.parametrize("dtype", ["float32", "float64"])
@pytest.mark.parametrize("ndim", [1, 2, 3])
@pytest.mark.parametrize("diagonal", [False, True])
@pytest.mark.parametrize("masked_seed", [False, True])
def test_marking_respects_the_seed_mask(mode, sign, dtype, ndim, diagonal, masked_seed):
    shape = (3,) * ndim
    seed = (1,) * ndim
    neighbor = seed[:-1] + (2,)
    values = np.full(shape, sign * 2., dtype=dtype)
    values[seed] = sign * 3.
    mask = np.zeros(shape, dtype=bool) if masked_seed else np.ones(shape, dtype=bool)
    mask[seed] = masked_seed
    if not masked_seed:
        mask[neighbor] = False
    data = ma.array(values.copy(), mask=mask)
    mapping = np.full(shape, 7, dtype=int)
    if not masked_seed:
        mapping[seed] = mapping[neighbor] = 0
    expected_map = mapping.copy()
    expected_mask = mask.copy()
    if not masked_seed:
        expected_map[seed] = expected_map[neighbor] = 5
        expected_mask[seed] = expected_mask[neighbor] = True

    getattr(seg, "mark_" + mode)(data, mapping, seed, 5, _structure(ndim, diagonal))

    np.testing.assert_array_equal(mapping, expected_map)
    np.testing.assert_array_equal(data.mask, expected_mask)
    np.testing.assert_array_equal(data.data, values)


@pytest.mark.parametrize("mode,sign", [("dseg", 1), ("useg", -1)])
@pytest.mark.parametrize("dtype", ["float32", "float64"])
@pytest.mark.parametrize("diagonal", [False, True])
def test_repeated_marking_of_the_same_seed_is_a_noop(mode, sign, dtype, diagonal):
    values = sign * np.array([3., 2., 1.], dtype=dtype)
    data = ma.array(values.copy(), mask=[False, False, False])
    mapping = np.zeros(3, dtype=int)
    function = getattr(seg, "mark_" + mode)
    function(data, mapping, (0,), 5, _structure(1, diagonal))
    np.testing.assert_array_equal(mapping, [5, 5, 5])
    assert data.mask.all()

    function(data, mapping, (0,), 9, _structure(1, diagonal))

    np.testing.assert_array_equal(mapping, [5, 5, 5])
    np.testing.assert_array_equal(data.data, values)
    assert data.mask.all()


@pytest.mark.parametrize("mode,sign", [("dseg", 1), ("useg", -1)])
@pytest.mark.parametrize("dtype", ["float32", "float64"])
def test_unmasked_array_with_scalar_nomask_can_be_marked(mode, sign, dtype):
    values = sign * np.array([3., 2., 1.], dtype=dtype)
    data = ma.array(values.copy())
    mapping = np.zeros(3, dtype=int)

    getattr(seg, "mark_" + mode)(data, mapping, (0,), 5, _structure(1, False))

    np.testing.assert_array_equal(mapping, [5, 5, 5])
    np.testing.assert_array_equal(data.data, values)
    assert data.mask.all()
