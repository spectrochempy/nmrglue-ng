"""Python 2.7 control script executed by xpy inside a running TopSpin."""
import json
import os
import sys
import traceback

source, cpython, work = sys.argv[1:4]
result_file = os.path.join(work, 'topspin-result.json')
result = {}
try:
    namespace = dict(globals())
    namespace['__name__'] = 'xcpy_under_test'
    execfile(source, namespace)
    result['host_guard'] = namespace['check_jython']()
    result['installation'] = str(namespace['topspin_location']())
    result['jython'] = str(sys.version)
    RE(['sample with spaces', '1', '1', work], 'n')
    current = namespace['current_data']()
    expected = [os.path.join(work, 'sample with spaces'), '1', '1']
    assert list(current) == expected, repr(current)
    result['current_data'] = [str(value) for value in current]
    messages = []
    namespace['MSG'] = messages.append
    script = os.path.join(work, 'echo args.py')
    with open(script, 'w') as stream:
        stream.write('import json, sys\nprint(json.dumps(sys.argv[1:]))\n')
    namespace['verify_completion'](namespace['run'](cpython, script))
    assert json.loads(messages[-1]) == expected, repr(messages)
    result['arguments'] = True
    namespace['verify_completion'](namespace['run'](cpython, script, False))
    assert json.loads(messages[-1]) == []
    result['no_args'] = True
    assert namespace['run'](cpython, script, dry=True) is None
    assert 'echo args.py' in messages[-1]
    result['dry_run'] = True
    config_dir = os.path.join(work, 'exp', 'stan', 'nmr', 'py', 'user')
    os.makedirs(config_dir)
    config = os.path.join(config_dir, 'xcpy.cfg')
    namespace['INPUT_DIALOG'] = lambda **kwargs: [cpython, work]
    namespace['write_cfg'](config)
    assert namespace['read_cfg'](config) == (cpython, [work])
    result['configuration'] = True
    namespace['topspin_location'] = lambda: work
    original_argv = sys.argv[:]
    try:
        sys.argv = ['xcpy', 'echo args.py']
        namespace['main']()
        assert json.loads(messages[-1]) == expected
        result['search'] = True
        namespace['INPUT_DIALOG'] = lambda *args: [script]
        sys.argv = ['xcpy', '--name', '--no-args']
        namespace['main']()
        assert json.loads(messages[-1]) == []
        result['named_script'] = True
        namespace['INPUT_DIALOG'] = lambda *args: None
        namespace['main']()
        result['cancellation'] = True
    finally:
        sys.argv = original_argv
    with open(script, 'w') as stream:
        stream.write('import sys\nprint("child failed")\nsys.exit(7)\n')
    namespace['verify_completion'](namespace['run'](cpython, script, False))
    assert 'exit status 7' in messages[-1] and 'child failed' in messages[-1]
    result['child_failure'] = True
    result['ok'] = True
except:
    result['ok'] = False
    result['error'] = traceback.format_exc()
with open(result_file, 'w') as output:
    json.dump(result, output, indent=2)
