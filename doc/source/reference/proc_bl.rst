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

For a one-point trace, the median is the sample itself. The usual centered
Gaussian convolution still applies, so smoothing windows longer than the
trace retain their existing zero-extension convention. This bypasses
singleton mirror-filter behavior that can return incorrect values in SciPy.

Polynomial baseline example
---------------------------

Choose regions of the real, phased spectrum that are free of signal. In this
example, a synthetic positive peak and a negative peak sit on a curved
background. Shading identifies the samples used for the fit.

.. code-block:: python

    import matplotlib.pyplot as plt
    import nmrglue as ng
    import numpy as np

    x = np.linspace(-1, 1, 401)
    background = 0.3 + 0.2 * x + 0.15 * x**2
    positive = np.maximum(0, 1 - abs(x + 0.35) / 0.15)**2
    negative = -0.5 * np.maximum(0, 1 - abs(x - 0.4) / 0.18)**2
    spectrum = background + positive + negative
    signal_free = (x < -0.65) | (abs(x) < 0.15) | (x > 0.7)

    corrected, baseline = ng.proc_bl.poly_fd(
        spectrum, degree=2, baseline_mask=signal_free, return_baseline=True,
    )

    fig, ax = plt.subplots()
    ax.fill_between(
        x, 0, 1, where=signal_free, transform=ax.get_xaxis_transform(),
        alpha=0.15, label="Fit regions",
    )
    ax.plot(x, spectrum, label="Spectrum")
    ax.plot(x, baseline, label="Fitted baseline")
    ax.plot(x, corrected, label="Corrected spectrum")
    ax.set_xlabel("Normalized position")
    ax.set_ylabel("Intensity")
    ax.legend()
    plt.show()

The correction is applied to every sample. When selecting regions for real
spectra, leave space for peak tails and spread the regions across the
spectrum to limit extrapolation. Check the effect on signed peak areas as
well as the residual baseline when quantitative results matter.


Automatic polynomial baseline selection
---------------------------------------

Use :func:`poly_fd_auto` to select the points for a polynomial fit on a real
1D spectrum. It returns the corrected spectrum, the fitted baseline, and the
boolean mask used for the fit. In this example, a solvent region is excluded
from classification and fitting.

.. code-block:: python

    import nmrglue as ng
    import numpy as np

    rng = np.random.default_rng(42)
    x = np.linspace(-1, 1, 1024)
    baseline_true = 0.2 + 0.1 * x
    peak = 0.15 * np.maximum(0, 1 - np.abs(x + 0.45) / 0.12)**2
    solvent = 0.4 * np.maximum(0, 1 - np.abs(x - 0.4) / 0.07)**2
    spectrum = baseline_true + peak + solvent + rng.normal(0, 0.01, x.size)
    exclude_mask = np.abs(x - 0.4) <= 0.1

    corrected, baseline, mask = ng.proc_bl.poly_fd_auto(
        spectrum, degree=1, window=31, exclude_mask=exclude_mask,
    )

The mask marks the samples used by :func:`poly_fd`. Inspect the mask and the
effect on signed peak areas before using the correction quantitatively.
A window width is a number of points, so change it with the sampling density
to keep the same physical width. This detector is calibrated for independent
Gaussian noise. Correlated noise, broad weak features, and a dense spectrum
can affect the selected support. Use known signal-free regions with
:func:`poly_fd` when the selected support is unreliable.


Tracewise correction of a 2D array
----------------------------------

For 2D data, give the NumPy axis explicitly. Axis 1 fits each row and axis 0
fits each column. Each trace has its own polynomial. A one-dimensional mask
with the selected axis length is shared across traces. A mask of the full
matrix shape supplies selections for individual traces in their original
order. In ``baseline_mask``, True selects fit points. In ``exclude_mask``, True
excludes points.

.. code-block:: python

    import nmrglue as ng
    import numpy as np

    # Process rows of a real 2D spectrum with a shared set of anchors.
    x = np.linspace(-1, 1, 129)
    matrix = np.array([0.3 + 0.2 * x, 0.1 - 0.4 * x])
    matrix[:, 60:65] += np.array([1.0, -0.5])[:, None]
    anchors = np.abs(x) > 0.3

    corrected, backgrounds = ng.proc_bl.poly_fd(
        matrix, axis=1, degree=1, baseline_mask=anchors, return_baseline=True,
    )

:func:`poly_fd_auto` also accepts an explicit axis. It returns the selected
support as a boolean matrix in the input's axis order. The noise level is
estimated separately for each trace unless a shared scalar is supplied.
Both functions preserve the input and its masks.

By default, one failing trace stops the whole call. The error reports the
normalized axis, the zero-based indices of all failing traces and the reason
for the first failure. Pass
``on_error="nan"`` to keep the other traces: failing traces are filled with
NaN, their support mask is False, and a ``RuntimeWarning`` lists them.

.. code-block:: python

    corrected, backgrounds, support = ng.proc_bl.poly_fd_auto(
        matrix, axis=1, degree=1, window=31, noise_sigma=0.01,
        on_error="nan",
    )
    refused = np.isnan(corrected).all(axis=1)

Automatic selection can refuse many traces when ``window`` is too narrow for
the point density or too wide for the signal-free regions, or with high degrees
such as 3. If many traces are refused, adjust ``window`` in either direction or
lower the degree. An all-zero trace is also refused unless
``noise_sigma`` is supplied. Check the refused traces before using the result.


User Functions
--------------

.. autosummary::
    :toctree: generated/

    base
    cbf
    cbf_explicit
    med
    baseline_corrector
    poly_fd
    poly_fd_auto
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
