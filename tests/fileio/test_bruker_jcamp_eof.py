"""A truncated Bruker parameter must stop at EOF rather than loop."""

import hashlib
import io
import subprocess
import sys

import pytest

from nmrglue.fileio import bruker


class EofGuard(io.StringIO):
    def __init__(self, text):
        super().__init__(text, newline=None)
        self.eof_reads = 0

    def readline(self, *args):
        line = super().readline(*args)
        if line == "":
            self.eof_reads += 1
            if self.eof_reads > 1:
                raise AssertionError("parser retried after EOF")
        return line


@pytest.mark.parametrize("header,tail", [
    ("<unfinished", ""), ("<first", "second\n"), ("<first", "\n\n"),
    ("(0..0)", ""), ("(0..2) 1", "2\n"), ("(0..2)", "\n1\n2\n"),
])
@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_direct_truncated_parameter_stops_on_first_eof(header, tail, newline):
    stream = EofGuard(tail.replace("\n", newline))
    with pytest.raises(ValueError, match="end of file"):
        bruker.parse_jcamp_line("##$BROKEN= " + header, stream)
    assert stream.eof_reads == 1


@pytest.mark.parametrize("header,tail,expected", [
    ("<simple>", "", "simple"),
    ("<first", "second>\n", "first\nsecond"),
    ("<first", "\nsecond>\n", "first\n\nsecond"),
    ("(0..2) 1 2 3", "", [1, 2, 3]),
    ("(0..2)", "1\n\n2 3\n", [1, 2, 3]),
    ("(0..-1)", "", []), ("1e3", "", 1000.0), ("yes", "", True),
])
@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_direct_complete_parameters_keep_values(header, tail, expected, newline):
    stream = EofGuard(tail.replace("\n", newline))
    assert bruker.parse_jcamp_line("##$GOOD= " + header, stream) == ("GOOD", expected)
    assert stream.eof_reads == 0


@pytest.mark.parametrize("broken", ["<unfinished", "(0..2)\n1 2"])
@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_public_reader_warns_and_keeps_completed_parameters(tmp_path, broken, newline):
    path = tmp_path / "acqus"
    path.write_bytes(("##TITLE=synthetic\n##$GOOD= 12\n##$BROKEN= " + broken)
                     .replace("\n", newline).encode("ascii"))
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    code = """
import sys
import warnings
from nmrglue.fileio import bruker
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter('always')
    result = bruker.read_jcamp(sys.argv[1])
assert result == {'_coreheader': ['##TITLE=synthetic'], '_comments': [], 'GOOD': 12}, result
assert len(caught) == 1, caught
assert 'Unable to correctly parse line: ##$BROKEN=' in str(caught[0].message)
"""
    child = subprocess.run([sys.executable, "-c", code, str(path)],
                           capture_output=True, text=True, timeout=20)
    assert child.returncode == 0, child.stdout + child.stderr
    assert hashlib.sha256(path.read_bytes()).hexdigest() == checksum
