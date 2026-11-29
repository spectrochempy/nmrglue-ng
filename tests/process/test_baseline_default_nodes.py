"""Default node lists act like an empty list before selecting endpoints.

NMRPipe BASE documents nl=None and -first/-last endpoint selection:
https://www.nmrscience.com/ref/nmrpipe/base.html
Executable probes confirm a no-op with fewer than two selected nodes.
"""
from copy import deepcopy
import shutil
import subprocess

import numpy as np
import pytest

import nmrglue as ng


def _input(dtype, ndim, size):
    row = np.array([1., 4., 3., 8., -2., 6., 2., 5.])[:size] / 4
    data = row if ndim == 1 else np.array([row, 2 * row + 1])
    if np.dtype(dtype).kind == 'c':
        data = data + 1j * (2 - data / 2)
    data = data.astype(dtype)
    udic = ng.fileiobase.create_blank_udic(ndim)
    for axis in range(ndim):
        udic[axis].update(size=data.shape[axis], complex=np.iscomplexobj(data),
                          time=False, freq=True)
    return ng.pipe.create_dic(udic), data


@pytest.mark.parametrize('dtype', ['float32', 'float64', 'complex64', 'complex128'])
@pytest.mark.parametrize('ndim', [1, 2])
@pytest.mark.parametrize('size', [1, 8])
@pytest.mark.parametrize('width', [0, 1])
@pytest.mark.parametrize('first,last', [(False, False), (False, True), (True, False), (True, True)])
def test_default_nodes_support_endpoint_selection_without_mutating_headers(
        dtype, ndim, size, width, first, last):
    header, data = _input(dtype, ndim, size)
    expected = data.copy()
    if first and last:
        for trace in np.ndindex(data.shape[:-1]):
            left = sum(complex(v) for v in data[trace][:min(size, width + 1)]) / min(size, width + 1)
            right = sum(complex(v) for v in data[trace][max(0, size - 1 - width):]) / min(size, width + 1)
            for point in range(size):
                fraction = point / (size - 1) if size > 1 else 0
                baseline = left * (1 - fraction) + right * fraction
                expected[trace + (point,)] -= baseline if np.iscomplexobj(data) else baseline.real
    tolerance = 3e-6 if np.dtype(dtype).itemsize <= (8 if np.iscomplexobj(data) else 4) else 2e-14
    for kwargs in [{}, {'nl': None}]:
        current = deepcopy(header)
        returned, actual = ng.pipe_proc.base(current, data.copy(), first=first, last=last, nw=width, **kwargs)
        assert returned is current
        np.testing.assert_allclose(actual, expected, rtol=tolerance, atol=tolerance)
        assert actual.dtype == data.dtype
        assert current['FDMIN'] == pytest.approx(expected.real.min(), rel=tolerance, abs=tolerance)
        assert current['FDMAX'] == pytest.approx(expected.real.max(), rel=tolerance, abs=tolerance)
        for key, value in header.items():
            if key not in {'FDMAX', 'FDMIN', 'FDDISPMAX', 'FDDISPMIN', 'FDSCALEFLAG'}:
                assert current[key] == value


@pytest.mark.parametrize('ndim', [1, 2])
@pytest.mark.parametrize('first,last', [(False, False), (False, True), (True, False), (True, True)])
def test_explicit_empty_list_keeps_existing_endpoint_behavior(ndim, first, last):
    header, data = _input('float64', ndim, 8)
    nodes = []
    _, actual = ng.pipe_proc.base(header, data.copy(), nl=nodes, first=first, last=last)
    expected = data.copy()
    if first and last:
        for trace in np.ndindex(data.shape[:-1]):
            for point in range(8):
                expected[trace + (point,)] -= data[trace][0] * (1 - point / 7) + data[trace][-1] * (point / 7)
    np.testing.assert_allclose(actual, expected, rtol=2e-14, atol=2e-14)
    assert nodes == []


@pytest.mark.external_software
@pytest.mark.parametrize('complex_data', [False, True])
@pytest.mark.parametrize('first,last', [(False, False), (False, True), (True, False), (True, True)])
def test_default_baseline_nodes_match_nmrpipe(tmp_path, complex_data, first, last):
    executable = shutil.which('nmrPipe')
    if executable is None:
        pytest.skip('nmrPipe executable not available on PATH')
    header, data = _input('complex64' if complex_data else 'float32', 1, 8)
    source, reference = tmp_path / 'input.ft1', tmp_path / 'reference.ft1'
    ng.pipe.write(str(source), header, data)
    command = [executable, '-in', str(source), '-fn', 'BASE']
    if first:
        command.append('-first')
    if last:
        command.append('-last')
    subprocess.run(command + ['-out', str(reference)], check=True, capture_output=True, timeout=30)
    _, expected = ng.pipe.read(str(reference))
    _, actual = ng.pipe_proc.base(header, data.copy(), first=first, last=last)
    np.testing.assert_allclose(actual, expected, rtol=3e-6, atol=3e-6)
