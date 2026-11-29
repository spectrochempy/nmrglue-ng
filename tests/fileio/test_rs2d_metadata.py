"""Synthetic RS2D metadata contracts, independent of XML and binary parsing.

Existing public RS2D/universal-dictionary APIs specify units and array order.
NMRProcFlow's developer reference documents RS2D header frequency/width units:
https://nmrprocflow.org/themes/pdf/NMRProcFlow_RS2D_SPINit.pdf (page 7).
Historical test_rs2d.py records manually extracted native 1D/2D references.
These synthetic higher-dimensional cases do not qualify native acquisitions.
"""
from copy import deepcopy

import numpy as np
import pytest

from nmrglue.fileio import fileiobase, rs2d


@pytest.mark.parametrize('ndim', [1, 2, 3, 4])
@pytest.mark.parametrize('receivers', [1, 3])
@pytest.mark.parametrize('ppm', [False, True])
@pytest.mark.parametrize('processed', [False, True])
def test_metadata_axes_units_receiver_exclusion_and_representation(
        ndim, receivers, ppm, processed):
    header = {'RECEIVER_COUNT': {'value': str(receivers)}}
    labels = ['1H', '13C', '15N', '31P']
    obs = [600., 150., 60., 240.]
    carriers = [1200., -750., 600., 12000.]
    widths = []
    states, representations = [], []
    for axis in range(ndim):
        number = axis + 1
        header[f'NUCLEUS_{number}'] = {'value': labels[axis]}
        header[f'BASE_FREQ_{number}'] = {'value': str(obs[axis] * 1e6)}
        header[f'TRANSMIT_FREQ_{number}'] = {'value': str(obs[axis] * 1e6 + carriers[axis])}
        name = 'SPECTRAL_WIDTH' if axis == 0 else f'SPECTRAL_WIDTH_{number}D'
        if ppm:
            # Deliberately distinct from BASE_FREQ: UUID chooses the Hz/ppm factor.
            header[f'WIDTH_REFERENCE_{number}'] = {'uuid': f'width-reference-{number}',
                                                  'value': str((obs[axis] + 2) * 1e6)}
            header[name] = {'value': str(10 + axis), 'numberEnum': 'FrequencyShift',
                            'uuidBaseFrequency': f'width-reference-{number}'}
            widths.append((10 + axis) * (obs[axis] + 2))
        else:
            widths.append(1000. + axis * 250)
            header[name] = {'value': str(widths[-1]), 'numberEnum': 'Frequency'}
        states.append(str((axis + int(processed)) % 2))
        representations.append('REAL' if (axis + int(processed)) % 2 else 'COMPLEX')
    header['STATE'] = {'value': states}
    header['DATA_REPRESENTATION'] = {'value': representations}
    spectral_shape = tuple(reversed([axis + 3 for axis in range(ndim)]))
    shape = ((receivers,) if receivers > 1 else ()) + spectral_shape
    dtype = 'float32' if representations[0] == 'REAL' else 'complex64'
    data = np.arange(np.prod(shape), dtype='float32').reshape(shape).astype(dtype)
    original, before = data.copy(), deepcopy(header)
    data.setflags(write=False)
    actual = rs2d.guess_udic(header, data)
    assert actual['ndim'] == ndim
    for axis in range(ndim):
        direct_order = ndim - axis - 1
        item = actual[axis]
        assert item['size'] == spectral_shape[axis]
        assert item['label'] == labels[direct_order]
        assert item['obs'] == obs[direct_order]
        assert item['sw'] == widths[direct_order]
        assert item['car'] == carriers[direct_order]
        assert item['freq'] is bool(int(states[direct_order]))
        assert item['time'] is (not bool(int(states[direct_order])))
        assert item['complex'] is (representations[direct_order] != 'REAL')
    assert header == before
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize('receivers', [1, 3])
def test_missing_metadata_keeps_documented_universal_defaults(receivers):
    header = {'RECEIVER_COUNT': {'value': str(receivers)}}
    data = np.zeros((receivers, 5, 7) if receivers > 1 else (5, 7))
    expected = fileiobase.create_blank_udic(2)
    expected[0]['size'], expected[1]['size'] = 5, 7
    before = deepcopy(header)
    assert rs2d.guess_udic(header, data) == expected
    assert header == before


@pytest.mark.parametrize('missing', ['STATE', 'DATA_REPRESENTATION'])
def test_missing_state_or_representation_preserves_other_metadata(missing):
    header = {'RECEIVER_COUNT': {'value': '1'}, 'NUCLEUS_1': {'value': '1H'},
              'BASE_FREQ_1': {'value': '400000000'},
              'TRANSMIT_FREQ_1': {'value': '400001200'},
              'SPECTRAL_WIDTH': {'value': '2000'},
              'STATE': {'value': ['1']}, 'DATA_REPRESENTATION': {'value': ['REAL']}}
    del header[missing]
    before = deepcopy(header)
    item = rs2d.guess_udic(header, np.zeros(8))[0]
    assert (item['size'], item['label'], item['obs'], item['sw'], item['car']) == (8, '1H', 400., 2000., 1200.)
    assert item['freq'] is (missing != 'STATE')
    assert item['time'] is (missing == 'STATE')
    assert item['complex'] is (missing == 'DATA_REPRESENTATION')
    assert header == before


@pytest.mark.parametrize('key', ['BASE_FREQ_1', 'TRANSMIT_FREQ_1', 'SPECTRAL_WIDTH'])
def test_malformed_numeric_metadata_warns_and_keeps_unavailable_defaults(key):
    header = {'RECEIVER_COUNT': {'value': '1'}, 'BASE_FREQ_1': {'value': '400000000'},
              'TRANSMIT_FREQ_1': {'value': '400001200'}, 'SPECTRAL_WIDTH': {'value': '2000'}}
    header[key]['value'] = 'not-a-number'
    before = deepcopy(header)
    with pytest.warns(UserWarning) as warnings:
        item = rs2d.guess_udic(header, np.zeros(8))[0]
    assert all('Cannot parse' in str(w.message) for w in warnings)
    default = fileiobase.create_blank_udic(1)[0]
    if key == 'BASE_FREQ_1':
        assert item['obs'] == default['obs']
    if key in ['BASE_FREQ_1', 'TRANSMIT_FREQ_1']:
        assert item['car'] == default['car']
    if key == 'SPECTRAL_WIDTH':
        assert item['sw'] == default['sw']
    assert header == before


@pytest.mark.parametrize('reference', ['missing-uuid', 'invalid-frequency'])
def test_ppm_width_requires_resolvable_numeric_uuid_frequency(reference):
    header = {'RECEIVER_COUNT': {'value': '1'},
              'SPECTRAL_WIDTH': {'value': '10', 'numberEnum': 'FrequencyShift',
                                 'uuidBaseFrequency': 'frequency-reference'}}
    if reference == 'invalid-frequency':
        header['REFERENCE'] = {'uuid': 'frequency-reference', 'value': 'not-a-frequency'}
    before = deepcopy(header)
    with pytest.warns(UserWarning, match='ppm to Hz conversion failed'):
        actual = rs2d.guess_udic(header, np.zeros(8))
    assert actual[0]['sw'] == fileiobase.create_blank_udic(1)[0]['sw']
    assert header == before


@pytest.mark.parametrize('present', ['neither', 'data-only'])
def test_missing_input_files_are_reported_before_optional_xml_import(tmp_path, present):
    if present == 'data-only':
        (tmp_path / 'data.dat').write_bytes(b'')
    with pytest.raises(OSError, match='header file' if present == 'data-only' else 'data file'):
        rs2d.read(tmp_path)
