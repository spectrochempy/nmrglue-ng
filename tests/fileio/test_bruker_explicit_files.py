"""Explicit raw-writer file lists select status files and their companions."""

from copy import deepcopy
import struct

import numpy as np
import pytest

from nmrglue.fileio import bruker


def _headers(big=False, isfloat=False):
    params = {
        'acqus': {'AQ_mod': 0, 'TD': 256, 'BYTORDA': int(big),
                  'DTYPA': 2 if isfloat else 0},
        'acqu2s': {'TD': 3},
        'procs': {'SI': 256, 'BYTORDP': int(big), 'DTYPP': 2 if isfloat else 0,
                  'NC_proc': 0},
        'proc2s': {'SI': 3},
    }
    return {name: {'_coreheader': [f'##TITLE= synthetic {name}'],
                   '_comments': [], **values} for name, values in params.items()}


def _parameter_text(name, header):
    # Independent literal JCAMP records, restricted here to integer parameters.
    values = ''.join(f'##${key}= {value}\n' for key, value in
                     sorted(header.items()) if not key.startswith('_'))
    return f'##TITLE= synthetic {name}\n' + values + '##END='


SELECTIONS = [None, [], ['acqus'], ('acqu2s', 'acqus')]
PROC_SELECTIONS = [None, [], ['procs'], ('proc2s', 'procs')]


@pytest.mark.parametrize('acqus_files', SELECTIONS)
@pytest.mark.parametrize('procs_files', PROC_SELECTIONS)
@pytest.mark.parametrize('pdata_folder', [False, 3])
@pytest.mark.parametrize('big,isfloat', [(False, False), (True, True)])
def test_explicit_lists_write_only_selected_families_and_exact_samples(
        tmp_path, acqus_files, procs_files, pdata_folder, big, isfloat):
    header = _headers(big, isfloat)
    original_header = deepcopy(header)
    original_acqus = deepcopy(acqus_files)
    original_procs = deepcopy(procs_files)
    data = np.arange(768).reshape(3, 256) - 300
    if isfloat:
        data = data / 8
    original = data.copy()
    data.setflags(write=False)
    raw = struct.pack(('>' if big else '<') + ('d' if isfloat else 'i') * 768,
                      *(data.flat if isfloat else map(int, data.flat)))
    output = tmp_path / 'first'
    output.mkdir()
    (output / 'keep.txt').write_text('unrelated')
    kwargs = dict(acqus_files=acqus_files, procs_files=procs_files,
                  write_prog=False, write_procs=True, pdata_folder=pdata_folder)
    bruker.write(str(output), header, data, **kwargs)
    selected_acqus = ['acqus', 'acqu2s'] if acqus_files is None else acqus_files
    selected_procs = ['procs', 'proc2s'] if procs_files is None else procs_files
    expected = {'ser', 'keep.txt'}
    for family, prefix in [(selected_acqus, ''),
                           (selected_procs, '' if pdata_folder is False else 'pdata/3/')]:
        for name in family:
            for filename in [name, name[:-1]]:
                relative = prefix + filename
                expected.add(relative)
                assert (output / relative).read_text() == _parameter_text(name, header[name])
                assert bruker.read_jcamp(output / relative) == header[name]
    assert {p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file()} == expected
    assert (output / 'keep.txt').read_text() == 'unrelated'
    assert (output / 'ser').read_bytes() == raw
    _, result = bruker.read_binary(output / 'ser', data.shape, cplex=False,
                                   big=big, isfloat=isfloat)
    np.testing.assert_array_equal(result, data)
    second = tmp_path / 'second'
    bruker.write(str(second), header, result, **kwargs)
    assert (second / 'ser').read_bytes() == raw
    _, reopened = bruker.read_binary(second / 'ser', data.shape, cplex=False,
                                     big=big, isfloat=isfloat)
    np.testing.assert_array_equal(reopened, data)
    assert header == original_header
    assert acqus_files == original_acqus
    assert procs_files == original_procs
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize('disabled', ['acquisition', 'processing', 'both'])
def test_disabled_family_does_not_require_its_selected_keys(tmp_path, disabled):
    header = _headers()
    disable_acq = disabled in ['acquisition', 'both']
    disable_proc = disabled in ['processing', 'both']
    data = np.tile(np.array([3, -7, 11, 2], dtype='int32'), 192).reshape(3, 256)
    bruker.write(str(tmp_path), header, data, write_prog=False,
                 write_acqus=not disable_acq, write_procs=not disable_proc,
                 acqus_files=['missing'] if disable_acq else ['acqus'],
                 procs_files=['missing'] if disable_proc else ['procs'])
    assert (tmp_path / 'ser').read_bytes() == struct.pack('<768i', *([3, -7, 11, 2] * 192))
    expected = {'ser'}
    if not disable_acq:
        expected.update(['acqus', 'acqu'])
    if not disable_proc:
        expected.update(['procs', 'proc'])
    assert {p.name for p in tmp_path.iterdir()} == expected


@pytest.mark.parametrize('selected', ['acqus', 'acqu2s', 'procs', 'proc2s'])
def test_explicit_selection_overwrites_only_selected_pairs(tmp_path, selected):
    header = _headers()
    filenames = [name for status in header for name in [status, status[:-1]]]
    for filename in filenames:
        (tmp_path / filename).write_text('preserve ' + filename)
    acq = [selected] if selected.startswith('acqu') else []
    proc = [selected] if selected.startswith('proc') else []
    bruker.write(str(tmp_path), header, np.tile(np.array([1, -2], dtype='int32'), 384).reshape(3, 256),
                 acqus_files=acq, procs_files=proc, write_procs=True,
                 write_prog=False, overwrite=True)
    for filename in filenames:
        expected = (_parameter_text(selected, header[selected])
                    if filename in [selected, selected[:-1]] else 'preserve ' + filename)
        assert (tmp_path / filename).read_text() == expected
