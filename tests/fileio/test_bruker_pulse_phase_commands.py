"""Parse phase-table identifiers and trailing text without executing a program."""

import struct
import warnings

import numpy as np
import pytest

from nmrglue import interop
from nmrglue.fileio import bruker


@pytest.mark.parametrize('command', ['ip0', 'dp0', 'ip2', 'dp2', 'ip31', 'dp31'])
@pytest.mark.parametrize('separator', [' ', '\t', ' \t '])
@pytest.mark.parametrize('extra', ['', '(p2)'])
@pytest.mark.parametrize('label', ['', '7 '])
def test_phase_commands_keep_identifier_and_extra(tmp_path, command, separator, extra, label):
    text = '; synthetic parser input\n' + label + 'd1' + separator + command
    if extra:
        text += separator + extra
    text += ' ; ignored comment\nlo to 0 times 2\n'
    source = tmp_path / 'pulseprogram'
    source.write_text(text, encoding='ascii')
    before = source.read_bytes()
    actual = bruker.read_pprog(source)
    expected = {'var': {}, 'incr': [[]], 'loop': [2],
                'phase': [[int(command[2:])]], 'ph_extra': [[extra]]}
    assert actual == expected
    output = tmp_path / 'roundtrip'
    bruker.write_pprog(output, actual)
    assert bruker.read_pprog(output) == expected
    assert source.read_bytes() == before


@pytest.mark.parametrize('command', ['ip2', 'dp2'])
@pytest.mark.parametrize('parse', [False, True])
@pytest.mark.parametrize('newline', ['\n', '\r\n', '\r'])
def test_ser_storage_retains_valid_phase_program(tmp_path, command, parse, newline):
    (tmp_path / 'acqus').write_text(
        '##TITLE= synthetic\n##$TD= 4\n##$BYTORDA= 0\n##$DTYPA= 0\n##END=\n',
        encoding='ascii')
    program = ('d1 ' + command + ' (p2)\nlo to 0 times 2\n').replace('\n', newline).encode('ascii')
    (tmp_path / 'pulseprogram').write_bytes(program)
    samples = struct.pack('<1024i', *range(1024))
    (tmp_path / 'ser').write_bytes(samples)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        actual = interop.read_bruker_ser_storage(tmp_path, read_pulseprogram=parse)
    assert not caught
    assert actual.metadata['pulseprogram_raw'] == program
    if parse:
        assert actual.metadata['pprog'] == {
            'var': {}, 'incr': [[]], 'loop': [2], 'phase': [[2]], 'ph_extra': [['(p2)']]}
    else:
        assert 'pprog' not in actual.metadata
    assert actual.data.shape == (4, 256)
    assert actual.data.tolist() == [list(range(i, i + 256)) for i in range(0, 1024, 256)]
    assert not actual.data.flags.writeable
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


@pytest.mark.parametrize('reader', [bruker.read, bruker.read_lowmem])
@pytest.mark.parametrize('command', ['ip2', 'dp2'])
def test_high_level_readers_keep_phase_metadata_and_samples(tmp_path, reader, command):
    (tmp_path / 'acqus').write_text(
        '##TITLE= synthetic\n##$TD= 4\n##$BYTORDA= 0\n##$DTYPA= 0\n'
        '##$AQ_mod= 3\n##$PARMODE= 1\n##END=\n', encoding='ascii')
    (tmp_path / 'pulseprogram').write_text(
        'd1 ' + command + ' (p2)\nlo to 0 times 2\n', encoding='ascii')
    (tmp_path / 'ser').write_bytes(struct.pack('<1024i', *range(1024)))
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        metadata, data = reader(tmp_path, read_procs=False, shape=(4, 128), cplex=True)
    assert not caught
    assert metadata['pprog']['phase'] == [[2]]
    assert metadata['pprog']['ph_extra'] == [['(p2)']]
    expected = np.array([complex(i, i + 1) for i in range(0, 1024, 2)]).reshape(4, 128)
    np.testing.assert_array_equal(data[:], expected)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before
