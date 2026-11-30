"""Unquoted table headers must reject unrepresentable names before opening."""

from contextlib import nullcontext

import numpy as np
import pytest

from nmrglue.fileio import pipe, table


INVALID = ['', 'A B', ' A', 'A\tB', 'A\nB', 'A\rB', 'A\u00a0B', 'A\u2003B']
CASES = [('glue', 0), ('glue', 1), ('glue', 3), ('pipe', 1), ('pipe', 3)]


def records(names, rows):
    dtype = np.dtype({'names': names, 'formats': ['i4', 'f8']})
    result = np.empty(rows, dtype=dtype)
    result[names[0]] = np.arange(rows) + 11
    result[names[1]] = np.arange(rows) / 8 - 0.5
    return result


def write(api, path, data, overwrite=False):
    if api == 'glue':
        table.write(path, ['# original\n'], data, overwrite=overwrite)
    else:
        pipe.write_table(path, ['REMARK original\n'], ['%d', '%.17e'], data,
                         overwrite=overwrite)


@pytest.mark.parametrize('invalid', INVALID)
@pytest.mark.parametrize('position', [0, 1])
@pytest.mark.parametrize('existing', [False, True])
@pytest.mark.parametrize('api,rows', CASES)
def test_invalid_names_rejected_before_destination_open(tmp_path, invalid, position, existing, api, rows):
    names = ['INDEX', 'VALUE']
    names[position] = invalid
    data = records(names, rows)
    original = data.copy()
    path = tmp_path / 'output.tab'
    sentinel = b'preserve existing destination\n'
    if existing:
        path.write_bytes(sentinel)
    with pytest.raises(ValueError, match='column names'):
        write(api, path, data, overwrite=existing)
    if existing:
        assert path.read_bytes() == sentinel
    else:
        assert not path.exists()
    assert data.dtype == original.dtype
    for name in data.dtype.names:
        np.testing.assert_array_equal(data[name], original[name])


@pytest.mark.parametrize('names', [('INDEX', 'VALUE'), ('α', 'étiquette'), ('A_B', 'file_')])
@pytest.mark.parametrize('api,rows', CASES)
def test_token_names_keep_their_existing_roundtrip(tmp_path, names, api, rows):
    data = records(names, rows)
    path = tmp_path / 'valid.tab'
    write(api, path, data)
    with pytest.warns(UserWarning, match='Empty input file') if not rows else nullcontext():
        result = (table.read(path) if api == 'glue' else pipe.read_table(path))[-1]
    assert result.dtype.names == data.dtype.names
    np.testing.assert_array_equal(result, data)
