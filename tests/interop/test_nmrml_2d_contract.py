"""Exercise the explicit real-plane profile without vendor calibration."""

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
FLAT = [1, -2, 4, 8, 16, -32, 64, 128, 3, 5, -7, 11]
OPTIONS = dict(shape=(3, 4), indirect_axis=(-100, 100, 'Hz'),
               storage_order='x-fastest', axis_endpoint='last-point')
DELETE = object()


def document(dtype='float32', compressed=False):
    result = xmltodict.parse(FIXTURE.read_bytes())['nmrML']
    binary = struct.pack('<12' + ('f' if dtype == 'float32' else 'd'), *FLAT)
    if compressed:
        binary = zlib.compress(binary)
    encoded = b64encode(binary).decode('ascii')
    result['spectrumList']['spectrumMultiD']['spectrumDataArray'] = {
        '@byteFormat': dtype, '@compressed': str(compressed).lower(),
        '@encodedLength': str(len(encoded)), '#text': encoded,
    }
    return result


def write_document(tmp_path, metadata, name='plane.nmrML'):
    path = tmp_path / name
    path.write_text(xmltodict.unparse({'nmrML': metadata}), encoding='utf-8')
    return path


@pytest.mark.parametrize('dtype', ['float32', 'float64'])
@pytest.mark.parametrize('compressed', [False, True])
def test_generated_planes_match_pinned_schema(tmp_path, dtype, compressed):
    etree = pytest.importorskip('lxml.etree')
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    schema = etree.XMLSchema(etree.parse(str(FIXTURE.with_name('nmrML.xsd')), parser))
    path = write_document(tmp_path, document(dtype, compressed))
    schema.assertValid(etree.parse(str(path), parser))


@pytest.mark.parametrize('dtype', ['float32', 'float64'])
@pytest.mark.parametrize('compressed', [False, True])
@pytest.mark.parametrize('order', ['x-fastest', 'y-fastest'])
@pytest.mark.parametrize('endpoint', ['last-point', 'outer-edge'])
@pytest.mark.parametrize('reverse', [False, True])
def test_real_plane_geometry_precision_and_ownership(tmp_path, dtype, compressed, order, endpoint, reverse):
    metadata = document(dtype, compressed)
    path = write_document(tmp_path, metadata)
    source = path.read_bytes()
    indirect = (100, -100, 'Hz') if reverse else (-100, 100, 'Hz')
    raw = interop.read_nmrml_2d(path, **{**OPTIONS, 'storage_order': order,
                               'axis_endpoint': endpoint, 'indirect_axis': indirect})
    saved = deepcopy(raw.metadata['document'])
    result = interop.normalize_nmrml_2d(raw)
    expected = ([[1, -2, 4, 8], [16, -32, 64, 128], [3, 5, -7, 11]]
                if order == 'x-fastest' else [[1, 8, 64, 5], [-2, 16, 128, -7], [4, -32, 3, 11]])
    np.testing.assert_array_equal(result.data, expected)
    assert result.data.dtype == np.dtype('<f4' if dtype == 'float32' else '<f8')
    f1 = [-100, 0, 100] if endpoint == 'last-point' else [-100, -100 / 3, 100 / 3]
    np.testing.assert_allclose(result.axes[0].values, -np.array(f1) if reverse else f1,
                               rtol=1e-14, atol=1e-12)
    np.testing.assert_array_equal(result.axes[1].values,
                                  [9, 7, 5, 3] if endpoint == 'last-point' else [9, 7.5, 6, 4.5])
    assert tuple(axis.unit for axis in result.axes) == ('Hz', 'ppm')
    assert tuple(axis.direction for axis in result.axes) == (
        'decreasing' if reverse else 'increasing', 'decreasing')
    assert result.dimensions == ('F1', 'F2')
    assert result.domains == ('frequency', 'frequency')
    assert result.acquisition['storage_order'] == order
    assert result.acquisition['axis_endpoint'] == endpoint
    np.testing.assert_array_equal(raw.data, expected)
    assert raw.metadata['document'] == saved
    assert path.read_bytes() == source
    assert not result.data.flags.writeable
    assert all(not axis.values.flags.writeable for axis in result.axes)


@pytest.mark.parametrize('option,value', [
    ('shape', None), ('shape', (3,)), ('shape', (3, 4, 1)), ('shape', (True, 12)),
    ('shape', (3., 4)), ('shape', (1, 12)), ('shape', (3, 5)),
    ('indirect_axis', None), ('indirect_axis', (0, 1)), ('indirect_axis', (0, 1, None)),
    ('indirect_axis', (0, 1, 'seconds')), ('indirect_axis', (0, 0, 'Hz')),
    ('indirect_axis', (0, np.inf, 'Hz')), ('storage_order', 'guess'),
    ('axis_endpoint', 'guess'),
])
def test_reader_rejects_ambiguous_or_inconsistent_geometry(tmp_path, option, value):
    path = write_document(tmp_path, document())
    with pytest.raises(ValueError):
        interop.read_nmrml_2d(path, **{**OPTIONS, option: value})


@pytest.mark.parametrize('stage', ['read', 'normalize'])
@pytest.mark.parametrize('field,value', [
    ('firstDimensionProcessingParameterSet', DELETE),
    ('higherDimensionProcessingParameterSet', DELETE),
    ('higherDimensionProcessingParameterSet', [{}, {}]),
    ('projected3DProcessingParamaterSet', {}),
    ('@numberOfDataPoints', '13'), ('xAxis', DELETE),
    ('xAxis.@unitName', 'seconds'), ('xAxis.@unitAccession', 'UO:0000106'),
    ('xAxis.@unitCvRef', 'undeclared'), ('xAxis.@endValue', '9'),
    ('xAxis.@startValue', 'NaN'), ('spectrumDataArray.@byteFormat', 'complex64'),
    ('spectrumDataArray.@compressed', DELETE), ('spectrumDataArray.@encodedLength', DELETE),
])
def test_source_contract_is_checked_at_read_and_normalization(tmp_path, stage, field, value):
    metadata = document()
    path = write_document(tmp_path, metadata)
    raw = interop.read_nmrml_2d(path, **OPTIONS)
    source = path.read_bytes()
    saved = deepcopy(raw.metadata['document'])
    changed = deepcopy(saved)
    selected = changed['spectrumList']['spectrumMultiD']
    keys = field.split('.')
    for key in keys[:-1]:
        selected = selected[key]
    if value is DELETE:
        del selected[keys[-1]]
    else:
        selected[keys[-1]] = value
    with pytest.raises(ValueError):
        if stage == 'read':
            interop.read_nmrml_2d(write_document(tmp_path, changed, 'invalid.nmrML'), **OPTIONS)
        else:
            interop.normalize_nmrml_2d(replace(raw, metadata={**raw.metadata, 'document': changed}))
    assert raw.metadata['document'] == saved
    assert path.read_bytes() == source


@pytest.mark.parametrize('field', ['data-values', 'data-dtype', 'domains', 'encoding', 'dimensions',
                                   'acquisition', 'corrections', 'component-count', 'component-name',
                                   'component-values', 'component-dtype', 'axis-count', 'axis-unit',
                                   'axis-domain', 'axis-direction', 'axis-reference', 'axis-label',
                                   'axis-values', 'axis-missing-values'])
def test_normalization_rejects_inconsistent_description(tmp_path, field):
    raw = interop.read_nmrml_2d(write_document(tmp_path, document()), **OPTIONS)
    component = raw.components[0]
    axis = raw.axes[0]
    changes = {
        'data-values': {'data': raw.data + 1}, 'data-dtype': {'data': raw.data.astype('f8')},
        'domains': {'domains': ('time', 'time')}, 'encoding': {'encoding': ('complex', 'real')},
        'dimensions': {'dimensions': {'shape': (4, 3)}}, 'acquisition': {'acquisition': {}},
        'corrections': {'applied_corrections': {'conjugation': 'conjugate'}},
        'component-count': {'components': ()},
        'component-name': {'components': (replace(component, name='imaginary'),)},
        'component-values': {'components': (replace(component, data=raw.data + 1),)},
        'component-dtype': {'components': (replace(component, data=raw.data.astype('f8')),)},
        'axis-count': {'axes': raw.axes[:1]},
    }
    if field.startswith('axis-') and field != 'axis-count':
        attribute = field.removeprefix('axis-')
        value = {'unit': 's', 'domain': 'time', 'direction': 'decreasing',
                 'reference': interop.Reference(source='processing'), 'label': 'F2',
                 'values': axis.values + 1, 'missing-values': None}[attribute]
        bad_axis = replace(axis, **{'values' if attribute == 'missing-values' else attribute: value})
        changes[field] = {'axes': (bad_axis, raw.axes[1])}
    with pytest.raises(ValueError, match='disagrees with its source'):
        interop.normalize_nmrml_2d(replace(raw, **changes[field]))
    np.testing.assert_array_equal(raw.data, np.array(FLAT).reshape(3, 4))
