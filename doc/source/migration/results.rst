Results to recheck
==================

Use this checklist for the workflows you actually used. Consult the
:doc:`release notes </whats-new>` to check availability in your installed version.
This checklist groups both released and development corrections by workflow;
it is not a release chronology. Keep original data and scripts when recomputing
results.

.. contents:: By workflow
   :local:
   :depth: 1

.. _migration-recent-results:

Recheck axes, acquisitions and baselines
----------------------------------------

* Recreate conversions built with
  :func:`~nmrglue.fileio.fileiobase.uc_from_freqscale` and ``unit="khz"``.
  A coordinate of 10 kHz is now 10,000 Hz. Remove compensating input
  rescaling and recompute peak coordinates and integration limits that
  used the old axes.
* Re-read original NMRPipe 3D plane series with a real time-domain or
  complex frequency-domain direct axis. Re-read 4D plane series that
  appeared empty or truncated. Check axis order, shape and quadrature
  before reprocessing. Some uncalibrated 4D crops still require separate
  validation. For a plane series whose recorded storage sizes agree
  with its file count, recheck shapes against the stored planes if
  the calibration sizes differ. Eager reads keep axes of length one.
  Keep plane series in separate directories so stale files from other
  exports do not affect discovery. Regenerate 4D streams whose headers
  recorded the wrong real fourth-axis size from their original samples
  and metadata.
* Rewrite Bruker parameter files from the original metadata if NumPy
  values were dropped or written incorrectly. Unsupported values raise
  ``TypeError``. Bare ``yes`` and ``no`` in arrays are read as booleans.
  Use ``<yes>`` and ``<no>`` for literal text in existing files.
* Regenerate real Bruker FIDs exported via
  :meth:`~nmrglue.fileio.convert.converter.to_bruker` from the original
  samples. Verify the direct-axis length and that the writer stores one
  real sample per point.
* Rerun apodization on the original integer FIDs. Keep the returned
  floating-point array, including for partial NMRPipe windows. Fractional
  weights now survive. Wide integer samples that require more precision
  than the platform provides can raise ``ValueError``.
* Update calls to ``proc_bl.poly_fd`` to supply a polynomial degree and
  an explicit boolean mask of signal-free points. For 2D data, choose
  the processing axis explicitly and check the fitted traces and masks.
  If using ``on_error="nan"``, inspect which traces failed before
  computing aggregate quantities.

.. _migration-axes:

Axes, domains and coordinates
-----------------------------

* Re-extract spectra from the original data if the direct-axis endpoints of
  :func:`~nmrglue.process.pipe_proc.ext` extend past the last stored point.
  The endpoints are clipped before ``round`` or ``pow2`` adjusts the width.
  On a 16-point axis, ``x1=5, xn=20`` selects points 5 through 16 with
  default width rounding. Recheck the extracted size and the calibration
  when using ``sw=True``.

* Re-extract spectra from the original data if your
  :func:`~nmrglue.process.pipe_proc.ext` calls start at zero. On a 16-point
  axis, ``x1=0, xn=3`` extracted points 1 through 4 in historical nmrglue.
  The corrected nmrglue-ng call selects points 1 through 3, matching NMRPipe.
  With a non-negative or default end, a non-negative start that rounds to
  zero selects the first point before ``round`` or ``pow2`` adjusts the width.
  Recheck the extracted size and, with ``sw=True``, the sweep width and
  calibrated axis before comparing or exporting the result.

* Rebuild time and frequency axes and conversions derived from generic Tecmag
  universal dictionaries. TNMR stores sweep half-widths; ``guess_udic`` now
  returns twice those values as full spectral widths. For example, a stored
  10 kHz half-width and 50 microsecond dwell now produce a 20 kHz width and
  50 microsecond time step, rather than 10 kHz and 100 microseconds. The
  qualified even-length processed 1D descending profile already used
  ``1 / dwell`` and retains its width. Stored samples and acquisition metadata
  are unchanged. This correction does not qualify multidimensional ppm axes,
  observation/carrier units or transformation flags.

* Repair JEOL 1D observation-frequency metadata if conversion from Hz to MHz
  loses the positive reference to floating-point underflow. Normalization now
  rejects that reference instead of exposing zero MHz. Representable positive
  subnormal values remain supported; no arbitrary frequency cutoff is added.

* Reload RS2D headers whose ``STATE`` or ``DATA_REPRESENTATION`` contains a
  single XML value. It now has the same meaning as a one-element list. Recheck
  time/frequency and real/complex flags used by subsequent processing or exports.
  Single-value ``REAL`` data can now be read with their declared float32 storage.
  Invalid scalar states raise ``ValueError`` like invalid list entries.

* Recompute Bruker indirect encoding metadata when acquisition ``FnMODE`` is
  absent or undefined and processing ``MC2`` is available. ``guess_udic`` now uses that
  fallback; explicit acquisition modes keep priority. Check downstream
  conversions that consumed the earlier unknown encoding. This does not
  establish native indirect phase ordering or alter stored samples.

* Rebuild ppm, Hz and time scales or limits from ``pipe_proc.make_uc`` and
  ``pipe_proc.unit_conversion``. Their endpoints now correspond to samples
  1 through N, matching the existing scalar conversions. Remove manual
  one-point axis compensations when adopting the corrected scales.

* RNMRTK unit conversion now interprets the carrier in ppm and multiplies it
  by the observation frequency in MHz to obtain Hz. Rebuild axes created with
  ``make_uc`` and compare peak positions with an independently referenced
  spectrum, including when the layout permutes dimensions.

* RNMRTK dimension mapping associates each
  array axis with the numbered dimension in its storage layout. Recompute
  ``make_uc`` axes and ``guess_udic`` metadata for cyclic 3D/4D permutations;
  earlier mappings could select another dimension's frequency, carrier,
  width, domain or size. ``find_array_dim`` now returns the zero-based
  inverse of ``find_dic_dim``. Stored samples and file layout are unchanged.

* Since nmrglue-ng 1.4.0, Spinsolve metadata identifies ``spectrum.1d``
  and ``spectrum_processed.1d`` as frequency-domain in ``guess_udic`` when the
  dictionary comes from ``read``. Avoid applying another FFT to those spectra.
  Legacy dictionaries without the selected filename keep their previous
  time-domain default. Calibration and the stored coordinate array are unchanged.

* Since nmrglue-ng 1.4.0, nD JCAMP-DX FID recognition returns pages
  for ``DATA TYPE=nD NMR FID`` instead of reporting no data. For these FIDs,
  ``guess_udic()`` now identifies the direct dimension as time-domain and
  computes its spectral width as ``(size - 1) / (LAST - FIRST)`` in seconds.
  Recompute direct-axis metadata previously inferred as frequency-domain.
  This does not qualify indirect quadrature or multidimensional processing.

* Since nmrglue-ng 1.0.0, axes reconstructed from descending processed
  JCAMP-DX spectra preserve the declared first and last coordinates.

* Since nmrglue-ng 1.2.4, SIMPSON XYREIM reads validate the complete
  coordinate grid. The axes follow first occurrence order, and every sample
  is placed at its coordinate pair. Use ``legacy_layout=True`` to reproduce
  the ascending axes of historical SpectroChemPy imports. Incomplete grids
  and truncated TEXT data raise an error.

* Since nmrglue-ng 1.3.0, the universal dictionary for JEOL 2D data follows
  the array order, with indirect F1 on rows and direct F2 on columns.
  Rebuild the axes and check any peak coordinates or exports based on the
  earlier metadata order.

* Since nmrglue-ng 1.3.1, Tecmag unit conversion recovers
  the referenced frequency axis for even-length processed 1D TNT
  spectra stored in descending TNMR order with valid reference metadata.
  Rebuild the axis and compare peak positions with the referenced TNMR
  spectrum. See :doc:`release notes </whats-new>` for release availability.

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

.. _migration-storage:

Binary storage, conversion and metadata
---------------------------------------

* Reuse original Bruker pulse-program metadata when updating acquisition sizes
  or exporting the program. Shape inference no longer replaces symbolic loop
  bounds in the caller's dictionary. Reload metadata already resolved by an
  older call before reusing it for another acquisition; a lost symbol cannot
  be recovered from its substituted number alone.

* Reread Bruker pulse-program metadata containing ``dpN`` phase commands or
  tab-separated phase arguments. Earlier parsing could fail or omit trailing
  text, and optional pulse-program readers could warn and omit the parsed
  metadata. Phase-table identifiers and loop grouping are now retained.
  Recheck automatic shape inference that used omitted pulse-program metadata.
  This descriptive parser does not execute phase commands or infer phase signs.

* Reload Bruker acquisition and processing parameter files containing blank
  lines, including exports with empty arrays. Earlier reads stopped at the
  first blank record and silently omitted subsequent parameters. Recheck
  sizes, axes and processing that used incomplete dictionaries. The reader now
  continues until the actual end of file or ``##END=``; binary samples and
  parameter-value interpretation are unchanged.

* Repair nmrML 1D metadata containing an empty ``samplingTimePoints`` element
  before using interop. Empty declarations now fail rather than being ignored
  when constructing uniform time coordinates. Re-export from the producer;
  omit the element only if acquisition provenance confirms uniform sampling.
  Explicit and nonuniform time grids remain outside this profile.

* Repair missing or blank vocabulary references in nmrML metadata before
  using the explicit interop profiles. Earlier validation could accept a
  missing or empty reference by matching a missing or empty CV identifier.
  Use the producer's vocabulary declaration to restore a real link; no
  vocabulary is inferred. Unit references remain optional when omitted.

* Reload JCAMP-DX files using lower-case, mixed-case or separator variants of
  ``TITLE``. Block opening now applies the standard label normalization used
  for other fields. Earlier reads could omit spectra or lose enclosing LINK
  blocks. Labels such as ``TITLEEXTRA`` stay in their original block instead
  of creating another block. Stored samples and calibration rules are unchanged.

* Regenerate Varian procpar exports whose quoted strings contain line breaks
  if they were written on Windows. Text-mode newline translation could add CR
  characters inside values and enumerations. The writer now preserves those
  characters exactly and uses LF record separators on every platform; Windows
  exports previously used CRLF. Numeric tokens and spectral binary data are
  unchanged. Use original dictionaries to recover intended string contents.

* Regenerate Varian procpar exports containing quotes or backslashes from their
  original parameter dictionaries. The writer now escapes these characters in
  values and enumerations, preserving them in a quoted-string reader. Earlier
  exports could truncate fields or lose backslashes; rereading a damaged export
  cannot recover the original strings. Spectral binary data are unchanged.

* Regenerate non-ASCII Varian procpar exports from their original dictionaries
  when they were written with a non-UTF-8 locale. Output now uses UTF-8 to match
  the reader; earlier exports could be unreadable or raise UnicodeEncodeError
  during writing. ASCII and numeric fields are unchanged.

* Reload Varian procpar metadata containing quoted or multiline strings.
  Values and enumerations now follow OpenVnmrJ's quoted-string rules: a backslash
  escapes the following character, and embedded newlines remain in the value.
  Earlier reads could truncate these fields or retain escape characters.
  Review backslash-containing metadata from older exports against the originals.
  Unterminated strings raise ValueError at EOF. Spectral samples are unchanged.

* Reload Sparky save files with empty or absent user metadata, or annotations
  without a view. Equal empty dictionaries previously caused view/peak fields
  to be parsed as user data; ornaments without a view could raise ``KeyError``.
  Recheck imported annotations; UCSF samples and calibration are unchanged.

* Reload Sparky save-file peak annotations. The last peak in an ornament
  block was previously omitted, including the only peak in a single-peak
  save file. Check peak counts, assignments and analyses that used those
  incomplete lists; spectral sample values are unchanged.

* Reload Sparky save files read together in the same Python process. Earlier
  reads shared annotation dictionaries, so later spectra could overwrite names
  and user metadata or leave unrelated views in returned results. Each read now
  owns its annotations; UCSF samples and calibration are unchanged.

* Reload NMRPipe files previously accessed through ``read_lowmem`` when the
  file byte order differs from the host. The lazy readers now retain the byte
  order detected before header normalization, so samples are swapped correctly.
  This affects 2D files, 3D/4D plane sets and 3D/4D streams, including complex
  samples. Recompute results and regenerate exports derived from affected lazy
  reads using the original files.

* Regenerate real Bruker exports made through ``create_dic`` from their original
  real arrays. Generated acquisition parameters now use single-channel QF
  (``AQ_mod=0``); earlier ``AQ_mod=1`` could combine successive real samples
  into complex pairs on reread, halving the point count. Complex-axis DQD
  metadata is unchanged. This fix does not add padding or qualify general
  pulse-program or indirect-quadrature handling.

* Recheck edited or reconstructed Agilent 1D ``ReadResult`` objects before
  normalization. Known time axes must use seconds, the time domain and an
  increasing grid starting at zero, with consistent positive finite spectral
  width and dwell time. Inconsistent descriptions now raise ``ValueError``
  instead of propagating incorrect coordinates or units. Re-read the original
  acquisition to restore its calibration. Unknown calibration remains unknown;
  valid samples, scaling and conjugation conventions are unchanged.

* Regenerate Varian binary exports made with ``write_fid(correct=True)``
  after changing data shape or reusing inconsistent file-header metadata.
  The writer now corrects all structural fields to match the actual samples,
  single-trace blocks and byte counts, including odd ``np`` values. Previously
  the normal reader could appear correct while the low-memory reader used
  stale block offsets and returned wrong samples. Use the original arrays
  or a verified normal read; do not rely on affected low-memory results.
  ``correct=False`` still preserves supplied structural fields deliberately.

* Retry Varian binary exports with at least two block headers using metadata
  read with ``read_blockhead=True``. Both writers now pass each supplied
  ``hyperhead`` to the binary encoder, including its additional phase fields.
  Earlier calls could raise ``Hyperheader required`` after opening the output;
  regenerate incomplete destinations from the original source in a new file.
  Missing hyperheaders are still rejected rather than fabricated. This fixes
  storage round trips without qualifying native hypercomplex processing.

* Retry Varian reads whose ``nbheaders`` word contains metadata flags such as
  ``S_NI3``. Readers now count only the low four bits when locating samples.
  Regenerate affected exports whose header flags were previously interpreted
  as extra physical headers or inflated the declared block size. The original
  encoded word remains available in the dictionary and file header.

* Retry Bruker ``write`` calls using explicit ``acqus_files`` or
  ``procs_files`` selections. Previously these could raise ``UnboundLocalError``
  after writing some parameter files. The writer now exports each selected
  status file and its non-status companion; an empty list suppresses that
  family. Use a new output directory, or inspect and replace incomplete exports
  with ``overwrite=True``. Processing exports require ``write_procs=True``.

* Regenerate Varian exports whose automatically generated block headers
  declared real floating-point data despite integer, complex or spectrum
  file flags. Both writers now preserve the six supported common file flags
  in generated block headers. This changes header metadata rather than sample
  values; explicitly supplied block headers retain their existing handling.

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

* Since nmrglue-ng 1.2.3, Varian reads warn and retain the complete flat
  trace matrix when declared multidimensional geometry conflicts with the
  binary data. Check the warning before treating the leading axis as a
  calibrated indirect dimension. Use ``legacy_layout=True`` if a consumer
  expects the historical singleton-trace presentation.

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

* Retry low-memory conversions of real arrays when an imaginary-channel factor
  is configured. They now preserve real-valued samples like the in-memory
  converter instead of raising ``TypeError``; existing sign alternation remains.

.. _migration-transforms:

Transforms, phasing and quadrature
----------------------------------

* Recompute spectra processed by ``proc_base.roll``, ``proc_base.cs`` or
  ``pipe_proc.cs`` with zero points and ``neg=True``: these calls now leave
  all samples intact instead of negating the complete spectrum. Nonzero
  integer shifts retain their wrapped-sample sign convention.

* Retry ``pipe_proc.base`` with an omitted or ``None`` node list.
  Endpoint selection with ``first=True, last=True`` now subtracts the line
  between the endpoint-window means. With fewer than two selected nodes,
  samples remain unchanged. Previously these calls raised ``TypeError``
  before baseline calculation; explicit node-list behavior is preserved.

* Rebuild chemical-shift axes or repeat ``pipe_proc.ls``, ``rs`` and ``cs``
  calls that used fractional point counts with ``sw=True``. ``CENTER`` and
  ``ORIG`` now follow the actual integer sample displacement. Earlier headers
  used the untruncated request, so a count such as ``0.9`` changed the axis
  despite leaving all samples unchanged. Sample values and their truncation
  toward zero are preserved; NMRPipe's nearest-integer rounding remains a
  documented compatibility difference. ``fsh`` continues to support fractions.

* Re-run temporal ``pipe_proc.ls`` or ``rs`` shifts with ``sw=True``
  before subsequent apodization or time-size-dependent processing. Their
  ``APOD`` and ``TDSIZE`` now follow the previous apodization count, using
  the stored vector length when that count is zero, and remain between zero
  and the stored length. Earlier ``rs`` retained stale counts and ``ls``
  used the allocated length, potentially recording negative sizes. Integer
  sample shifts themselves are unchanged. Fractional shift rounding against
  NMRPipe remains a separate compatibility question.

* Real-input phase correction returns complex arrays
  from ``proc_base.ps``, ``ps_exp`` and ``pipe_proc.ps``. Real inputs start
  with a zero imaginary component unless the wrapper's ``ht=True`` option
  reconstructs it first. Recompute earlier real-input phase corrections:
  the phase factor lost its imaginary part, and inverse mode could amplify
  the signal instead of rotating it. Select ``result.real`` explicitly if
  needed after phasing. The wrapper updates complex-packing header flags,
  including for transposed 2D data, so the full result survives writing.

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

* Automatic quadrature correction preserves the real
  channel and orthogonalizes and balances the imaginary channel using an
  amplitude gain. Reprocess spectra corrected with ``qart_auto`` or
  ``pipe_proc.qart(auto=True)``; earlier output could introduce imbalance
  even for ideal data. Recompute stored ``gram_schmidt`` coefficients, which
  now match ``qart``'s amplitude/leakage convention. Empty, real-only,
  nonfinite or dependent channels raise ``ValueError``. Manual ``qart``
  coefficients retain their meaning. Automatic estimation can still be
  unsuitable for signals symmetric about the spectral center.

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

* Since nmrglue-ng 1.4.0, automatic HT preserves the requested
  ``zf`` value outside mirror mode. ``auto=True`` no longer adds padding
  implicitly, matching NMRPipe 13. Recompute affected Hilbert transforms of
  non-power-of-two arrays; pass ``zf=True`` to request the former padding.

* Since nmrglue-ng 1.4.0, real-input TP nohyper represents the new
  complex last axis as adjacent real/imaginary pairs and records its true size.
  The returned array can therefore become complex and have half as many last
  axis elements. Re-run affected transposes and exports; earlier files could
  mix quadrature components or carry an incorrect real-axis size.

* Since nmrglue-ng 1.4.0, ACME input validation rejects constant,
  nonfinite or insufficient spectra before optimization. Earlier calls could
  return initial phases after invalid score divisions; treat those outputs
  as unvalidated. Custom scoring functions retain their own input contract.

* Since nmrglue-ng 1.2.3, peak-minima automatic phasing evaluates the
  samples available when a scoring window reaches a spectrum boundary.
  Re-run automatic phasing if edge peaks affected the earlier result.

* Since nmrglue-ng 1.3.0, ``autops(data, "acme")`` rejects multidimensional
  arrays. Earlier versions scored differences along the first axis while
  applying phase along the last. Recompute affected results on individual
  traces or use a custom score with an explicit multidimensional convention.

.. _migration-windows:

Windows, filters and baselines
------------------------------

* Reprocess spectra if you used a fractional boxcar half-width with
  :func:`~nmrglue.process.pipe_proc.zd` (``func=0``). The wrapper rounds
  ``wide`` to the nearest point, with ties rounded up: ``wide=5.5``
  uses 6 points rather than 5. Direct calls to ``proc_base.zd_boxcar``
  retain their previous conversion. Recheck downstream results based
  on the size of the zeroed band.

* Recompute ``proc_bl.med`` results obtained from integer or boolean matrices.
  Fractional baseline residuals are now returned as floating-point values,
  matching 1D arithmetic. The original integer matrix is preserved; floating
  matrices retain their in-place behavior. This does not qualify the complete
  Friedrichs estimator or NMRPipe MED equivalence.

* Recompute MED baselines for one-point traces. Their median now uses the
  only sample directly, avoiding incorrect singleton mirror-filter output.
  The Gaussian convolution and its zero-extension convention are retained.

* Recompute ``proc_base.smo`` and ``proc_base.center`` results when the radius
  makes both edge windows overlap or exceeds the vector length. Each moving
  mean now counts the available samples once, without double normalization or
  out-of-bounds indexing. Output dtype is retained; the NMRPipe wrapper keeps
  its separately defined left-edge treatment.

* Generic ``pipe_proc.apod(..., hdr=True)`` now selects the stored window code
  and preserves its saved parameters before dispatch. Retry calls that failed
  on floating header codes, and recompute results from integer-coded headers
  whose saved parameters were replaced by defaults.

* TM/TRI windows now accept integer-valued floating point counts, including
  counts restored from a serialized NMRPipe header. Retry those calls and the
  default trapezoid call if they failed in NumPy's point-count arguments.
  Fractional counts remain invalid; existing integer window weights are unchanged.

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

* Since nmrglue-ng 1.4.0, distribution-baseline correction interprets
  ``wd`` as a positive integer half-width: up to ``2*wd+1`` centered samples.
  Signal segments use both locally averaged boundaries and the final smoother
  is a clipped mean, following the non-diffusion-edited published routine.
  Earlier results used misaligned windows and different interpolation and
  smoothing; recompute affected corrections and derived integrals. Flat and
  short spectra now work. Invalid, masked or wholly signal-classified inputs
  raise ``ValueError``. Broad weak peaks can still be removed as background;
  inspect the estimated baseline before quantitative use.

* Since nmrglue-ng 1.4.0, linear-baseline node windows use the available
  samples when a node's averaging window reaches a trace boundary. Re-run
  baselines and derived integrals if earlier edge windows produced NaN values.

* Since nmrglue-ng 1.4.0, iterative noise estimation updates the median after
  every rejection step in distribution-based baseline correction. Recompute
  affected noise thresholds and downstream baselines when comparing results.
  This fix does not qualify the complete baseline interpolation algorithm.

* Since nmrglue-ng 1.4.0, constant-baseline correction uses the actual selected
  sample count at ``cbf(last=100)``. Recompute affected baselines and derived
  integrals if the previous residual offset mattered. Intermediate percentages
  retain their historical sample selection, including one trailing sample at
  zero percent. Empty traces and percentages outside 0--100 are rejected.

* ``pipe_proc.smo`` rejects noninteger radii with ``TypeError`` and negative or
  oversized integer radii with ``ValueError`` before calculation. Use an integer
  radius no greater than the last-axis length, or ``proc_base.smo`` for arbitrary
  nonnegative radii with clipped means. The wrapper keeps its separately defined
  edge convention.

.. _migration-prediction:

Linear prediction and enhancement
---------------------------------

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

* The Cholesky method is accepted by ``proc_lp.lp_model``. Re-run models that
  previously failed before calculation with ``method="cholesky"``.

* Since nmrglue-ng 1.2.2, ``ng.proc_lp.cadzow()`` processes each row of a 2D
  array. Earlier versions returned the input unchanged for 2D arrays.
  Re-run Cadzow if you need to compare previously processed 2D results.

* Recompute LP2D predictions affected by overflow, underflow or subnormal
  stabilization: oversized predictions are reduced by magnitude while retaining
  their sign or phase. Acquired samples and unstabilized predictions are
  unchanged. Re-export extended real-direct/complex-indirect results so their
  headers record all row pairs. Request an even output row count; odd counts
  now raise ``ValueError`` instead of producing an unrepresentable file.

.. _migration-fitting:

Fitting, lineshapes and uncertainties
-------------------------------------

* Refit bounded models that passed integer or boolean starting values to
  ``leastsqbound``. The bound transformation now uses double precision for
  these starts. For example, with ``x0=[1]``, a lower bound of 0.8 and residual
  ``p[0] - 1.5``, an earlier fit could stop at 0.8 and report convergence.
  The corrected fit reaches 1.5. Recheck fitted parameters and uncertainties
  before reusing earlier results.

* Refit models started exactly on a parameter bound. A previous fit could
  report convergence at that bound even when a step into the feasible region
  reduced the residual norm. The solver now checks feasible steps after fitting
  the other parameters. Starting values of lower floating precision are
  converted to double precision before the bound transformation. Recheck
  fitted parameters and covariance. A restarted
  interior fit uses the Jacobian at the final solution to calculate covariance.
  A fitted parameter on a bound still leaves covariance unavailable.

* Recompute ``linesh.estimate_scales`` initial parameters from original spectra
  when large finite intensities overflowed projection sums, or very small
  complex intensities lost ratios. The same local profiles now give stable
  parameters under a finite common intensity factor. A zero first projection
  still cannot identify normalized ratios; this correction does not choose
  a new reference point or change fitting conventions.

* Recompute masked ``linesh.fit_NDregion`` and ``linesh.fit_spectrum`` uncertainty
  estimates. Residual variance now uses the selected sample count rather than
  the full array size. Fits with no residual degrees of freedom return ``None``
  uncertainties, consistently with unavailable covariance. Fitted peak values
  retain their existing meaning.

* Recompute center uncertainties from ``linesh.fit_spectrum(..., error_flag=True)``.
  Standard errors no longer include the region origin; peak coordinates still
  use the full spectrum coordinate system.

* ``linesh.unpack_table`` now returns the documented reusable parameter list,
  suitable for direct fitting and indexing. Wrap it in ``iter(params)`` if a
  custom consumer specifically needs an iterator.

* Callers using ``voigt_sigmagamma.pnames`` should use ``sigma`` and ``gamma``
  instead of ``fwhm_gauss`` and ``fwhm_lorentz``. These labels now describe the
  existing Gaussian standard deviation and Lorentzian half-width parameters;
  positional simulation values and ``voigt_fwhm`` labels are unchanged.

* Recompute widths from ``center_fwhm_bymoments``: the second raw moment is
  now divided by total intensity before subtracting the squared center.
  Single-sign profiles retain their width when their amplitude or polarity
  changes. The historical Gaussian conversion factor 2.3548 is unchanged.

* Bounded fits return ``None`` for
  covariance when a fitted parameter reaches a bound. The transformation
  is singular at an endpoint even if its floating-point derivative is
  nonzero. Endpoint detection also covers inward rounding during parameter
  reconstruction. Reassess earlier uncertainties for such fits: numerical and
  analytic Jacobians could yield misleadingly different covariance values.
  Lineshape parameter errors are also unavailable; fitted values and
  interior covariance calculations retain their behavior. This does not
  qualify uncertainty estimates arbitrarily close to a bound.

* Bounded analytic-Jacobian fits evaluate the
  residual and its derivatives in consistent transformed coordinates.
  Refit models that used ``leastsqbound`` with both ``bounds`` and ``Dfun``;
  earlier successful convergence codes could accompany incorrect parameters.
  Numerical-Jacobian fits and fits without bounds retain their behavior.

When comparing results with an older environment, record both package
versions. Use the checks below for workflows you rely on, and consult the
:doc:`release notes </whats-new>` for all changes between those versions.

* Fitting corrections restore
  ``leastsqbound(full_output=True)`` and lineshape ``error_flag=True`` with
  current NumPy. Covariance accounts for MINPACK pivot indexing and the bound
  transformation in external parameter units. Recompute earlier reported
  uncertainties when comparing environments. A zero transformation derivative
  at a bound leaves covariance unavailable; the fit parameters remain usable
  subject to the solver's convergence status.

* Recompute bounded-fit covariance at interior solutions: numerical uncertainty
  calculations now differentiate the residual in physical parameter units.
  In full output, ``nfev`` includes covariance probes and ``fjac``, ``ipvt`` and
  ``qtf`` describe the external Jacobian. Endpoint covariance remains unavailable;
  this does not qualify uncertainty arbitrarily close to a bound.

* Retry ``fit_spectrum`` calls using ``None`` bounds at full, peak, dimension or
  parameter levels, including amplitude bounds. Finite location bounds are
  translated without changing the caller's data. A one-point ``scale`` region
  accepts empty shape parameters; amplitude uncertainty remains unavailable
  without residual degrees of freedom.

.. _migration-peaks:

Integration and segmentation
----------------------------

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

* Since nmrglue-ng 1.4.0, slow positive-threshold detection returns one
  segment per detected peak, including an empty list when no peak is present.
  Calls with ``find_segs=True`` previously failed or returned an empty tuple;
  re-run workflows that could not complete this segmentation.

* Since nmrglue-ng 1.4.0, integration clips converted bounds
  to the available data instead of interpreting negative indices from the
  end of the spectrum. Uncertainty counts the actual selected bins. Recompute
  integrals and uncertainties whose limits exceeded the data domain; empty
  noise windows now raise an error rather than returning NaN estimates.

* Since nmrglue-ng 1.4.0, negative-threshold segmentation estimates
  negative peak widths and signed volumes from samples below the threshold.
  Re-run affected threshold peak picking; these paths previously selected
  empty or incorrect segments. This does not qualify the separate legacy
  slow-window iterator implementation.

* Since nmrglue-ng 1.1.1, integration noise estimates use the same bin width
  or volume as the integral. This can change uncertainty estimates.

* Since nmrglue-ng 1.2.3, integration uncertainty remains nonnegative
  after normalization against a signed reference integral. A zero
  reference integral raises an error. Recompute previously normalized
  uncertainties when comparing results.

.. _migration-tables:

Text tables and validation
--------------------------

* Reload NMRPipe tables containing text tokens longer than 256 UTF-8 bytes
  from their original files. ``pipe.read_table`` now widens affected byte-string
  fields to preserve complete values; short text fields remain ``S256`` and
  numeric dtypes are unchanged. Recheck code that assumes a fixed record size.
  Values lost in previously rewritten, truncated exports cannot be recovered
  from those exports. The ``FORMAT`` output width does not limit input length,
  as described in the `NMRPipe table specification
  <https://spin.niddk.nih.gov/bax-apps/NMRPipe/table/>`_.

* Reload UTF-8 NMRPipe tables that were previously read under another locale
  encoding, including on Windows. Non-ASCII comments and labels are now read
  consistently with ``pipe.write_table``. Convert legacy tables saved in
  another encoding to UTF-8 before reading them.

* Reload nmrglue and NMRPipe tables whose field names contain punctuation or
  words such as ``file``, ``print`` and ``return``. Readers now retain the
  declared names instead of NumPy's sanitized aliases. Update field lookups
  that relied on those aliases and recheck associations where distinct names
  previously collapsed to similar labels. Field order and values are unchanged;
  duplicate NMRPipe field names are rejected rather than silently renamed.

* Rename empty or whitespace-containing column names before exporting
  nmrglue or NMRPipe tables. Their unquoted headers cannot represent these
  labels. Writers now raise ``ValueError`` before creating or overwriting
  the destination instead of emitting ambiguous or unreadable tables.

* Retry ``table.glue2pipe`` or ``guess_pformat`` for floating columns containing
  only zeros, no rows, NaN or infinities. Format inference now chooses a default
  fixed width for zero/empty columns and exponential formatting for nonfinite
  values. Finite-value display precision is unchanged. Missing or invalid
  measurement values are still NaN/inf; formatting does not repair them.
  This does not add support for writing empty NMRPipe tables.

* Retry ``table.glue2pipe`` or ``guess_pformat`` for integer columns containing
  signed minima, only zeros or no rows. Width inference now counts decimal
  digits exactly, reserving a sign position without fixed-width overflow or
  logarithm warnings. Columns whose largest magnitude is a power of ten may
  gain one padding space; numeric tokens and caller data are unchanged.
  This does not extend the integer dtype used by ``pipe.read_table`` or add
  support for writing empty NMRPipe tables.

* Unicode table fields containing empty strings, whitespace or ``#`` now raise
  ``ValueError`` before the output is opened, preserving existing files even
  with ``overwrite=True``. The unquoted table format cannot represent those
  values. Use nonempty labels without whitespace or ``#``, or choose another
  storage format. Recheck previously exported labels against their original
  arrays: a read may have silently truncated text after ``#`` or lost rows.
  Valid non-ASCII tokens remain supported.

* Retry ``table.insert_column`` or ``append_column`` with a single-field
  structured column. Name and format inference now uses that field rather
  than its enclosing record. Recreate earlier renamed columns from their
  source values if inference produced a void dtype, then check downstream
  table consumers.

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

* Since nmrglue-ng 1.4.0, metadata comparison rejects missing keys
  regardless of dictionary argument order. Review earlier validation results
  that used ``misc.isdicsimilar`` or ``pair_similar``: metadata present only in
  the second dictionary could previously pass unnoticed. Explicitly ignored
  NMRPipe display fields remain excluded when requested.

These versions describe when the fixes landed in nmrglue-ng. For a dated
upstream reference, see the
`nmrglue source at cd0c2c9 (8 October 2026)
<https://github.com/jjhelmus/nmrglue/tree/cd0c2c9d1cac4f1125a89dbe6ecdcd8ca194b59d>`_.
