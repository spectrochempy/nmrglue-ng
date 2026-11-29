"""Baseline endpoint selection must not change caller-owned configuration."""
from copy import deepcopy

import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize('first', [False, True])
@pytest.mark.parametrize('last', [False, True])
@pytest.mark.parametrize('ndim', [1, 2])
@pytest.mark.parametrize('complex_data', [False, True])
@pytest.mark.parametrize('width', [0, 1])
def test_baseline_endpoints_preserve_nodes_and_repeatable_results(
        first, last, ndim, complex_data, width):
    row = np.array([1., 4., 3., 8., -2., 6., 2., 5.])
    data = row if ndim == 1 else np.array([row, 3 * row + 2])
    if complex_data:
        data = data + 1j * (2 - data ** 2 / 8)
    original = data.copy()
    udic = ng.fileiobase.create_blank_udic(ndim)
    for axis in range(ndim):
        udic[axis].update(size=data.shape[axis], complex=complex_data)
    header = ng.pipe.create_dic(udic)
    nodes = [3, 6]
    before = deepcopy(nodes)
    selected = ([1] if first else []) + nodes + ([8] if last else [])
    indices = [value - 1 for value in selected]
    expected = original.copy()
    rows = original.reshape(-1, 8)
    output_rows = expected.reshape(-1, 8)
    for row, output in zip(rows, output_rows):
        for left, right in zip(indices, indices[1:]):
            means = []
            for node in [left, right]:
                samples = [row[index] for index in range(max(0, node - width),
                                                        min(8, node + width + 1))]
                means.append(sum(samples) / len(samples))
            for point in range(left, right + 1):
                fraction = (point - left) / (right - left)
                output[point] = row[point] - (means[0] * (1 - fraction) + means[1] * fraction)
    for _ in range(2):
        actual_header, actual = ng.pipe_proc.base(
            deepcopy(header), original.copy(), nl=nodes, nw=width, first=first, last=last)
        assert nodes == before
        np.testing.assert_allclose(actual, expected, rtol=1e-13, atol=1e-13)
        assert actual_header['FDMAX'] == pytest.approx(expected.real.max())
        assert actual_header['FDMIN'] == pytest.approx(expected.real.min())
    np.testing.assert_array_equal(data, original)
