import struct
from xml.etree.ElementTree import Element, SubElement, tostring

import numpy as np
import pytest

from nmrglue.fileio import rs2d


pytest.importorskip('xmltodict', reason='RS2D XML reading requires xmltodict')
pytestmark = pytest.mark.optional_dependency


def _xml(parameters):
    root = Element('header')
    entries = SubElement(root, 'params')
    for key, values in parameters.items():
        entry = SubElement(entries, 'entry')
        SubElement(entry, 'key').text = key
        node = SubElement(entry, 'value')
        SubElement(node, 'name').text = 'synthetic parameter'
        SubElement(node, 'irrelevant').text = 'ignored'
        for value in values if isinstance(values, list) else [values]:
            SubElement(node, 'value').text = value
    return tostring(root, encoding='utf-8', xml_declaration=True)


@pytest.mark.parametrize('ndim', [1, 2, 3, 4])
@pytest.mark.parametrize('receivers', [1, 2])
@pytest.mark.parametrize('real', [False, True])
@pytest.mark.parametrize('single', [False, True])
@pytest.mark.parametrize('processed', [False, True])
def test_xml_binary_layout_and_single_values(tmp_path, ndim, receivers, real, single, processed):
    dimensions = [4, 6, 2, 8][:ndim] + [1] * (4 - ndim)
    shape = tuple(reversed(dimensions[:ndim]))
    if receivers > 1:
        shape = (receivers,) + shape
    count = int(np.prod(shape))
    values = [n - .5 for n in range(count)]
    expected = np.array(values, dtype='float32').reshape(shape)
    if real:
        stored = values
    else:
        imaginary = [3 * n + .25 for n in range(count)]
        stored = [v for pair in zip(values, imaginary) for v in pair]
        expected = expected + 1j * np.array(imaginary, dtype='float32').reshape(shape)
    representation = 'REAL' if real else 'COMPLEX'
    state = '1' if processed else '0'
    parameters = {'RECEIVER_COUNT': str(receivers),
                  **{f'MATRIX_DIMENSION_{axis + 1}D': str(size) for axis, size in enumerate(dimensions)},
                  'DATA_REPRESENTATION': representation if single else [representation] + ['COMPLEX'] * 3,
                  'STATE': state if single else [state] + ['0'] * 3}
    xml = _xml(parameters)
    payload = struct.pack('>' + str(len(stored)) + 'f', *stored)
    (tmp_path / 'header.xml').write_bytes(xml)
    (tmp_path / 'data.dat').write_bytes(payload)
    dic, actual = rs2d.read(tmp_path)
    assert actual.shape == shape
    assert actual.dtype == np.dtype('>f4' if real else '>c8')
    np.testing.assert_array_equal(actual, expected)
    assert dic['DATA_REPRESENTATION']['value'] == parameters['DATA_REPRESENTATION']
    assert dic['STATE']['value'] == parameters['STATE']
    assert dic['STATE']['name'] == 'synthetic parameter'
    assert 'irrelevant' not in dic['STATE']
    udic = rs2d.guess_udic(dic, actual)
    assert udic['ndim'] == ndim
    assert udic[ndim - 1]['freq'] is processed
    assert udic[ndim - 1]['complex'] is (not real)
    assert (tmp_path / 'header.xml').read_bytes() == xml
    assert (tmp_path / 'data.dat').read_bytes() == payload


@pytest.mark.parametrize('key', ['RECEIVER_COUNT'] + [f'MATRIX_DIMENSION_{n}D' for n in range(1, 5)])
@pytest.mark.parametrize('absent', [False, True])
def test_xml_dimension_errors_are_explicit(tmp_path, key, absent):
    parameters = {'RECEIVER_COUNT': '1', **{f'MATRIX_DIMENSION_{n}D': '1' for n in range(1, 5)}}
    if absent:
        del parameters[key]
    else:
        parameters[key] = 'not-an-integer'
    (tmp_path / 'header.xml').write_bytes(_xml(parameters))
    (tmp_path / 'data.dat').write_bytes(b'')
    with pytest.raises(ValueError, match='Cannot find data dimensions'):
        rs2d.read(tmp_path)


@pytest.mark.parametrize('representation', [None, 'UNRECOGNIZED'])
def test_missing_or_unknown_representation_keeps_complex_default(tmp_path, representation):
    parameters = {'RECEIVER_COUNT': '1', **{f'MATRIX_DIMENSION_{n}D': '4' if n == 1 else '1' for n in range(1, 5)}}
    if representation is not None:
        parameters['DATA_REPRESENTATION'] = representation
    (tmp_path / 'header.xml').write_bytes(_xml(parameters))
    (tmp_path / 'data.dat').write_bytes(struct.pack('>8f', 1, -1, 2, -2, 3, -3, 4, -4))
    dic, data = rs2d.read(tmp_path)
    np.testing.assert_array_equal(data, [1-1j, 2-2j, 3-3j, 4-4j])
    assert rs2d.guess_udic(dic, data)[0]['time'] is True


@pytest.mark.parametrize('real', [False, True])
@pytest.mark.parametrize('count', [3, 5])
def test_incomplete_or_extra_samples_do_not_fit_declared_shape(tmp_path, real, count):
    parameters = {'RECEIVER_COUNT': '1', **{f'MATRIX_DIMENSION_{n}D': '4' if n == 1 else '1' for n in range(1, 5)},
                  'DATA_REPRESENTATION': ['REAL' if real else 'COMPLEX'] * 2}
    (tmp_path / 'header.xml').write_bytes(_xml(parameters))
    floats = count * (1 if real else 2)
    (tmp_path / 'data.dat').write_bytes(struct.pack('>' + str(floats) + 'f', *range(floats)))
    with pytest.raises(ValueError, match='reshape'):
        rs2d.read(tmp_path)


def test_explicit_xml_and_binary_filenames(tmp_path):
    parameters = {'RECEIVER_COUNT': '1', **{f'MATRIX_DIMENSION_{n}D': '4' if n == 1 else '1' for n in range(1, 5)},
                  'DATA_REPRESENTATION': ['REAL', 'REAL']}
    (tmp_path / 'custom.xml').write_bytes(_xml(parameters))
    (tmp_path / 'custom.bin').write_bytes(struct.pack('>4f', 1, 2, 3, 4))
    _, data = rs2d.read(tmp_path, datafile='custom.bin', headerfile='custom.xml')
    np.testing.assert_array_equal(data, [1, 2, 3, 4])
