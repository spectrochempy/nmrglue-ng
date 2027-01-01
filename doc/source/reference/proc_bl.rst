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
