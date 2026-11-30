"""Agilent normalization must preserve the reader's t[i] = i / sw contract."""

from copy import deepcopy
from dataclasses import replace

import numpy as np
import pytest

from nmrglue import interop, varian


def _read(tmp_path, monkeypatch, size, dtype, width=2000.):
    data = np.array([1 + 2j, 3 + 4j, -1 + .5j, -2j][:size], dtype=dtype)
    procpar = {key: {'values': [str(value)]} for key, value in
               [('np', 2 * size), ('sfrq', 125.), ('ns', 4), ('ne', 2)]}
    if width is not None:
        procpar['sw'] = {'values': [str(width)]}
    metadata = {'nblocks': 1, 'ntraces': 1, 'procpar': procpar}
    monkeypatch.setattr(varian, 'read', lambda *args, **kwargs: (metadata, data.copy()))
    return interop.read_agilent_fid(tmp_path), data


@pytest.mark.parametrize('size', [1, 4])
@pytest.mark.parametrize('dtype', ['complex64', 'complex128'])
@pytest.mark.parametrize('legacy', [False, True])
@pytest.mark.parametrize('change', [
    'unit', 'domain', 'direction', 'shift', 'missing-grid',
    'zero-width', 'negative-width', 'missing-width', 'bool-width', 'text-width',
    'huge-width', 'inf-width', 'nan-width',
    'missing-dwell', 'zero-dwell', 'negative-dwell', 'nan-dwell', 'bool-dwell', 'wrong-dwell',
    'huge-dwell', 'inf-dwell',
])
def test_normalization_rejects_inconsistent_time_calibration(tmp_path, monkeypatch, size, dtype, legacy, change):
    raw, data = _read(tmp_path, monkeypatch, size, dtype)
    axis = raw.axes[0]
    acquisition = dict(raw.acquisition)
    if change == 'unit':
        axis = replace(axis, unit='ppm')
    elif change == 'domain':
        axis = replace(axis, domain='frequency')
    elif change == 'direction':
        axis = replace(axis, direction='decreasing')
    elif change == 'shift':
        axis = replace(axis, values=axis.values + 1.)
    elif change == 'missing-grid':
        axis = replace(axis, values=None)
    elif change.endswith('width'):
        acquisition['spectral_width_hz'] = {
            'zero-width': 0., 'negative-width': -2000., 'missing-width': None,
            'bool-width': True, 'text-width': '2000',
            'huge-width': 10 ** 400, 'inf-width': np.inf, 'nan-width': np.nan,
        }[change]
    else:
        acquisition['dwell_time_s'] = {
            'missing-dwell': None, 'zero-dwell': 0., 'negative-dwell': -.0005,
            'nan-dwell': np.nan, 'bool-dwell': True, 'wrong-dwell': .001,
            'huge-dwell': 10 ** 400, 'inf-dwell': np.inf,
        }[change]
    altered = replace(raw, axes=(axis,), acquisition=acquisition)
    metadata = deepcopy(dict(raw.metadata))
    values = raw.axes[0].values.copy()
    with pytest.raises(ValueError, match='Agilent'):
        interop.normalize_agilent_fid(altered, legacy_presentation=legacy)
    assert dict(raw.metadata) == metadata
    np.testing.assert_array_equal(raw.data, data)
    np.testing.assert_array_equal(raw.axes[0].values, values)


@pytest.mark.parametrize('dtype', ['complex64', 'complex128'])
def test_original_spacing_tolerance_is_retained(tmp_path, monkeypatch, dtype):
    raw, _ = _read(tmp_path, monkeypatch, 4, dtype)
    original = raw.axes[0].values.copy()
    values = raw.axes[0].values.copy()
    values[-1] += 2e-15
    altered = replace(raw, axes=(replace(raw.axes[0], values=values),))
    with pytest.raises(ValueError, match='spacing'):
        interop.normalize_agilent_fid(altered)
    np.testing.assert_array_equal(raw.axes[0].values, original)


@pytest.mark.parametrize('dtype', ['complex64', 'complex128'])
@pytest.mark.parametrize('width', [2000., 1e20])
@pytest.mark.parametrize('grid', ['constant', 'decreasing', 'complex', 'boolean', 'nan', 'inf', 'text'])
def test_time_coordinates_are_real_finite_and_increasing(tmp_path, monkeypatch, dtype, width, grid):
    raw, _ = _read(tmp_path, monkeypatch, 4, dtype, width)
    values = {
        'constant': np.zeros(4), 'decreasing': raw.axes[0].values[::-1],
        'complex': raw.axes[0].values.astype(complex), 'boolean': np.zeros(4, dtype=bool),
        'nan': np.full(4, np.nan), 'inf': np.full(4, np.inf),
        'text': raw.axes[0].values.astype(str),
    }[grid]
    altered = replace(raw, axes=(replace(raw.axes[0], values=values),))
    with pytest.raises(ValueError, match='Agilent'):
        interop.normalize_agilent_fid(altered)


@pytest.mark.parametrize('size', [1, 4])
@pytest.mark.parametrize('dtype', ['complex64', 'complex128'])
@pytest.mark.parametrize('legacy', [False, True])
@pytest.mark.parametrize('width', [2000., 8000., 1e20, None])
def test_valid_or_unknown_time_calibration_is_preserved(tmp_path, monkeypatch, size, dtype, legacy, width):
    raw, data = _read(tmp_path, monkeypatch, size, dtype, width)
    if width is None and legacy:
        with pytest.raises(ValueError, match='calibrated time axis'):
            interop.normalize_agilent_fid(raw, legacy_presentation=True)
        return
    result = interop.normalize_agilent_fid(raw, legacy_presentation=legacy)
    np.testing.assert_array_equal(result.data, data / 8 if legacy else data)
    assert result.data.dtype == np.dtype(dtype)
    assert result.axes[0].domain == 'time'
    if width is None:
        assert result.axes[0].values is None
        assert result.axes[0].unit is None
        assert result.axes[0].direction == 'unknown'
    else:
        np.testing.assert_array_equal(result.axes[0].values, np.arange(size) / width)
        assert result.axes[0].unit == 's'
        assert result.axes[0].direction == 'increasing'
    assert result.acquisition['spectral_width_hz'] == width
    assert result.acquisition['dwell_time_s'] == (None if width is None else 1 / width)
    np.testing.assert_array_equal(raw.data, data)


@pytest.mark.parametrize('size', [1, 4])
@pytest.mark.parametrize('dtype', ['complex64', 'complex128'])
@pytest.mark.parametrize('width', [2000., 1e20])
@pytest.mark.parametrize('shift', [1e-16, -1e-16, np.nextafter(0., 1.), -np.nextafter(0., 1.)])
def test_nonzero_origin_is_rejected_independently_of_spacing_tolerance(tmp_path, monkeypatch, size, dtype, width, shift):
    raw, _ = _read(tmp_path, monkeypatch, size, dtype, width)
    altered = replace(raw, axes=(replace(raw.axes[0], values=raw.axes[0].values + shift),))
    with pytest.raises(ValueError, match='start at zero'):
        interop.normalize_agilent_fid(altered)


@pytest.mark.parametrize('size', [1, 4])
@pytest.mark.parametrize('dtype', ['complex64', 'complex128'])
def test_signed_zero_origin_is_preserved(tmp_path, monkeypatch, size, dtype):
    raw, data = _read(tmp_path, monkeypatch, size, dtype)
    values = raw.axes[0].values.copy()
    values[0] = -0.
    result = interop.normalize_agilent_fid(replace(raw, axes=(replace(raw.axes[0], values=values),)))
    assert np.signbit(result.axes[0].values[0])
    np.testing.assert_array_equal(result.data, data)
