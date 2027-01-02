.. _pipe_proc:

nmrglue.pipe_proc
=================

.. automodule:: nmrglue.process.pipe_proc

This module is imported as nmrglue.pipe_proc and can be called as such.

Apodization
-----------

.. autosummary::
    :toctree: generated/

    apod
    em
    gm
    gmb
    jmod
    sp
    sine
    tm
    tri

Shifts
------

``rs``, ``ls`` and ``cs`` shift by an integer number of samples. Point
counts are truncated toward zero, and ``sw=True`` calibrates the frequency
axis by that same integer displacement. For example, ``2.7`` shifts by two
points and ``0.9`` leaves the samples and calibration unchanged. This preserves
the historical nmrglue sample convention; NMRPipe rounds fractional counts to
the nearest integer. Use ``fsh`` for a fractional Fourier shift.

.. autosummary::
    :toctree: generated/

    rs
    ls
    cs
    fsh

Transforms
----------

.. autosummary::
    :toctree: generated/

    ft
    rft
    ha
    ht

Standard NMR
------------

.. autosummary::
    :toctree: generated/

    di
    ps
    tp
    zf

Baseline
--------

``cbf`` estimates one constant per trace from ``reg`` (a sample slice) or
from the trailing ``last`` percentage. The percentage convention includes
one additional trailing sample, capped at the trace length. For 2D arrays,
``slice`` selects which traces receive the correction; 1D correction applies
to the whole vector.

Use :func:`poly` to fit and subtract a polynomial background on a real
frequency-domain Pipe axis. Supply inclusive one-based regions or exact
one-based nodes, or ask for automatic selection with an odd window length.
Each row of a 2D array is processed independently along the last stored axis.
Use :func:`tp` to select the other axis in real 2D data.

.. code-block:: python

    dic, spectrum = ng.pipe.read("spectrum.ft1")
    dic, corrected = ng.pipe_proc.poly(
        dic, spectrum, degree=2, regions=[(1, 64), (448, 512)],
    )
    ng.pipe.write("corrected.ft1", dic, corrected)

The corrected data are returned as Pipe float32. The call updates the four
extrema fields and the scale flag in the supplied header only after all traces
succeed. For the estimated baseline and the automatic support mask, use
:func:`nmrglue.process.proc_bl.poly_fd` or
:func:`nmrglue.process.proc_bl.poly_fd_auto`.

The exact-node operation was compared with NMRPipe 13.0 POLY using explicit
nodes and zero node width on synthetic 1D and 2D inputs at degrees 0, 1
and 2. The automatic mode uses the nmrglue-ng selector, whose initial
``background_fraction`` and noise settings have their own definitions.
Node averaging, unit strings, partial subtraction and time-domain
correction are outside this API.

``sol`` implements low-pass solvent subtraction with boxcar, sine or squared
sine weights. ``head`` leading points remain unchanged; filtering starts on
the remaining region and uses zero extension at its edges. It updates display
extrema and modifies the supplied array. This covers the implemented low-pass
operation, rather than the full set of NMRPipe SOL modes.

.. autosummary::
    :toctree: generated/

    base
    cbf
    med
    poly
    sol

Utilities
---------

.. autosummary::
    :toctree: generated/

    add
    dx
    ext
    integ
    mc
    mir
    mult
    rev
    set
    shuf
    sign

Misc
----

.. autosummary::
    :toctree: generated/

    coadd
    coad
    dev
    img
    mac
    null
    qart
    qmix
    save
    smo
    zd


Linear Prediction
-----------------

.. autosummary::
    :toctree: generated/

    lp
    lpc
    lp2d

Not Implemented
---------------

.. autosummary::
    :toctree: generated/

    ann
    ebs
    mac
    mem
    ml
    xyz2zyx
    ztp


Smoothing radius domain
-----------------------

``smo`` accepts an integer radius from zero through the last-axis length,
including the historical equal-length case. The interior window spans
``2*n+1`` samples. Its special left-edge normalization is preserved, also
when edge windows overlap; it is not an ordinary clipped moving average.

A larger or negative radius raises ``ValueError`` before processing or
header updates. A non-integer raises ``TypeError``; convert explicitly to
an integer only when that is the intended radius. Oversized radii previously
failed with ``IndexError``. If a clipped mean for an arbitrary non-negative
integer radius is required, use :func:`nmrglue.process.proc_base.smo`, or
:func:`nmrglue.process.proc_base.center` for centering.

This validation defines the Python wrapper's supported domain. It does not
claim that native NMRPipe supports every boundary case: oversized native SMO
windows have been observed to abort. The historical left-edge convention is
retained rather than extrapolating a new averaging rule beyond this domain.


LP2D output trace counts
------------------------

``lp2d`` updates ``FDSLICECOUNT`` to the number of output rows and
``FDSPECNUM`` to the corresponding NMRPipe serialized trace count. When the
current direct dimension is real and the indirect dimension remains complex,
``FDSPECNUM`` is half the stored row count; otherwise it is the row count.
The current direct dimension is resolved through ``FDDIMORDER``, including
transposed layouts. This keeps the output shape consistent on writing and
reading a NMRPipe file. Quadrature flags and dimension ordering are preserved.
Earlier versions retained the input counts after predicting additional rows.


LP2D mixed-quadrature row domain
--------------------------------

When the current direct dimension is real and ``FDQUADFLAG`` indicates
remaining complex data, NMRPipe stores ``FDSPECNUM`` as half the row count.
An odd output row count cannot represent complete real/imaginary row pairs
in this layout. ``lp2d`` now raises ``ValueError`` before either prediction
or header updates when such an output is requested, including transposed
physical-axis layouts.

Choose an even ``ySize`` or keep the default, which doubles the row count.
Earlier versions could return an array that reopened with a flat shape and
a reshape warning. The array-only :func:`nmrglue.process.proc_lp.lp2d` remains
available for numerical arrays without a NMRPipe serialization contract.
Other quadrature layouts retain their existing odd-row behavior. Supply a
header whose quadrature flags describe the input data rather than a blank
header with unspecified quadrature.
