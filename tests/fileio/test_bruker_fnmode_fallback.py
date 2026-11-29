"""Bruker Acquisition Reference H9775SA3_2_003, pp21–22 and43:
MC2 supplies the indirect mode when acquisition FnMODE is undefined.
https://chemistry.beloit.edu/classes/instruments/Manuals/Bruker_acquisition-reference%202017.pdf
Synthetic metadata contracts do not qualify native phase ordering.
"""
from copy import deepcopy

import numpy as np
import pytest

from nmrglue.fileio import bruker


ENCODINGS = ['magnitude', 'magnitude', 'tppi', 'states', 'states-tppi', 'echo-antiecho']


def _headers(ndim, fnmode, mc2):
    result = {
        'acqus': {'SFO1': 400., 'O1': 0., 'SW_h': 8000., 'NUC1': '1H', 'AQ_mod': 3},
        'procs': {'SF': 400., 'SW_p': 6000., 'OFFSET': 12., 'MC2': mc2},
    }
    for order in range(1, ndim):
        result[f'acqu{order + 1}s'] = {
            'SFO1': 100., 'O1': 0., 'SW': 20., 'NUC1': '13C', 'FnMODE': fnmode,
        }
        result[f'proc{order + 1}s'] = {
            'SF': 100., 'SW_p': 1800., 'OFFSET': 120., 'MC2': (mc2 + order - 1) % 6,
        }
    return result


@pytest.mark.parametrize('ndim', [2, 3, 4])
@pytest.mark.parametrize('pdata', [None, False, True])
@pytest.mark.parametrize('mc2', range(6))
def test_undefined_fnmode_uses_matching_axis_processing_mode(ndim, pdata, mc2):
    header = _headers(ndim, 0, mc2)
    before = deepcopy(header)
    data = np.zeros((8,) * ndim, dtype='complex64')
    data.setflags(write=False)
    actual = bruker.guess_udic(header, data, pdata=pdata)
    for axis in range(ndim - 1):
        mode = (mc2 + ndim - axis - 2) % 6
        assert actual[axis]['encoding'] == ENCODINGS[mode]
        assert actual[axis]['complex'] is (mode > 1)
        assert actual[axis]['size'] == 8
        assert actual[axis]['obs'] == 100.
        assert actual[axis]['sw'] == (1800. if pdata is True else 2000.)
        assert actual[axis]['car'] == (11100. if pdata is True else 0.)
    assert actual[ndim - 1]['complex'] is True
    assert header == before


@pytest.mark.parametrize('ndim', [2, 3, 4])
@pytest.mark.parametrize('pdata', [None, False, True])
@pytest.mark.parametrize('fnmode', range(1, 7))
def test_explicit_fnmode_keeps_priority_over_conflicting_mc2(ndim, pdata, fnmode):
    header = _headers(ndim, fnmode, (fnmode + 2) % 6)
    before = deepcopy(header)
    actual = bruker.guess_udic(header, np.zeros((8,) * ndim), pdata=pdata)
    for axis in range(ndim - 1):
        assert actual[axis]['encoding'] == ENCODINGS[fnmode - 1]
        assert actual[axis]['complex'] is (fnmode > 2)
    assert header == before


@pytest.mark.parametrize('ndim', [2, 3, 4])
@pytest.mark.parametrize('pdata', [None, False, True])
@pytest.mark.parametrize('mc2', [None, -1, 6])
def test_undefined_fnmode_without_defined_mc2_stays_unknown(ndim, pdata, mc2):
    header = _headers(ndim, 0, 0)
    for name, entry in header.items():
        if name.startswith('proc') and name != 'procs':
            if mc2 is None:
                del entry['MC2']
            else:
                entry['MC2'] = mc2
    before = deepcopy(header)
    actual = bruker.guess_udic(header, np.zeros((8,) * ndim), pdata=pdata)
    for axis in range(ndim - 1):
        assert actual[axis]['encoding'] == 'undefined'
    assert header == before


@pytest.mark.parametrize('mc2', [0, 3, 5])
@pytest.mark.parametrize('pdata', [None, False, True])
def test_processing_mc2_does_not_change_direct_acquisition_complexity(mc2, pdata):
    header = _headers(1, 0, mc2)
    actual = bruker.guess_udic(header, np.zeros(8, dtype='complex64'), pdata=pdata)
    assert actual[0]['complex'] is True
