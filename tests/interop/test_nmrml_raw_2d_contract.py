"""Bounded raw 2D contracts with independently encoded asymmetric traces."""

from base64 import b64encode
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import struct
import zlib

import numpy as np
import pytest

from nmrglue import interop

xmltodict = pytest.importorskip('xmltodict')
pytestmark = pytest.mark.optional_dependency
FIXTURE = Path(__file__).parents[1] / 'fixtures' / 'nmrml' / 'synthetic-2d-real.nmrML'
TRACES = np.array([[1-.5j, 2-2.5j, 3-4.5j], [11-3.5j, 12-5.5j, 13-7.5j],
                   [21-6.5j, 22-8.5j, 23-10.5j], [31-9.5j, 32-11.5j, 33-13.5j]])
DELETE = object()


def document(dtype='complex128', count='scalar', compressed=False, rows=4, cols=3):
    result = xmltodict.parse(FIXTURE.read_bytes())['nmrML']
    acquisition = result['acquisition']['acquisitionMultiD']
    params = acquisition['acquisitionParameterSet']
    params['directDimensionParameterSet']['@numberOfDataPoints'] = str(cols * (2 if count == 'scalar' else 1))
    params['directDimensionParameterSet']['sweepWidth']['@value'] = '4000'
    params['indirectDimensionParameterSet']['@numberOfDataPoints'] = str(rows)
    params['encodingScheme'] = {'@cvRef': 'NMR', '@accession': 'NMR:1400057',
                                '@name': 'echo anti-echo coherence selection'}
    scalars = [part for value in TRACES[:rows, :cols].flat for part in (value.real, value.imag)]
    payload = struct.pack('<' + str(len(scalars)) + ('f' if dtype == 'complex64' else 'd'), *scalars)
    if compressed:
        payload = zlib.compress(payload)
    encoded = b64encode(payload).decode('ascii')
    acquisition['fidData'] = {'@byteFormat': dtype, '@compressed': str(compressed).lower(),
                              '@encodedLength': str(len(encoded)), '#text': encoded}
    return result


def write_document(tmp_path, metadata, name='fid.nmrML'):
    path = tmp_path / name
    path.write_text(xmltodict.unparse({'nmrML': metadata}), encoding='utf-8')
    return path


def normalize(raw, **options):
    return interop.normalize_nmrml_raw_2d(
        raw, **{'indirect_dwell_s': .001, 'confirm_adjacent_pairs': True, **options})


@pytest.mark.parametrize('dtype', ['complex64', 'complex128'])
@pytest.mark.parametrize('compressed', [False, True])
def test_generated_fids_match_pinned_schema(tmp_path, dtype, compressed):
    etree = pytest.importorskip('lxml.etree')
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    schema = etree.XMLSchema(etree.parse(str(FIXTURE.with_name('nmrML.xsd')), parser))
    path = write_document(tmp_path, document(dtype, compressed=compressed))
    schema.assertValid(etree.parse(str(path), parser))


@pytest.mark.parametrize('dtype', ['complex64', 'complex128'])
@pytest.mark.parametrize('count', ['scalar', 'complex'])
@pytest.mark.parametrize('compressed', [False, True])
def test_trace_pairs_precision_time_axes_and_ownership(tmp_path, dtype, count, compressed):
    path = write_document(tmp_path, document(dtype, count, compressed))
    before = path.read_bytes()
    raw = interop.read_nmrml_raw_2d(path, direct_point_count=count)
    saved = deepcopy(raw.metadata['document'])
    result = normalize(raw)
    np.testing.assert_array_equal(raw.data, TRACES)
    np.testing.assert_array_equal(result.data[0], TRACES[[0, 2]])
    np.testing.assert_array_equal(result.data[1], TRACES[[1, 3]])
    assert result.data.dtype == np.dtype('<c8' if dtype == 'complex64' else '<c16')
    assert result.dimensions == ('channels', 'F1', 'F2')
    assert result.branch_order == ('first', 'second')
    assert result.channel_axis == 0
    np.testing.assert_array_equal(result.axes[0].values, [0, .001])
    np.testing.assert_array_equal(result.axes[1].values, [0, .00025, .0005])
    assert tuple(axis.unit for axis in result.axes) == ('s', 's')
    assert result.acquisition['spectral_width_hz'] == (2000, 4000)
    assert result.acquisition['indirect_dwell_source'] == 'caller'
    assert result.acquisition['direct_point_count'] == count
    assert not result.data.flags.writeable
    assert all(not axis.values.flags.writeable for axis in result.axes)
    assert path.read_bytes() == before
    assert raw.metadata['document'] == saved


@pytest.mark.parametrize('field,value', [
    ('acquisitionParameterSet', DELETE),
    ('acquisitionParameterSet.directDimensionParameterSet', DELETE),
    ('acquisitionParameterSet.indirectDimensionParameterSet', DELETE),
    ('acquisitionParameterSet.encodingScheme', DELETE),
    ('acquisitionParameterSet.directDimensionParameterSet.@numberOfDataPoints', '5'),
    ('acquisitionParameterSet.directDimensionParameterSet.@numberOfDataPoints', '0'),
    ('acquisitionParameterSet.indirectDimensionParameterSet.@numberOfDataPoints', '-1'),
    ('acquisitionParameterSet.indirectDimensionParameterSet.@numberOfDataPoints', 'four'),
    ('acquisitionParameterSet.indirectDimensionParameterSet.@numberOfDataPoints', '6'),
    ('fidData', DELETE), ('fidData.@byteFormat', 'float64'),
    ('fidData.@compressed', DELETE), ('fidData.@encodedLength', DELETE),
])
@pytest.mark.parametrize('stage', ['read', 'normalize'])
def test_decoding_contract_is_checked_at_both_boundaries(tmp_path, field, value, stage):
    path = write_document(tmp_path, document())
    raw = interop.read_nmrml_raw_2d(path, direct_point_count='scalar')
    saved = deepcopy(raw.metadata['document'])
    changed = deepcopy(saved)
    target = changed['acquisition']['acquisitionMultiD']
    keys = field.split('.')
    for key in keys[:-1]:
        target = target[key]
    if value is DELETE:
        del target[keys[-1]]
    else:
        target[keys[-1]] = value
    with pytest.raises(ValueError):
        if stage == 'read':
            interop.read_nmrml_raw_2d(write_document(tmp_path, changed, 'invalid.nmrML'),
                                      direct_point_count='scalar')
        else:
            normalize(replace(raw, metadata={**raw.metadata, 'document': changed}))
    assert raw.metadata['document'] == saved
    np.testing.assert_array_equal(raw.data, TRACES)


@pytest.mark.parametrize('dimension', ['directDimensionParameterSet', 'indirectDimensionParameterSet'])
@pytest.mark.parametrize('field,value', [
    ('samplingStrategy', DELETE), ('samplingStrategy.@accession', 'NMR:unknown'),
    ('samplingStrategy.@name', 'nonuniform sampling'), ('samplingTimePoints', None),
    ('sweepWidth', DELETE), ('sweepWidth.@unitName', 'ppm'),
    ('sweepWidth.@value', '0'), ('sweepWidth.@value', 'NaN'),
])
def test_normalization_requires_qualified_sampling(tmp_path, dimension, field, value):
    metadata = document()
    target = metadata['acquisition']['acquisitionMultiD']['acquisitionParameterSet'][dimension]
    keys = field.split('.')
    for key in keys[:-1]:
        target = target[key]
    if value is DELETE:
        del target[keys[-1]]
    else:
        target[keys[-1]] = value
    raw = interop.read_nmrml_raw_2d(write_document(tmp_path, metadata), direct_point_count='scalar')
    np.testing.assert_array_equal(raw.data, TRACES)
    with pytest.raises(ValueError):
        normalize(raw)


@pytest.mark.parametrize('options', [
    {'confirm_adjacent_pairs': False}, {'confirm_adjacent_pairs': 1},
    {'indirect_dwell_s': 0}, {'indirect_dwell_s': -1}, {'indirect_dwell_s': np.nan},
    {'indirect_dwell_s': np.inf}, {'indirect_dwell_s': True}, {'indirect_dwell_s': '.001'},
])
def test_pair_confirmation_and_finite_positive_dwell_are_explicit(tmp_path, options):
    raw = interop.read_nmrml_raw_2d(write_document(tmp_path, document()), direct_point_count='scalar')
    with pytest.raises(ValueError):
        normalize(raw, **options)


@pytest.mark.parametrize('rows,cols', [(3, 3), (2, 1)])
def test_incomplete_pairs_or_direct_vectors_are_not_normalized(tmp_path, rows, cols):
    path = write_document(tmp_path, document(rows=rows, cols=cols))
    raw = interop.read_nmrml_raw_2d(path, direct_point_count='scalar')
    np.testing.assert_array_equal(raw.data, TRACES[:rows, :cols])
    with pytest.raises(ValueError, match='complete trace pairs'):
        normalize(raw)


@pytest.mark.parametrize('field,value', [
    ('@accession', 'NMR:1000008'), ('@name', 'quadrature detection'),
    ('@cvRef', ''), ('@cvRef', 'undeclared'), ('@cvRef', DELETE),
])
def test_encoding_requires_a_declared_echo_antiecho_term(tmp_path, field, value):
    metadata = document()
    term = metadata['acquisition']['acquisitionMultiD']['acquisitionParameterSet']['encodingScheme']
    if value is DELETE:
        del term[field]
    else:
        term[field] = value
    raw = interop.read_nmrml_raw_2d(write_document(tmp_path, metadata), direct_point_count='scalar')
    np.testing.assert_array_equal(raw.data, TRACES)
    with pytest.raises(ValueError):
        normalize(raw)


@pytest.mark.parametrize('field', ['samples', 'dtype', 'domains', 'encoding', 'dimensions',
                                   'acquisition', 'corrections', 'component-count',
                                   'component-name', 'component-dtype', 'component-values'])
def test_normalization_revalidates_edited_descriptions(tmp_path, field):
    raw = interop.read_nmrml_raw_2d(write_document(tmp_path, document()), direct_point_count='scalar')
    component = raw.components[0]
    changes = {
        'samples': {'data': raw.data + 1}, 'dtype': {'data': raw.data.astype('c8')},
        'domains': {'domains': ('frequency', 'time')}, 'encoding': {'encoding': ('real', 'real')},
        'dimensions': {'dimensions': {'shape': (3, 4)}}, 'acquisition': {'acquisition': {}},
        'corrections': {'applied_corrections': {'scale': 2}}, 'component-count': {'components': ()},
        'component-name': {'components': (replace(component, name='real'),)},
        'component-dtype': {'components': (replace(component, data=raw.data.astype('c8')),)},
        'component-values': {'components': (replace(component, data=raw.data + 1),)},
    }
    with pytest.raises(ValueError, match='disagrees with its source'):
        normalize(replace(raw, **changes[field]))
    np.testing.assert_array_equal(raw.data, TRACES)
