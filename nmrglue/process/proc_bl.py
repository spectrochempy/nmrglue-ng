"""
A collection of NMR processing functions for filtering, smoothing, and
correcting spectral baselines.
"""

import warnings
import numpy as np
import scipy
import scipy.ndimage
import scipy.signal
from functools import partial
from itertools import groupby, repeat
from operator import itemgetter
from numbers import Integral, Real


# Linear (First order) baseline correction
def base(data, nl, nw=0):
    """
    Linear (first-order) baseline correction based on node list.

    Parameters
    ----------
    data : 1D or 2D ndarray
        Array of 1D or 2D NMR data.
    nl : list
        List of baseline nodes.
    nw : int, optional
        Node half-width in points.

    Returns
    -------
    ndata : ndarray
        NMR data with first order baseline correction applied.  For 2D data
        baseline correction is applied for each trace along the last
        dimension. Integer and boolean inputs return a new floating-point
        array. Floating-point and complex 2D inputs are corrected in place.

    """
    if data.dtype.kind in 'biu':
        data = data.astype('float64')
    if data.ndim == 1:
        data = data - calc_bl_linear(data, nl, nw)
    else:   # for 2D array loop over traces
        for i, vec in enumerate(data):
            data[i] = data[i] - calc_bl_linear(vec, nl, nw)
    return data


def calc_bl_linear(x, nl, nw=0):
    """
    Calculate a baseline using linear approximation between nodes

    Parameters
    ----------
    x : 1D ndarray
        One-dimensional NMR data.
    nl : list
        List of baseline nodes
    nw : int
        Node half-width in points. Averaging windows are clipped to the
        available samples at either edge.

    Returns
    -------
    baseline : ndarray
        Base calculated using linear approximation between nodes.

    """
    bl = np.zeros_like(x, dtype=np.float64 if x.dtype.kind in 'biu' else x.dtype)
    for i in range(len(nl) - 1):
        # minimum and maximum index
        start = nl[i]
        stop = nl[i + 1]
        # linspace s1 and s2
        s1 = x[max(0, start - nw):min(x.size, start + nw + 1)].mean()
        s2 = x[max(0, stop - nw):min(x.size, stop + nw + 1)].mean()
        bl[start:stop + 1] = np.linspace(s1, s2, stop - start + 1)
    return bl


# Constant baseline correction
def cbf(data, last=10, apply=slice(None)):
    """
    Constant baseline correction from percentage of data.

    Parameters
    ----------
    data : 1D or 2D ndarray
        Array of 1D or 2D NMR data.
    last : float, optional
        Percent (0 - 100) of last axis used to calculate the baseline
        correction. The historical selection includes one trailing sample
        beyond the truncated percentage, up to the full trace length.
    apply : slice, optional
        Slice describing first-axis region(s) to which the baseline correction
        should be applied.  Parameter is ignored for 1D data.

    Returns
    -------
    ndata : 1D or 2D ndarray
        NMR data with a constant baseline subtracted. Integer and boolean
        inputs return a new floating-point array. Floating-point and complex
        2D inputs are corrected in place.

    """
    # calculate the correction
    if not isinstance(last, Real) or not np.isfinite(last) or not 0 <= last <= 100:
        raise ValueError("last must be a finite percentage between 0 and 100")
    size = data.shape[-1]
    if size == 0:
        raise ValueError("cannot estimate baseline from an empty trace")
    n = min(size, int(size * last // 100) + 1)
    if data.dtype.kind in 'biu':
        data = data.astype('float64')
    corr = data[..., -n:].mean(axis=-1)

    # apply correction
    if data.ndim == 2:
        data[apply] = data[apply] - np.array([corr]).transpose()[apply]
        return data
    else:
        return data - corr


def cbf_explicit(data, calc=slice(None), apply=slice(None)):
    """
    Constant Baseline correction from an explicit region of the data.

    Parameters
    ----------
    data : 1D or 2D ndarray
        Array of 1D or 2D NMR data.
    calc : slice, optional
        Slice describing region to use for calculating the baseline correction.
    apply : slice, optional
        Slice describing first-axis region(s) to which the baseline correction
        should be applied.  Parameter is ignored for 1D data.

    Returns
    -------
    ndata : 1D or 2D ndarray
        NMR data with a constant baseline subtracted. Integer and boolean
        inputs return a new floating-point array. Floating-point and complex
        2D inputs are corrected in place.

    """
    # calculate correction
    n = len(range(data.shape[-1])[calc])
    if data.dtype.kind in 'biu':
        data = data.astype('float64')
    corr = data[..., calc].sum(axis=-1) / n

    # apply correction
    if data.ndim == 2:
        data[apply] = data[apply] - np.array([corr]).transpose()[apply]
        return data
    else:
        return data - corr


# Median baseline correction
def med(data, mw=24, sf=16, sigma=5.0):
    """
    Median baseline correction.

    Algorithm described in: Friedrichs, M.S. JBNMR 1995 5 147-153.

    Parameters
    ----------
    data : 1D or 2D ndarray
        Array of 1D or 2D NMR data.
    mw : float
        Median window size in pts.
    sf : float
        Smooth window size in pts.
    sigma : float
        Standard-deviation of convoluted Gaussian window.

    Returns
    -------
    ndata : 1D or 2D ndarray
        NMR data with the median baseline subtracted.
        Integer and boolean arrays return floating-point corrections.
        Floating-point 2D arrays retain their existing in-place behavior.

    """
    if data.ndim == 1:
        data = data - calc_bl_med(data, mw, sf, sigma)
    else:
        if data.dtype.kind in 'biu':
            data = data.astype('float64')
        for i, vec in enumerate(data):
            data[i] = vec - calc_bl_med(vec, mw, sf, sigma)
    return data


def calc_bl_med(x, mw, sf, sigma):
    """
    Calculate a baseline using median baseline correction.

    Algorithm described in: Friedrichs, M.S. JBNMR 1995 5 147-153

    Parameters
    ----------
    x : 1D ndarray
        One dimensional NMR data
    mw : float
        Median window size in pts.
    sf : float
        Smooth window size in pts.
    sigma : float
        Standard-deviation of convoluted Gaussian window.

    Returns
    -------
    baseline : 1D ndarray
        Baseline calculated using median baseline correction

    """
    # create extrema array (non extrema values are masked out)
    mask = x == scipy.ndimage.median_filter(x, size=3)
    mask[0] = False     # first pt always extrema
    mask[-1] = False    # last pt always extrema
    e = np.ma.masked_array(x, mask)

    # fill in the median vector
    if x.size == 1 and isinstance(mw, (int, np.integer)) and mw >= 0:
        m = x
    else:
        m = scipy.ndimage.median_filter(e, mw + 1, mode="mirror")
    # using the median_filter might give slightly different results than
    # described algorithm but is MUCH faster

    # convolve with a gaussian
    g = scipy.signal.windows.gaussian(sf, sigma)
    g = g / g.sum()
    return scipy.signal.convolve(m, g, mode='same')


# Distribution based classification method for calculation of baseline
# in 1D spectra
def baseline_corrector(data, wd=20):
    """
    Subtract a distribution-classified baseline from a real 1D spectrum.

    Based on the main routine in Wang et al., Anal. Chem. 2013, 85,
    1231-1239, DOI: 10.1021/ac303233c, Supporting Information S5-S7.

    Parameters
    ----------
    data : 1D ndarray
        One dimensional NMR data with real values
    wd : int
        Positive half-width of the centered standard-deviation window in points.
        Windows contain up to ``2 * wd + 1`` available samples.

    Returns
    -------
    data : 1D ndarray
        Baseline corrected spectrum  calculated using distribution based
        classification

    Raises
    ------
    ValueError
        If the input is not a nonempty finite unmasked real vector, wd is not
        a positive integer, or every sample is classified as signal.

    Notes
    -----
    Uses centered clipped standard-deviation windows, local interpolation
    across signal segments and a centered clipped mean filter. The published
    pseudocode averages segment endpoints but writes the interpolation formula
    with the original intensities; here the averaged endpoints define the line.
    Historical NumPy population standard deviations and the noise-rejection
    helper are retained. The diffusion-edited extension and resampling described
    in the paper are not implemented.

    Broad low-contrast signals may be classified as baseline and removed.
    Check the estimated baseline (input minus output) and peak areas before
    quantitative use; this is not a universal automatic baseline estimator.

    """
    if np.ma.isMaskedArray(data):
        raise ValueError("data must be a nonempty finite real one-dimensional array without a mask")
    data = np.asarray(data)
    if (data.ndim != 1 or data.size == 0 or np.iscomplexobj(data)
            or data.dtype.kind not in "buif" or not np.isfinite(data).all()):
        raise ValueError("data must be a nonempty finite real one-dimensional array")
    if isinstance(wd, (bool, np.bool_)) or not isinstance(wd, (int, np.integer)) or wd < 1:
        raise ValueError("wd must be a positive integer half-width")
    data = data.astype(np.float64, copy=False)
    sd_set = _get_sd(data, wd)
    sigma = _find_noise_sd(sd_set, 0.999)
    sn_vector = _is_signal(sigma, sd_set, 3)
    if np.all(sn_vector):
        raise ValueError("classification provides no noise-only support for baseline estimation")
    s_start = _get_signal_start(sn_vector)
    s_end = np.sort(len(data) - 1 - _get_signal_start(sn_vector[::-1]))
    r = _get_temp_baseline(data, s_start, s_end, 7)
    baseline = _smooth(r, 60)
    return data - baseline


def _rolling_window(a, window):
    shape = a.shape[:-1] + (a.shape[-1] - window + 1, window)
    strides = a.strides + (a.strides[-1],)
    return np.lib.stride_tricks.as_strided(a, shape=shape, strides=strides)


def _get_sd(data, k):
    size = len(data)
    radius = min(k, size - 1)
    result = np.empty(size, dtype=float)
    width = 2 * radius + 1
    if width <= size:
        windows = np.lib.stride_tricks.sliding_window_view(data, width)
        result[radius:size-radius] = np.std(windows, axis=-1)
        edges = list(range(radius)) + list(range(size-radius, size))
    else:
        edges = range(size)
    for i in edges:
        result[i] = np.std(data[max(0, i-radius):min(size, i+radius+1)])
    return result


def _find_noise_sd(sd_set, ratio):
    '''Recompute the median after each rejection of estimates above twice it.

    Positive estimates are retained as in the historical filter. Stop when
    the ratio of consecutive medians reaches ratio; a zero median gives zero.
    '''
    sd_set = np.asarray(sd_set, dtype=float)
    if (sd_set.ndim != 1 or sd_set.size == 0
            or not np.isfinite(sd_set).all() or np.any(sd_set < 0)):
        raise ValueError("noise estimates must be a nonempty finite nonnegative vector")
    if not np.isfinite(ratio) or not 0 < ratio <= 1:
        raise ValueError("ratio must be finite and in (0, 1]")

    def median(values):
        low, high = (values.size - 1) // 2, values.size // 2
        ordered = np.partition(values, (low, high))
        a, b = ordered[low], ordered[high]
        if b > np.finfo(float).max / 2:
            return a / 2 + b / 2
        return (a + b) / 2

    m1 = median(sd_set)
    if m1 == 0:
        return m1
    while True:
        sd_set = sd_set[(sd_set > 0) & (sd_set - m1 <= m1)]
        m2 = median(sd_set)
        if m2 / m1 >= ratio:
            return m2
        m1 = m2


def _is_signal(sigma, sd_set, w):
    sn_vector = sd_set * 0
    for i in np.arange(len(sn_vector)):
        if sd_set[i] > sigma * 1.1:
            sn_vector[np.maximum(0, i-w):np.minimum(i + w + 1, len(sn_vector))] = 1
    return sn_vector


def _get_signal_start(sn_vector):
    s_start = []
    for k, v in groupby(enumerate(sn_vector), key=itemgetter(1)):
        if k:
            v = list(v)
            s_start.append(v[0][0])
    return np.array(s_start, dtype=np.intp)


def _get_temp_baseline(data, s_start, s_end, w):
    result = np.array(data, dtype=float, copy=True)
    size = len(data)
    for start, end in zip(s_start, s_end):
        left = np.mean(data[max(0, start-w):min(size, start+w+1)])
        right = np.mean(data[max(0, end-w):min(size, end+w+1)])
        result[start:end+1] = np.linspace(left, right, end-start+1)
    return result


def _smooth(r, w):
    radius = min(w, len(r) - 1)
    weights = np.full(2 * radius + 1, 1. / (2 * radius + 1))
    numerator = scipy.signal.convolve(r, weights, mode='same')
    denominator = scipy.signal.convolve(np.ones(len(r)), weights, mode='same')
    return numerator / denominator


# Solvent Filter
def sol_general(data, filter, w=16, mode='same'):
    """
    Solvent filter with generic filter.

    Algorithm described in: Marion et al. JMR 1989 84 425-430

    Parameters
    ----------
    data : 1D or 2D ndarray
        Array of 1D or 2D NMR data.
    filter : ndarray
        Filter to convolve with data.  Not used in solvent filter functions
        which specific the filter, e.g. sol_boxcar.
    w : int, optional
        Filter length.  Not used here but is used in solent filter functions
        which specify the filter, e.g. sol_boxcar.
    mode : {'valid', 'same', 'full'}, optional
        Convolution mode, 'same' should be used.

    Returns
    -------
    ndata : 1D or 2D ndarray
        NMR data with solvent filter applied

    """
    A = filter.sum()
    if data.ndim == 2:
        filter = np.atleast_2d(filter)
    return data - scipy.signal.convolve(data, filter, mode=mode) / A


def sol_boxcar(data, w=16, mode='same'):
    """
    Solvent filter with boxcar filter.  See :py:func:`sol_general`.
    """
    filter = scipy.signal.windows.boxcar(w)
    return sol_general(data, filter, w=w, mode=mode)


def sol_sine(data, w=16, mode='same'):
    """
    Solvent filter with sine-bell filter. See :py:func:`sol_general`.
    """
    filter = np.cos(np.pi * np.linspace(-0.5, 0.5, w))
    return sol_general(data, filter, w=w, mode=mode)


def sol_sine2(data, w=16, mode='same'):
    """
    Solvent filter with square sine-bell filter. See :py:func:`sol_general`.
    """
    filter = np.cos(np.pi * np.linspace(-0.5, 0.5, w)) ** 2
    return sol_general(data, filter, w=w, mode=mode)


def sol_gaussian(data, w=16, mode='same'):
    """
    Solvent filter with square gaussian filter. See :py:func:`sol_general`.
    """
    filter = scipy.signal.windows.gaussian(w, w / 2.)
    return sol_general(data, filter, w=w, mode=mode)


# Polynomial Solvent Subtraction
def poly_td(data):
    """
    Polynomial time domain solvent subtraction - Not Implemented
    """
    # From NMRPipe paper(appendix):
    #
    # when used with the argument -time, fits all data points to a polynomial,
    # which is then subtracted from the original data.  It is intended to fit
    # and subtract low-freqency solvent signal in the FID, a procedure that
    # often causes less distortions than time-domain convolution methods.
    # By default, a fourth-order polynomials is used.  For speed successive
    # averages of regions are usually fit, rather than fitting all of the data.
    #
    # Algorithm
    #
    # 1. Calculate average of blocks
    # 2. Fit these averages to polynomial (block parameters)
    # 3. Back out "real" polynomial parameters from these block parameters
    # 4. Subtract off the polynomial from data
    raise NotImplementedError


def poly_fd(
    data, *, degree, baseline_mask, return_baseline=False, axis=None,
    on_error="raise",
):
    """Subtract a polynomial baseline from a spectrum or from each 2D trace.

    Parameters
    ----------
    data : array_like
        Nonempty 1D or 2D real integer or floating-point data.
        All samples must be finite after conversion to double precision.
    degree : int
        Nonnegative polynomial degree. Use zero for a constant baseline.
    baseline_mask : array_like of bool
        Same shape as data, or one-dimensional with the length of the
        processing axis to share a mask across traces. True selects
        points presumed free of signal. Each trace needs at least
        ``degree + 1`` selected points and a full-rank fit.
    return_baseline : bool, optional
        Return the estimated baseline alongside the corrected data.
    axis : int, optional
        Axis along which each trace is corrected. Required for 2D input.
        Axis 0 processes columns and axis 1 processes rows. Negative
        indices follow NumPy conventions. Defaults to the only axis
        for 1D input.
    on_error : {"raise", "nan"}, optional
        What to do when a trace cannot be corrected. "raise" (default)
        raises an error that lists every failing trace. "nan" fills the
        outputs of failing traces with NaN (False in a returned mask),
        keeps the other traces and emits a RuntimeWarning. A 1D spectrum
        counts as one trace. Invalid types, shapes, axes and parameter
        values always raise. Selecting too few points for the requested
        degree is a trace failure, even when a shared mask causes it
        for every trace.

    Returns
    -------
    corrected : ndarray
        Corrected spectrum, with the same shape as data and dtype float64.
    baseline : ndarray, optional
        Estimated baseline, with the same shape and dtype as corrected.
        Returned as ``(corrected, baseline)`` when requested.

    Raises
    ------
    TypeError
        If an argument has an unsupported type. Neither data nor baseline_mask
        may be a MaskedArray, and the mask must have boolean dtype.
    ValueError
        If shapes or the degree are invalid, the support is insufficient,
        the fit is rank deficient, or conversion, evaluation or subtraction
        produces a nonfinite value.
    numpy.linalg.LinAlgError
        If the least-squares solver fails to converge.

    Notes
    -----
    For 2D data, each trace is fitted independently. With the default
    ``on_error="raise"``, the error identifies the axis and the zero-based
    indices of all failing traces, and the call returns no partial result.

    The fit uses equally weighted selected samples from the original index
    grid, scaled to [-1, 1] over the full spectrum (0 for a single point).
    A constant fit uses the mean of the selected points. For higher degrees,
    the Chebyshev design matrix uses a relative singular-value cutoff of
    float64 epsilon times the larger matrix dimension. The fitted baseline
    is evaluated and subtracted at every point. Distribute the selected
    regions across the spectrum: extrapolation beyond them can amplify
    noise, and signal within them can bias the fit. Neither input is modified.
    """
    if np.ma.isMaskedArray(data) or np.ma.isMaskedArray(baseline_mask):
        raise TypeError("data and baseline_mask must not be masked arrays")
    if not isinstance(degree, Integral) or isinstance(
        degree, (bool, np.bool_, np.timedelta64),
    ):
        raise TypeError("degree must be an integer")
    if not isinstance(return_baseline, (bool, np.bool_)):
        raise TypeError("return_baseline must be a boolean")
    degree = int(degree)
    if degree < 0:
        raise ValueError("degree must be nonnegative")

    _check_on_error(on_error)
    data, axis = _baseline_data_axis(data, axis)
    baseline_mask = _baseline_input_mask(baseline_mask, "baseline_mask", data, axis)
    fit = partial(_poly_fd_trace, degree=degree)
    dtypes = (np.float64, np.float64) if return_baseline else (np.float64,)
    result = _apply_baseline_traces(data, axis, baseline_mask, fit, dtypes, on_error)
    return result if return_baseline else result[0]


def _poly_fd_trace(data, baseline_mask, *, degree):
    if np.count_nonzero(baseline_mask) <= degree:
        raise ValueError("baseline_mask must select at least degree + 1 points")

    data = _baseline_float64(data)

    values = data[baseline_mask]
    precision = np.finfo(np.float64)
    scale = max(np.max(np.abs(values)), precision.tiny)
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        scaled_values = values / scale
        if degree == 0:
            baseline = np.full(data.shape, np.mean(scaled_values) * scale)
        else:
            span = data.size - 1
            grid = (2 * np.arange(data.size, dtype=np.float64) - span) / span
            design = np.polynomial.chebyshev.chebvander(grid[baseline_mask], degree)
            cutoff = precision.eps * max(design.shape)
            # Center the scaled values so a constant background is exact
            # even when its magnitude reaches the float64 limit.
            offset = (np.min(scaled_values) + np.max(scaled_values)) / 2
            coefficients, _, rank, _ = np.linalg.lstsq(
                design, scaled_values - offset, rcond=cutoff,
            )
            if rank != degree + 1:
                raise ValueError("polynomial baseline fit is rank deficient")
            baseline = np.polynomial.chebyshev.chebval(grid, coefficients)
            baseline = (baseline + offset) * scale
        corrected = data - baseline
    if not np.isfinite(baseline).all() or not np.isfinite(corrected).all():
        raise ValueError("polynomial baseline and corrected data must be finite")

    return corrected, baseline


def poly_fd_auto(
    data, *, degree, window, exclude_mask=None, noise_sigma=None,
    threshold=3.5, background_fraction=0.30, axis=None, on_error="raise",
):
    """Select and subtract a polynomial baseline independently per trace.

    Parameters
    ----------
    data : array_like
        Nonempty 1D or 2D real integer or floating-point data.
        All samples must be finite after conversion to double precision.
    degree : int
        Nonnegative degree of the polynomial background.
    window : int
        Odd window width in points, from 5 through the processing axis length.
        Adjust the width in points to keep the same physical width when
        changing the sampling grid.
    exclude_mask : array_like of bool, optional
        Same shape as data, or one-dimensional with the length of the
        processing axis to share an exclusion mask across traces. True
        points are excluded from detection, noise estimation, and both
        fits. The fitted baseline is subtracted everywhere.
    noise_sigma : float, optional
        Positive finite noise standard deviation in intensity units.
        Shared by every trace when supplied. If omitted, estimate it
        separately for each trace from contiguous second differences.
    threshold : float, optional
        Positive finite multiplier of the noise standard deviation for
        rejection by point amplitude and coherent window average.
    background_fraction : float, optional
        Fraction in (0, 1] of the quietest windows in each third of the
        trace used to initialize the fit.
        Ties at the cutoff are included. The final support can be larger or
        smaller than the initial selection.
    axis : int, optional
        Axis along which each trace is corrected. Required for 2D input.
        Axis 0 processes columns and axis 1 processes rows. Negative
        indices follow NumPy conventions. Defaults to the only axis
        for 1D input.
    on_error : {"raise", "nan"}, optional
        What to do when a trace cannot be corrected. "raise" (default)
        raises an error that lists every failing trace. "nan" fills the
        outputs of failing traces with NaN (False in a returned mask),
        keeps the other traces and emits a RuntimeWarning. A 1D spectrum
        counts as one trace. Invalid types, shapes, axes and parameter
        values always raise. Selecting too few points for the requested
        degree is a trace failure, even when a shared mask causes it
        for every trace.

    Returns
    -------
    corrected : ndarray
        Corrected spectrum with dtype float64.
    baseline : ndarray
        Estimated polynomial baseline with dtype float64.
    baseline_mask : ndarray of bool
        True at the points used by the final fit. All outputs have the shape
        of data. Inputs are preserved.

    Raises
    ------
    TypeError
        If an argument has an unsupported type. MaskedArray inputs are rejected.
    ValueError
        If parameters, shapes or data are invalid, no full window is available,
        noise cannot be estimated as positive and finite, or the support is
        insufficient, rank deficient or poorly distributed over the grid.
        Nonfinite evaluation or subtraction also raises ValueError.
    numpy.linalg.LinAlgError
        If the fit or support decomposition fails to converge.

    Notes
    -----
    For 2D data the returned mask has the shape of the matrix, even if
    exclusions were shared. With the default ``on_error="raise"``, an error
    identifies the axis and the zero-based indices of all failing traces and
    prevents a partial result. Refusals can be frequent when the window is
    too narrow for the point density or too wide for the signal-free regions,
    or for high degrees. An all-zero trace is refused unless ``noise_sigma``
    is supplied.

    A window never crosses an excluded point. A segment shorter than the
    window supplies no fit points. At segment edges, the nearest complete
    window provides the local statistic. An affine detrend ranks windows
    for the provisional fit. The point and averaged residual tests then
    reassess all admissible points over a fixed sequence of refinements.
    The coherent test is tightened to the noise threshold, with a guard
    of about three quarters of a window on either side of final excursions.
    :func:`poly_fd` performs the final fit.

    The noise estimate and window threshold are calibrated for independent
    Gaussian noise. Correlated noise or a dense spectrum can bias selection,
    even with a supplied noise level. A broad feature that resembles the
    polynomial background may be included in the support. Inspect the mask
    and signed peak areas when quantitative results matter.
    """
    if np.ma.isMaskedArray(data) or np.ma.isMaskedArray(exclude_mask):
        raise TypeError("data and exclude_mask must not be masked arrays")
    for value, name in ((degree, "degree"), (window, "window")):
        if not isinstance(value, Integral) or isinstance(
            value, (bool, np.bool_, np.timedelta64),
        ):
            raise TypeError(f"{name} must be an integer")
    degree, window = int(degree), int(window)
    if degree < 0:
        raise ValueError("degree must be nonnegative")
    threshold = _auto_baseline_positive(threshold, "threshold")
    background_fraction = _auto_baseline_positive(
        background_fraction, "background_fraction",
    )
    if background_fraction > 1:
        raise ValueError("background_fraction must be at most 1")
    if noise_sigma is not None:
        noise_sigma = _auto_baseline_positive(noise_sigma, "noise_sigma")

    _check_on_error(on_error)
    data, axis = _baseline_data_axis(data, axis)
    if not 5 <= window <= data.shape[axis] or window % 2 == 0:
        raise ValueError("window must be an odd width from 5 through the axis length")
    if exclude_mask is not None:
        exclude_mask = _baseline_input_mask(exclude_mask, "exclude_mask", data, axis)
    fit = partial(
        _poly_fd_auto_trace, degree=degree, window=window, noise_sigma=noise_sigma,
        threshold=threshold, background_fraction=background_fraction,
    )
    dtypes = (np.float64, np.float64, bool)
    return _apply_baseline_traces(data, axis, exclude_mask, fit, dtypes, on_error)


def _poly_fd_auto_trace(
    data, exclude_mask, *, degree, window, noise_sigma, threshold, background_fraction,
):
    eligible = np.ones(data.shape, dtype=bool) if exclude_mask is None else ~exclude_mask
    data = _baseline_float64(data)

    bounds = np.flatnonzero(np.diff(eligible, prepend=False, append=False)).reshape(-1, 2)
    segments = [slice(start, stop) for start, stop in bounds]
    full_segments = [
        segment for segment in segments if segment.stop - segment.start >= window
    ]
    if not full_segments:
        raise ValueError("no complete baseline window outside exclusions")

    # Normalize using eligible points only, so excluded intensities cannot
    # affect the detector. In the provisional trace they are replaced by zero.
    values = data[eligible]
    scale = max(np.max(np.abs(values)), noise_sigma or 0, np.finfo(float).tiny)
    scaled = np.zeros_like(data)
    with np.errstate(under="ignore"):
        scaled[eligible] = values / scale
    if noise_sigma is None:
        second_differences = np.concatenate([
            np.diff(scaled[segment], n=2) for segment in segments
            if segment.stop - segment.start >= 3
        ])
        mad = np.median(np.abs(second_differences - np.median(second_differences)))
        sigma = mad / (0.6744897501960817 * np.sqrt(6))
    else:
        sigma = noise_sigma / scale
    if sigma <= 0 or not np.isfinite(sigma):
        raise ValueError("cannot determine positive noise; supply noise_sigma or use poly_fd")

    radius = window // 2
    ramp = np.arange(-radius, radius + 1, dtype=float)
    ramp /= np.linalg.norm(ramp)
    scores = [_auto_baseline_dispersion(scaled[segment], ramp) for segment in full_segments]
    # Rank the quiet windows within each third to spread the initial support.
    third = data.size // 3
    split = [third, data.size - third]
    sectors = [
        np.searchsorted(split, np.arange(segment.start + radius, segment.stop - radius), side="right")
        for segment in full_segments
    ]
    limits = []
    for sector in range(3):
        pool = np.concatenate([score[index == sector] for score, index in zip(scores, sectors)])
        if pool.size:
            cutoff_index = int(np.ceil(background_fraction * pool.size)) - 1
            limits.append(np.partition(pool, cutoff_index)[cutoff_index])
        else:
            limits.append(-np.inf)
    seed = np.zeros_like(eligible)
    for segment, dispersion, sector in zip(full_segments, scores, sectors):
        seed[segment] = np.pad(dispersion <= np.asarray(limits)[sector], radius, mode="edge")

    if np.count_nonzero(seed) < max(window, degree + 1):
        raise ValueError("insufficient initial baseline support")
    span = data.size - 1
    grid = (2 * np.arange(data.size, dtype=np.float64) - span) / span
    design = np.polynomial.chebyshev.chebvander(grid, degree)
    _check_auto_baseline_support(design, seed, window, "initial")
    residual = poly_fd(scaled, degree=degree, baseline_mask=seed)

    point_limit = threshold * float(sigma)
    noise_limit = threshold * (float(sigma) / float(np.sqrt(window)))
    mean_kernel = np.full(window, 1 / window)
    # Tighten the coherent test after the provisional fit has moved away
    # from broad peaks. At the final noise limit, exclude a half-window
    # around coherent excursions to protect their immediately adjacent tails.
    for multiplier in (1.5, 1.0, 0.7, 0.5, 0.0, 0.0):
        mask = _auto_baseline_mask(
            residual, eligible, full_segments, mean_kernel, point_limit,
            max(multiplier * sigma, noise_limit), guard=multiplier == 0,
        )
        _check_auto_baseline_support(design, mask, window, "refined")
        residual = poly_fd(scaled, degree=degree, baseline_mask=mask)

    mask = _auto_baseline_mask(
        residual, eligible, full_segments, mean_kernel, point_limit,
        noise_limit, guard=True,
    )
    _check_auto_baseline_support(design, mask, window, "final")
    corrected, baseline = poly_fd(
        data, degree=degree, baseline_mask=mask, return_baseline=True,
    )
    return corrected, baseline, mask


def _baseline_data_axis(data, axis):
    """Validate the array and resolve its processing axis."""
    data = np.asarray(data)
    if data.dtype.kind not in "iuf":
        raise TypeError("data must contain real integers or floats")
    if data.ndim not in (1, 2) or data.size == 0:
        raise ValueError("data must be a nonempty one-dimensional spectrum or 2D matrix")
    if axis is None:
        if data.ndim == 2:
            raise ValueError("axis is required for 2D data; omit it only for a one-dimensional spectrum")
        return data, 0
    if not isinstance(axis, Integral) or isinstance(axis, (bool, np.bool_, np.timedelta64)):
        raise TypeError("axis must be an integer")
    axis = int(axis)
    if not -data.ndim <= axis < data.ndim:
        raise ValueError(f"axis {axis} is out of bounds for data with {data.ndim} dimensions")
    return data, axis % data.ndim


def _baseline_input_mask(mask, name, data, axis):
    """Accept an exact array mask or a one-dimensional mask shared by traces."""
    mask = np.asarray(mask)
    if mask.dtype.kind != "b":
        raise TypeError(f"{name} must contain booleans")
    if mask.shape not in (data.shape, (data.shape[axis],)):
        if data.ndim == 1:
            raise ValueError(f"{name} must have the same shape as data")
        raise ValueError(f"{name} must have the same shape as data or match the axis length")
    return mask


def _baseline_float64(data):
    """Convert one real trace to float64 and reject nonfinite values."""
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        data = data.astype(np.float64, copy=False)
    if not np.isfinite(data).all():
        raise ValueError("data must be finite in float64")
    return data


def _check_on_error(on_error):
    """Validate the trace failure policy."""
    if not isinstance(on_error, str) or on_error not in ("raise", "nan"):
        raise ValueError('on_error must be "raise" or "nan"')


def _apply_baseline_traces(data, axis, mask, fit, dtypes, on_error):
    """Run a 1D fit on each trace and restore the original dimension order."""
    errors = (ValueError, FloatingPointError, np.linalg.LinAlgError)
    if data.ndim == 1 and on_error == "raise":
        return fit(data, mask)[:len(dtypes)]

    traces = np.atleast_2d(np.moveaxis(data, axis, -1))
    if mask is not None and mask.ndim == 2:
        trace_masks = np.moveaxis(mask, axis, -1)
    else:
        trace_masks = repeat(mask)
    outputs = tuple(np.empty(traces.shape, dtype=dtype) for dtype in dtypes)
    failed, first = [], None
    for index, (trace, trace_mask) in enumerate(zip(traces, trace_masks)):
        try:
            result = fit(trace, trace_mask)
        except errors as exc:
            failed.append(index)
            first = first or exc
            for output in outputs:
                output[index] = False if output.dtype == bool else np.nan
            continue
        for output, values in zip(outputs, result):
            output[index] = values

    if failed:
        message = f"axis {axis}, trace {failed[0]}: {first}"
        if len(failed) > 1:
            indices = ", ".join(map(str, failed))
            message += f" (first error; {len(failed)} traces failed: {indices})"
        try:
            if on_error == "raise":
                raise type(first)(message) from first
        finally:
            first = None
        warnings.warn(message, RuntimeWarning, stacklevel=3)
    if data.ndim == 1:
        return tuple(output[0] for output in outputs)
    return tuple(np.moveaxis(output, -1, axis) for output in outputs)


def _auto_baseline_positive(value, name):
    """Validate a positive, finite intensity or dimensionless parameter."""
    if not isinstance(value, Real) or isinstance(value, (bool, np.bool_, np.timedelta64)):
        raise TypeError(f"{name} must be a real number")
    try:
        value = float(value)
    except OverflowError as error:
        raise ValueError(f"{name} must be positive and finite") from error
    if not np.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be positive and finite")
    return value


def _auto_baseline_dispersion(data, unit_ramp):
    """RMS after local affine detrending, one value per full window."""
    width = unit_ramp.size
    windows = np.lib.stride_tricks.sliding_window_view(data, width)
    dispersion = np.empty(len(windows))
    # Bound memory for centered windows independently of spectrum length.
    batch_size = max(1, 65536 // width)
    for start in range(0, len(windows), batch_size):
        batch = windows[start:start + batch_size]
        centered = batch - batch.mean(axis=1, keepdims=True)
        centered -= (centered @ unit_ramp)[:, None] * unit_ramp
        dispersion[start:start + len(batch)] = np.linalg.norm(centered, axis=1)
    return dispersion / np.sqrt(width)


def _check_auto_baseline_support(design, mask, window, stage):
    """Reject underdetermined fits and noisy extrapolation on the full grid."""
    if np.count_nonzero(mask) < max(window, design.shape[1]):
        raise ValueError(f"insufficient {stage} baseline support")
    selected = design[mask]
    _, singular_values, right_vectors = np.linalg.svd(selected, full_matrices=False)
    cutoff = np.finfo(float).eps * max(selected.shape) * singular_values[0]
    if singular_values[-1] <= cutoff:
        raise ValueError(f"{stage} baseline support is rank deficient")
    # On the support, the squared norms are diagonal entries of an
    # orthogonal projector and are at most one by construction.
    unselected = design[~mask]
    if unselected.size:
        # Left singular vectors preserve row norms, so the support-by-grid
        # prediction matrix does not need to be formed.
        scaled_vectors = right_vectors.T / singular_values
        amplification = np.linalg.norm(unselected @ scaled_vectors, axis=1)
        if np.max(amplification) > 1:
            raise ValueError(f"{stage} baseline support is poorly distributed")


def _auto_baseline_mask(residual, eligible, segments, kernel, point_limit, mean_limit, guard):
    """Classify points and coherent excursions within eligible segments."""
    width = kernel.size
    radius = width // 2
    mask = np.zeros_like(eligible)
    guard_radius = (3 * radius + 1) // 2
    for segment in segments:
        region = residual[segment]
        averaged = np.convolve(region, kernel, mode="valid")
        coherent = np.pad(np.abs(averaged) > mean_limit, radius, mode="edge")
        if guard:
            coherent = scipy.ndimage.maximum_filter1d(
                coherent, size=2 * guard_radius + 1, mode="constant",
            )
        mask[segment] = (np.abs(region) <= point_limit) & ~coherent
    return mask
