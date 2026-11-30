"""Missing FnMODE uses MC2: Bruker Processing Reference, entry MC2.

https://nmr.chem.ucsb.edu/docs/Bruker_NMR_Manuals/processing-reference_v007.pdf
These are metadata tests, not native indirect phase-order qualification.
"""
from copy import deepcopy
import warnings

import numpy as np
import pytest

from nmrglue.fileio import bruker


MODES = ['magnitude', 'magnitude', 'tppi', 'states', 'states-tppi', 'echo-antiecho']


def _headers(ndim, mode):
    result = {
        'acqus': {'SFO1': 400., 'O1': 0., 'SW_h': 8000., 'NUC1': '1H', 'AQ_mod': 3},
        'procs': {'SF': 400., 'SW_p': 6000., 'OFFSET': 12.},
    }
    for order in range(1, ndim):
        result[f'acqu{order + 1}s'] = {'SFO1': 100., 'O1': 0., 'SW': 20., 'NUC1': '13C'}
        result[f'proc{order + 1}s'] = {
            'SF': 100., 'SW_p': 1800., 'OFFSET': 120., 'MC2': (mode + order - 1) % 6,
        }
    return result


@pytest.mark.parametrize('ndim', [2, 3, 4])
@pytest.mark.parametrize('pdata', [None, False, True])
@pytest.mark.parametrize('mode', range(6))
def test_absent_fnmode_uses_per_axis_mc2_without_failed_metadata_warning(ndim, pdata, mode):
    header = _headers(ndim, mode)
    before = deepcopy(header)
    data = np.zeros((8,) * ndim, dtype='complex64')
    data.setflags(write=False)
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        actual = bruker.guess_udic(header, data, pdata=pdata)
    for axis in range(ndim - 1):
        mc2 = (mode + ndim - axis - 2) % 6
        assert actual[axis]['encoding'] == MODES[mc2]
        assert actual[axis]['complex'] is (mc2 > 1)
        assert actual[axis]['sw'] == (1800. if pdata is True else 2000.)
        assert actual[axis]['car'] == (11100. if pdata is True else 0.)
        assert actual[axis]['size'] == 8
    assert actual[ndim - 1]['complex'] is True
    assert header == before


@pytest.mark.parametrize('ndim', [2, 3, 4])
@pytest.mark.parametrize('pdata', [None, False, True])
def test_missing_both_modes_records_unknown_encoding_without_aborting_axis(ndim, pdata):
    header = _headers(ndim, 0)
    for name, entry in header.items():
        if name.startswith('proc'):
            entry.pop('MC2', None)
    before = deepcopy(header)
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        actual = bruker.guess_udic(header, np.zeros((8,) * ndim), pdata=pdata)
    for axis in range(ndim - 1):
        assert actual[axis]['encoding'] == 'undefined'
    assert header == before


@pytest.mark.parametrize('missing_order', [1, 2])
@pytest.mark.parametrize('pdata', [None, False, True])
def test_mixed_explicit_and_absent_modes_keep_independent_axis_precedence(missing_order, pdata):
    header = _headers(3, 0)
    for order in [1, 2]:
        header[f'proc{order + 1}s']['MC2'] = 0
        if order != missing_order:
            header[f'acqu{order + 1}s']['FnMODE'] = 6
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        actual = bruker.guess_udic(header, np.zeros((8, 8, 8)), pdata=pdata)
    for axis in [0, 1]:
        missing = 2 - axis == missing_order
        assert actual[axis]['encoding'] == ('magnitude' if missing else 'echo-antiecho')
        assert actual[axis]['complex'] is (not missing)
