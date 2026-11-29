nmrglue.leastsqbound
====================

.. automodule:: nmrglue.analysis.leastsqbound

This module is imported as nmrglue.leastsqbound and can be called as such.


Interior numerical covariance
-----------------------------

For successful fits with bounds and no supplied Jacobian, the full-output
calculation evaluates a three-point Jacobian in physical parameter coordinates.
This avoids cancellation near zero in the transformed coordinates used by
MINPACK. The fitted parameters and convergence status are unchanged.
Covariance remains unavailable at a bound or for a numerically rank-deficient
physical Jacobian.

The additional residual evaluations (up to twice the number of parameters)
are included in ``nfev`` and occur after the solver's ``maxfev`` budget.
The residual must be smooth and accurate at the finite-difference step scale;
use ``epsfcn`` to describe function errors or supply ``Dfun`` when appropriate.
This is a local linear approximation, not a confidence interval accounting
for active constraints.

``fjac`` stores the new triangular factor column-wise, ``ipvt`` its column
permutation and ``qtf`` the corresponding projection of the final residual.
The remaining ``fjac`` entries are zero. Code reading undocumented MINPACK
Householder vectors must instead compute its own Jacobian/factorization.
Analytic-Jacobian fits, unsuccessful fits and fits without actual bounds retain
their existing solver-output behavior.

The calculation uses SciPy's bound-aware three-point difference scheme and
pivoted QR decomposition (see :func:`scipy.optimize.least_squares` and
:func:`scipy.linalg.qr`). It inverts the resulting normal matrix; multiply
by the residual variance to estimate the parameter covariance.

Developer Functions
-------------------

.. autofunction:: leastsqbound
