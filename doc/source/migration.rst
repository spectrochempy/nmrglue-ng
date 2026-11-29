Coming from nmrglue?
====================

What changes beyond installation
--------------------------------

nmrglue-ng continues the original project and preserves its history and
attribution. Alongside maintenance and additional readers, it corrects
defects in the original I/O, processing and analysis code. Keeping the same
``import nmrglue`` does not mean every numerical result stays unchanged.

The changes include corrected spectral axes and dimension order, complete
complex transforms for real inputs, quadrature balancing, bounded fitting and
uncertainties, and working filters. RNMRTK corrections also cover carrier units,
permuted layouts, real/complex packing and export order. Earlier integration,
baseline and peak-picking corrections remain relevant when moving from the
historical package.

Structured interop results additionally expose samples, physical axes,
components, acquisition domains and applied normalization explicitly. These
profiles have bounded coverage; decoding a format does not automatically
qualify its complete processing workflow.

Use the :doc:`release notes <whats-new>` to check availability in your installed
version. Changes not yet listed in a published release remain development
changes. Record your previous environment and compare the workflows that
matter to you against known data before replacing it.

Install in a separate environment
---------------------------------

Install ``nmrglue-ng`` in a new environment using the :doc:`installation guide
<install>`. Both distributions provide the same ``nmrglue`` Python package,
so use one distribution per environment.

Keep ``import nmrglue as ng`` and your existing format reader calls.
For example, ``ng.pipe.read(path)`` still returns the header dictionary and
the data array. If you want to try a complete workflow, use the downloadable
FID and notebook in :doc:`getting-started/index`.

Check results affected by fixes
-------------------------------

The current correction campaign particularly affects the following workflows.
Consult the release notes for availability in your installed version.

* Retry Varian reads whose ``nbheaders`` word contains metadata flags such as
  ``S_NI3``. Readers now count only the low four bits when locating samples.
  Regenerate affected exports whose header flags were previously interpreted
  as extra physical headers or inflated the declared block size. The original
  encoded word remains available in the dictionary and file header.

* Regenerate Varian exports whose automatically generated block headers
  declared real floating-point data despite integer, complex or spectrum
  file flags. Both writers now preserve the six supported common file flags
  in generated block headers. This changes header metadata rather than sample
  values; explicitly supplied block headers retain their existing handling.

* Rebuild ppm, Hz and time scales or limits from ``pipe_proc.make_uc`` and
  ``pipe_proc.unit_conversion``. Their endpoints now correspond to samples
  1 through N, matching the existing scalar conversions. Remove manual
  one-point axis compensations when adopting the corrected scales.

* Recompute masked ``linesh.fit_NDregion`` and ``linesh.fit_spectrum`` uncertainty
  estimates. Residual variance now uses the selected sample count rather than
  the full array size. Fits with no residual degrees of freedom return ``None``
  uncertainties, consistently with unavailable covariance. Fitted peak values
  retain their existing meaning.

* Recompute center uncertainties from ``linesh.fit_spectrum(..., error_flag=True)``.
  Standard errors no longer include the region origin; peak coordinates still
  use the full spectrum coordinate system.

* Re-decode original Varian block headers before regenerating exports with
  NI2 phase, absolute-value or power modes. Their masks are now ``0x800``,
  ``0x1000`` and ``0x2000``; older decoded flag dictionaries may be incorrect.
  Recover flags from the original raw metadata rather than reusing those
  dictionaries. Phase-angle modes remain unrepresented; use ``repack=False``
  when retaining a raw word containing such bits. Sample values are unchanged.

* Regenerate Varian exports written with an explicit ``blockheader`` list
  and ``repack=True`` if their block metadata differ. Both writers now repack
  each header instead of repeating the first block's index, phases and counters.
  Sample payloads and the ``repack=False`` path retain their existing behavior.

* ``linesh.unpack_table`` now returns the documented reusable parameter list,
  suitable for direct fitting and indexing. Wrap it in ``iter(params)`` if a
  custom consumer specifically needs an iterator.

* Recompute ``proc_base.smo`` and ``proc_base.center`` results when the radius
  makes both edge windows overlap or exceeds the vector length. Each moving
  mean now counts the available samples once, without double normalization or
  out-of-bounds indexing. Output dtype is retained; the NMRPipe wrapper keeps
  its separately defined left-edge treatment.

* Recompute spectra processed by ``proc_base.roll``, ``proc_base.cs`` or
  ``pipe_proc.cs`` with zero points and ``neg=True``: these calls now leave
  all samples intact instead of negating the complete spectrum. Nonzero
  integer shifts retain their wrapped-sample sign convention.

* Callers using ``voigt_sigmagamma.pnames`` should use ``sigma`` and ``gamma``
  instead of ``fwhm_gauss`` and ``fwhm_lorentz``. These labels now describe the
  existing Gaussian standard deviation and Lorentzian half-width parameters;
  positional simulation values and ``voigt_fwhm`` labels are unchanged.

* Recompute widths from ``center_fwhm_bymoments``: the second raw moment is
  now divided by total intensity before subtracting the squared center.
  Single-sign profiles retain their width when their amplitude or polarity
  changes. The historical Gaussian conversion factor 2.3548 is unchanged.

* ``mark_dseg`` and ``mark_useg`` leave an already masked starting point
  unchanged. Recompute custom marking workflows whose prior labels were
  overwritten by repeated or masked seeds. Retry inputs with scalar
  ``ma.nomask`` that previously failed on mask indexing; valid unmasked
  traversal and underlying numeric data are preserved.

* Seeded segmentation now uses the same strict threshold as whole-array
  searches: above for connected/downward, below for nconnected/upward.
  Recompute segments started at a value equal to the threshold or involving
  a NaN comparison; an ineligible seed now returns no nodes instead of a false
  segment. Values just past the threshold retain their previous eligibility.

* Regenerate affected RNMRTK low-memory exports from original arrays when
  their input bytes did not match the declared format, especially a different
  byte order or precision wider than float32/complex64. ``write_lowmem`` now
  converts each trace to the declared format before writing, matching ``write``.

* Reload RNMRTK complex files whose byte order differs from the host, using
  either reader. Regenerate exports made from nonnative or complex128 input
  arrays: component packing previously reinterpreted their bytes as native
  float32. The supported file precision remains float32/complex64; numeric
  conversion now precedes packing, including for noncontiguous arrays.

* Retry one-dimensional RNMRTK ``read_lowmem`` indexing and exports from
  those lazy arrays. An empty indirect-coordinate tuple now selects trace zero
  instead of raising ``IndexError``; existing axis order and squeezing remain.

* Text-table exports retain the byte order of nonnative field dtypes. Rewrite
  earlier exports from their original arrays if downstream code needs the
  exact dtype schema; text values and native dtype formatting are unchanged.

* Reload tables with one Unicode column from their original files. NumPy's
  single-field structured conversion could replace non-ASCII tokens with
  ``None`` text truncated to the field width. The reader now uses scalar
  Unicode conversion before restoring the named record dtype.

* Byte-string table fields now write their ASCII content, without Python's
  ``b'...'`` representation. Regenerate affected exports from original arrays;
  values truncated during an earlier read cannot be recovered automatically.
  Empty tokens, whitespace, ``#``, control characters and non-ASCII bytes now
  raise ``ValueError`` before opening the output. Use Unicode fields for
  non-ASCII labels; the table format has no quoting for whitespace or ``#``.

* Text tables use UTF-8 explicitly and retain Unicode field widths in
  characters (``U3`` stays ``U3``, rather than becoming ``U12``). Convert
  legacy tables saved in another locale encoding to UTF-8 before reading.
  Rewrite earlier exported schemas from the original dtype if their Unicode
  widths were inflated; existing text values are not shortened automatically.

* RNMRTK unit conversion now interprets the carrier in ppm and multiplies it
  by the observation frequency in MHz to obtain Hz. Rebuild axes created with
  ``make_uc`` and compare peak positions with an independently referenced
  spectrum, including when the layout permutes dimensions.
* Order-one linear prediction now keeps a one-element filter when roots are
  stabilized or the filter direction is reversed. Retry predictions that
  previously failed with ``TypeError: len() of unsized object``.
* Forward/backward averaged linear prediction now uses one coefficient per
  pole even with ``bad_roots=None``. Retry ``mode="fb"`` or ``mode="bf"``
  predictions that previously failed because of coefficient broadcasting.
* Real-valued linear-prediction filters now retain a real leading polynomial
  coefficient. Retry real-input predictions that previously failed in
  ``find_roots`` when converting a complex scalar into a real array.
* ``pipe_proc.lp`` with the default ``pred`` now doubles the vector for
  ``append="after"`` for every filter mode. Specify ``pred=1`` to retain the
  earlier one-point extension. ``append="before"`` still replaces one point
  by default without extending the array.
* Explicit LP ``x1``/``xn`` bounds now select an inclusive window in original
  one-based coordinates. Recompute predictions whose selected model region
  excluded its last point or was shifted after replacing a prefix. Remove
  endpoint workarounds; for ``append="before"``, select retained input points
  after the replaced prefix. Out-of-range windows now raise ``ValueError``.
* Generic ``pipe_proc.apod(..., hdr=True)`` now selects the stored window code
  and preserves its saved parameters before dispatch. Retry calls that failed
  on floating header codes, and recompute results from integer-coded headers
  whose saved parameters were replaced by defaults.
* TM/TRI windows now accept integer-valued floating point counts, including
  counts restored from a serialized NMRPipe header. Retry those calls and the
  default trapezoid call if they failed in NumPy's point-count arguments.
  Fractional counts remain invalid; existing integer window weights are unchanged.
* The Cholesky method is accepted by ``proc_lp.lp_model``. Re-run models that
  previously failed before calculation with ``method="cholesky"``.
* The mean-image callback and real-channel filters now complete instead of
  failing. ``pipe_proc.img`` converts each full size ``2 * width + 1`` to an
  integer, preserving the existing min/max truncation convention. Retry
  affected pipelines; do not reuse an input array partly modified by an
  earlier failed in-place filter.
* Thresholded ``pipe_proc.img`` now returns an ordinary array and selects
  contributors strictly above the threshold in each channel. Retry workflows
  that failed on ``MaskedArray.real``. Empty selections give zero; input arrays
  are preserved on this thresholded path. Recompute any earlier results whose
  neighborhoods included below-threshold samples. Wrapped edges, upper-middle medians
  and population standard deviation retain the existing SciPy conventions,
  which can differ from NMRPipe.

* Real-input phase correction returns complex arrays
  from ``proc_base.ps``, ``ps_exp`` and ``pipe_proc.ps``. Real inputs start
  with a zero imaginary component unless the wrapper's ``ht=True`` option
  reconstructs it first. Recompute earlier real-input phase corrections:
  the phase factor lost its imaginary part, and inverse mode could amplify
  the signal instead of rotating it. Select ``result.real`` explicitly if
  needed after phasing. The wrapper updates complex-packing header flags,
  including for transposed 2D data, so the full result survives writing.

* RNMRTK exports honor ``dim_order`` in
  both ``create_dic`` and ``converter.to_rnmrtk``. Regenerate exports that used
  this option: numbered metadata and storage-layout labels could disagree,
  and the converter previously ignored the option. Array storage order is
  retained; metadata numbering follows the requested permutation. Complex
  direct-axis point counts are also preserved when odd. Invalid permutations
  raise ``ValueError``.

* RNMRTK reads use the real/complex
  type of the fastest storage dimension in both ``read`` and ``read_lowmem``.
  Reload files with permuted layouts and mixed real/complex dimensions;
  earlier readers could expose interleaved components as separate real
  points or combine real samples into incorrect complex values.

* Corrected frequency-shift directions make
  ``pipe_proc.fsh(dir='rs')`` shift right and ``dir='ls'`` shift left.
  Reprocess earlier wrapper shifts, especially when ``sw=True``: the old
  samples moved opposite to the header calibration. Remove any manual sign
  compensation. The existing positive-to-left convention of the lower-level
  ``proc_base.fsh`` and ``fsh2`` functions is retained and now documented.

* Real-input low-level frequency shifts return complex
  output from ``proc_base.fsh`` and ``fsh2`` for real arrays. Recompute earlier
  shifts of real data: the discarded phase could split peaks and change
  signal power. Inspect the complex result before selecting its real channel.
  Existing complex-input transforms retain their convention.

* Bounded fits return ``None`` for
  covariance when a fitted parameter reaches a bound. The transformation
  is singular at an endpoint even if its floating-point derivative is
  nonzero. Endpoint detection also covers inward rounding during parameter
  reconstruction. Reassess earlier uncertainties for such fits: numerical and
  analytic Jacobians could yield misleadingly different covariance values.
  Lineshape parameter errors are also unavailable; fitted values and
  interior covariance calculations retain their behavior. This does not
  qualify uncertainty estimates arbitrarily close to a bound.

* RNMRTK dimension mapping associates each
  array axis with the numbered dimension in its storage layout. Recompute
  ``make_uc`` axes and ``guess_udic`` metadata for cyclic 3D/4D permutations;
  earlier mappings could select another dimension's frequency, carrier,
  width, domain or size. ``find_array_dim`` now returns the zero-based
  inverse of ``find_dic_dim``. Stored samples and file layout are unchanged.

* Automatic quadrature correction preserves the real
  channel and orthogonalizes and balances the imaginary channel using an
  amplitude gain. Reprocess spectra corrected with ``qart_auto`` or
  ``pipe_proc.qart(auto=True)``; earlier output could introduce imbalance
  even for ideal data. Recompute stored ``gram_schmidt`` coefficients, which
  now match ``qart``'s amplitude/leakage convention. Empty, real-only,
  nonfinite or dependent channels raise ``ValueError``. Manual ``qart``
  coefficients retain their meaning. Automatic estimation can still be
  unsuitable for signals symmetric about the spectral center.

* Bounded analytic-Jacobian fits evaluate the
  residual and its derivatives in consistent transformed coordinates.
  Refit models that used ``leastsqbound`` with both ``bounds`` and ``Dfun``;
  earlier successful convergence codes could accompany incorrect parameters.
  Numerical-Jacobian fits and fits without bounds retain their behavior.

When comparing results with an older environment, record both package
versions. Use the checks below for workflows you rely on, and consult the
:doc:`release notes <whats-new>` for all changes between those versions.

* Since nmrglue-ng 1.4.0, distribution-baseline correction interprets
  ``wd`` as a positive integer half-width: up to ``2*wd+1`` centered samples.
  Signal segments use both locally averaged boundaries and the final smoother
  is a clipped mean, following the non-diffusion-edited published routine.
  Earlier results used misaligned windows and different interpolation and
  smoothing; recompute affected corrections and derived integrals. Flat and
  short spectra now work. Invalid, masked or wholly signal-classified inputs
  raise ``ValueError``. Broad weak peaks can still be removed as background;
  inspect the estimated baseline before quantitative use.

* Complex FFTs promote real
  arrays to a complex result in ``fft``, ``ifft`` and their positive-exponent
  and normalized variants. Earlier calls discarded the imaginary component
  with a warning, so transform/inverse round trips could lose information.
  Recompute affected transforms and downstream spectra. To select only the
  real component, use ``.real`` explicitly after the transform. Complex-input
  behavior and the separately packed real transform ``rft`` are unchanged.

* Since nmrglue-ng 1.4.0, zero-offset JMOD rotates complex data by
  -90 degrees when the effective modulation offset is zero, matching NMRPipe.
  Re-run affected JMOD processing and downstream spectra; nonzero offsets
  and the lower-level ``proc_base.jmod`` window retain their behavior.

* Fitting corrections restore
  ``leastsqbound(full_output=True)`` and lineshape ``error_flag=True`` with
  current NumPy. Covariance accounts for MINPACK pivot indexing and the bound
  transformation in external parameter units. Recompute earlier reported
  uncertainties when comparing environments. A zero transformation derivative
  at a bound leaves covariance unavailable; the fit parameters remain usable
  subject to the solver's convergence status.

* Since nmrglue-ng 1.4.0, automatic HT preserves the requested
  ``zf`` value outside mirror mode. ``auto=True`` no longer adds padding
  implicitly, matching NMRPipe 13. Recompute affected Hilbert transforms of
  non-power-of-two arrays; pass ``zf=True`` to request the former padding.

* Since nmrglue-ng 1.4.0, real-input TP nohyper represents the new
  complex last axis as adjacent real/imaginary pairs and records its true size.
  The returned array can therefore become complex and have half as many last
  axis elements. Re-run affected transposes and exports; earlier files could
  mix quadrature components or carry an incorrect real-axis size.

* Since nmrglue-ng 1.4.0, slow positive-threshold detection returns one
  segment per detected peak, including an empty list when no peak is present.
  Calls with ``find_segs=True`` previously failed or returned an empty tuple;
  re-run workflows that could not complete this segmentation.

* Since nmrglue-ng 1.4.0, integration clips converted bounds
  to the available data instead of interpreting negative indices from the
  end of the spectrum. Uncertainty counts the actual selected bins. Recompute
  integrals and uncertainties whose limits exceeded the data domain; empty
  noise windows now raise an error rather than returning NaN estimates.

* Since nmrglue-ng 1.4.0, metadata comparison rejects missing keys
  regardless of dictionary argument order. Review earlier validation results
  that used ``misc.isdicsimilar`` or ``pair_similar``: metadata present only in
  the second dictionary could previously pass unnoticed. Explicitly ignored
  NMRPipe display fields remain excluded when requested.

* Since nmrglue-ng 1.4.0, linear-baseline node windows use the available
  samples when a node's averaging window reaches a trace boundary. Re-run
  baselines and derived integrals if earlier edge windows produced NaN values.

* Since nmrglue-ng 1.4.0, ACME input validation rejects constant,
  nonfinite or insufficient spectra before optimization. Earlier calls could
  return initial phases after invalid score divisions; treat those outputs
  as unvalidated. Custom scoring functions retain their own input contract.

* Since nmrglue-ng 1.4.0, iterative noise estimation updates the median after
  every rejection step in distribution-based baseline correction. Recompute
  affected noise thresholds and downstream baselines when comparing results.
  This fix does not qualify the complete baseline interpolation algorithm.

* Since nmrglue-ng 1.4.0, negative-threshold segmentation estimates
  negative peak widths and signed volumes from samples below the threshold.
  Re-run affected threshold peak picking; these paths previously selected
  empty or incorrect segments. This does not qualify the separate legacy
  slow-window iterator implementation.

* Since nmrglue-ng 1.4.0, constant-baseline correction uses the actual selected
  sample count at ``cbf(last=100)``. Recompute affected baselines and derived
  integrals if the previous residual offset mattered. Intermediate percentages
  retain their historical sample selection, including one trailing sample at
  zero percent. Empty traces and percentages outside 0--100 are rejected.
* Since nmrglue-ng 1.4.0, Spinsolve metadata identifies ``spectrum.1d``
  and ``spectrum_processed.1d`` as frequency-domain in ``guess_udic`` when the
  dictionary comes from ``read``. Avoid applying another FFT to those spectra.
  Legacy dictionaries without the selected filename keep their previous
  time-domain default. Calibration and the stored coordinate array are unchanged.

* Since nmrglue-ng 1.4.0, NUS validation rejects repeated or out-of-grid
  increments, inconsistent trace counts and invalid acquisition or quadrature
  permutations. Check earlier expansions for overwritten or misplaced FIDs.
  Combine repeated acquisitions explicitly before calling ``expand_nus``.
  Narrow-integer NumPy coordinates are also expanded without scalar overflow;
  re-expand earlier grids if those coordinate dtypes were used.
* Since nmrglue-ng 1.4.0, Bruker integer conversion scales very small
  and large signals into the documented integer range instead of losing them
  to truncation or overflow. Nonfinite inputs are rejected and the conversion
  helper no longer modifies its input. Check earlier ``write_pdata`` exports
  made with automatic scaling. This normalization sets an arbitrary intensity
  scale; it does not infer or update ``NC_proc`` for absolute calibration.

* Since nmrglue-ng 1.4.0, nD JCAMP-DX FID recognition returns pages
  for ``DATA TYPE=nD NMR FID`` instead of reporting no data. For these FIDs,
  ``guess_udic()`` now identifies the direct dimension as time-domain and
  computes its spectral width as ``(size - 1) / (LAST - FIRST)`` in seconds.
  Recompute direct-axis metadata previously inferred as frequency-domain.
  This does not qualify indirect quadrature or multidimensional processing.

* Since nmrglue-ng 1.0.0, axes reconstructed from descending processed
  JCAMP-DX spectra preserve the declared first and last coordinates.
* Since nmrglue-ng 1.1.1, integration noise estimates use the same bin width
  or volume as the integral. This can change uncertainty estimates.
* Since nmrglue-ng 1.2.2, ``ng.proc_lp.cadzow()`` processes each row of a 2D
  array. Earlier versions returned the input unchanged for 2D arrays.
  Re-run Cadzow if you need to compare previously processed 2D results.

* Since nmrglue-ng 1.2.3, Varian reads warn and retain the complete flat
  trace matrix when declared multidimensional geometry conflicts with the
  binary data. Check the warning before treating the leading axis as a
  calibrated indirect dimension. Use ``legacy_layout=True`` if a consumer
  expects the historical singleton-trace presentation.
* Since nmrglue-ng 1.2.3, integration uncertainty remains nonnegative
  after normalization against a signed reference integral. A zero
  reference integral raises an error. Recompute previously normalized
  uncertainties when comparing results.
* Since nmrglue-ng 1.2.3, peak-minima automatic phasing evaluates the
  samples available when a scoring window reaches a spectrum boundary.
  Re-run automatic phasing if edge peaks affected the earlier result.

* Since nmrglue-ng 1.2.4, SIMPSON XYREIM reads validate the complete
  coordinate grid. The axes follow first occurrence order, and every sample
  is placed at its coordinate pair. Use ``legacy_layout=True`` to reproduce
  the ascending axes of historical SpectroChemPy imports. Incomplete grids
  and truncated TEXT data raise an error.

* Since nmrglue-ng 1.3.0, ``autops(data, "acme")`` rejects multidimensional
  arrays. Earlier versions scored differences along the first axis while
  applying phase along the last. Recompute affected results on individual
  traces or use a custom score with an explicit multidimensional convention.
* Since nmrglue-ng 1.3.0, the universal dictionary for JEOL 2D data follows
  the array order, with indirect F1 on rows and direct F2 on columns.
  Rebuild the axes and check any peak coordinates or exports based on the
  earlier metadata order.
* Since nmrglue-ng 1.3.1, Tecmag unit conversion recovers
  the referenced frequency axis for even-length processed 1D TNT
  spectra stored in descending TNMR order with valid reference metadata.
  Rebuild the axis and compare peak positions with the referenced TNMR
  spectrum. See :doc:`release notes <whats-new>` for release availability.

* Since nmrglue-ng 1.3.1,
  ``bruker.guess_udic(..., strip_fake=True, pdata=True)`` retains the
  calibrated axis derived from processing parameters. Use ``pdata=True``
  to select those parameters when acquisition parameters are also present.
  Rebuild the axis and check previously reported peak positions and spectral
  widths.
* Since nmrglue-ng 1.3.1, the JCAMP-DX reader accepts compact 2D NTUPLES
  with signed axis factors and truncated F2 line anchors. Re-import affected
  exports and check peak positions against the source. Re-read XYW and XYM
  tables if downstream results depend on peak widths or multiplicities.
* Since nmrglue-ng 1.3.1, interop rejects arrays with active
  NumPy masks.
  Check earlier results if an input mask might have been discarded. Resolve
  the missing values explicitly before passing data to interop.

* Since nmrglue-ng 1.3.2, JEOL 2D reads retain both ends of the valid
  acquisition window, preserve complete indirect quadrature pairs, and read
  regular float32 storage. Uniform complex/complex acquisitions can be
  normalized as two branches with calibrated time coordinates. Re-import
  affected JDF files and check array shapes, time axes and downstream
  transforms. The legacy presentation retains its historical signs.
* Since nmrglue-ng 1.3.2, the JEOL reader recovers the final acquisition
  parameter when the declared block confirms an inclusive last index. Re-read
  affected JDF files before using previously missing acquisition metadata.

These versions describe when the fixes landed in nmrglue-ng. For a dated
upstream reference, see the
`nmrglue source at cd0c2c9 (8 October 2026)
<https://github.com/jjhelmus/nmrglue/tree/cd0c2c9d1cac4f1125a89dbe6ecdcd8ca194b59d>`_.

Limits still outside this correction campaign
-----------------------------------------------

The added regressions do not establish complete parity with every NMRPipe
operation. In particular, fractional or complex-input FSH can differ from
NMRPipe, and the historical GM coefficient remains ``0.6`` rather than its
exact current NMRPipe counterpart.

Known defects still affect RNMRTK complex big-endian data and one-dimensional
low-memory reads; the corrected native-endian layout tests do not resolve
those paths. Use the explicitly
validated parameter paths and independently check results for other cases.
Automatic quadrature estimation remains unsuitable at extreme channel
imbalance and for some symmetric signals. These are limitations of the
current campaign, not additional capabilities claimed by the release.

Increasing JCAMP-DX frequency axes
----------------------------------

For processed JCAMP-DX spectra with increasing Hz or ppm coordinates,
use ``uc_from_udic()`` or ``glue.make_uc()`` to reconstruct coordinates
in sample order. Check that the first and last coordinates agree with
the source before comparing peaks or exporting the spectrum.
See :ref:`jcampdx-increasing-frequency-axes` for compatible exports and
details of the axis reconstruction.

When to use interop
-------------------

Keep using format readers and the universal dictionary for existing
processing and conversion workflows. Use the optional ``nmrglue.interop``
layer when another library needs named components, axes, or explicit
storage conventions. Coverage varies by format and profile.

The first published profile, introduced in nmrglue-ng 1.1.0, reads
processed Bruker/TopSpin 1D data. The
`stable interop reference
<https://nmrglue-ng.readthedocs.io/stable/reference/interop.html>`_ describes
the API available in the latest release. The :doc:`interop guide
<tutorials/interop>` and :ref:`interop-profile-table` on this site describe
the API for this documentation version.

Raw JCAMP-DX and two-dimensional processing
-------------------------------------------

The legacy reader's ``show_all_data=True`` returns all decoded R/I pages;
``guess_udic()`` still describes only the direct dimension. This is useful
for inspecting storage, but does not establish indirect quadrature.

nmrglue-ng 1.4.0 introduced the explicit ``jcampdx-fid-2d`` interop profile
for regular ``T1,T2,R,I`` NTUPLES with one real/imaginary pair per increment.
Normalization requires both a declared non-phase-sensitive acquisition
scheme and caller confirmation ``quadrature="qf"``, plus an explicit
complex-sign choice. The output can use the SpectroChemPy NMR plugin's
existing QF processing path; no experiment-name inference is needed.

This profile retains time-domain samples and axes. It applies no digital
filter correction, FFT, phasing or chemical-shift reference.

nmrglue-ng 1.5.0 additionally normalizes declared echo/anti-echo with
simultaneous DQD acquisition. Choose ``quadrature="echo-antiecho"``, confirm
``confirm_adjacent_pairs=True`` and supply ``indirect_dwell_s`` from validated
acquisition provenance. The stored T1 row grid alone does not establish the
time between physical pairs. Normalization preserves the first and second
complex traces as two channels; reconstruction belongs to processing.
Any recorded group delay remains unapplied and can be used explicitly by
the plugin's common processor. The EPFL HSQC qualification covers four
TopSpin compression modes, native Bruker parity and signed NMRPipe planes,
with and without phase-domain digital-filter correction. This does not
establish absolute phase or chemical-shift references for every acquisition.
nmrglue-ng 1.5.0 also accepts declared ``quadrature="states"`` or
``quadrature="states-tppi"`` under the same explicit pair/dwell/DQD conditions.
They expose four stored planes (rr, ri, ir, ii). States-TPPI alternation is
recorded as declared but not applied, so processing applies it once. The
plugin's explicit ``conversion_profile`` must agree with the declared mode.
Native acquisitions exported by TopSpin in four compression modes reproduce
their native channels and common FFT results; matrix DFTs and synthetic
NMRPipe checkpoints qualify the signed components. Reading does not establish
an absolute experimental phase or chemical-shift reference.
Changing the JCAMP compression does not change that physical scope.


Real 2D JCAMP-DX spectra exported by TopSpin
--------------------------------------------

nmrglue-ng 1.5.0 accepts ``VAR_DIM=(ny,nx,nx)`` exports in
``jcampdx-spectrum-2d``: the dependent dimension describes one page.
Positive coordinate factors are accepted for this layout. F1 PAGE values
are physical coordinates and are not multiplied by F1 FACTOR; endpoint
agreement accounts for their written decimal precision. F2 remains the
declared FIRST/LAST grid, checked against all line anchors.

Only the exported real plane is returned. In the qualified TopSpin 4.5.0
examples, even RSPEC+ISPEC exports contain F1,F2,Y with no imaginary pages.
The real values reproduce unscaled native ``2rr`` counts. YFACTOR is applied,
but vendor ``NC_proc``, scan/gain scaling and chemical-shift references are
not inferred. Retain native 2ri/2ir/2ii separately when their information is
needed. These frequency-domain data are not raw FIDs and must not receive
another Fourier transform. Reimporting a previously rejected file is sufficient;
existing supported layouts keep their behavior.

Explicit ppm calibration of processed 2D spectra
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

nmrglue-ng 1.5.0 accepts ``axis_reference`` in ``normalize`` for
``jcampdx-spectrum-2d`` when both declared axes are in Hz. Supply both axes:

.. code-block:: python

   referenced = ng.interop.normalize(result, axis_reference={
       "F1": {"reference_frequency_mhz": 100.0, "point_index": 0,
              "ppm": 12.0, "source": "processing"},
       "F2": {"reference_frequency_mhz": 400.0, "point_index": 0,
              "ppm": 10.0, "source": "processing"},
   })

Here ``point_index`` is zero-based and identifies a known point in each
axis. The conversion is ``ppm[j] = ppm_anchor + (Hz[j] - Hz_anchor) / MHz``.
These illustrative numbers must be replaced with the experiment's references.
For a full native Bruker processed grid, use ``proc2s`` for F1 and ``procs``
for F2: ``SF`` supplies MHz and ``OFFSET`` supplies the ppm at index zero.
The resulting native grid is ``OFFSET - j * SW_p / (SF * SI)``; the bin width
uses ``SI``, not ``SI - 1``. Acquisition ``SFO1`` can differ from processing
``SF`` and is not substituted automatically.

Data values and sample order are unchanged. Reference provenance is retained
in the normalized acquisition and its operations. ``source`` defaults to
``unknown``; it can also be ``processing`` or ``acquisition``. Missing axes,
invalid or nonfinite references, and already ppm axes are rejected. Without
this option the declared coordinates are preserved. No F1 reference is
inferred from direct-dimension SHIFT REFERENCE or repeated vendor fields.
This option concerns already processed real spectra; it does not calibrate
a Fourier transform of raw 2D FIDs.

Explicit physical dwell for QF JCAMP FIDs
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

nmrglue-ng 1.5.0 optionally accepts ``indirect_dwell_s`` for QF
normalization. Supply it only from known acquisition provenance when the
declared T1 grid is not the physical evolution step. Without the option,
QF retains the declared grid. The input read result and sample values are
unchanged; normalization records both declared and caller-supplied dwell,
its source, and an unscaled time-coordinate operation. No vendor field is
selected automatically. Adjacent-pair confirmation remains invalid for QF.


Declared TPPI and QSEQ JCAMP FIDs
---------------------------------

nmrglue-ng 1.6.0 accepts ``quadrature="tppi"`` or ``"qseq"`` for declared
real-F1 JCAMP 2D FIDs with direct simultaneous QSIM or DQD acquisition. Supply
``indirect_dwell_s`` from independent acquisition provenance and choose
``conjugation`` explicitly. The exported T1 row interval does not establish
the physical TPPI/QSEQ dwell; no automatic factor-of-two correction is made.
Adjacent-pair confirmation is not accepted for these modes.

The result preserves one complex F2 trace per F1 sample in the common
``tppi-stored-2d`` contract. QSEQ applies its ``++--`` sign alternation before
processing and records both that operation and the original scheme. TPPI
samples receive only the requested conjugation. The input read result is
unchanged. No FFT, phasing, digital-filter correction or ppm reference is
implicit. Filter delay metadata remains unapplied and can be unknown.
The accepted direct-mode declarations are ``SIMULTANEOUS`` (QSIM) and
``SIMULTANEOUS (DQD)``. Missing, sequential or unknown declarations are
rejected. This extension does not relax the DQD requirement of the separate
States-family and echo/anti-echo normalizers.

Values remain in the JCAMP sample units, including its explicit NTUPLES
factors. A Bruker ``NC`` record is retained as metadata without implicitly
rescaling these samples. A comparison with native TopSpin intensities must
account for the native raw ``NC`` and processed ``NC_proc`` separately.
QSIM does not imply a zero filter delay: processing still requires an explicit
valid filter descriptor.

The QSIM path is additionally checked using a QSEQ pseudo-raw SER generated
by TopSpin 4.5.0 from a known spectrum, inverse ``iqr`` in F1 and ``iqc`` in
F2, then ``genser``. All four raw JCAMP codecs decode exactly; the companion
plugin checks four FFT planes and ppm axes against TopSpin, with the recorded
integer raw ``NC=2`` accounted for only in the reference comparison. This is
a synthetic conversion/processing reference, not an experimental QSEQ
acquisition or a digital-filter qualification. See the
`QSEQ/QSIM qualification
<https://www.spectrochempy.fr/projects/nmr/latest/reference/interop.html#qseq-qsim-generated-reference>`_.

The numerical convention is checked with synthetic matrix DFTs and controlled
TopSpin processing. Experimental TPPI decoding is additionally checked on the
CC0 `Young lab dataset
<https://github.com/the-young-lab/2025-indole-azo-sterics/tree/73af741bff1059a2a8491254a5f765644b985952>`_,
under ``Data for SI/1H and 2D NOESY NMR``: ``OMe-PAI-H cis NOESY`` and
``OMe-PAI-H trans NOESY/1``. Both declare ``acqu2s.FnMODE=3`` and direct
``acqus.AQ_mod=3``; neither is States-TPPI. Their complete SER/acqus/acqu2s
folders are public, with 256 by 1024 complex samples and ``GRPDLY=76``.

TopSpin 4.5.0 exports in FIX, PACKED, SQUEEZED and DIFF/DUP reproduce the
native complex samples exactly through ``read(..., profile="jcampdx-fid-2d")``.
Processed real 2D exports reproduce the stored TopSpin RR plane exactly through
``profile="jcampdx-spectrum-2d"``. This is stored-value parity, not automatic
``NC_proc`` or NS/RG intensity normalization. On copied acquisitions, an
uncorrected four-plane FFT is separately qualified in the `plugin workflow
<https://www.spectrochempy.fr/projects/nmr/latest/reference/interop.html#public-experimental-tppi-qualification>`_.
Its physical dwell is supplied from native TPPI metadata, not inferred by the
normalizer. The filter descriptor retains its unapplied 76-point delay.

On these two native TPPI acquisitions, explicit F2 phase compensation of the
76-point delay is additionally qualified against TopSpin 4.5.0 ``PKNL=yes``
in the `plugin filter workflow
<https://www.spectrochempy.fr/projects/nmr/latest/reference/interop.html#tppi-digital-filter-phase-compensation>`_.
It preserves F2 size and grids and records an applied correction without changing
the input. This remains a processing step: the normalizer keeps the delay
unapplied. No correction is inferred during reading.

Native indirect-QSEQ acquisitions, other filters, time-domain TPPI correction,
absolute experimental phase and full TPPI/QSEQ vendor recipes remain unqualified.
The automatic native Bruker TPPI/QSEQ processing guards are unchanged.

The acquisition-mode definitions are documented in the Bruker
`Acquisition Reference <https://nmrcore.chem.kuleuven.be/media/files/guides/bruker_manuals_4.2.0/acquisition-reference.pdf>`_
under ``FnMODE``. The Bruker
`Processing Reference <https://nmr.chem.ucsb.edu/docs/Bruker_NMR_Manuals/processing-reference_v007.pdf>`_
distinguishes the real F1 transforms used by TPPI and QSEQ.
