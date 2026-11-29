"""Header-to-axis contracts; no general native quadrature qualification.

Bruker Acquisition Commands/Parameters v003 H9775SA3_2_003 (2017),
FnMODE pp21-22, and Processing Reference v007 H9776SA3_7_007 (2020),
MC2/OFFSET/SF/SW_p, define the parameter conventions used here:
https://chemistry.beloit.edu/classes/instruments/Manuals/Bruker_acquisition-reference%202017.pdf
https://nmr.chem.ucsb.edu/docs/Bruker_NMR_Manuals/processing-reference_v007.pdf
Tests preserve explicit unknown encodings and do not infer phase ordering.
"""
from copy import deepcopy
import hashlib
from pathlib import Path
import re

import numpy as np
import pytest

from nmrglue.fileio import bruker, fileiobase


ENCODINGS = ['magnitude', 'magnitude', 'tppi', 'states', 'states-tppi', 'echo-antiecho']


def _headers(ndim, mode=4, acquisition=True):
    result = {}
    for direct_order in range(ndim):
        obs = [400., 100., 40., 160.][direct_order]
        label = ['1H', '13C', '15N', '31P'][direct_order]
        acq = 'acqus' if direct_order == 0 else f'acqu{direct_order + 1}s'
        proc = 'procs' if direct_order == 0 else f'proc{direct_order + 1}s'
        if acquisition:
            result[acq] = {'SFO1': obs + 1 / 1024, 'O1': 976.5625,
                           'SW_h': 800., 'SW': 10., 'NUC1': label,
                           'AQ_mod': 3, 'FnMODE': mode}
        result[proc] = {'SF': obs, 'SW_p': 1200. + direct_order * 100,
                        'OFFSET': 12. + direct_order, 'AXNUC': label,
                        'MC2': 3, 'SI': 8, 'FTSIZE': 16, 'STSR': 4, 'STSI': 4}
    return result


@pytest.mark.parametrize('ndim', [1, 2, 3, 4])
@pytest.mark.parametrize('pdata', [None, False, True])
def test_acquisition_and_processed_axis_selection_uses_explicit_reference_units(ndim, pdata):
    header = _headers(ndim)
    before = deepcopy(header)
    data = np.zeros((8,) * ndim, dtype='complex64')
    data.setflags(write=False)
    actual = bruker.guess_udic(header, data, pdata=pdata)
    for axis in range(ndim):
        direct_order = ndim - axis - 1
        obs = [400., 100., 40., 160.][direct_order]
        width = (1200. + direct_order * 100 if pdata is True else
                 800. if direct_order == 0 else 10 * (obs + 1 / 1024))
        carrier = (12. + direct_order) * obs - width / 2 if pdata is True else 976.5625
        assert actual[axis]['size'] == 8
        assert actual[axis]['obs'] == obs
        assert actual[axis]['sw'] == width
        assert actual[axis]['car'] == carrier
        assert actual[axis]['label'] == ['1H', '13C', '15N', '31P'][direct_order]
    assert header == before


@pytest.mark.parametrize('mode', range(1, 7))
@pytest.mark.parametrize('ndim', [2, 3, 4])
def test_acquisition_indirect_encoding_takes_precedence_over_processing_mode(mode, ndim):
    header = _headers(ndim, mode=mode)
    before = deepcopy(header)
    actual = bruker.guess_udic(header, np.zeros((8,) * ndim))
    for axis in range(ndim - 1):
        assert actual[axis]['encoding'] == ENCODINGS[mode - 1]
        assert actual[axis]['complex'] is (mode > 2)
    assert actual[ndim - 1]['complex'] is True
    assert header == before


@pytest.mark.parametrize('mode', range(6))
@pytest.mark.parametrize('ndim', [2, 3, 4])
def test_processing_only_modes_map_without_inventing_direct_complexity(mode, ndim):
    header = _headers(ndim, acquisition=False)
    for entry in header.values():
        entry['MC2'] = mode
    before = deepcopy(header)
    actual = bruker.guess_udic(header, np.zeros((8,) * ndim), pdata=True)
    for axis in range(ndim - 1):
        assert actual[axis]['encoding'] == ENCODINGS[mode]
        assert actual[axis]['complex'] is (mode > 1)
    assert actual[ndim - 1]['complex'] == 'undefined'
    assert header == before


def test_undefined_acquisition_without_alternate_mode_remains_explicitly_unknown():
    header = _headers(2, mode=0)
    del header['proc2s']['MC2']
    actual = bruker.guess_udic(header, np.zeros((8, 8)))
    assert actual[0]['encoding'] == 'undefined'


@pytest.mark.parametrize('ndim', [1, 2, 3, 4])
def test_missing_processing_reference_warns_and_uses_acquisition_reference(ndim):
    header = _headers(ndim)
    for name, entry in header.items():
        if name.startswith('proc'):
            del entry['SF']
    before = deepcopy(header)
    with pytest.warns(UserWarning, match='referencing was not corrected') as warnings:
        actual = bruker.guess_udic(header, np.zeros((8,) * ndim), pdata=False)
    assert len(warnings) == ndim
    for axis in range(ndim):
        direct_order = ndim - axis - 1
        obs = [400., 100., 40., 160.][direct_order] + 1 / 1024
        assert actual[axis]['obs'] == obs
        assert actual[axis]['car'] == 976.5625
        assert actual[axis]['sw'] == (800. if direct_order == 0 else 10 * obs)
    assert header == before


def test_extracted_acquisition_axis_retains_original_selected_sample_coordinates():
    header = _headers(1)
    before = deepcopy(header)
    actual = bruker.guess_udic(header, np.zeros(4), strip_fake=True, pdata=False)
    assert actual[0]['sw'] == 200.
    assert actual[0]['car'] == 1076.5625
    expected = np.array([(1176.5625 - 50 * point) / 400 for point in range(4)])
    np.testing.assert_array_equal(fileiobase.uc_from_udic(actual).ppm_scale(), expected)
    assert header == before


@pytest.mark.parametrize('shape', [(8,), (4, 8)])
def test_unavailable_axis_metadata_warns_and_preserves_known_sizes(shape):
    with pytest.warns(UserWarning) as warnings:
        actual = bruker.guess_udic({}, np.zeros(shape))
    assert sum('Failed to determine udic parameters' in str(w.message) for w in warnings) == len(shape)
    assert all('Failed to determine udic parameters' in str(w.message) or
               'referencing was not corrected' in str(w.message) for w in warnings)
    assert [actual[axis]['size'] for axis in range(len(shape))] == list(shape)


def test_native_cc0_cosy_processed_axes_match_literal_status_fields():
    root = Path(__file__).parents[1] / 'fixtures/fileio/data/bruker_pdata/exp2d_cosy'
    folder = root / 'pdata/1'
    paths = [folder / name for name in ['procs', 'proc2s', '2rr']]
    paths += [root / 'acqus']
    before = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    header, data = bruker.read_pdata(str(folder))
    actual = bruker.guess_udic(header, data, pdata=True)
    for axis, name in enumerate(['proc2s', 'procs']):
        text = (folder / name).read_text(encoding='latin1')
        values = {key: float(re.search(r'^##\$' + key + r'=\s*(\S+)', text, re.M).group(1))
                  for key in ['SF', 'OFFSET', 'SW_p']}
        assert actual[axis]['obs'] == values['SF']
        assert actual[axis]['sw'] == values['SW_p']
        assert actual[axis]['car'] == values['OFFSET'] * values['SF'] - values['SW_p'] / 2
    assert {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths} == before


@pytest.mark.parametrize('missing', ['FTSIZE', 'STSR', 'STSI', 'all'])
def test_missing_extraction_parameters_preserve_full_acquisition_axis(missing):
    header = _headers(1)
    for key in ['FTSIZE', 'STSR', 'STSI'] if missing == 'all' else [missing]:
        del header['procs'][key]
    before = deepcopy(header)
    actual = bruker.guess_udic(header, np.zeros(8), strip_fake=True, pdata=False)
    assert actual[0]['size'] == 8
    assert actual[0]['sw'] == 800.
    assert actual[0]['obs'] == 400.
    assert actual[0]['car'] == 976.5625
    expected = np.array([(1376.5625 - 100 * point) / 400 for point in range(8)])
    np.testing.assert_array_equal(fileiobase.uc_from_udic(actual).ppm_scale(), expected)
    assert header == before
