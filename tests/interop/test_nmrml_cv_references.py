"""Profile CV links require an explicit nonempty reference, per the pinned XSD."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from nmrglue import interop

xmltodict = pytest.importorskip('xmltodict')
pytestmark = pytest.mark.optional_dependency
FIXTURES = Path(__file__).parents[1] / 'fixtures' / 'nmrml'
LOCATIONS = ['sampling', 'raw-unit', 'spectrum-unit', 'plane-unit']
BAD_LINKS = [('sampling', None)] + [
    (location, reference) for location in LOCATIONS for reference in ('', ' ', '\t')
]


def selected(document, location):
    if location in ('sampling', 'raw-unit'):
        params = document['acquisition']['acquisition1D']['acquisitionParameterSet']['DirectDimensionParameterSet']
        return params['samplingStrategy' if location == 'sampling' else 'sweepWidth']
    key = 'spectrumMultiD' if location == 'plane-unit' else 'spectrum1D'
    return document['spectrumList'][key]['xAxis']


def profile(tmp_path, location):
    fixture = FIXTURES / ('synthetic-2d-real.nmrML' if location == 'plane-unit' else 'synthetic.nmrML')
    document = xmltodict.parse(fixture.read_bytes())['nmrML']
    if location != 'sampling':
        document['cvList']['cv'].append({
            '@id': 'UO', '@fullName': 'Unit Ontology',
            '@URI': 'https://purl.obolibrary.org/obo/uo.owl',
        })
        selected(document, location)['@unitCvRef'] = 'UO'
    if location == 'plane-unit':
        reader = lambda path: interop.read_nmrml_2d(
            path, shape=(3, 4), indirect_axis=(-100, 100, 'Hz'),
            storage_order='x-fastest', axis_endpoint='last-point')
        normalizer = interop.normalize_nmrml_2d
    elif location == 'spectrum-unit':
        reader = lambda path: interop.read_nmrml_1d(
            path, read_processed=True, axis_endpoint='last-point')
        normalizer = interop.normalize_nmrml_1d
    else:
        reader = lambda path: interop.read_nmrml_1d(path, raw_point_count='scalar')
        normalizer = lambda raw: interop.normalize_nmrml_1d(raw, conjugation='none')
    path = tmp_path / 'valid.nmrML'
    path.write_text(xmltodict.unparse({'nmrML': document}), encoding='utf-8')
    return path, reader, normalizer


def set_link(document, location, reference):
    term = selected(document, location)
    attribute = '@cvRef' if location == 'sampling' else '@unitCvRef'
    cv = document['cvList']['cv'][0 if location == 'sampling' else -1]
    if reference is None:
        del term[attribute]
        del cv['@id']
    else:
        term[attribute] = reference
        cv['@id'] = reference


@pytest.mark.parametrize('location,reference', BAD_LINKS)
@pytest.mark.parametrize('stage', ['read', 'normalize'])
def test_missing_or_empty_cv_link_is_not_a_declaration(tmp_path, location, reference, stage):
    path, reader, normalize = profile(tmp_path, location)
    original = path.read_bytes()
    raw = reader(path)
    saved = deepcopy(raw.metadata['document'])
    document = deepcopy(saved)
    set_link(document, location, reference)
    with pytest.raises(ValueError, match='CV reference'):
        if stage == 'read':
            invalid = tmp_path / 'invalid.nmrML'
            invalid.write_text(xmltodict.unparse({'nmrML': document}), encoding='utf-8')
            reader(invalid)
        else:
            normalize(replace(raw, metadata={**raw.metadata, 'document': document}))
    assert raw.metadata['document'] == saved
    assert path.read_bytes() == original


@pytest.mark.parametrize('location', LOCATIONS)
@pytest.mark.parametrize('reference', ['renamed', 'CV_123'])
def test_declared_cv_aliases_preserve_samples_and_axes(tmp_path, location, reference):
    path, reader, normalize = profile(tmp_path, location)
    raw = reader(path)
    expected = normalize(raw)
    document = deepcopy(raw.metadata['document'])
    set_link(document, location, reference)
    alias = tmp_path / 'alias.nmrML'
    alias.write_text(xmltodict.unparse({'nmrML': document}), encoding='utf-8')
    actual = normalize(reader(alias))
    np.testing.assert_array_equal(actual.data, expected.data)
    for axis, other in zip(actual.axes, expected.axes, strict=True):
        np.testing.assert_array_equal(axis.values, other.values)
        assert (axis.unit, axis.domain, axis.direction) == (other.unit, other.domain, other.direction)


@pytest.mark.parametrize('location', LOCATIONS[1:])
def test_unit_reference_remains_optional(tmp_path, location):
    path, reader, normalize = profile(tmp_path, location)
    raw = reader(path)
    document = deepcopy(raw.metadata['document'])
    del selected(document, location)['@unitCvRef']
    output = tmp_path / 'without-unit-ref.nmrML'
    output.write_text(xmltodict.unparse({'nmrML': document}), encoding='utf-8')
    np.testing.assert_array_equal(normalize(reader(output)).data, normalize(raw).data)
