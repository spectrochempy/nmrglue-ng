"""Opt-in runtime validation, distinct from a test inside the TopSpin GUI."""
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.external_software
def test_installed_topspin_jython(tmp_path):
    installation = os.environ.get('TOPSPIN_HOME')
    if not installation:
        pytest.skip('set TOPSPIN_HOME to run the installed TopSpin Jython')
    home = Path(installation)
    java = home / 'jre/bin' / ('java.exe' if os.name == 'nt' else 'java')
    jar = home / 'classes/lib/jython.jar'
    for path in (java, jar, home / 'jython/Lib'):
        assert path.exists(), 'incomplete TOPSPIN_HOME: {}'.format(path)
    source = Path(__file__).resolve().parents[2] / 'nmrglue/util/xcpy.py'
    harness = Path(__file__).with_name('xcpy_jython_check.py')
    result = subprocess.run([
        str(java), '-Djava.io.tmpdir={}'.format(tmp_path),
        '-Dpython.home={}'.format(home / 'jython'), '-Dpython.cachedir.skip=true',
        '-cp', str(jar), 'org.python.util.jython', '-B',
        str(harness), str(source), sys.executable, str(tmp_path),
    ], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'JYTHON_XCPY_OK:' in result.stdout
    assert '2.7.' in result.stdout
