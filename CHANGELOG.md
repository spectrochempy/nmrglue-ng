# Changelog

All notable changes to nmrglue-ng are documented in this file.

nmrglue-ng is an independent continuation of nmrglue. Entries in the Historical nmrglue changelog section below belong to the
original nmrglue project and are preserved for attribution and continuity.

Versions without a published Git tag describe development or release preparation.

## Unreleased

### Bug fixes: processing

- Honor `diag=True` when clustering picked peaks, including diagonally
  touching positive and negative peaks. Preserve axial connectivity by default
  and the configured dilation structure. (#391)

- Use the only sample as the MED median on one-point traces, avoiding
  unreliable singleton mirror-filter output before Gaussian smoothing. (#390)

- Stabilize `estimate_scales` when integer/floating projections or small
  complex ratios overflow, preserving cancellation, masks and output dtypes.
  Ordinary floating projections retain their existing arithmetic. (#389)

- Return floating-point MED corrections for integer and boolean matrices,
  avoiding truncation of fractional residuals. Preserve existing floating
  in-place behavior and the baseline estimator. (#388)

- Accept default `nl=None` in `pipe_proc.base`, including endpoint-only
  baselines with `first=True, last=True`. Fewer than two nodes are a no-op. (#382)
- Calibrate `LS`, `RS` and `CS` by their actual integer sample displacement
  when point counts have fractional parts. Preserve existing truncation and
  sample values; rebuild axes from corrected headers. (#381)
- Preserve caller-owned baseline node lists when `pipe_proc.base(last=True)`
  includes the final point, so the same configuration can be reused. (#379)
- Update NMRPipe time-domain `LS`/`RS` sizes from the existing apodization
  count with `sw=True`, using the stored length when that count is zero and
  clipping to the available vector length. Preserve zero-filled samples. (#378)

### Bug fixes: file formats

- Preserve symbolic pulse-program loops during Bruker shape inference, so
  reused metadata can resolve updated acquisition sizes and retain symbols
  when the pulse program is written again. (#443)

- Reject JEOL 1D observation frequencies that round to zero when converted
  from Hz to MHz, preserving representable positive subnormal references. (#440)

- Reject JCAMP-DX 2D FID time steps that round to zero before computing
  their sampling rates, returning `ValueError` rather than dividing by zero.
  Preserve representable subnormal time grids and stored samples. (#438)

- Accept representable real-number dwell values, including fractions, in
  JCAMP-DX echo/anti-echo, States and States-TPPI normalization. Reject
  nonpositive or unrepresentable values with `ValueError`, preserving
  sample values and established time calibration. (#437)

- Reject empty `samplingTimePoints` declarations in nmrML 1D interop instead
  of silently replacing them with a uniform time grid. Explicit time grids
  remain unsupported; absent declarations retain the uniform profile. (#434)

- Reject inconsistent Agilent 1D time-axis descriptions during interop
  normalization, including incorrect units, domains, origins and contradictory
  spectral-width/dwell metadata. Preserve valid and unknown calibration. (#432)

- Close owned Varian binary output files when either writer raises during
  header conversion or data writing, preserving the original exceptions
  and existing partial-output behavior. (#431)

- Keep Varian `write_fid(correct=True)` structural headers consistent with
  the written samples, including odd `np`, single-trace blocks and byte
  counts, avoiding incorrect low-memory read offsets. Preserve supplied
  structural fields with `correct=False`. (#430)

- Preserve supplied Varian hypercomplex block headers in both binary writers,
  including per-block phase fields and optional status repacking, instead of
  raising `Hyperheader required` during read/write/read round trips. (#429)

- Close owned JCAMP-DX input files on decoding errors and other parsing
  exceptions, including warnings promoted to errors. Preserve decoding modes,
  block metadata, values and existing errors. (#428)

- Preserve complete NMRPipe text-table values longer than 256 UTF-8 bytes,
  sizing only the affected string columns from their input values. Keep
  numeric dtypes and the existing minimum string width of 256 bytes. (#427)

- Close owned nmrglue and NMRPipe text-table input files when UTF-8 decoding
  fails, preserving parsing, metadata and existing errors. (#426)

- Close Bruker pulse-program input files when parsing or decoding fails,
  preserving the existing errors and successfully parsed metadata. (#425)

- Read NMRPipe text tables explicitly as UTF-8, matching the writer and
  preserving non-ASCII comments, labels and field names on systems with a
  different default locale encoding. (#421)

- Preserve declared field names when reading nmrglue and NMRPipe tables,
  including punctuation, reserved words and names that NumPy would otherwise
  collapse to the same label. Keep field order, values and formats. (#420)

- Reject empty or whitespace-containing table column names before opening
  nmrglue or NMRPipe outputs, avoiding unreadable headers and preserving
  existing files even with overwrite enabled. (#422)

- Read Bruker pulse-program phase commands ``dpN`` without searching for
  ``ip`` in the line. Preserve phase-table identifiers and trailing text
  separated by spaces or tabs in both command forms. (#423)

- Reject absent or blank required nmrML vocabulary references instead of
  matching them to an undeclared or empty CV identifier. Preserve declared
  aliases and optional unit references in the explicit interop profiles. (#419)

- Accept explicit `None` in low-memory `transpose(None)` calls, reversing
  axis order like `transpose()` without loading data. Preserve explicit
  permutations and the existing singleton-squeeze behavior. (#416)

- Stop parsing truncated Bruker JCAMP strings and arrays at end of file
  instead of looping indefinitely. The public reader warns and retains
  completed parameters, without inventing a value for the incomplete one. (#417)

- Continue reading Bruker JCAMP parameters after blank lines instead of
  treating them as EOF, including blank records emitted after empty arrays.
  Retain later parameters, comments and the existing END marker handling. (#418)

- Infer floating NMRPipe table formats for empty, all-zero and nonfinite
  columns without logarithm warnings or exceptions. Keep existing finite-value
  display precision and use exponential formatting for NaN and infinities. (#415)

- Recognize JCAMP-DX block titles by their normalized label, accepting case
  and separator variants of TITLE without mistaking longer label names for
  another block. Preserve nested block parentage and spectrum selection. (#413)

- Infer integer NMRPipe table formats using exact decimal digit counts,
  avoiding overflow on signed minima and logarithms of zero. Empty integer
  columns use a default width; powers of ten may gain one padding space. (#412)

- Reject Unicode table fields containing empty tokens, whitespace or `#`
  before opening the output, avoiding unreadable exports or silently truncated
  labels. Valid non-ASCII tokens remain supported. (#410)

- Avoid a false missing-carrier warning for Spinsolve JCAMP metadata when
  REFERENCEPOINT already supplies the carrier. Preserve SF priority and the
  warning when neither path can determine the carrier. (#409)

- Preserve line breaks inside quoted Varian procpar values and enumerations
  on Windows. Exports now use LF record separators on every platform instead
  of translating embedded LF to CRLF. (#408)

- Escape quotes and backslashes in Varian procpar string exports, preserving
  values and allowed-value lists when read back by a quoted-string parser. (#406)

- Write Varian procpar text as UTF-8 on every locale so non-ASCII values and
  enumerations can be read back by the existing UTF-8 reader. (#407)

- Read Varian procpar strings by their quoted boundaries and counts, retaining
  embedded quotes, escaped characters and newlines in values and enumerations.
  Unterminated strings now raise ValueError at EOF. (#405)

- Read zero-value Varian string parameters without raising `IndexError`,
  preserving their allowed values and the following parameters. (#404)

- Use the documented default parameter filenames for Spinsolve reads with
  ``acqupar=None`` or ``procpar=None``, preserving explicit custom filenames. (#403)

- Route Sparky save-file sections by their identity, preserving view and peak
  annotations when user metadata is empty and reading ornaments without views. (#402)

- Retain the final peak in Sparky save-file annotations, including a sole
  peak and its optional label, instead of silently dropping it. (#401)

- Keep Sparky save-file annotations local to each read, preventing subsequent
  spectra from overwriting earlier results or inheriting unrelated views. (#400)

- Interpret single-valued RS2D XML state/representation parameters like lists,
  enabling scalar `REAL` reads and correct domain/complex flags. Invalid scalar
  states raise `ValueError` consistently with invalid list entries. (#398)

- Preserve equals signs inside Spinsolve `proc.par` values instead of aborting
  parameter parsing; keep existing string and quote handling. (#397)

- Check the exact one-based plane numbers with `pipe_4d(fcheck=True)`,
  accepting complete one/two-index file sets and reporting actual missing planes. (#396)

- Preserve the detected byte order in all lazy NMRPipe readers, correcting
  silent sample corruption for files stored with the opposite endianness. Reload
  affected files and recompute results derived from earlier lazy reads. (#395)

- Read isolated 2D planes from NMRPipe 3D/4D file sets lazily, using the
  non-stream header flag instead of constructing an incompatible stream reader. (#394)

- Write complex NMRPipe slices using the full real/imaginary storage width
  and an integer block boundary, preserving unselected complex samples. (#393)

- Initialize full NMRPipe planes before assigning partial 3D slices, preserving
  zero-filled unwritten points and allowing `iter3D` to create output planes. (#392)

- Infer indirect Bruker encoding from `MC2` when the acquisition header
  omits `FnMODE`, rather than aborting metadata determination with a warning.
  Without either mode, retain an explicitly unknown encoding. (#387)

- Insert or append a single-field structured table column using its field
  name, type and values. Name/format overrides remain available; earlier
  inference raised `TypeError` or created an opaque void column. (#386)

- Use the matching processing `MC2` for indirect Bruker encoding when
  acquisition `FnMODE` is undefined, preserving explicit acquisition modes
  and unknown encodings without a defined fallback. (#385)

- Honor explicit acquisition and processing file lists in `bruker.write`,
  including empty lists, and write each selected status file and its non-status
  companion without raising `UnboundLocalError`. (#376)

- Declare single-channel QF (`AQ_mod=0`) when creating Bruker acquisition
  metadata for real axes, preserving real sample counts on reread. Complex
  axes retain DQD (`AQ_mod=3`). Regenerate affected real exports from their
  original arrays. (#375)

### Documentation

- Preserve custom `BUILDDIR` paths containing spaces across documentation
  Makefile targets, including recursive LaTeX builds and cleanup. (#439)

- Bound the full Read the Docs build to two Sphinx workers and one OpenBLAS
  thread per process, retaining notebook execution, API pages and warning
  failures while reducing serial build work. (#424)

### Tests

- Cover JCAMP-DX 1D FID declarations, optional page columns, extreme time
  grids and normalization consistency while preserving source samples. (#445)

- Verify Varian 4D shape and phase-loop ordering with independent scalar
  fixtures, eager/low-memory slices and byte-exact writer roundtrips. (#444)

- Check Bruker 2D processed-plane normalization against contradictory axes,
  dimensions, components and scaling provenance, including gain overflow. (#442)

- Exercise Agilent scalar-storage decoding under explicit States, TPPI and
  series profiles, including two block headers, types and malformed geometry. (#441)

- Run every interop nmrML test module in the Python 3.10/3.14 XML jobs,
  including contract and regression tests previously omitted by the fixed
  file list. Preserve the global coverage profile and zero-skip gate. (#436)

- Exercise raw nmrML 2D decoding, explicit echo/anti-echo trace pairing,
  time axes, precision, compression and rejection of inconsistent source
  metadata or edited descriptions. (#435)

- Exercise explicit nmrML 2D spectrum geometry, binary precision and compression,
  caller ownership, and rejection of inconsistent source metadata or edited
  descriptions before normalization. (#433)

- Exercise NMRPipe ReadResult export validation for unsupported axes,
  dimensions, encodings, metadata, components, float32 samples and provenance.
  Check destination preservation, caller ownership and valid round trips. (#414)

- Cover peak-table row insertion, appending, deletion and reordering, and
  column deletion/reordering with native and nonnative dtypes, strided and
  read-only inputs, empty tables, ownership and edited-table round trips. (#411)

- Execute nmrML/RS2D XML tests in the coverage environment and extend the
  existing XML jobs to RS2D, retaining the global badge. Reports now measure
  optional XML paths previously exercised only by dedicated jobs. (#399)

- Exercise Bruker acquisition/processing axis references, SR fallbacks,
  extracted-region coordinates and FnMODE/MC2 metadata mappings, with native
  CC0 processed-axis controls and independent scalar expectations. (#384)
- Cover RS2D metadata units, UUID-linked ppm widths, receiver-axis exclusion,
  domain/representation flags and incomplete-header warnings with independent
  synthetic dictionaries and no XML dependency. (#383)
- Exercise NMRPipe-style constant-baseline and low-pass solvent wrappers with
  scalar mean/convolution oracles, selected traces, skipped leading points,
  strided complex arrays and metadata preservation. (#380)
- Exercise processed Bruker component selection, tiled 2D/3D storage, byte
  order, numeric types and intensity scaling with independent synthetic binary
  fixtures. Cover incomplete geometry and scaling metadata explicitly. (#377)

## 1.6.2 - 2026-11-29

### Bug fixes: processing and prediction

- Restore order-one and real-input linear prediction, forward/backward averaging
  without root stabilization, and default prediction lengths based on append
  location. Interpret model windows as inclusive original-vector coordinates;
  reject selections outside retained input. (#320, #321, #324, #326, #329)
- Stabilize oversized LP2D predictions by magnitude without changing sign or
  phase, including extreme and subnormal signals. Record extended indirect
  trace counts for NMRPipe round trips; reject odd row counts when storage
  requires complete complex-indirect pairs. (#357, #358, #362, #363)
- Replay saved APOD codes and parameters from headers, and accept integer-valued
  floating counts in TM/TRI windows. Restore thresholded IMG filters with
  ordinary arrays, contributor selection and zero for empty selections.
  (#327, #328, #330)
- Normalize moving averages once per point when edge windows overlap or radii
  exceed the signal length. Reject invalid or oversized NMRPipe smoothing radii
  explicitly; low-level smoothing retains arbitrary nonnegative radii. (#345, #355)
- Preserve samples for zero-point circular shifts with wrapped-sample negation.
  Align NMRPipe unit-converter scales and limits with existing one-based scalar
  conversions; rebuild affected ppm, Hz and time axes. (#344, #353)

### Bug fixes: analysis and uncertainties

- Apply strict segmentation thresholds to seeds, exclude unordered NaN seeds,
  respect existing labels and accept NumPy's scalar no-mask representation.
  (#339, #340)
- Normalize intensity moments before estimating widths, and label Voigt
  sigma/gamma parameters according to their actual meaning. (#342, #343)
- Restore reusable parameter lists from table unpacking. Remove region-origin
  offsets from center uncertainties and count only selected observations in
  masked-fit residual variance; return unavailable errors without residual
  degrees of freedom. (#350, #351, #352)
- Compute interior bounded-fit covariance from the physical residual Jacobian;
  preserve endpoint guards and report covariance probes in full-output `nfev`.
  Accept `None` bounds at all supported nesting levels without mutating caller
  data. Support one-point `scale` regions with empty shape parameters; amplitude
  uncertainty still requires residual degrees of freedom. (#354, #364, #365)

### Bug fixes: file formats and conversion

- Restore numeric peak-table text I/O and empty-table exports. Preserve Unicode
  field widths, UTF-8 text, non-ASCII single-column values and nonnative dtype
  schemas. Write ASCII byte tokens without Python wrappers and reject invalid
  tokens before opening an output. (#322, #331, #332, #333, #334, #335)
- Restore RNMRTK 1D low-memory indexing and convert samples numerically before
  complex packing or writing. Honor declared byte order and float32 storage for
  nonnative, wider-precision and noncontiguous inputs. (#336, #337, #338)
- Respect Sparky tile budgets for singleton axes and reject budgets smaller than
  one float32 value. Preserve real data in low-memory conversion when imaginary
  channel factors are configured. (#325, #367)
- Restore Varian default block headers and their supported file flags, and repack
  each supplied block's own metadata. Mask metadata flags out of the physical
  `nbheaders` count while retaining the raw word; correct NI2 mode masks to
  `0x800/0x1000/0x2000`. Regenerate affected exports from original metadata.
  Phase-angle fields and general native 4D qualification remain outside this
  correction. (#368, #369, #371, #372)

### Bug fixes: TopSpin integration

- Restore Python 2.7/Jython compatibility in the `xcpy` bridge, including
  configuration, cancellation and external-process handling. (#348)

### Documentation

- Recommend native TopSpin `xpy3` for new Python 3 scripts, with examples for
  export, plotting, signed integration and monitoring named regions across
  samples. (#356)
- Group documentation navigation by workflow and use consistent Guides and API
  reference labels. Reorganize the README and migration checklist, and classify
  earlier nmrglue-ng release notes while retaining attribution and references.
  (#359, #361, #374)

### Validation and coverage

- Add autonomous storage contracts for UCSF/Sparky, Varian and Bruker, plus
  conversion checks for channel/sign conventions, dtypes, partial reads,
  reordered axes and NMRPipe round trips. Synthetic storage contracts do not
  establish general vendor equivalence. (#323, #366, #370, #373)
- Add independent oracles for segmentation, lineshapes, phase estimation,
  solvent filtering and real Fourier transforms, with separate native synthetic
  checks for quadrature and axis orders. (#341, #346, #347, #349, #360)

## 1.6.1 - 2026-11-28

### Bug fixes: processing

- Preserve complete complex results for real-input FFTs, phase rotations and
  low-level frequency shifts, including inverse operations. The phase wrapper
  records complex packing so results survive NMRPipe write/read. Recompute
  affected spectra and select the real channel explicitly when needed. (#304, #309, #313)

- Correct `pipe_proc.fsh` right/left directions to agree with its calibration;
  the low-level positive-to-left convention is retained. Remove manual sign
  workarounds when reprocessing earlier wrapper shifts. (#310)

- Balance automatic quadrature using Gram-Schmidt projection and amplitude
  normalization, preserve already balanced data, and reject undefined
  corrections. Manual correction coefficients retain their meaning. (#303)

- Restore the arithmetic-mean filter, accept real arrays in channelwise filters
  and sign utilities, and normalize IMG window sizes consistently across all
  eight filters, including default floating widths. (#314, #315, #316)

- Restore the valid Cholesky method in `lp_model`. (#300)

### Bug fixes: RNMRTK calibration and layout

- Correct carrier conversion from ppm to Hz and associate array axes with
  their numbered metadata, including cyclic 3D/4D layouts. Rebuild affected
  axes and universal dictionaries. (#301, #306)

- Read sample packing from the fastest layout dimension and honor `dim_order`
  during dictionary creation and converter export. Preserve complex direct-axis
  point counts, including odd sizes, and reject invalid permutations. (#311, #312)

### Bug fixes: fitting and uncertainties

- Evaluate bounded analytic Jacobians in the same transformed coordinates as
  residuals; refit earlier models that combined bounds with `Dfun`. (#302)

- Restore complete fitting output with current NumPy and compute covariance
  using the correct pivot and external parameter scales. Covariance and
  derived uncertainties remain unavailable at parameter bounds, including
  endpoints affected by floating-point rounding. (#305, #307)

### Documentation

- Summarize the numerical corrections and remaining limits for users migrating
  from nmrglue, and show the existing project badges at the foot of the
  documentation home page. (#319)

### Validation and coverage

- Add 1,120 autonomous numerical cases covering processing windows, transforms,
  prediction, channel packing and header calibration. Reject empty or unequal
  external comparisons, qualify integer real-input FSH against NMRPipe, and
  verify the development no-op directly. (#317, #318)

- Report autonomous branch coverage through the existing global Codecov badge;
  checks remain informational, with no new blocking percentage. (#308)

## 1.6.0 - 2026-11-25

### Features

- Accept declared simultaneous QSIM as well as DQD for TPPI/QSEQ JCAMP
  normalization. Preserve JCAMP sample units and keep sequential/unknown modes
  rejected; native Bruker NC is not an implicit normalization scale. (#298)

- Normalize declared JCAMP-DX TPPI and QSEQ DQD FIDs with an explicit physical
  indirect dwell and conjugation. Record QSEQ sign alternation and retain the
  declared sampling grid and unapplied filter metadata. (#294)

### Bug fixes

- Reject a nonfinite initial or fitted ACME score explicitly instead of
  returning misleading phase angles. Exclude undefined or overflowing trial
  scores without changing the historical finite objective; adjust initial
  phases or rescale the input when needed. (#297)

### Documentation and qualification

- Document native experimental TPPI JCAMP decoding checks against two public
  CC0 Bruker NOESY acquisitions and TopSpin 4.5.0 exports. Distinguish exact
  raw/stored-spectrum parity from unapplied filtering, phase and native QSEQ
  qualifications. (#295)

- Document the separately qualified plugin TPPI phase compensation against
  TopSpin PKNL on the two public 76-point-delay acquisitions. Keep reading
  free of implicit correction and distinguish remaining filter/phase limits. (#296)

## 1.5.0 - 2026-11-23

### Features

- Accept an explicit physical indirect dwell for QF JCAMP-DX FID normalization,
  retaining declared-grid provenance and unchanged sample values. Default QF
  normalization still uses the declared T1 grid. (#292)

- Calibrate both Hz axes of processed real 2D JCAMP-DX spectra to ppm using
  explicit per-axis MHz frequencies and point anchors. Preserve intensities,
  sample order and reference provenance; leave default declared axes unchanged. (#291)

- Normalize declared JCAMP-DX States and States-TPPI DQD FIDs into four
  stored component planes with explicit pair confirmation, physical indirect
  dwell and conjugation. Retain TPPI alternation for separate processing. (#289)

- Read real 2D JCAMP-DX spectra whose dependent VAR_DIM is specified per
  page, including native TopSpin exports with positive coordinate factors.
  Preserve physical PAGE coordinates and declared YFACTOR scaling; do not
  infer vendor intensity normalization or missing imaginary components. (#290)

- Normalize declared JCAMP-DX echo/anti-echo DQD FIDs into two stored complex
  channels, requiring explicit confirmation of adjacent pairs, physical
  indirect dwell and complex-sign choice. Preserve the unapplied digital
  filter delay for separate processing; keep QF behavior unchanged. (#288)

## 1.4.0 - 2026-11-23

### Features

- Add the explicit `jcampdx-fid-2d` interop profile for regular T1/T2 R/I
  pages and bounded QF normalization. Require the declared acquisition
  scheme, explicit QF confirmation and complex-sign choice; leave echo/anti-echo
  and other phase-sensitive normalization outside this profile. (#286)

- Read `nD NMR FID` NTUPLES blocks as real/imaginary pages with
  `show_all_data=True`. Recognize their direct dimension as time-domain in
  `guess_udic()` and derive its spectral width from the sampling interval.
  The legacy universal dictionary still describes only the direct dimension. (#285)

### Bug fixes

- Restore distribution-based baseline correction with point-aligned centered
  noise windows, interpolation between both segment boundaries and mean
  smoothing. Handle flat/short traces and reject invalid or unsupported input. (#284)

- Match NMRPipe JMOD zero-offset sine modulation by applying its -90 degree
  phase rotation to complex data, including partial-window exterior samples. (#281)

- Preserve the explicit HT zero-fill choice in ordinary automatic mode,
  matching NMRPipe instead of always padding non-power-of-two inputs. (#282)

- Pack transposed real-input quadrature pairs correctly with TP nohyper and
  record the actual last-axis size, preserving NMRPipe write/read results. (#283)

- Build one positive-threshold segment per peak in the slow detector instead
  of passing the complete peak list to the single-segment helper. (#280)

- Compare metadata dictionary keys symmetrically, excluding only the explicit
  NMRPipe display fields when requested. (#278)

- Preserve `autops` return values when SciPy solver diagnostic options
  `full_output` or `retall` are requested. (#273)

- Reject nonfinite or constant spectra before ACME automatic phasing instead
  of returning meaningless initial phases after invalid score divisions. (#274)

- Clip integration and noise windows to available data, using the actual
  selected bins for uncertainty estimates and rejecting empty noise windows. (#275)

- Restore multidimensional window iteration on Python 3 and use integer slice
  bounds for partial windows while retaining even-window centering. (#270)

- Restore the boxcar solvent filter using SciPy's window namespace. (#271)

- Clip linear-baseline node averaging windows to available samples at trace
  boundaries, preventing empty slices and NaN baselines. (#272)

- Recompute the noise median after every rejection step in distribution-based
  baseline estimation, handling zero noise and invalid estimates explicitly. (#267)

- Use negative-threshold segments when estimating negative peak widths and
  signed volumes in threshold peak picking. (#268)

- Return an empty peak table with the requested axis, cluster and parameter
  columns when no peaks exceed the thresholds, instead of raising IndexError. (#269)

- Remove the complete constant baseline at `cbf(last=100)`, support floating
  percentages and reject invalid percentages or empty traces. (#264)

- Preserve the selected Spinsolve binary filename and mark known processed
  spectra as frequency-domain in `guess_udic`. (#265)

- Reject inconsistent NUS expansion geometry before allocating the full grid,
  preventing silent trace loss, branch overwrites and negative-index placement. (#262)
  Compute valid narrow-integer NumPy coordinates without index overflow. (#266)

- Normalize Bruker integer conversion safely across the float64 dynamic range,
  without mutating the input or silently overflowing large signals. (#263)

### Validation

- Check exact peak-position tuples and counts in synthetic regression tests
  instead of permissive relative tolerances and independent axis sorting. (#276)

- Validate Gaussian fitting convergence, recovered parameters and residuals
  against a reproducible analytic synthetic signal. (#277)

- Isolate NMRPipe comparison writes in temporary copies, restore their working
  directory on failure and reject failed external commands before comparison. (#279)

## 1.3.2 - 2026-11-20

### Features

- Read JEOL 2D float32 storage without widening its raw sections. Normalize
  regular real_complex/real_complex acquisitions with the historical signs
  available through the legacy presentation. (#259)

- Normalize uniform complex/complex JEOL 2D acquisitions as two stored
  branches with calibrated F1 and F2 times. The optional legacy presentation
  preserves the historical signs and repeats each F1 time for its two rows. (#256)

### Bug fixes

- Recover the final JEOL JDF acquisition parameter in the legacy reader
  when the declared block confirms an inclusive last index and the record
  can be decoded. (#257)

- Respect both ends of the JEOL 2D valid window. Keep complete indirect
  quadrature pairs when selecting a window in complex/complex data, and
  retain valid rows in real/real data. (#255)

## 1.3.1 - 2026-11-14

### Bug fixes

- Recover the referenced frequency axis for even-length processed 1D Tecmag
  TNT spectra in descending TNMR order. Warn when multidimensional TNT
  axis calibration and FFT flags still need TNMR verification. (#235, #240)

- Preserve the calibrated axis and strip width of processed Bruker strips
  when using `strip_fake=True` with processing parameters. (#238)

- Read compact JCAMP-DX 2D NTUPLES exports with signed axis factors and
  truncated F2 line anchors. Preserve widths and multiplicities in XYW and
  XYM coordinate tables. (#239, #241)

- Reject active NumPy masks on interop axes, reader data, components, and
  normalized acquisition data before ndarray conversion. (#253)

### Documentation

- Expand the format references and Bruker interoperability tutorial.
  Clarify Colab installation, example downloads, and contributor validation
  and migration guidance. (#242, #243, #244, #245, #246, #247, #248, #249,
  #250, #251, #252)

## 1.3.0 - 2026-11-11

### Features

- Estimate zero- and first-order phase corrections with masked ACME or local
  DISPA references. Both can account for a provisional linear background and
  fit zero-order phase with a fixed slope derived from acquisition timing. (#236)

- Normalize complete uniform Bruker States SER acquisitions with direct DQD,
  preserving the stored branches without applying TPPI alternation.

- Record manual or source-verified Agilent 2D States quadrature in interop
  while preserving the stored complex branches.

### Bug fixes

- Reject multidimensional inputs to the built-in ACME score in `autops()`.
  Pass a single trace or an explicit custom score for multidimensional data.

- Match JEOL 2D universal-dictionary metadata to the NumPy array order,
  with indirect F1 on rows and direct F2 on columns. (#234)

- Preserve increasing JCAMP-DX frequency coordinates in unit conversion,
  including after a Glue/HDF5 round trip. Report increasing axes as unsupported
  by the NMRPipe, Sparky, RNMRTK, Agilent/Varian and Bruker exporters,
  including the direct NMRPipe, Sparky and Bruker axis builders. (#231, #232)

- Accept whitespace around SIMPSON header fields and the DATA delimiter in
  interop detection and reading. (#230)

- Reject higher-dimensional acquisitions in the Bruker SER 2D States,
  States-TPPI and echo/anti-echo profiles, including with explicit acquisition
  file lists. (#229)

### Documentation

- Demonstrate automatic phasing of a synthetic spectrum in the processing
  tutorial. (#233)

### Packaging and maintenance

- Publish the Conda package automatically after the GitHub release, with
  manual publication available for historical tags.

## 1.2.4 - 2026-11-10

### Features and bug fixes

- Read short indexed SIMPSON XREIM files, padded headers, and complete
  XYREIM grids with or without blank separators. Set `legacy_layout=True`
  to sort both XYREIM axes for SpectroChemPy compatibility. Reject incomplete
  TEXT blocks and incomplete or duplicated XYREIM samples. (#223)

- Expose the JEOL complex 1D carrier offset and opt-in historical
  presentation. Qualify the direct F2 convention for regular and listed 2D
  acquisitions. The listed presentation pairs each acquired F1 time with
  its two historical rows. F1 remains unqualified. (#220, #221, #222)

### Documentation

- Organize the workflow guides and JBNMR examples under Tutorials, restore
  historical data links, and document verified experimental results. (#216)

## 1.2.3 - 2026-11-09

### Features

- Normalize Agilent/Varian States, TPPI and flat FID series from verified
  binary storage. Expose the physical time grid where declared, preserve
  trace order, and offer explicit historical display and NS/NE scaling.
  (#213, #214, #217)

- Offer an opt-in Agilent 1D FID presentation with explicit NS/NE scaling
  and the historical direct FFT convention. (#210)

### Bug fixes

- Preserve all raw Varian traces when declared 3D or 4D geometry disagrees
  with the binary matrix. Derive the third phase count from `phase3` and
  offer the legacy presentation of a single stored trace. (#218)

- Keep integration uncertainty nonnegative after signed normalization and
  reject a zero reference integral. (#208)

- Fix automatic peak-minima phasing when a scoring window reaches a
  spectrum boundary. (#207)

### Documentation

- Link to PyPI and Conda releases from the documentation toolbar, remove
  page downloads and improve dark-mode visibility in mobile navigation.
  (#215)

- Document the Cadzow 2D result change in the migration guide and require
  a migration-note review for each release. (#212)

- Improve the homepage FID contrast in light and dark themes. (#211)

## 1.2.2 - 2026-11-09

### Features

- Allow Bruker raw readers to retain flat samples after a declared shape
  mismatch, select the historical layout, and skip opening the NUS schedule
  independently. (#204)

- Add opt-in Bruker 2D pdata normalization for calibrated complex channel pairs,
  with acquisition or processing axes and explicit receiver gain. (#203)

- Normalize complete uniform Bruker echo/anti-echo SER storage and retain
  both branches in file order for downstream reconstruction. (#202)

- Normalize complete uniform Bruker States-TPPI SER storage, preserving
  acquired E1/E2 branches and deferring indirect alternation. (#201)

- Offer explicit per-trace DC removal, digital-filter correction and scan/gain
  normalization for complete Bruker QF SER data. (#200)

- Normalize complete uncorrected Bruker QF SER grids for interop while
  preserving the stored complex convention and calibrated time axes. (#199)

- Extend Bruker 1D FID interop with optional storage-length preservation,
  DC removal before digital filtering, and scan/gain normalization. (#197)

### Bug fixes

- Fix Cadzow enhancement for 2D arrays by processing each row independently. (#205)

### Documentation

- Describe deferred DC, digital-filter and scan/gain preparation for
  normalized Bruker 1D FIDs without applying the corrections at import. (#198)

## 1.2.1 - 2026-11-08

### Features

- Offer acquisition-centered axes and optional receiver-gain normalization for
  the Bruker 1D processed interop profile. (#195)

- Normalize complete raw NMRPipe QF 2D grids after explicit confirmation. (#193)

### Documentation

- Document the Bruker post-FFT digital-filter phase convention and how to use
  it with NMRPipe-style positive-exponent FFTs. (#194)

## 1.2.0 - 2026-11-08

### Features: interoperability

- Use `nmrglue.interop.read(path, profile=None, **options)` to select a profile
  explicitly or detect recognized headers and dataset directories. Use
  `nmrglue.interop.normalize(result, **options)` to validate and normalize a
  supported result using its reported profile. Profile-specific options and
  confirmations still apply. (#180, #181)

- **Bruker/TopSpin:** Read raw 1D FIDs, stored 2D SER traces, and qualified QF
  and States-TPPI acquisitions. Normalize complex QSIM/DQD 1D FIDs with
  documented padding, sign, and optional digital-filter handling. Read
  processed 1D and stored 2D data and normalize complete 1D spectra and
  qualified four-component 2D int32 spectra with calibrated axes.
  (#140, #142, #144, #156, #158, #162, #164)

- **Agilent/Varian:** Read stored traces, descriptive 2D States acquisitions,
  and complex 1D FIDs. Normalize the supported 1D profile without rescaling
  samples and expose reference candidates and requested and completed
  scan-count evidence. Use the observed transmitter nucleus `tn` for the
  acquisition label, leaving it unknown when absent. (#146, #151, #152, #153, #154, #155, #164)

- **NMRPipe:** Read and normalize complete processed 1D spectra with
  last-point ORIG calibration. Read 2D storage in file order and normalize
  qualified frequency, time, and mixed-domain grids, including supported
  States and pure TPPI layouts. Export qualified 1D and raw 2D QF and
  States-TPPI `ReadResult` profiles to float32 NMRPipe storage.
  (#141, #143, #145, #159, #161, #165, #166, #167)

- **nmrML:** Extend 1D reading and add a precision-preserving writer with
  optional XSD validation. Interop supports raw and processed 1D, real
  processed 2D, and qualified raw 2D echo/anti-echo pairs. Reduce decoding
  time and peak memory for the official 2D HSQC compatibility profile.
  (#160, #168, #169, #185)

- **JEOL JDF:** Read and normalize complex 1D FIDs and qualified regular or
  listed-axis 2D acquisitions. Preserve 2D storage geometry and the
  acquired indirect branches for NUS data. (#170, #171, #172)

- **JCAMP-DX:** Read and normalize regular real 1D spectra, complex 1D
  NTUPLES FIDs, and real 2D NTUPLES spectra with explicit F1 pages.
  (#173, #174, #175)

- **SIMPSON:** Read and normalize native complex 1D and 2D FIDs and spectra
  in TEXT and BINARY formats. (#176, #177, #178, #179)

### Bug fixes and compatibility

- Fix indexing and slicing of 1D Bruker FIDs opened with `read_lowmem()`. (#189, #190)

- Fix Bruker low-memory trace offsets for real int32 and real or complex
  float64 data. Preserve fractional values in real float64 reads. (#191)

- The package attribute `nmrglue.interop.normalize` now refers to the generic
  function. Import individual normalizers from `nmrglue.interop.normalize`
  or from `nmrglue.interop`. (#180)

- Automatic Bruker pdata 1D detection uses stored scale
  (`scale_data=False`). Pass `scale_data` explicitly when the scale matters,
  especially when comparing with the specialized reader. (#181)

- Preserve real and imaginary samples independently when decoding NMRPipe
  complex traces containing infinities or NaNs. (#165)

### Documentation

- Put installation, a runnable example, and the additions in released
  versions of nmrglue-ng at the top of the repository and PyPI README. (#186)

- Add a home-page migration guide for users of the historical nmrglue distribution. (#188)

- Clarify the interop workflow and restore mobile documentation navigation.
  Shorten the tutorial and add a profile table covering detection, reader
  options, and normalization, with format conventions on a separate page.
  (#163, #187)

### Packaging and maintenance

- Derive the Conda package version from the release tag and automate PyPI
  and GitHub Release publication from validated tags. (#134, #136, #139)

- Align commit-subject and pull-request-title prefixes with SpectroChemPy and
  validate pull-request titles in CI. (#157)

## 1.1.2 - 2026-10-23

### Documentation

- Link the complete release notes from the documentation home page.

### Packaging and maintenance

- Update the publication and artifact workflows to a hash-verified pip
  security release and document temporary certificate guidance. (#130)

## 1.1.1 - 2026-10-23

### Features

- Publish noarch Conda packages on `spectrocat`, with a constraint against
  installing both distributions in one environment. (#117)

### Bug fixes

- Correct 1D and multidimensional integration noise estimates to use the
  same bin width or volume as the integral. Fix multidimensional noise-region
  indexing. (upstream #295, #296, fork #128)

- Restore slicing, iteration and axis transforms for the HDF5 low-memory
  wrappers `glue_2d` and `glue_3d`. Their `order` argument uses numeric
  file-axis indices. (#122)

### Documentation

- Simplify the documentation home page labels. (#127)

### Validation and maintenance

- Add spelling and import checks for maintained sources and extend static
  typing checks from interop to the whole package. Improve the missing-key
  error for Spinsolve acquisition metadata. (#118, #120, #121, #124, #125)

## 1.1.0 - 2026-10-16

### Features

- Introduce the optional `nmrglue.interop` API with `ReadResult`. Its first
  profile reads processed Bruker/TopSpin 1D data with a calibrated Hz axis,
  named components and validated diagnostics. Historical `(dic, data)`
  readers keep their existing return values. (#113)

### Documentation

- Publish the public documentation in English at the version root, clarify
  the project's relationship to upstream, and explain Bruker status
  parameter files and explicit `procs_files` selection. (#104, #114, #115)

## 1.0.2 - 2026-10-14

### Packaging and documentation

- Derive the package version from Git tags with setuptools-scm. Display the
  version in the documentation navigation, or `dev` for development builds.

- Point package metadata to the stable documentation and publish release
  notes generated from the changelog.

## 1.0.1 - 2026-10-14

### Documentation

- Point the README and package metadata to stable Read the Docs. Build the
  English API reference at the version root and keep the historical JBNMR
  examples and glossary available by direct link.

## 1.0.0 - 2026-10-14

### Bug fixes

- Preserve descending processed JCAMP-DX `FIRSTX` and `LASTX` coordinates
  when building axes with `guess_udic()` and `uc_from_udic()`.
  (#87, issue #86)

### Documentation

- Introduce tutorial-first documentation with downloadable MyST-NB notebooks
  and reproducible inputs. Cover reading and calibrated axes, plotting,
  conversion, processing, quantification, simulation and low-memory access.
  Keep historical examples available and provide a fast documentation build.
  (#85, #90, #92, #93, #94, #95)

- Publish English and French documentation builds and provide a dedicated
  contributor guide. (#96)

### Validation and packaging

- Add the CC0 JEOL epicatechin fixture and verify its samples and metadata.
  Stop retaining built distributions from routine CI and release dry runs
  while continuing to validate them. (#89, #91)

## 1.0.0rc1 - 2026-10-11

### Packaging and compatibility

- Publish under the distribution name `nmrglue-ng` with a `pyproject.toml`
  build, retaining the `nmrglue` import. Update source installation
  instructions. The wheel contains runtime code only and drops the
  `nmrglue.fileio.tests` and `nmrglue.analysis.tests` namespaces. Tests and
  fixtures remain in the source distribution. (#3, #11, #64)

### Features and bug fixes

- **Bruker:** Support explicit processing-parameter axis selection with
  `pdata=True`, preserving default acquisition precedence. Add optional
  `remove_dc_offset` before digital-filter removal, incompatible with
  `post_proc=True`, and support older `DSPFVS` values via the DQD lookup
  default. Make JCAMP text decoding locale-independent and handle CR-only
  records. The decoding fixes adapt jjhelmus/nmrglue#261 (harivyasi).
  (#50, #51, #53, #55, #81)

- **JCAMP-DX:** Read multiple and nested LINK blocks, multidimensional
  NTUPLES pages, and XYPOINTS/PEAKTABLE coordinate pairs with scaling and
  decimal commas. Add configurable decoding errors via `read_err`.
  These reader changes adapt jjhelmus/nmrglue#259, #260, #262 and #277
  (harivyasi). Correct FID sweep width to `(N - 1) / span`, improve complex
  data and domain metadata, and derive the carrier for processed spectra.
  Related upstream work includes jjhelmus/nmrglue#231, #284 and #291.
  (#46, #47, #49, #52, #54, #63)

- **NMRPipe:** Preserve `FDDMXVAL` in conversions and write compatible
  `FDPIPECOUNT` metadata. Correct 2D extraction bounds and indirect sizes,
  including rounded-window placement after clipping. The extraction fix
  adapts jjhelmus/nmrglue#289 (reneeotten). Match NMRPipe's ZD width and
  `HT -ps90-180` conventions. (#9, #13, #15, #62, #65)

- **SIMPSON:** Return shape `(NP,)` for single-element 1D TEXT and BINARY
  data, matching XREIM and RAWBIN. Multi-element 1D and 2D shapes are
  unchanged. (#66)

- **Agilent/Varian:** Fix multi-trace block-header reads and preserve each
  block's header in low-memory writes. Add the `correct` option and derive
  structural header fields from the written data layout. Includes
  adaptations of jjhelmus/nmrglue#268 and #270. (#36, #37, #38)

- **Low-memory access:** Repair copying and negative-axis handling, including
  Bruker and RNMRTK subclasses, based on jjhelmus/nmrglue#272. Match NumPy
  for 1D transpose and reject floating-point axes. Restore linear prediction
  with current SciPy. (#14, #33, #56, #57)

### Validation, documentation and maintenance

- Define self-contained, external dataset, optional dependency and NMRPipe
  test profiles. Add a versioned manifest with integrity, availability and
  redistribution evidence. Separate local corpus use from redistribution
  and make the verifier report incomplete critical coverage separately.
  (#5, #39, #61, #67, #68)

- Package redistributable Bruker, JEOL and JCAMP-DX fixtures, including
  nmrXiv P33 and P52, Harvard Dataverse Rutin, and MIT-licensed cheminfo
  JEOL samples. Replace release-critical Bruker pdata and JCAMP-DX corpus
  dependencies with checked fixtures and document unavailable real-axis
  JEOL cases. (#18, #40, #41, #42, #43, #44, #45, #69, #74)

- Expand autonomous coverage for Bruker, JCAMP-DX, CSDM, NMRPipe, RNMRTK and
  SIMPSON, and use symmetric numerical tolerances. Validate on Windows and
  macOS and test the wheel built from the source distribution.
  (#21, #22, #23, #24, #25, #29, #34)

- Restore Read the Docs builds, add a release-artifact dry run and
  pre-commit checks, and document the contribution process, roadmap,
  changelog policy and agent workflow. Replace Travis CI and TODO.txt.
  (#1, #2, #8, #11, #12, #28, #35, #70, #84)

---

## Historical nmrglue changelog

0.12 (2026-08-16)
=================
* Bruker to csdm conversion returns the correct dimension units (#227)
* When reading bruker files both utf-8 and cp1252 encodings are tried (#239)
* Correctly read Bruker data  in floating point format (#249)
* Support reading partially acquired Bruker data (#252)
* Add support for reading JEOL jdf format (#228)
* Add support for reading RS2D/QUAD format (#230)
* Add the update_uc function to update a unit_conversion object (#250)
* Add a guess_tables function for use when reading Tecmat sequence tables (#257)
* The read function in nmrml can optionally return processed data (#232)
* Add support for Numpy 2.0+ (#224, #248)
* Various minor fixes (#233, #236, #242, #238, #246, #245, #251)


0.11 (2024-10-29)
=================

* Add support for Python 3.12, drop support for Python 3.7 (#208)
* Bruker vd list can be read (#212, #213)
* Minor typos and fixes (#209, #210, #211)
* Tests for peak picking (#216)
* Sparky related fix (#222)


0.10 (2023-11-14)
=================

* Remove use of deprecated np.float compatibility with NumPy 1.24+ (#193)
* Remove use of deprecated np.prod function (#207)
* Switch from nose to pytest for running tests (#201, #206)
* Bruker NUS data can now be expanded (#189)
* Fix JCAMP-DX digit parsing (#198)
* Fix JCAMP-DX block reading (#191)
* Fix a bug with ndimage slices (#197)
* Updates to the CI (#185, #183)
* Code changes to reflect Python 3 preferred syntax (#179, #180, #181, #204, #205)
* Fixed various typos and misspelling (#172, #173, #177, #182, #203)


0.9 (2022-04-20)
================

FileIO
------
* Fix a bug fix passing specific procs_file in read_fid or read_pdata (#134, #141)
* Add support for reading 4D UCSF (sparky) files (#142)
* Update NMRPipe metadata keys (#144)
* Support for reading Spinsolve files (#147, #151, #155, #161)
* The converter objects can output csdm-formatted data (#152)
* nmrglue.pipe.read can read from io.Bytes objects (#153)
* nmrglue.pipe can read from Path objects (#159)
* Fix a bug in reading sparky .save files (#164)


Documentation
-------------
* Update examples with python 3 syntax (#137, #138)
* Document support for reading spinsolve files (#151)
* Spelling fixes in documentation (#153, #165)
* Example of using the peakpick.pick function (#163)
* Various other small fixes to the documentation (#162)


Analysis
--------
* Update leastsqbound to support scipy 1.8 (#167)


Misc
----
* CI framework using GitHub Actions (#132)
* Fix various test warnings (#133)
* Drop Python 2.7 support (#131)

0.8 (2020-10-29)
================

File IO
-------
* Handle data processed with nmrPipe EXT in the z-dimension (#92)
* Guess spectral widths in multi-dimensional Bruker datasets (#98)
* Allow bracket-less text values in JCAMP files (#100)
* Allow different character encodings in JCAMP files (#101)
* Only consider relevant DATATYPEs when reading JCAMP-DX files (#120)
* Support reading of Sparky .save files (#118)

Processing
----------
* Add the util/xcpy.py module for interfacing nmrglue with TopSpin (#103, #105)
* Add additional options to the autops function (#108)
* Improvements to the autops function (#124)

Documentation
-------------
* Clarify tutorial documentation (#96)
* Docstring fixes (#107)
* Document the use of nmrglue on Google Colabs (#125)
* Documentation can be built with sphinx 2.1.0 (127)
* Documentation is update at ReadTheDocs
* Various updates to the documentation (#129)
* Added a CHANGELOG.md file (#130)


Misc
----
* Replace deprecated matplotlib axisbg keyword with facecolor (#93)
* Case to int after round (#95, #106)
* Fix FutureWarnings from recent NumPy releases (#99)
* Support numpy >=1.18 (#114)
