"""Comparison contracts with independently chosen values and tolerances."""
from copy import deepcopy

import numpy as np
import pytest

from nmrglue.util import misc


@pytest.mark.parametrize('left, right, kwargs, expected', [
    ([1., 2.], [1., 2.], {}, True),
    ([0.], [.125], {'atol': .125, 'rtol': 0}, True),
    ([0.], [.25], {'atol': .125, 'rtol': 0}, False),
    ([8.], [9.], {'atol': 0, 'rtol': .125}, True),
    ([8.], [10.], {'atol': 0, 'rtol': .125}, False),
    ([1.+2.j], [1.+2.125j], {'atol': .125, 'rtol': 0}, True),
    ([], [], {}, True),
    ([np.nan], [np.nan], {}, False),
    ([np.inf], [np.inf], {}, True),
    ([np.inf], [-np.inf], {}, False),
])
def test_data_values(left, right, kwargs, expected):
    assert misc.isdatasimilar(np.array(left), np.array(right), **kwargs) == expected


@pytest.mark.parametrize('verbose', [True, False])
def test_data_dtype_shape_and_diagnostics(capsys, verbose):
    assert misc.isdatasimilar(np.array([1], dtype='i4'),
                             np.array([1], dtype='f8'), verb=verbose) is False
    assert misc.isdatasimilar(np.array([[1., 2.]]), np.array([1., 2.]),
                             verb=verbose) is False
    assert misc.isdatasimilar(np.array([0.]), np.array([5.]), verb=verbose) is False
    output = capsys.readouterr().out
    if verbose:
        assert all(text in output for text in (
            'Dtypes do not match', 'Shapes do not match', 'Data does not match'))
    else:
        assert output == ''


def test_nonbroadcastable_shape_current_limitation():
    with pytest.raises(ValueError):
        misc.isdatasimilar(np.zeros(2), np.zeros(3))


@pytest.mark.parametrize('left, right, dtol, expected', [
    (1, 1., 1, False), (1., 1.125, .125, True), (1., 1.25, .125, False),
    (1, 2, 0, False), ('H1', 'H1', 0, True), ('H1', 'C13', 0, False),
    (None, None, 0, True),
    ({'nested': [1., 2.]}, {'nested': [1.125, 2.]}, .125, True),
    ({'nested': [1., 2.]}, {'nested': [1.25, 2.]}, .125, False),
    ([1, 2], [1, 3], 0, False),
])
@pytest.mark.parametrize('verbose', [True, False])
def test_item_comparison(left, right, dtol, expected, verbose):
    assert misc.isitemsimilar(left, right, dtol=dtol, verb=verbose) is expected


@pytest.mark.parametrize('left, right, expected', [
    (-1., -1.125, True), (-1.125, -1., True),
    (-1., -1.25, False), (-1.25, -1., False),
])
@pytest.mark.parametrize('verbose', [True, False])
def test_negative_float_item_comparison(left, right, expected, verbose):
    assert misc.isitemsimilar(left, right, dtol=.125, verb=verbose) is expected


@pytest.mark.parametrize('left, right, expected', [
    ({}, {}, True), ({'a': 1}, {'a': 1}, True),
    ({'a': 1}, {'a': 1, 'extra': 2}, False),
    ({'a': 1, 'extra': 2}, {'a': 1}, False),
    ({'a': 1}, {'b': 1}, False),
    ({'a': {'b': [1., 2.]}}, {'a': {'b': [1., 2.]}}, True),
])
@pytest.mark.parametrize('verbose', [True, False])
def test_dictionary_comparison(left, right, expected, verbose):
    originals = deepcopy((left, right))
    assert misc.isdicsimilar(left, right, verb=verbose, dtol=0) is expected
    assert (left, right) == originals


@pytest.mark.parametrize('key', ['FDMIN', 'FDMAX', 'FDDISPMIN', 'FDDISPMAX', 'FDSCALEFLAG'])
@pytest.mark.parametrize('missing', [True, False])
def test_pipe_display_opt_in(key, missing):
    left = {'FDF1SW': 2000., key: 1.}
    right = {'FDF1SW': 2000.}
    if not missing:
        right[key] = 200.
    originals = deepcopy((left, right))
    assert misc.isdicsimilar(left, right, dtol=0) is False
    assert misc.isdicsimilar(left, right, dtol=0, ignore_pipe_display=True) is True
    right['FDF1SW'] = 2100.
    assert misc.isdicsimilar(left, right, dtol=0, ignore_pipe_display=True) is False
    right['FDF1SW'] = 2000.
    assert (left, right) == originals


@pytest.mark.parametrize('left, right, expected', [
    ([], [], True), ([1], [], False), ([], [1], False),
    ([1., [2.]], [1.125, [2.]], True),
    ([1., [2.]], [1.25, [2.]], False),
])
@pytest.mark.parametrize('verbose', [True, False])
def test_list_comparison(left, right, expected, verbose):
    assert misc.islistsimilar(left, right, dtol=.125, verb=verbose) is expected


@pytest.mark.parametrize('data_match', [True, False])
@pytest.mark.parametrize('metadata_match', [True, False])
def test_pair_independent_results(data_match, metadata_match):
    left = {'nested': [1.], 'FDMIN': 0.}
    right = {'nested': [1.125 if metadata_match else 1.25], 'FDMIN': 999.}
    originals = deepcopy((left, right))
    data1 = np.array([0., 8.])
    data2 = np.array([.125 if data_match else .25, 9.])
    result = misc.pair_similar(left, data1, right, data2, atol=.125,
                               rtol=.125, dtol=.125, ignore_pipe_display=True)
    assert result == (data_match, metadata_match)
    assert (left, right) == originals
