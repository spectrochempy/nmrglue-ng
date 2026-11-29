"""Opt-in xpy validation against the API of an already running TopSpin."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


@pytest.mark.external_software
def test_running_topspin_host(tmp_path):
    home = os.environ.get('TOPSPIN_HOME')
    api_python = os.environ.get('TOPSPIN_API_PYTHON')
    if not home or not api_python:
        pytest.skip('set TOPSPIN_HOME and TOPSPIN_API_PYTHON for a running TopSpin API')
    source = Path(home) / 'examdata/Cyclosporine/1'
    assert source.is_dir(), 'TopSpin Cyclosporine example is required'
    def hashes():
        return {str(path.relative_to(source)): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in source.rglob('*') if path.is_file()}
    before = hashes()
    copy = tmp_path / 'sample with spaces/1'
    shutil.copytree(source, copy)
    harness = Path(__file__).with_name('xcpy_topspin_check.py')
    bridge = Path(__file__).resolve().parents[2] / 'nmrglue/util/xcpy.py'
    driver = (
        'import sys\nfrom bruker.api.topspin import Topspin\n'
        'top = Topspin()\nprint(top.getVersion(), flush=True)\n'
        'top.executeCommand("xpy", args=sys.argv[1:], wait=True)\n')
    try:
        completed = subprocess.run([
            api_python, '-c', driver, str(harness), str(bridge), sys.executable,
            str(tmp_path),
        ], capture_output=True, text=True, timeout=60)
        assert completed.returncode == 0, completed.stdout + completed.stderr
        report = tmp_path / 'topspin-result.json'
        assert report.is_file(), completed.stdout + completed.stderr
        result = json.loads(report.read_text())
        assert result.get('ok') is True, result
        assert Path(result['installation']).resolve() == Path(home).resolve()
        assert all(result[key] is True for key in (
            'host_guard', 'arguments', 'no_args', 'dry_run', 'configuration',
            'search', 'named_script', 'cancellation', 'child_failure'))
        assert result['current_data'] == [str(tmp_path / 'sample with spaces'), '1', '1']
    finally:
        assert hashes() == before, 'installed TopSpin example changed during validation'
