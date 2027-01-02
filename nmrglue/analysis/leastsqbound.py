"""Constrained multivariate least-squares optimization"""

from warnings import warn

from numpy import array, asarray, take, eye, triu, transpose, dot
from numpy import empty_like, sqrt, cos, sin, arcsin, inf, finfo, maximum, minimum
from numpy import abs as absolute, atleast_1d, atleast_2d, nextafter, spacing, zeros_like
from numpy.linalg import inv, LinAlgError

from scipy.optimize import leastsq
from scipy.linalg import norm, qr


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
            if sin(internal) in (-1., 1.):
                return True
        elif (lower is not None or upper is not None) and sqrt(internal * internal + 1.) == 1.:
            return True
    return False


def _near_starting_endpoint(x, x0, bounds, endpoints):
    """Detect possible stagnation without classifying an endpoint as active."""
    for index in endpoints:
        lower, upper = bounds[index]
        if lower is None or upper is None:
            scale = max(1., abs(x0[index]))
        else:
            scale = upper - lower
        if abs(x[index] - x0[index]) <= sqrt(finfo(float).eps) * scale:
            return True
    return False


def _improves(candidate, residual, affected=None):
    """Compare squared norms while allowing for rounding in affected residuals."""
    candidate = asarray(candidate, dtype=float)
    residual = asarray(residual, dtype=float)
    scale = max(absolute(candidate).max(), absolute(residual).max())
    if not (0 < scale < inf):
        return False
    candidate = candidate / scale
    residual = residual / scale
    difference = candidate - residual
    total = candidate + residual
    changed = difference != 0
    if affected is not None:
        changed |= affected
    rounding = 4 * finfo(float).eps * dot(
        absolute(total[changed]), maximum(absolute(candidate[changed]), absolute(residual[changed])),
    )
    return dot(difference, total) < -rounding


def _probe_inward(trial, index, endpoint, bound, i2e, func, args, residual, budget):
    """Leave a trial at its first improving step or restore its endpoint."""
    lower, upper = bound
    side = -1 if endpoint == lower else 1
    limit = upper if side == -1 else lower
    if limit is None:
        limit = -side * inf

    start = trial[index]
    step = finfo(float).eps**(1./8.)
    affected = zeros_like(residual, dtype=bool)
    evaluations = 0
    ascent = False
    while evaluations < budget:
        trial[index] = start + step
        candidate = i2e(trial)
        rounded = side * candidate[index] >= side * endpoint
        if rounded:
            closest = nextafter(endpoint, limit)
            trial[index] = _external2internal_lambda(bound)(closest)
            candidate = i2e(trial)
            if side * candidate[index] >= side * endpoint:
                break

        value = atleast_1d(func(candidate, *args)).copy()
        evaluations += 1
        affected |= value != residual
        if _improves(value, residual, affected):
            return value, evaluations, ascent
        ascent |= _improves(residual, value, affected)
        if rounded:
            break
        step /= 2.
    trial[index] = start
    return None, evaluations, ascent


def _endpoint_trial(xi, xe, x0, i0, bounds, fixed, released, i2e, func, args, residual, budget):
    """Try feasible steps off fixed endpoints and back to released endpoints."""
    trial = xi.copy()
    moved = set()
    restored = set()
    evaluations = 0
    best = residual
    if not (0 < norm(best, check_finite=False) < inf):
        return trial, moved, restored, evaluations

    for index in sorted(released):
        if evaluations >= budget:
            break
        if xe[index] == x0[index]:
            continue
        trial[index] = i0[index]
        value = atleast_1d(func(i2e(trial), *args)).copy()
        evaluations += 1
        restore = _improves(value, best)
        if (not restore and not _improves(best, value)
                and _near_starting_endpoint(xe, x0, bounds, (index,))):
            remaining = budget - evaluations
            inward, probes, ascent = _probe_inward(
                trial, index, x0[index], bounds[index], i2e, func, args, value, remaining,
            )
            evaluations += probes
            restore = inward is None and ascent and probes < remaining
        if restore:
            best = value
            restored.add(index)
        else:
            trial[index] = xi[index]

    for index in fixed:
        if evaluations >= budget:
            break
        value, probes, _ = _probe_inward(
            trial, index, x0[index], bounds[index], i2e, func, args, best, budget - evaluations,
        )
        evaluations += probes
        if value is not None:
            best = value
            moved.add(index)
    return trial, moved, restored, evaluations

def _restart_epsfcn(epsfcn, trial, moved, bounds, i2e):
    """Keep the internal difference step above external reconstruction noise."""
    indices = list(moved)
    values = absolute(i2e(trial)[indices])
    widths = array([
        1. if lower is None or upper is None else upper - lower
        for lower, upper in (bounds[index] for index in indices)
    ])
    resolution = spacing(maximum(values, widths))
    jac = _internal2external_grad(trial, bounds)[indices]
    scale = absolute(trial[indices] * jac)
    nonzero = scale > 0
    if nonzero.any():
        relative_step = 4 * resolution[nonzero] / scale[nonzero]
        return max(epsfcn, min(.5, relative_step.max())**2)
    return epsfcn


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
        return lambda x: lower + (sqrt(x * x + 1.) - 1.)
    elif lower is None:     # only upper bound
        return lambda x: upper - (sqrt(x * x + 1.) - 1.)
    else:
        half_width = (upper - lower) / 2.

        def convert(x):
            fraction = sin(x)
            if fraction <= 0.:
                return lower + half_width * (1. + fraction)
            return upper - half_width * (1. - fraction)

        return convert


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
        half_width = (upper - lower) / 2.

        def convert(x):
            from_lower, from_upper = x - lower, upper - x
            if from_lower <= from_upper:
                return arcsin(from_lower / half_width - 1.)
            return arcsin(1. - from_upper / half_width)

        return convert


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
        The starting estimate for the minimization. For bounded fits, integer,
        boolean and lower-precision floating starting values are converted to
        double precision before applying the bound transformation. If a fit
        stalls at an endpoint,
        the solver can first hold the starting endpoints fixed, then release
        them with feasible steps that lower the residual norm.
        A released endpoint can be restored if it improves the fitted residual.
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
        The residual evaluation budget for the solver, including inward
        probes and any restart. If zero, the budget is 100*(N+1) with Dfun
        and 200*(N+1) otherwise, as in SciPy leastsq.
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

            - 'nfev' : the solver evaluation count, including inward probes,
                       earlier solver runs and any covariance evaluations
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
            - 'qtf'  : the vector (transpose(q) * fvec)
            - 'njev' : when Dfun is supplied, the number of Jacobian
                       evaluations across all solves and final covariance.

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

    Both two-sided transformations are evaluated relative to the nearer bound.

    With only ``max`` defined ::

        p_i = sqrt((max - p_e + 1.)**2 - 1.)
        p_e = max - (sqrt(p_i**2 + 1.) - 1.)

    With only ``min`` defined ::

        p_i = sqrt((p_e - min + 1.)**2 - 1.)
        p_e = min + (sqrt(p_i**2 + 1.) - 1.)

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
    should not be interpreted as MINPACK Householder vectors. Analytic
    fits without a restart and unsuccessful fits retain the transformed
    solver outputs. After an analytic restart, one extra call to Dfun at
    the final interior solution builds the external factorization.

    The ``factor`` and ``diag`` parameters scale the internal parameters.

    When the external factorization is rebuilt for covariance, ``qtf``
    uses the external Jacobian. Otherwise, it reflects the solver's
    internal factorization.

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
    casting = 'unsafe' if x0.dtype.kind in "biu" else 'safe'
    x0 = x0.astype(float, casting=casting, copy=False)
    i0 = e2i(x0)
    n = len(x0)
    if len(bounds) != n:
        raise ValueError('length of x0 != length of bounds')
    if not isinstance(args, tuple):
        args = (args,)
    if Dfun is None and epsfcn is None:
        raise TypeError("epsfcn must be a real number")

    endpoints = {
        index for index, (value, (lower, upper)) in enumerate(zip(x0, bounds))
        if lower != upper and value in (lower, upper)
    }
    started_on_bound = bool(endpoints)
    initial_endpoints = endpoints.copy()
    fixed = []
    restarted = False

    def fixed_start(x):
        if fixed:
            x = x.copy()
            x[fixed] = i0[fixed]
        return x

    # define a wrapped func which accept internal parameters, converts them
    # to external parameters and calls func
    def wfunc(x, *args):
        residual = func(i2e(fixed_start(x)), *args)
        return atleast_1d(residual).copy() if started_on_bound else residual

    def external_jacobian(x, *args):
        jac = asarray(Dfun(x, *args))
        if n > 1 and (jac.ndim != 2 or jac.shape[0 if col_deriv else 1] != n):
            raise TypeError("Dfun must return one derivative vector per parameter")
        return jac

    def wDfun(x, *args):
        x = fixed_start(x)
        jac = external_jacobian(i2e(x), *args)
        grad = _internal2external_grad(x, bounds)
        grad[fixed] = 0.
        return jac * (grad[:, None] if col_deriv else grad)

    def solve(start, budget, diagnostics, step_eps=epsfcn):
        return leastsq(
            wfunc, start, args=args, Dfun=wDfun if Dfun is not None else None,
            full_output=diagnostics, col_deriv=col_deriv, ftol=ftol, xtol=xtol,
            gtol=gtol, maxfev=budget, epsfcn=step_eps, factor=factor, diag=diag,
        )

    diagnostics = full_output or started_on_bound
    result = solve(i0, maxfev, diagnostics)
    if not diagnostics:
        xi, info = result
        return i2e(xi), info

    used = 0
    jacobian_evaluations = 0
    budget = maxfev or (200 if Dfun is None else 100) * (n + 1)
    min_solver_calls = n + 2 if Dfun is None else 2
    baseline = None
    if started_on_bound:
        xi, _, primary_info, _, status = result
        x = i2e(xi)
        possible_stall = _at_bound(xi, x, bounds) or _near_starting_endpoint(x, x0, bounds, endpoints)
        if status in (1, 2, 3, 4) and possible_stall and asarray(primary_info['fvec']).any():
            fixed = sorted(endpoints)
            if len(fixed) != n or (x != x0).any():
                if primary_info['nfev'] + min_solver_calls < budget:
                    baseline = result
                    used = primary_info['nfev']
                    jacobian_evaluations = primary_info.get('njev', 0)
                    result = solve(i0, budget - used, True)
                else:
                    fixed = []
                    result = (*result[:-1], 5)
        else:
            started_on_bound = False

    while True:
        xi, _, infodict, mesg, info = result
        xi = fixed_start(xi)
        x = i2e(xi)
        used += infodict.get('nfev', 0)
        jacobian_evaluations += infodict.get('njev', 0)
        if not started_on_bound or info not in (1, 2, 3, 4):
            break
        if not asarray(infodict['fvec']).any():
            break
        if used + min_solver_calls >= budget:
            info = 5
            break

        remaining = budget - used - min_solver_calls
        trial, moved, pinned, probes = _endpoint_trial(
            xi, x, x0, i0, bounds, fixed, initial_endpoints - endpoints, i2e, func, args,
            infodict['fvec'], remaining,
        )
        used += probes
        if not (moved or pinned):
            if probes == remaining:
                info = 5
            break

        endpoints.difference_update(moved)
        endpoints.update(pinned)
        fixed = sorted(endpoints)
        restarted = True
        step_eps = epsfcn
        if Dfun is None and moved:
            step_eps = _restart_epsfcn(epsfcn, trial, moved, bounds, i2e)
        result = solve(trial, budget - used, True, step_eps)

    if baseline is not None and _improves(baseline[2]['fvec'], infodict['fvec']):
        xi, _, infodict, baseline_message, baseline_status = baseline
        if info in (1, 2, 3, 4):
            mesg, info = baseline_message, baseline_status
        x = i2e(xi)
        restarted = False

    if info == 5 and started_on_bound:
        mesg = f"Number of calls to function has reached maxfev = {budget}."

    if not full_output:
        if info == 0:
            raise TypeError(mesg)
        if info in (5, 6, 7, 8):
            warn(mesg, RuntimeWarning, stacklevel=2)
        return x, info

    infodict['nfev'] = used
    if 'njev' in infodict:
        infodict['njev'] = jacobian_evaluations
    m = asarray(infodict['fvec']).size

    # convert fjac from internal params to external
    grad = _internal2external_grad(xi, bounds)
    pivots = infodict['ipvt'].copy()
    if pivots.min() == 1:
        pivots -= 1
    cov_x = None
    at_bound = _at_bound(xi, x, bounds)
    can_transform = not at_bound and (grad != 0).all()
    if can_transform:
        r = triu(transpose(infodict['fjac'])[:n, :]) / take(grad, pivots)
        for column in range(n):
            infodict['fjac'][column, :column + 1] = r[:column + 1, column]
    numerical_covariance = Dfun is None and any(lo is not None or hi is not None for lo, hi in bounds)
    if info in (1, 2, 3, 4) and can_transform and (numerical_covariance or restarted):
        if Dfun is None:
            # Only numerical covariance needs SciPy's private bounded stencil.
            from scipy.optimize._numdiff import approx_derivative

            lower = array([-inf if lo is None else lo for lo, hi in bounds])
            upper = array([inf if hi is None else hi for lo, hi in bounds])
            scale = minimum(maximum(1., absolute(x)), upper - lower)
            step = scale * max(epsfcn, finfo(float).eps)**(1./3.)
            infodict['fvec'] = infodict['fvec'].copy()

            def covariance_func(parameters, *arguments):
                infodict['nfev'] += 1
                return asarray(func(parameters, *arguments)).copy()

            jacobian = approx_derivative(
                covariance_func, x, method='3-point', abs_step=step,
                f0=infodict['fvec'], bounds=(lower, upper), args=args)
        else:
            jacobian = external_jacobian(x, *args)
            if n == 1:
                jacobian = jacobian.reshape(-1, 1)
            elif col_deriv:
                jacobian = jacobian.T
            infodict['njev'] += 1
        external = atleast_2d(asarray(jacobian, dtype=float))
        q, r, new_pivots = qr(external, mode='economic', pivoting=True)
        origin = infodict['ipvt'].min()
        infodict['ipvt'] = new_pivots + origin
        pivots = new_pivots
        infodict['fjac'] = infodict['fjac'] * 0.
        infodict['fjac'][:, :n] = r.T
        infodict['qtf'] = dot(q.T, infodict['fvec'])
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
    return x, cov_x, infodict, mesg, info
