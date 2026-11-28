from itertools import product

import numpy as np
import pytest

from nmrglue.analysis import segmentation as seg


MODES = ["connected", "nconnected", "downward", "upward"]


def _reachable(data, seed, threshold, mode, diagonal, available=None):
    positive = mode in ("connected", "downward")
    eligible = {
        point for point in np.ndindex(data.shape)
        if (data[point] > threshold if positive else data[point] < threshold)
    }
    if available is not None:
        eligible &= available
    if seed not in eligible:
        return set()
    found = {seed}
    while True:
        added = set()
        for candidate in eligible - found:
            for parent in found:
                delta = [abs(a - b) for a, b in zip(parent, candidate)]
                adjacent = max(delta) == 1 and (diagonal or sum(delta) == 1)
                slope = (
                    data[candidate] < data[parent] if mode == "downward" else
                    data[candidate] > data[parent] if mode == "upward" else True
                )
                if adjacent and slope:
                    added.add(candidate)
                    break
        if not added:
            return found
        found |= added


def _parts(data, threshold, mode, diagonal):
    positive = mode in ("connected", "downward")
    remaining = {
        point for point in np.ndindex(data.shape)
        if (data[point] > threshold if positive else data[point] < threshold)
    }
    parts = []
    while remaining:
        seed = (max if positive else min)(remaining, key=lambda point: data[point])
        group = _reachable(data, seed, threshold, mode, diagonal, remaining)
        parts.append(group)
        remaining -= group
    return parts


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("diagonal", [False, True])
@pytest.mark.parametrize("ndim", [1, 2, 3, 4])
@pytest.mark.parametrize("strided", [False, True])
def test_segmentation_matches_independent_graph_paths(mode, diagonal, ndim, strided):
    shape = (3,) * ndim
    count = int(np.prod(shape))
    data = np.random.default_rng(517).permutation(count).reshape(shape).astype(float) - count // 2
    if strided:
        data = data[(slice(None, None, -1),) * ndim]
    original = data.copy()
    threshold = .25 if mode in ("connected", "downward") else -.25
    expected_parts = _parts(data, threshold, mode, diagonal)
    choose = max if mode in ("connected", "downward") else min
    expected = {
        (choose(group, key=lambda point: data[point]),
         tuple((min(p[d] for p in group), max(p[d] for p in group) + 1) for d in range(ndim)))
        for group in expected_parts
    }

    locations, slices = getattr(seg, "find_all_" + mode)(
        data, threshold, find_segs=True, diag=diagonal
    )

    actual = {
        (tuple(location), tuple((s.start, s.stop) for s in bounds))
        for location, bounds in zip(locations, slices)
    }
    assert len(locations) == len(slices) == len(expected_parts)
    assert actual == expected
    assert set(map(tuple, getattr(seg, "find_all_" + mode)(data, threshold, diag=diagonal))) == {p[0] for p in expected}
    points = list(product(*(range(n) for n in shape)))
    seeds = points if ndim <= 2 else points[::max(1, len(points) // 8)]
    for seed in seeds:
        actual_nodes = getattr(seg, "find_" + mode)(data, seed, threshold, diag=diagonal)
        assert len(actual_nodes) == len(set(actual_nodes))
        assert set(actual_nodes) == _reachable(data, seed, threshold, mode, diagonal)
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("diagonal", [False, True])
def test_two_peaks_separated_by_a_valley(mode, diagonal):
    data = np.array([0., 6., 4., 2., 3., 5., 0.])
    positive = mode in ("connected", "downward")
    if not positive:
        data = -data
    threshold = 1. if positive else -1.
    locations, slices = getattr(seg, "find_all_" + mode)(data, threshold, find_segs=True, diag=diagonal)
    if mode in ("connected", "nconnected"):
        assert list(map(tuple, locations)) == [(1,)]
        assert slices == [(slice(1, 6),)]
    else:
        assert list(map(tuple, locations)) == [(1,), (5,)]
        assert slices == [(slice(1, 4),), (slice(4, 6),)]


@pytest.mark.parametrize("mode", ["downward", "upward"])
def test_monotonic_path_does_not_cross_equal_height_plateau(mode):
    data = np.array([3., 3., 2.])
    if mode == "upward":
        data = -data
    assert getattr(seg, "find_" + mode)(data, 0, 1. if mode == "downward" else -1.) == [(0,)]
    locations, slices = getattr(seg, "find_all_" + mode)(
        data, 1. if mode == "downward" else -1., find_segs=True
    )
    assert list(map(tuple, locations)) == [(0,), (1,)]
    assert slices == [(slice(0, 1),), (slice(1, 3),)]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("ndim", [1, 2, 3, 4])
@pytest.mark.parametrize("diagonal", [False, True])
def test_no_eligible_nodes_yields_no_segments(mode, ndim, diagonal):
    data = np.zeros((3,) * ndim)
    threshold = 1. if mode in ("connected", "downward") else -1.
    assert getattr(seg, "find_all_" + mode)(data, threshold, diag=diagonal) == []
    assert getattr(seg, "find_all_" + mode)(
        data, threshold, find_segs=True, diag=diagonal
    ) == ([], [])


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("diagonal", [False, True])
def test_one_dimensional_integer_seed(mode, diagonal):
    data = np.array([0., 3., 2., 0.])
    threshold = 1.
    if mode in ("nconnected", "upward"):
        data = -data
        threshold = -threshold
    nodes = getattr(seg, "find_" + mode)(data, 1, threshold, diag=diagonal)
    assert set(nodes) == {(1,), (2,)}


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("ndim", [1, 2, 3, 4])
@pytest.mark.parametrize("diagonal", [False, True])
def test_all_eligible_nodes_form_one_segment(mode, ndim, diagonal):
    shape = (3,) * ndim
    data = np.arange(1, int(np.prod(shape)) + 1, dtype=float).reshape(shape)
    if mode in ("nconnected", "upward"):
        data = -data
    seed = (2,) * ndim
    locations, slices = getattr(seg, "find_all_" + mode)(
        data, 0., find_segs=True, diag=diagonal
    )
    assert list(map(tuple, locations)) == [seed]
    assert slices == [tuple(slice(0, 3) for _ in shape)]
    assert set(getattr(seg, "find_" + mode)(data, seed, 0., diag=diagonal)) == set(np.ndindex(shape))


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("diagonal", [False, True])
def test_diagonal_contact_changes_connectivity(mode, diagonal):
    data = np.zeros((3, 3))
    data[0, 0], data[1, 1] = 2., 3.
    threshold = 1.
    if mode in ("nconnected", "upward"):
        data = -data
        threshold = -threshold
    locations, slices = getattr(seg, "find_all_" + mode)(
        data, threshold, find_segs=True, diag=diagonal
    )
    actual = {
        (tuple(location), tuple((s.start, s.stop) for s in bounds))
        for location, bounds in zip(locations, slices)
    }
    expected = {((1, 1), ((0, 2), (0, 2)))} if diagonal else {
        ((0, 0), ((0, 1), (0, 1))), ((1, 1), ((1, 2), (1, 2)))
    }
    assert len(locations) == len(slices) == len(expected)
    assert actual == expected
    nodes = getattr(seg, "find_" + mode)(data, (1, 1), threshold, diag=diagonal)
    assert set(nodes) == ({(0, 0), (1, 1)} if diagonal else {(1, 1)})
