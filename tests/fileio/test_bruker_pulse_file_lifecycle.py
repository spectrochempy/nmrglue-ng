"""Parser-owned input files must close on normal return and parse errors."""

import builtins
from contextlib import nullcontext

import pytest

from nmrglue.fileio import bruker


CASES = [
    (b'd1 ip2 (p2)\nlo to 0 times 2\n', None),
    (b'd1 dp2 (p2)\nlo to 0 times 2\n', None),
    (b'lo\n', IndexError),
    (b'd1 ipX\n', ValueError),
    (b'd1 dp12*2\n', ValueError),
    (b'd1 idX\n', ValueError),
    (b'\xff\n', UnicodeDecodeError),
]


@pytest.mark.parametrize('payload,error', CASES)
@pytest.mark.parametrize('newline', [b'\n', b'\r\n', b'\r'])
def test_owned_pulseprogram_file_closes_on_every_exit(tmp_path, monkeypatch, payload, error, newline):
    source = tmp_path / 'pulseprogram'
    original = payload.replace(b'\n', newline)
    source.write_bytes(original)
    opened = []

    def tracked_open(path, mode='r', *args, **kwargs):
        kwargs.setdefault('encoding', 'ascii')
        stream = builtins.open(path, mode, *args, **kwargs)
        opened.append(stream)
        return stream

    monkeypatch.setattr(bruker, 'open', tracked_open, raising=False)
    try:
        with pytest.raises(error) if error else nullcontext():
            result = bruker.read_pprog(source)
        assert len(opened) == 1
        assert opened[0].closed
        if error is None:
            assert result == {'var': {}, 'incr': [[]], 'loop': [2],
                              'phase': [[2]], 'ph_extra': [['(p2)']]}
        assert source.read_bytes() == original
    finally:
        for stream in opened:
            stream.close()
