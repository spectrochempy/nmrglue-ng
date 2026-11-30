nmrglue.linesh
==============

.. automodule:: nmrglue.analysis.linesh

This module is imported as nmrglue.linesh and can be called as such

Optional bounds in regional fits
--------------------------------

``fit_spectrum`` accepts ``bounds=None`` for all parameters, ``None`` for a
peak or dimension, and ``None`` for an individual parameter. Explicit
``(min, max)`` pairs may independently use ``None`` at either endpoint.
``ampbounds=None`` leaves all amplitudes unbounded; an amplitude entry may
also be ``None``. These forms follow ``fit_NDregion`` and may be mixed.

Finite location endpoints are translated from spectrum to region coordinates;
unbounded endpoints and non-location parameters retain their meaning.
The input bounds and parameter lists are not modified. Regional lineshapes
with a length-dependent parameter count, such as ``scale``, retain their
usual regional parameter convention. Earlier ``fit_spectrum`` versions could
raise ``TypeError`` while translating the documented unbounded forms.

User Functions
--------------

``estimate_scales`` sums each local region along the axes other than
``scale_axis``, divides by the first projected value, and omits that leading
one from the returned parameters. Integer sums use exact accumulation before
conversion to floating point. Finite floating/complex inputs use a local
high-precision fallback if projections or ratios become nonfinite, without
rescaling away small residuals. Ordinary floating projections are unchanged. The first
projected value must be nonzero for identifiable ratios. Floating/complex
output dtypes are retained; integer inputs produce floating-point parameters.

For a one-point ``scale`` dimension, supply an empty parameter list: its
shape is the constant one and only the peak amplitude is fitted. For example,
``fit_NDregion(data, ['s'], [[[]]], [1.0])`` fits a one-element array.
Simulation may sum several amplitudes, but one observed point cannot determine
multiple free amplitudes separately. A single-point, single-amplitude fit has
no residual degrees of freedom: with ``error_flag=True`` its amplitude error
is ``None`` and its shape parameter/error lists are empty. Earlier versions
raised ``ValueError`` while splitting the empty shape parameters.

These are the functions the majority of users will use from the linesh module.

.. autosummary::
    :toctree: generated/

    fit_spectrum
    fit_NDregion
    sim_NDregion

    add_to_table
    pack_table
    unpack_table
    estimate_scales


Developer Functions
-------------------

These functions are typically not used directly by users.  Developers who
want fine control over lineshape fitting may be interested in these
functions.

.. autosummary::
    :toctree: generated/

    make_slist
    split_list
    calc_errors
    s_NDregion
    s_single_NDregion
    err_NDregion
    f_NDregion
