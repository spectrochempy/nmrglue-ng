from itertools import product

import numpy as np
import pytest

from nmrglue.analysis.peakpick import pick


def _cluster_ids(data, locations, pthres, nthres, diagonal, offsets=(), ndil=0):
    active = {p for p in np.ndindex(data.shape)
              if ((pthres is not None and data[p] > pthres)
                  or (nthres is not None and data[p] < nthres))}
    for _ in range(ndil):
        expanded = {tuple(a + b for a, b in zip(p, delta))
                    for p in active for delta in offsets}
        active = {q for q in expanded
                  if all(0 <= v < n for v, n in zip(q, data.shape))}
    labels = {}
    number = 0
    while active:
        number += 1
        pending = {min(active)}
        while pending:
            p = pending.pop()
            active.remove(p)
            labels[p] = number
            pending |= {q for q in active
                        if max(abs(a - b) for a, b in zip(p, q)) == 1
                        and (diagonal or sum(abs(a - b) for a, b in zip(p, q)) == 1)}
    return [labels[p] for p in locations]


@pytest.mark.parametrize('ndim', [1, 2, 3])
@pytest.mark.parametrize('sign', ['positive', 'negative', 'mixed'])
@pytest.mark.parametrize('algorithm', ['thres', 'thres-fast', 'downward', 'connected'])
@pytest.mark.parametrize('diagonal', [False, True])
@pytest.mark.parametrize('est_params', [False, True])
@pytest.mark.parametrize('as_table', [False, True])
def test_peak_clusters_follow_selected_connectivity(
        ndim, sign, algorithm, diagonal, est_params, as_table):
    data = np.zeros((7,) * ndim)
    points = [(v,) * ndim for v in (1, 2, 5)]
    values = {'positive': [3., 2., 4.], 'negative': [-3., -2., -4.],
              'mixed': [3., -2., 4.]}[sign]
    for point, value in zip(points, values):
        data[point] = value
    original = data.copy()
    pthres = None if sign == 'negative' else 1.
    nthres = None if sign == 'positive' else -1.
    names = [f'F{axis}' for axis in range(ndim)]
    edge = tuple(10 * (axis + 1) for axis in range(ndim))
    kw = dict(pthres=pthres, nthres=nthres, msep=(0,) * ndim,
              algorithm=algorithm, diag=diagonal, est_params=est_params,
              table=as_table, axis_names=names, edge=edge)
    result = pick(data, **kw)
    unclustered = pick(data, cluster=False, **kw)
    if as_table:
        locations = [tuple(int(row[name + '_AXIS']) - shift
                           for name, shift in zip(names, edge)) for row in result]
        ids = result['cID']
        assert set(result.dtype.names) == set(unclustered.dtype.names) | {'cID'}
        for name in unclustered.dtype.names:
            np.testing.assert_array_equal(result[name], unclustered[name])
    else:
        locations = [tuple(v - shift for v, shift in zip(p, edge)) for p in result[0]]
        ids = result[1]
        if est_params:
            assert (result[0], *result[2:]) == unclustered
        else:
            assert result[0] == unclustered
    expected_locations = set(points)
    if sign != 'mixed' and algorithm in ('connected', 'downward') and (diagonal or ndim == 1):
        expected_locations.remove(points[1])
    assert set(locations) == expected_locations
    np.testing.assert_array_equal(ids, _cluster_ids(data, locations, pthres, nthres, diagonal))
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize('ndim', [2, 3])
@pytest.mark.parametrize('diagonal', [False, True])
@pytest.mark.parametrize('ndil', [1, 2])
@pytest.mark.parametrize('full_structure', [False, True])
@pytest.mark.parametrize('est_params', [False, True])
@pytest.mark.parametrize('as_table', [False, True])
def test_diagonal_labeling_preserves_custom_dilation(
        ndim, diagonal, ndil, full_structure, est_params, as_table):
    data = np.zeros((9,) * ndim)
    points = [(2,) * ndim, (5,) * ndim]
    data[points[0]] = 3.
    data[points[1]] = -2.
    offsets = [delta for delta in product((-1, 0, 1), repeat=ndim)
               if full_structure or sum(abs(v) for v in delta) <= 1]
    structure = np.zeros((3,) * ndim, dtype=bool)
    for delta in offsets:
        structure[tuple(v + 1 for v in delta)] = True
    original_structure = structure.copy()
    result = pick(data, 1., -1., msep=(0,) * ndim, algorithm='thres-fast',
                  diag=diagonal, c_struc=structure, c_ndil=ndil,
                  est_params=est_params, table=as_table)
    if as_table:
        names = ['Z', 'Y', 'X'][-ndim:]
        locations = [tuple(int(row[name + '_AXIS']) for name in names) for row in result]
        ids = result['cID']
    else:
        locations, ids = result[:2]
    assert locations == points
    np.testing.assert_array_equal(
        ids, _cluster_ids(data, locations, 1., -1., diagonal, offsets, ndil))
    np.testing.assert_array_equal(structure, original_structure)
