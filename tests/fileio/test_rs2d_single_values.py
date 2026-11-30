from copy import deepcopy

import numpy as np
import pytest

from nmrglue.fileio import rs2d


@pytest.mark.parametrize('state', ['0', '1'])
@pytest.mark.parametrize('representation', ['REAL', 'COMPLEX', 'UNKNOWN'])
@pytest.mark.parametrize('scalar_state', [False, True])
@pytest.mark.parametrize('scalar_representation', [False, True])
@pytest.mark.parametrize('receivers', [1, 2])
def test_single_values_match_one_element_lists(
        state, representation, scalar_state, scalar_representation, receivers):
    dic = {'RECEIVER_COUNT': {'value': str(receivers)},
           'STATE': {'value': state if scalar_state else [state]},
           'DATA_REPRESENTATION': {'value': representation if scalar_representation else [representation]},
           'BASE_FREQ_1': {'value': '400000000'},
           'TRANSMIT_FREQ_1': {'value': '400000800'},
           'SPECTRAL_WIDTH': {'value': '4000'}, 'NUCLEUS_1': {'value': '1H'}}
    before = deepcopy(dic)
    shape = (receivers, 4) if receivers > 1 else (4,)
    data = np.zeros(shape, dtype='float32' if representation == 'REAL' else 'complex64')
    result = rs2d.guess_udic(dic, data)
    assert result['ndim'] == 1
    assert result[0]['size'] == 4
    assert result[0]['freq'] is (state == '1')
    assert result[0]['time'] is (state != '1')
    assert result[0]['complex'] is (representation != 'REAL')
    assert result[0]['obs'] == 400.
    assert result[0]['car'] == 800.
    assert result[0]['sw'] == 4000.
    assert result[0]['label'] == '1H'
    assert dic == before


@pytest.mark.parametrize('missing', ['data.dat', 'header.xml'])
def test_reader_reports_missing_files_before_xml_import(tmp_path, missing):
    if missing == 'data.dat':
        (tmp_path / 'header.xml').write_text('<header/>')
    else:
        (tmp_path / 'data.dat').write_bytes(b'')
    with pytest.raises(OSError, match=('data file' if missing == 'data.dat' else 'header file')):
        rs2d.read(tmp_path)


@pytest.mark.parametrize('state', ['invalid', ['invalid']])
def test_invalid_scalar_state_matches_invalid_list(state):
    with pytest.raises(ValueError):
        rs2d.guess_udic({'RECEIVER_COUNT': {'value': '1'}, 'STATE': {'value': state}}, np.zeros(4))
