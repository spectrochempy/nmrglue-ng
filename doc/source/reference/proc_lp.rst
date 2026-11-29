.. _proc_lp:

nmrglue.proc_lp
===============

.. automodule:: nmrglue.process.proc_lp

Use ``ng.proc_lp.lp()`` to extrapolate a trace or each row of a 2D
array, ``lp2d()`` for two-dimensional extrapolation, and
``lp_model()`` to estimate signal parameters from a trace.
``cadzow()`` denoises a trace or each row of a 2D array.

LP2D point stabilization
------------------------

With ``fix_points=True``, LP2D compares each predicted modulus ``r`` with
``A``, the largest acquired modulus. If ``r > A``, it replaces that modulus
by ``A**2/r`` while retaining the predicted phase (or sign for real data).
This is the historical positive-real reciprocal reduction extended consistently
to negative and complex signals. The acquired points are unchanged.
The implementation applies two successive real scale factors ``A/r``. It
avoids both explicitly squaring the signal scale and dividing a complex value
by a tiny real modulus (which can overflow an intermediate reciprocal).
Subnormal outputs retain only their representable precision; tests use an
absolute error budget based on the dtype's smallest subnormal spacing and
normal machine precision, as described by :class:`numpy.finfo`. This does
not guarantee exact phase or relative accuracy at the smallest representable
values, nor prevent overflow in the prediction recurrence itself.

The calculation is invariant under a global phase rotation of the input:
changing the global phase does not change which predictions are stabilized.
Set ``fix_points=False`` to retain the raw recurrence. Earlier versions compared
signed/complex values directly and could leave excessive negative predictions
unchanged or modify their phase. Results can therefore change for those inputs.

This convention belongs to this implementation of the Zhu--Bax recurrence.
It does not establish equivalence with native NMRPipe LP2D, whose parameters
and algorithm are not replicated here (see :func:`nmrglue.process.pipe_proc.lp2d`).
The documented magnitude-reduction contract is also present in the
`historical nmrglue API <https://nmrglue.readthedocs.io/en/latest/reference/generated/nmrglue.process.pipe_proc.lp2d.html>`_.

User Functions
--------------

.. autosummary::
    :toctree: generated/

    lp
    lp_svd
    lp_qr
    lp_cho
    lp_tls
    lp2d
    cadzow
    lp_model



Developer Functions
-------------------

.. _notes:

See :ref:`developer-linear-prediction-notes` for algorithm references and
validation guidance for the helpers below.

.. autosummary::
    :toctree: generated/

    lp_1d
    extrapolate_2d
    make_lp2d_Dd
    cadzow_single
    root2damp
    root2freq
    cof2amp
    cof2phase
    make_D
    make_little_d
    make_Dd
    make_mirror
    find_lpc
    find_lpc_svd
    pinv_diagsvd
    find_lpc_qr
    find_lpc_cholesky
    find_lpc_tls
    find_lpc_fb
    find_lpc_bf
    find_lproots_hsvd
    find_roots
    find_coeff
    reverse_filter
    fix_roots
    extrapolate
