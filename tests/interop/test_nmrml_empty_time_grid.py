"""An explicit time-grid declaration is not the absence of that declaration."""

from base64 import b64encode
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import struct

import numpy as np
import pytest

from nmrglue import interop, nmrml

xmltodict = pytest.importorskip('xmltodict')
pytestmark = pytest.mark.optional_dependency
FIXTURE = Path(__file__).parents[1] / 'fixtures' / 'nmrml' / 'synthetic.nmrML'
SAMPLES = [1 + 2j, -3 + 4j, 5 - 6j, -7 - 8j]
EMPTY_GRIDS = ['<samplingTimePoints/>', '<samplingTimePoints></samplingTimePoints>',
               '<samplingTimePoints> \n\t </samplingTimePoints>']


def acquisition(tmp_path, count):
    metadata = xmltodict.parse(FIXTURE.read_bytes())['nmrML']
    selected = metadata['acquisition']['acquisition1D']
    params = selected['acquisitionParameterSet']['DirectDimensionParameterSet']
    params['@numberOfDataPoints'] = '8' if count == 'scalar' else '4'
    payload = b64encode(struct.pack('<8d', 1, 2, -3, 4, 5, -6, -7, -8)).decode('ascii')
    selected['fidData'] = {'@compressed': 'false', '@byteFormat': 'complex128',
                           '@encodedLength': str(len(payload)), '#text': payload}
    path = tmp_path / 'uniform.nmrML'
    path.write_text(xmltodict.unparse({'nmrML': metadata}), encoding='utf-8')
    return path


def add_grid(tmp_path, path, element):
    source = path.read_text()
    closing = '</DirectDimensionParameterSet>'
    assert source.count(closing) == 1
    target = tmp_path / 'explicit.nmrML'
    target.write_text(source.replace(closing, element + closing), encoding='utf-8')
    return target


@pytest.mark.parametrize('count', ['scalar', 'complex'])
@pytest.mark.parametrize('stage', ['read', 'normalize'])
@pytest.mark.parametrize('element', EMPTY_GRIDS + [
    '<samplingTimePoints compressed="false" byteFormat="float64" encodedLength="0"/>',
])
def test_explicit_time_grid_is_rejected_even_when_empty(tmp_path, count, stage, element):
    valid = acquisition(tmp_path, count)
    raw = interop.read_nmrml_1d(valid, raw_point_count=count)
    saved = deepcopy(raw.metadata['document'])
    explicit = add_grid(tmp_path, valid, element)
    before = explicit.read_bytes()
    metadata, _ = nmrml.read(explicit, strict=True)
    params = metadata['acquisition']['acquisition1D']['acquisitionParameterSet']['DirectDimensionParameterSet']
    assert 'samplingTimePoints' in params
    if element in EMPTY_GRIDS:
        assert params['samplingTimePoints'] is None
    with pytest.raises(ValueError, match='explicit/nonuniform time grids'):
        if stage == 'read':
            interop.read_nmrml_1d(explicit, raw_point_count=count)
        else:
            changed = replace(raw, metadata={**raw.metadata, 'document': metadata})
            interop.normalize_nmrml_1d(changed, conjugation='none')
    assert explicit.read_bytes() == before
    assert raw.metadata['document'] == saved
    np.testing.assert_array_equal(raw.data, SAMPLES)


@pytest.mark.parametrize('count', ['scalar', 'complex'])
@pytest.mark.parametrize('sign', ['none', 'conjugate'])
def test_absent_grid_preserves_uniform_times_and_complex_sign(tmp_path, count, sign):
    path = acquisition(tmp_path, count)
    before = path.read_bytes()
    raw = interop.read_nmrml_1d(path, raw_point_count=count)
    result = interop.normalize_nmrml_1d(raw, conjugation=sign)
    expected = SAMPLES if sign == 'none' else [1 - 2j, -3 - 4j, 5 + 6j, -7 + 8j]
    np.testing.assert_array_equal(result.data, expected)
    np.testing.assert_array_equal(result.axes[0].values, [0, .0005, .001, .0015])
    assert result.axes[0].unit == 's'
    assert result.axes[0].domain == 'time'
    assert result.acquisition['spectral_width_hz'] == 2000
    np.testing.assert_array_equal(raw.data, SAMPLES)
    assert path.read_bytes() == before


@pytest.mark.parametrize('element', EMPTY_GRIDS)
def test_empty_declaration_is_not_a_valid_schema_time_array(tmp_path, element):
    etree = pytest.importorskip('lxml.etree')
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    schema = etree.XMLSchema(etree.parse(str(FIXTURE.with_name('nmrML.xsd')), parser))
    valid = acquisition(tmp_path, 'scalar')
    schema.assertValid(etree.parse(str(valid), parser))
    explicit = add_grid(tmp_path, valid, element)
    assert not schema.validate(etree.parse(str(explicit), parser))
