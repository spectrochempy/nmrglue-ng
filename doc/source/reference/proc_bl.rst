.. _proc_bl:

nmrglue.proc_bl
===============

.. automodule:: nmrglue.process.proc_bl

This module is imported as nmrglue.proc_bl and can be called as such.

``med`` promotes integer and boolean matrices to floating point before
subtracting each trace's baseline, matching 1D arithmetic. Those input arrays
are preserved; floating-point matrices retain their in-place behavior.
Constant-trace controls qualify dtype and convolution arithmetic, rather than
general equivalence with the Friedrichs algorithm or NMRPipe MED.

User Functions
--------------

.. autosummary::
    :toctree: generated/

    base
    cbf
    cbf_explicit
    med
    baseline_corrector
    sol_general
    sol_boxcar
    sol_sine
    sol_sine2
    sol_gaussian

Developer Functions
-------------------

.. autosummary::
    :toctree: generated/

    calc_bl_linear
    calc_bl_med
