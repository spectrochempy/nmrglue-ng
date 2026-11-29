"""Constrained multivariate least-squares optimization"""

import warnings

from numpy import array, asarray, take, eye, triu, transpose, dot
from numpy import empty_like, sqrt, cos, sin, arcsin, inf, finfo, maximum, minimum
from numpy import abs as absolute, atleast_2d
from numpy.linalg import inv, LinAlgError

try:
    from scipy.optimize.minpack import _check_func
except ImportError:
    from scipy.optimize._minpack_py import _check_func

from scipy.optimize import _minpack, leastsq
from scipy.optimize._numdiff import approx_derivative
from scipy.linalg import qr


def _internal2external_grad(xi, bounds):
    """
    Calculate the internal (unconstrained) to external (constrained)
    parameter gradients.
    """
    grad = empty_like(xi)
    for i, (v, bound) in enumerate(zip(xi, bounds)):
        lower, upper = bound
        if lower is None and upper is None:  # No constraints
            grad[i] = 1.0
        elif upper is None:     # only lower bound
            grad[i] = v / sqrt(v * v + 1.)
        elif lower is None:     # only upper bound
            grad[i] = -v / sqrt(v * v + 1.)
        else:   # lower and upper bounds
            grad[i] = (upper - lower) * cos(v) / 2.
    return grad


def _at_bound(xi, xe, bounds):
    """Detect transformation endpoints before external reconstruction rounding."""
    for internal, value, (lower, upper) in zip(xi, xe, bounds):
        if ((lower is not None and value <= lower) or
                (upper is not None and value >= upper)):
            return True
        if lower is not None and upper is not None:
            fraction = (sin(internal) + 1.) / 2.
            if fraction in (0., 1.):
                return True
        elif (lower is not None or upper is not None) and sqrt(internal * internal + 1.) == 1.:
            return True
    return False


def _internal2external_func(bounds):
    """
    Make a function which converts between internal (unconstrained) and
    external (constrained) parameters.
    """
    ls = [_internal2external_lambda(b) for b in bounds]

    def convert_i2e(xi):
        xe = empty_like(xi)
        xe[:] = [l(p) for l, p in zip(ls, xi)]
        return xe

    return convert_i2e


def _internal2external_lambda(bound):
    """
    Make a lambda function which converts a single internal (unconstrained)
    parameter to a external (constrained) parameter.
    """
    lower, upper = bound

    if lower is None and upper is None:  # no constraints
        return lambda x: x
    elif upper is None:     # only lower bound
        return lambda x: lower - 1. + sqrt(x * x + 1.)
    elif lower is None:     # only upper bound
        return lambda x: upper + 1. - sqrt(x * x + 1.)
    else:
        return lambda x: lower + ((upper - lower) / 2.) * (sin(x) + 1.)


def _external2internal_func(bounds):
    """
    Make a function which converts between external (constrained) and
    internal (unconstrained) parameters.
    """
    ls = [_external2internal_lambda(b) for b in bounds]

    def convert_e2i(xe):
        xi = empty_like(xe)
        xi[:] = [l(p) for l, p in zip(ls, xe)]
        return xi

    return convert_e2i


def _external2internal_lambda(bound):
    """
    Make a lambda function which converts an single external (constrained)
    parameter to a internal (unconstrained) parameter.
    """
    lower, upper = bound

    if lower is None and upper is None:  # no constraints
        return lambda x: x
    elif upper is None:     # only lower bound
        return lambda x: sqrt((x - lower + 1.) ** 2 - 1)
    elif lower is None:     # only upper bound
        return lambda x: sqrt((upper - x + 1.) ** 2 - 1)
    else:
        return lambda x: arcsin((2. * (x - lower) / (upper - lower)) - 1.)


def leastsqbound(func, x0, args=(), bounds=None, Dfun=None, full_output=0,
                 col_deriv=0, ftol=1.49012e-8, xtol=1.49012e-8,
                 gtol=0.0, maxfev=0, epsfcn=0.0, factor=100, diag=None):
    """
    Bounded minimization of the sum of squares of a set of equations.

    ::

        x = arg min(sum(func(y)**2,axis=0))
                 y

    Parameters
    ----------
    func : callable
        should take at least one (possibly length N vector) argument and
        returns M floating point numbers.
    x0 : ndarray
        The starting estimate for the minimization.
    args : tuple
        Any extra arguments to func are placed in this tuple.
    bounds : list
        ``(min, max)`` pairs for each element in ``x``, defining
        the bounds on that parameter. Use None for one of ``min`` or
        ``max`` when there is no bound in that direction.
    Dfun : callable
        A function or method to compute the Jacobian of func with derivatives
        across the rows. If this is None, the Jacobian will be estimated.
    full_output : bool
        non-zero to return all optional outputs.
    col_deriv : bool
        non-zero to specify that the Jacobian function computes derivatives
        down the columns (faster, because there is no transpose operation).
    ftol : float
        Relative error desired in the sum of squares.
    xtol : float
        Relative error desired in the approximate solution.
    gtol : float
        Orthogonality desired between the function vector and the columns of
        the Jacobian.
    maxfev : int
        The maximum number of solver calls to the function. If zero, then 100*(N+1) is
        the maximum where N is the number of elements in x0.
    epsfcn : float
        A suitable step length for the forward-difference approximation of the
        Jacobian (for Dfun=None). If epsfcn is less than the machine precision,
        it is assumed that the relative errors in the functions are of the
        order of the machine precision.
    factor : float
        A parameter determining the initial step bound
        (``factor * || diag * x||``). Should be in interval ``(0.1, 100)``.
    diag : sequence
        N positive entries that serve as a scale factors for the variables.

    Returns
    -------
    x : ndarray
        The solution (or the result of the last iteration for an unsuccessful
        call).
    cov_x : ndarray
        Uses the fjac and ipvt optional outputs to construct an
        estimate of the jacobian around the solution.  ``None`` if a
        singular matrix encountered (indicates very flat curvature in
        some direction).  This matrix must be multiplied by the
        residual variance to get the covariance of the
        parameter estimates -- see curve_fit.
    infodict : dict
        a dictionary of optional outputs with the key s::

            - 'nfev' : the number of function calls
            - 'fvec' : the function evaluated at the output
            - 'fjac' : A permutation of the R matrix of a QR
                     factorization of the final approximate
                     Jacobian matrix, stored column wise.
                     Together with ipvt, the covariance of the
                     estimate can be approximated.
            - 'ipvt' : an integer array of length N which defines
                     a permutation matrix, p, such that
                     fjac*p = q*r, where r is upper triangular
                     with diagonal elements of nonincreasing
                     magnitude. Column j of p is column ipvt(j)
                     of the identity matrix.
            - 'qtf'  : the vector (transpose(q) * fvec).

    mesg : str
        A string message giving information about the cause of failure.
    ier : int
        An integer flag.  If it is equal to 1, 2, 3 or 4, the solution was
        found.  Otherwise, the solution was not found. In either case, the
        optional output variable 'mesg' gives more information.

    Notes
    -----
    "leastsq" is a wrapper around MINPACK's lmdif and lmder algorithms.

    cov_x is a Jacobian approximation to the Hessian of the least squares
    objective function.
    This approximation assumes that the objective function is based on the
    difference between some observed target data (ydata) and a (non-linear)
    function of the parameters `f(xdata, params)` ::

           func(params) = ydata - f(xdata, params)

    so that the objective function is ::

           min   sum((ydata - f(xdata, params))**2, axis=0)
         params

    Constraints on the parameters are enforced using an internal parameter list
    with appropriate transformations such that these internal parameters can be
    optimized without constraints. The transformation between a given internal
    parameter, p_i, and a external parameter, p_e, are as follows:

    With ``min`` and ``max`` bounds defined ::

        p_i = arcsin((2 * (p_e - min) / (max - min)) - 1.)
        p_e = min + ((max - min) / 2.) * (sin(p_i) + 1.)

    With only ``max`` defined ::

        p_i = sqrt((max - p_e + 1.)**2 - 1.)
        p_e = max + 1. - sqrt(p_i**2 + 1.)

    With only ``min`` defined ::

        p_i = sqrt((p_e - min + 1.)**2 - 1.)
        p_e = min - 1. + sqrt(p_i**2 + 1.)

    These transformations are used in the MINUIT package, and described in
    detail in the section 1.3.1 of the MINUIT User's Guide.

    Covariance is unavailable when a fitted parameter reaches a bound.
    The bound transformation is singular there, so its floating-point
    derivative must not be used to infer external parameter uncertainty.
    Endpoints are detected before rounding in external reconstruction.
    In this case cov_x is None and fjac remains in internal coordinates.

    For successful interior fits without Dfun and with at least one bound,
    covariance is recomputed from a three-point numerical Jacobian in external
    coordinates. Steps respect the bounds and use epsfcn (at least machine
    precision) to the power 1/3, scaled by the external parameter magnitude
    and capped by the bound interval width. This avoids loss of precision
    when internal parameters approach zero. It assumes a smooth residual
    function accurate at that step scale; supply Dfun for a known Jacobian.
    Numerically rank-deficient Jacobians yield cov_x=None.

    This calculation leaves the fitted parameters and solver status unchanged.
    It adds up to 2*N residual evaluations after the solver, included in nfev
    but outside maxfev. The reported fjac triangular block, ipvt and qtf are
    rebuilt from the external Jacobian. Unused fjac entries are zero; they
    should not be interpreted as MINPACK Householder vectors. Analytic-Dfun
    and unsuccessful fits retain the existing transformed solver outputs.

    To Do
    -----
    Currently the ``factor`` and ``diag`` parameters scale the
    internal parameter list, but should scale the external parameter list.

    Outside the numerical interior covariance calculation described above,
    qtf still reflects the internal solver factorization.

    References
    ----------
    * F. James and M. Winkler. MINUIT User's Guide, July 16, 2004.

    """
    # use leastsq if no bounds are present
    if bounds is None:
        return leastsq(func, x0, args, Dfun, full_output, col_deriv,
                       ftol, xtol, gtol, maxfev, epsfcn, factor, diag)

    # create function which convert between internal and external parameters
    i2e = _internal2external_func(bounds)
    e2i = _external2internal_func(bounds)

    x0 = array(x0, ndmin=1)
    i0 = e2i(x0)
    n = len(x0)
    if len(bounds) != n:
        raise ValueError('length of x0 != length of bounds')
    if not isinstance(args, tuple):
        args = (args,)
    m = _check_func('leastsq', 'func', func, x0, args, n)[0][0]
    if n > m:
        raise TypeError(f'Improper input: N={n} must not exceed M={m}')

    # define a wrapped func which accept internal parameters, converts them
    # to external parameters and calls func
    def wfunc(x, *args):
        return func(i2e(x), *args)

    if Dfun is None:
        if (maxfev == 0):
            maxfev = 200 * (n + 1)
        retval = _minpack._lmdif(wfunc, i0, args, full_output, ftol, xtol,
                                 gtol, maxfev, epsfcn, factor, diag)
    else:
        if col_deriv:
            _check_func('leastsq', 'Dfun', Dfun, x0, args, n, (n, m))
        else:
            _check_func('leastsq', 'Dfun', Dfun, x0, args, n, (m, n))
        if (maxfev == 0):
            maxfev = 100 * (n + 1)

        def wDfun(x, *args):  # wrapped Dfun
            grad = _internal2external_grad(x, bounds)
            if col_deriv:
                grad = grad[:, None]
            return asarray(Dfun(i2e(x), *args)) * grad

        retval = _minpack._lmder(
            wfunc, wDfun, i0, args, full_output, col_deriv, ftol, xtol, gtol,
            maxfev, factor, diag)

    errors = {0: ["Improper input parameters.", TypeError],
              1: ["Both actual and predicted relative reductions "
                  "in the sum of squares\n  are at most %f" % ftol, None],
              2: ["The relative error between two consecutive "
                  "iterates is at most %f" % xtol, None],
              3: ["Both actual and predicted relative reductions in "
                  "the sum of squares\n  are at most %f and the "
                  "relative error between two consecutive "
                  "iterates is at \n  most %f" % (ftol, xtol), None],
              4: ["The cosine of the angle between func(x) and any "
                  "column of the\n  Jacobian is at most %f in "
                  "absolute value" % gtol, None],
              5: ["Number of calls to function has reached "
                  "maxfev = %d." % maxfev, ValueError],
              6: ["ftol=%f is too small, no further reduction in the sum "
                  "of squares\n  is possible.""" % ftol, ValueError],
              7: ["xtol=%f is too small, no further improvement in the "
                  "approximate\n  solution is possible." % xtol, ValueError],
              8: ["gtol=%f is too small, func(x) is orthogonal to the "
                  "columns of\n  the Jacobian to machine "
                  "precision." % gtol, ValueError],
              'unknown': ["Unknown error.", TypeError]}

    info = retval[-1]    # The FORTRAN return value

    if (info not in [1, 2, 3, 4] and not full_output):
        if info in [5, 6, 7, 8]:
            warnings.warn(errors[info][0], RuntimeWarning)
        else:
            try:
                raise errors[info][1](errors[info][0])
            except KeyError:
                raise errors['unknown'][1](errors['unknown'][0])

    mesg = errors[info][0]
    x = i2e(retval[0])  # internal params to external params

    if full_output:
        # convert fjac from internal params to external
        grad = _internal2external_grad(retval[0], bounds)
        pivots = retval[1]['ipvt'].copy()
        if pivots.min() == 1:
            pivots -= 1
        cov_x = None
        at_bound = _at_bound(retval[0], x, bounds)
        can_transform = not at_bound and (grad != 0).all()
        if can_transform:
            r = triu(transpose(retval[1]['fjac'])[:n, :]) / take(grad, pivots)
            for column in range(n):
                retval[1]['fjac'][column, :column + 1] = r[:column + 1, column]
        if (info in [1, 2, 3, 4] and can_transform and Dfun is None
                and any(lower is not None or upper is not None for lower, upper in bounds)):
            lower = array([-inf if lo is None else lo for lo, hi in bounds])
            upper = array([inf if hi is None else hi for lo, hi in bounds])
            scale = minimum(maximum(1., absolute(x)), upper - lower)
            step = scale * max(epsfcn, finfo(float).eps)**(1./3.)
            evaluations = 0

            def covariance_func(parameters, *arguments):
                nonlocal evaluations
                evaluations += 1
                return func(parameters, *arguments)

            jacobian = approx_derivative(
                covariance_func, x, method='3-point', abs_step=step,
                f0=retval[1]['fvec'], bounds=(lower, upper), args=args)
            q, r, new_pivots = qr(atleast_2d(jacobian), mode='economic', pivoting=True)
            origin = retval[1]['ipvt'].min()
            retval[1]['ipvt'] = new_pivots + origin
            pivots = new_pivots
            retval[1]['fjac'] = retval[1]['fjac'] * 0.
            retval[1]['fjac'][:, :n] = r.T
            retval[1]['qtf'] = dot(q.T, retval[1]['fvec'])
            retval[1]['nfev'] += evaluations
            can_transform = (absolute(r.diagonal()) >
                             finfo(float).eps * max(m, n) * absolute(r[0, 0])).all()
        if info in [1, 2, 3, 4] and can_transform:
            perm = take(eye(n), pivots, 0)
            R = dot(r, perm)
            try:
                inverse_R = inv(R)
                cov_x = dot(inverse_R, transpose(inverse_R))
            except (LinAlgError, ValueError):
                pass
        return (x, cov_x) + retval[1:-1] + (mesg, info)
    else:
        return (x, info)
