"""Exercise Make-to-Sphinx argv and clean using only test-owned files."""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

import pytest

pytestmark = pytest.mark.external_software
MAKEFILE = Path(__file__).resolve().parents[2] / 'doc' / 'Makefile'
TARGETS = ['html', 'html-fast', 'html-rtd', 'html-rtd-en', 'dirhtml', 'singlehtml',
           'pickle', 'json', 'htmlhelp', 'qthelp', 'devhelp', 'epub', 'latex',
           'latexpdf', 'text', 'man', 'changes', 'linkcheck', 'doctest']


def make_command(tmp_path):
    if os.name != 'posix':
        pytest.skip('POSIX shell is required for documentation Makefile integration tests')
    make = shutil.which('make')
    if make is None:
        pytest.skip('GNU make is required for documentation recipe integration tests')
    return [make, '-f', str(MAKEFILE), '-C', str(tmp_path)]


@pytest.mark.parametrize('builddir', ['build', 'build with spaces', 'parent space/build dir'])
@pytest.mark.parametrize('target', TARGETS)
def test_sphinx_receives_single_build_paths(tmp_path, target, builddir):
    log = tmp_path / 'argv.json'
    stub = tmp_path / 'sphinx recorder.py'
    stub.write_text(
        'import json, os, sys\n'
        'from pathlib import Path\n'
        'Path(os.environ["DOC_MAKE_ARGV_LOG"]).write_text(json.dumps(sys.argv[1:]))\n'
        'output = Path(sys.argv[-1])\n'
        'output.mkdir(parents=True, exist_ok=True)\n'
        'if sys.argv[2] == "latex":\n'
        '    (output / "Makefile").write_text("all-pdf:\\n\\t@echo compiled > compiled.ok\\n")\n',
        encoding='utf-8',
    )
    command = [*make_command(tmp_path), target, 'BUILDDIR=' + builddir,
               'SPHINXBUILD=' + shlex.join([sys.executable, str(stub)]),
               'SPHINXOPTS=-W --keep-going', 'PAPER=a4']
    result = subprocess.run(command, env={**os.environ, 'DOC_MAKE_ARGV_LOG': str(log)},
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    args = json.loads(log.read_text())
    builder = {'html-fast': 'html', 'html-rtd': 'html', 'html-rtd-en': 'html',
               'latexpdf': 'latex'}.get(target, target)
    cache = 'doctrees-fast' if target == 'html-fast' else (
        'doctrees-rtd-en' if target in ('html-rtd', 'html-rtd-en') else 'doctrees')
    assert args[:2] == ['-b', builder]
    assert args[args.index('-d') + 1] == str(Path(builddir) / cache)
    assert args[-2:] == ['source', str(Path(builddir) / builder)]
    assert '-W' in args and '--keep-going' in args
    assert 'latex_paper_size=a4' in args
    if target == 'latexpdf':
        assert (tmp_path / builddir / 'latex' / 'compiled.ok').read_text().strip() == 'compiled'


def test_clean_preserves_other_test_owned_directories(tmp_path):
    build = tmp_path / 'build with spaces'
    build.mkdir()
    generated = build / 'generated.html'
    generated.write_text('disposable output')
    hidden = build / '.keep'
    hidden.write_text('existing clean excludes hidden files')
    siblings = [tmp_path / name for name in ('build', 'with', 'spaces')]
    for sibling in siblings:
        sibling.mkdir()
        (sibling / 'sentinel').write_text('must survive')
    result = subprocess.run([*make_command(tmp_path), 'clean', 'BUILDDIR=build with spaces'],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert not generated.exists()
    assert hidden.read_text() == 'existing clean excludes hidden files'
    for sibling in siblings:
        assert (sibling / 'sentinel').read_text() == 'must survive'
