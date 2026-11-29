"""Autonomous tests: TopSpin dialogs and current-data state are simulated."""
import importlib.util
import io
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


SOURCE = Path(__file__).resolve().parents[2] / 'nmrglue' / 'util' / 'xcpy.py'


@pytest.fixture
def bridge(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location('tested_xcpy', SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.messages = []
    module.MSG = module.messages.append
    module.INPUT_DIALOG = lambda *args, **kwargs: None
    module.CURDATA = lambda: ['sample', '12', '3', str(tmp_path)]
    module.sys = SimpleNamespace(argv=['xcpy'], getBaseProperties=lambda: {
        'XWINNMRHOME': str(tmp_path)})
    return module


@pytest.fixture
def configured(bridge, tmp_path):
    config = tmp_path / 'exp/stan/nmr/py/user/xcpy.cfg'
    config.parent.mkdir(parents=True)
    scripts = tmp_path / 'scripts with spaces'
    scripts.mkdir()
    config.write_text('[xcpy]\ncpython = {}\nscripts_location = {}\n'.format(
        sys.executable, scripts))
    return bridge, config, scripts


@pytest.mark.parametrize('missing', ['MSG', 'INPUT_DIALOG', 'CURDATA'])
def test_host_guard(bridge, missing):
    assert bridge.check_jython() is True
    delattr(bridge, missing)
    with pytest.raises(Exception, match='Jython from within TopSpin'):
        bridge.check_jython()


@pytest.mark.parametrize('generation', ['modern', 'registry', 'environ'])
def test_topspin_location(bridge, generation):
    attrs = {'getBaseProperties': lambda: {'XWINNMRHOME': '/modern'}}
    if generation != 'modern':
        attrs = {'registry': {'XWINNMRHOME': '/registry'}}
    if generation == 'environ':
        attrs = {'registry': {}, 'getEnviron': lambda: {'XWINNMRHOME': '/environ'}}
    bridge.sys = SimpleNamespace(**attrs)
    assert bridge.topspin_location() == '/' + generation


@pytest.mark.parametrize('content, expected', [
    ('', ('', [''])),
    ('[other]\nx = y\n', ('', [''])),
    ('[xcpy]\ncpython = python\n', ('python', [''])),
    ('[xcpy]\nscripts_location = /one,/two\n', ('', ['/one', '/two'])),
])
def test_incomplete_config(bridge, tmp_path, content, expected):
    config = tmp_path / 'test.cfg'
    config.write_text(content)
    assert bridge.read_cfg(str(config), check_python=False) == expected
    assert bridge.read_cfg(str(tmp_path / 'absent.cfg')) == ('', [''])


def test_config_verifies_python(configured):
    bridge, config, scripts = configured
    assert bridge.read_cfg(str(config)) == (sys.executable, [str(scripts)])
    config.write_text('[xcpy]\ncpython = /absent/python\n')
    with pytest.raises(OSError, match='does not seem to exist'):
        bridge.read_cfg(str(config))


@pytest.mark.parametrize('answer', [None, ['', '/scripts'], ['python', '']])
def test_cancel_or_empty_settings(bridge, tmp_path, answer):
    target = tmp_path / 'xcpy.cfg'
    bridge.INPUT_DIALOG = lambda **kwargs: answer
    bridge.write_cfg(str(target))
    assert not target.exists()


def test_write_and_edit_config(bridge, tmp_path):
    target = tmp_path / 'xcpy.cfg'
    target.write_text('[xcpy]\ncpython = /absent/python\nscripts_location = /old\n')
    dialogs = []
    def dialog(**kwargs):
        dialogs.append(kwargs)
        return [sys.executable, '/one\n/two']
    bridge.INPUT_DIALOG = dialog
    bridge.write_cfg(str(target), str(target))
    assert dialogs[0]['values'] == ['/absent/python', '/old']
    assert bridge.read_cfg(str(target)) == (sys.executable, ['/one', '/two'])
    assert any('likely incorrect' in message for message in bridge.messages)
    assert 'Written Configuration' in bridge.messages[-1]


def test_new_config(bridge, tmp_path):
    target = tmp_path / 'xcpy.cfg'
    bridge.INPUT_DIALOG = lambda **kwargs: [sys.executable, '/scripts']
    bridge.write_cfg(str(target))
    assert bridge.read_cfg(str(target)) == (sys.executable, ['/scripts'])


def test_show_config_and_missing_file(bridge, tmp_path):
    target = tmp_path / 'xcpy.cfg'
    assert bridge.show_config(str(target)) is None
    assert 'not found' in bridge.messages[-1]
    bridge.messages.clear()
    assert bridge.show_config(str(target), printing=False) is None
    assert bridge.messages == []
    target.write_text('[xcpy]\n')
    assert bridge.show_config(str(target)) == '[xcpy]\n'
    assert bridge.messages == ['[xcpy]\n']
    assert bridge.show_config(str(target), printing=False) == '[xcpy]\n'
    assert bridge.messages == ['[xcpy]\n']


def test_exists(bridge, tmp_path):
    assert bridge.exists(str(tmp_path)) is True
    assert bridge.exists(str(tmp_path / 'absent')) is False
    with pytest.raises(Exception, match='not found'):
        bridge.exists(str(tmp_path / 'absent'), raise_error=True)


def test_show_config_preserves_other_io_errors(bridge):
    def inaccessible(*args):
        raise IOError(13, 'Permission denied')
    bridge.open = inaccessible
    with pytest.raises(IOError, match='Permission denied'):
        bridge.show_config('/inaccessible/xcpy.cfg')


def test_current_data(bridge, tmp_path):
    assert bridge.current_data() == [str(tmp_path / 'sample'), '12', '3']
    bridge.CURDATA = lambda: None
    assert bridge.current_data() == []
    assert 'No data folder' in bridge.messages[-1]


@pytest.mark.parametrize('answer, expected', [
    (None, None), ([], None), ([''], None), (['/path/script.py'], '/path/script.py')])
def test_script_dialog(bridge, answer, expected):
    bridge.INPUT_DIALOG = lambda *args: answer
    assert bridge.get_scriptname() == expected


@pytest.mark.parametrize('dry', [True, False])
@pytest.mark.parametrize('pass_folder', [True, False])
def test_run_arguments(bridge, tmp_path, dry, pass_folder):
    calls = []
    process = SimpleNamespace(stdin=io.StringIO())
    bridge.Popen = lambda args, **kwargs: calls.append((args, kwargs)) or process
    result = bridge.run('/usr/bin/python', '/script.py', pass_folder, False, dry)
    expected = ['/usr/bin/python', '/script.py']
    if pass_folder:
        expected += [str(tmp_path / 'sample'), '12', '3']
    if dry:
        assert result is None and calls == []
        assert ' '.join(expected) in bridge.messages[-1]
    else:
        assert result is process and process.stdin.closed
        assert calls[0][0] == expected
        assert calls[0][1]['universal_newlines'] is True
        assert calls[0][1]['shell'] is False


@pytest.mark.parametrize('output, code, expected', [
    ('', 0, 'Script executed to completion'),
    ('hello\n', 0, 'hello\n'),
    ('failure\n', 7, 'Script failed with exit status 7\nfailure\n'),
    ('', 9, 'Script failed with exit status 9\n')])
def test_completion(bridge, output, code, expected):
    bridge.verify_completion(SimpleNamespace(stdout=io.StringIO(output), wait=lambda: code))
    assert bridge.messages == [expected]
    bridge.verify_completion(None)
    assert bridge.messages == [expected]


def test_real_cpython_subprocess(bridge, tmp_path):
    script = tmp_path / 'echo args.py'
    script.write_text('import sys\nprint(repr(sys.argv[1:]))\n')
    bridge.verify_completion(bridge.run(sys.executable, str(script)))
    assert repr([str(tmp_path / 'sample'), '12', '3']) in bridge.messages[-1]


@pytest.mark.parametrize('name, valid', [('python3', True), ('Python.exe', True), ('not-python', False)])
def test_verify_python(bridge, tmp_path, name, valid):
    executable = tmp_path / name
    executable.touch()
    if valid:
        bridge.verify_python(str(executable))
    else:
        with pytest.raises(OSError, match='valid python file'):
            bridge.verify_python(str(executable))


@pytest.mark.parametrize('args', [[], ['-h'], ['--help', 'ignored']])
def test_help_does_not_mutate_argv(bridge, args):
    bridge.sys.argv += args
    before = bridge.sys.argv[:]
    bridge.main()
    assert bridge.sys.argv == before
    assert bridge.messages[-1] == bridge.__doc__


def test_main_first_configuration(bridge, tmp_path):
    calls = []
    bridge.write_cfg = lambda path: calls.append(path)
    bridge.sys.argv += ['demo']
    bridge.main()
    assert calls == [str(tmp_path / 'exp/stan/nmr/py/user/xcpy.cfg')]


@pytest.mark.parametrize('args', [['-c'], ['--config'], ['-s'], ['--settings', 'ignored']])
def test_main_config_options(configured, args):
    bridge, config, scripts = configured
    calls = []
    bridge.write_cfg = lambda *paths: calls.append(paths)
    bridge.sys.argv += args
    bridge.main()
    if args[0] in ('-c', '--config'):
        assert bridge.messages == [config.read_text()]
    else:
        assert calls == [(str(config), str(config))]


@pytest.mark.parametrize('name', ['demo', 'demo.py'])
@pytest.mark.parametrize('flags', [[], ['--no-args'], ['--dry-run'], ['-d'], ['--use-shell']])
def test_main_search_and_flags(configured, name, flags):
    bridge, config, scripts = configured
    script = scripts / 'demo.py'
    script.touch()
    calls = []
    bridge.run = lambda *args: calls.append(args)
    bridge.sys.argv += flags + [name]
    bridge.main()
    assert calls == [(sys.executable, str(script), '--no-args' not in flags,
                      '--use-shell' in flags, any(f in flags for f in ('-d', '--dry-run'))) ]


def test_search_priority(configured, tmp_path):
    bridge, config, scripts = configured
    second = tmp_path / 'second'
    second.mkdir()
    (second / 'demo.py').touch()
    config.write_text('[xcpy]\ncpython = {}\nscripts_location = {},{}\n'.format(
        sys.executable, scripts, second))
    calls = []
    bridge.run = lambda *args: calls.append(args)
    bridge.sys.argv += ['demo']
    bridge.main()
    assert calls[0][1] == str(second / 'demo.py')
    (scripts / 'demo.py').touch()
    bridge.main()
    assert calls[1][1] == str(scripts / 'demo.py')


@pytest.mark.parametrize('option', ['-n', '--name'])
def test_main_named_script(configured, option):
    bridge, config, scripts = configured
    script = scripts / 'selected.py'
    script.write_text('print("named script ran")\n')
    bridge.INPUT_DIALOG = lambda *args: [str(script)]
    bridge.sys.argv += [option, '--no-args']
    bridge.main()
    assert bridge.messages[-1] == 'named script ran\n'


def test_main_cancel_named_script(configured):
    bridge, config, scripts = configured
    bridge.sys.argv += ['-n']
    bridge.main()
    assert bridge.messages == []


def test_main_missing_script(configured):
    bridge, config, scripts = configured
    bridge.sys.argv += ['absent']
    with pytest.raises(Exception, match='not found in the following folders'):
        bridge.main()


def test_main_missing_python(configured):
    bridge, config, scripts = configured
    config.write_text('[xcpy]\nscripts_location = /scripts\n')
    bridge.sys.argv += ['demo']
    with pytest.raises(ValueError, match='CPython executable is missing'):
        bridge.main()


@pytest.mark.parametrize('platform, expected', [('posix', False), ('nt', True)])
def test_default_shell_choice(bridge, platform, expected):
    calls = []
    bridge.os = SimpleNamespace(name=platform)
    process = SimpleNamespace(stdin=io.StringIO())
    bridge.Popen = lambda *args, **kwargs: calls.append(kwargs) or process
    bridge.run('python', 'script.py', pass_current_folder=False)
    assert calls[0]['shell'] is expected


@pytest.mark.parametrize('args, text', [
    ([], 'No directory is currently open'),
    (['/dataset', '12', '3'], 'EXPNO 12 is currently open at PROCNO 3')])
def test_example_script(monkeypatch, capsys, args, text):
    import runpy
    monkeypatch.setattr(sys, 'argv', ['xcpy_test.py'] + args)
    runpy.run_path(str(SOURCE.with_name('xcpy_test.py')), run_name='__main__')
    assert text in capsys.readouterr().out


def test_direct_execution_requires_topspin():
    import runpy
    with pytest.raises(Exception, match='Jython from within TopSpin'):
        runpy.run_path(str(SOURCE), run_name='__main__')
