"""Python 2.7 harness for the installed TopSpin Jython (no GUI session)."""
import json
import os
import sys

source, cpython, work = sys.argv[1:]
messages = []
namespace = {'__name__': 'xcpy_under_test'}
execfile(source, namespace)
namespace['MSG'] = messages.append
namespace['INPUT_DIALOG'] = lambda *args, **kwargs: None
namespace['CURDATA'] = lambda: ['sample with spaces', '12', '3', work]
assert namespace['check_jython']()
assert namespace['read_cfg'](os.path.join(work, 'absent.cfg')) == ('', [''])
assert namespace['show_config'](os.path.join(work, 'absent.cfg')) is None

script = os.path.join(work, 'echo args.py')
with open(script, 'w') as stream:
    stream.write('import json, sys\nprint(json.dumps(sys.argv[1:]))\n')
namespace['verify_completion'](namespace['run'](cpython, script))
assert json.loads(messages[-1]) == [os.path.join(work, 'sample with spaces'), '12', '3']
namespace['verify_completion'](namespace['run'](cpython, script, False))
assert json.loads(messages[-1]) == []

marker = os.path.join(work, 'dry-run-marker')
with open(script, 'w') as stream:
    stream.write('open(%r, "w").write("executed")\n' % marker)
assert namespace['run'](cpython, script, False, False, True) is None
assert not os.path.exists(marker)

with open(script, 'w') as stream:
    stream.write('import sys\nprint("child failed")\nsys.exit(7)\n')
namespace['verify_completion'](namespace['run'](cpython, script, False))
assert 'exit status 7' in messages[-1] and 'child failed' in messages[-1]

config = os.path.join(work, 'xcpy.cfg')
namespace['INPUT_DIALOG'] = lambda **kwargs: [cpython, work]
namespace['write_cfg'](config)
assert namespace['read_cfg'](config) == (cpython, [work])
namespace['INPUT_DIALOG'] = lambda **kwargs: None
namespace['write_cfg'](config, config)
assert namespace['read_cfg'](config) == (cpython, [work])

config_dir = os.path.join(work, 'exp', 'stan', 'nmr', 'py', 'user')
os.makedirs(config_dir)
with open(os.path.join(config_dir, 'xcpy.cfg'), 'w') as stream:
    stream.write('[xcpy]\ncpython = %s\nscripts_location = %s\n' % (cpython, work))
with open(script, 'w') as stream:
    stream.write('print("named script ran")\n')
namespace['topspin_location'] = lambda: work
namespace['INPUT_DIALOG'] = lambda *args: [script]
original_argv = sys.argv[:]
sys.argv = ['xcpy', '--name', '--no-args']
try:
    namespace['main']()
finally:
    sys.argv = original_argv
assert messages[-1].strip() == 'named script ran'
print('JYTHON_XCPY_OK: config, cancellation, arguments, dry-run, subprocess output, exit status, named script')
print(sys.version)
