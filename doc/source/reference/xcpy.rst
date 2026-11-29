nmrglue.util.xcpy
=================

For new scripts on recent TopSpin installations with the Bruker Python API,
prefer the vendor-supplied ``xpy3`` launcher. See
:doc:`../tutorials/topspin-python` for setup and practical Python 3 examples.
The ``xcpy`` bridge remains supported for existing scripts and installations
that need its argument-based interface; it is not deprecated.

``xcpy`` launches an external CPython script from the Jython interpreter in
Bruker TopSpin. It passes the current dataset directory, EXPNO and PROCNO as
three command-line arguments, unless ``--no-args`` is selected. The external
script can import nmrglue and other packages installed in its own environment;
these packages do not need to run under Jython.

The bridge must remain compatible with Python 2.7 syntax, used by TopSpin's
Jython. It is separate from TopSpin's native Python 3 command ``xpy3``.
The original bridge and demonstration are described in
`upstream PR #103 <https://github.com/jjhelmus/nmrglue/pull/103>`_.

Installation and first check
----------------------------

1. Copy or symlink ``nmrglue/util/xcpy.py`` to
   ``<topspin_location>/exp/stan/nmr/py/user/xcpy.py``.
2. Put ``nmrglue/util/xcpy_test.py`` in a directory for your external scripts.
3. In TopSpin, enter ``xcpy -s``. Set **CPython Executable** to the absolute
   path of your environment's Python executable, and **CPython Scripts
   Location** to the scripts directory. Enter one directory per line; the
   first matching script takes priority. Cancelling leaves the configuration
   unchanged.
4. Enter ``xcpy --dry-run xcpy_test`` to inspect the command, then
   ``xcpy xcpy_test`` to run it. With a dataset open, the output reports its
   directory, EXPNO and PROCNO. ``xcpy --no-args xcpy_test`` checks execution
   without a dataset argument.

The settings are stored in ``xcpy.cfg`` alongside the installed bridge. For
example, the equivalent manually written configuration is::

   [xcpy]
   cpython = /home/user/nmr-env/bin/python
   scripts_location = /home/user/nmr-scripts,/home/user/other-scripts

Use full paths, without shell quotes or ``~`` expansion. A named script may
contain spaces; it is passed as a single subprocess argument. The executable
check is a basic path/name check, not an environment or dependency check.
The external script's output is shown in a TopSpin message. A nonzero exit
status is reported as a failure, including any captured output.

Options
-------

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Command
     - Behavior
   * - ``xcpy`` or ``xcpy -h`` / ``--help``
     - Show help.
   * - ``xcpy -s`` / ``--settings``
     - Create or edit the configuration.
   * - ``xcpy -c`` / ``--config``
     - Display the configuration.
   * - ``xcpy -n`` / ``--name``
     - Choose a script by its full path in a dialog, then execute it.
   * - ``xcpy -d SCRIPT`` / ``--dry-run SCRIPT``
     - Display the command without launching a subprocess.
   * - ``xcpy --no-args SCRIPT``
     - Omit dataset arguments; useful when no dataset is open.
   * - ``xcpy --use-shell SCRIPT``
     - Enable the legacy shell option. Shell behavior is platform dependent;
       use only trusted scripts and arguments. Normal TopSpin invocation
       disables the shell.

For script lookup, place the script name last. The ``.py`` suffix is optional.

Validation
----------

The automated checks distinguish three scopes:

* Autonomous tests simulate TopSpin functions and dialogs and test configuration,
  lookup, cancellation and command handling. They also launch a real CPython
  child process. They do not validate TopSpin itself.
* An opt-in external-software test runs the bridge with the Jython runtime
  shipped in ``TOPSPIN_HOME``. It checks Python 2.7 compatibility and actual
  subprocess execution without a TopSpin GUI session.
* A second opt-in test uses a running TopSpin API and its ``xpy`` command. It
  checks host functions, actual ``CURDATA`` values and CPython execution on a
  temporary copy of the installed Cyclosporine example. Configuration is
  written only under the test directory; the installed example is checked
  for changes. Message and input dialogs are simulated, so their visual
  appearance still requires a manual check.

See :doc:`../contribute/index` and ``CONTRIBUTING.md`` for test commands.
These external tests have been exercised with TopSpin 4.5.0 / Jython 2.7.2
on Linux; they do not establish compatibility with every TopSpin version or
Windows shell behavior.
