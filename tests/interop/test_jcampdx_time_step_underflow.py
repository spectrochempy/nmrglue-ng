"""Reject collapsed time steps while retaining representable subnormal grids."""

from copy import deepcopy
from dataclasses import replace

import numpy as np
import pytest

from nmrglue import interop
from test_jcampdx_echo_antiecho import _fid


def fid_text():
    text, expected = _fid()
    return text.replace('Echo-Antiecho', 'NOT PHASE SENSITIVE'), expected


def with_endpoint(text, axis, endpoint):
    lines = text.splitlines()
    index = next(i for i, line in enumerate(lines) if line.startswith('##LAST='))
    values = lines[index].removeprefix('##LAST=').split(',')
    values[axis] = endpoint
    lines[index] = '##LAST=' + ','.join(values)
    return '\n'.join(lines) + '\n'


@pytest.mark.parametrize('axis', [0, 1], ids=['F1', 'F2'])
@pytest.mark.parametrize('endpoint', ['5e-324', '1e-323', '1e-325'])
@pytest.mark.parametrize('stage', ['read', 'normalize'])
def test_unrepresentable_time_step_is_rejected(tmp_path, axis, endpoint, stage):
    text, expected = fid_text()
    path = tmp_path / 'fid.dx'
    path.write_text(text)
    raw = interop.read(path, profile='jcampdx-fid-2d')
    source = path.read_bytes()
    bad = tmp_path / 'bad.dx'
    bad.write_text(with_endpoint(text, axis, endpoint))
    with pytest.raises(ValueError):
        if stage == 'read':
            interop.read(bad, profile='jcampdx-fid-2d')
        else:
            metadata = deepcopy(dict(raw.metadata))
            values = metadata['LAST'][0].split(',')
            values[axis] = endpoint
            metadata['LAST'] = [','.join(values)]
            interop.normalize(replace(raw, metadata=metadata), quadrature='qf', conjugation='none')
    np.testing.assert_array_equal(raw.data, expected)
    assert path.read_bytes() == source


@pytest.mark.parametrize('axis', [None, 0, 1], ids=['ordinary', 'subnormal-F1', 'subnormal-F2'])
@pytest.mark.parametrize('sign', ['none', 'conjugate'])
def test_representable_subnormal_grid_keeps_data_and_sampling_rate(tmp_path, axis, sign):
    text, expected = fid_text()
    grids = [[0, .002, .004, .006], [0, .001, .002]]
    widths = [500, 1000]
    if axis is not None:
        text = with_endpoint(text, axis, '3e-308' if axis == 0 else '2e-308')
        grids[axis] = [0, 1e-308, 2e-308, 3e-308][:len(grids[axis])]
        widths[axis] = 1e308
        if axis == 0:
            for index in range(4):
                original = f'##PAGE=T1={index * .002}\n'
                assert text.count(original) == 2
                text = text.replace(original, f'##PAGE=T1={index * 1e-308}\n')
    path = tmp_path / 'valid.dx'
    path.write_text(text)
    raw = interop.read(path, profile='jcampdx-fid-2d')
    result = interop.normalize(raw, quadrature='qf', conjugation=sign)
    for observed, grid in zip(result.axes, grids):
        np.testing.assert_allclose(observed.values, grid, rtol=1e-14, atol=0)
        assert np.all(observed.values[1:] > observed.values[:-1])
    np.testing.assert_allclose(result.acquisition['spectral_width_hz'], widths, rtol=1e-14, atol=0)
    np.testing.assert_array_equal(result.data[0] + 1j * result.data[1],
                                  expected.conj() if sign == 'conjugate' else expected)
    np.testing.assert_array_equal(raw.data, expected)
