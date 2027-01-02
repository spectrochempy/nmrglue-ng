# Changelog

All notable changes to nmrglue-ng are documented in this file.

nmrglue-ng is an independent continuation of nmrglue. Entries in the Historical nmrglue changelog section below belong to the
original nmrglue project and are preserved for attribution and continuity.

Versions without a published Git tag describe development or release preparation.

## Unreleased

- Ignore blank Spinsolve parameter lines and preserve empty acquisition
  values. (#488)

- Accept path objects in the NMRPipe low-memory reader. (#487)

- Record the time of conversion in generated NMRPipe and Sparky headers,
  unless an explicit timestamp is supplied. (#486)

- Accept signed and scientific notation in unit-conversion strings. (#485)

- Ignore blank lines in Bruker delay and NUS lists and parse delay suffixes in
  seconds. (#484)

- Preserve the caller's Bruker component list and report missing explicitly
  requested components when none can be read. (#483)

- Preserve text with spaces and angle brackets in Bruker parameter arrays.
  (#482)

- Run the Python 3.10 autonomous CI profile with the declared NumPy and SciPy
  minimums. (#480)

- Document the reverse NumPy axis order used by multidimensional integration.
  (#479)

- Warn and continue reading Bruker raw data when the pulse program is missing
  or unreadable. (#478)

- Read Bruker acquisitions when the processed-data directory is empty. (#477)

- Locate Bruker acquisition parameters from equivalent processed paths,
  including a trailing separator or the current directory. (#476)

- Keep fractional linear and constant baseline corrections for integer input
  by returning floating-point data. (#475)

- Protect existing singly linked NMRPipe data files and Bruker parameter files
  during overwrite. Replacement requires parent-directory write access and
  retains mode bits. Owner, group, ACLs and extended attributes can differ.
  Links and streams are written directly. Protection applies per file. (#474)

- Read NMRPipe 4D plane series using consistent stored extents after
  uncalibrated extraction. Decode real XY planes with complex outer axes and
  preserve singleton axes in eager reads. (#473)

- Decode signed JEOL unit prefixes and powers and account for frequency
  prefixes in calibrated axes. (#472)

- Subtract polynomial baselines from real 1D and 2D Pipe data with
  `pipe_proc.poly`, using one-based fit regions or nodes, or automatic
  selection. Write the float32 result with the original axis calibration and
  refreshed extrema. (#463)

## 1.7.0 - 2027-01-02

- Require NumPy 1.25.2 and SciPy 1.9.3 or newer. Python 3.10 remains supported.

For results to recheck, see the migration checklist at
https://nmrglue-ng.readthedocs.io/stable/migration/results.html#migration-recent-results

### Axes and processing

- Read NMRPipe 3D plane series with the recorded direct-axis quadrature.
  Re-read original planes if a time-domain real or frequency-domain
  complex series was decoded with the wrong direct-axis size or type. (#465)
- Convert kHz axes to Hz correctly in `fileiobase.uc_from_freqscale`.
  Recreate existing conversions built from kHz coordinates and remove any
  compensating rescaling of the input. (#464)
- Preserve the real fourth-axis size when generating NMRPipe 4D headers.
  Regenerate streams with affected headers from their original data. (#466)
- List every failing trace when a 2D polynomial baseline correction fails,
  and keep the other traces with the new `on_error="nan"` option of
  `proc_bl.poly_fd` and `proc_bl.poly_fd_auto`. (#462)
- Read the third and fourth dimensions of NMRPipe 4D plane series
  using their recorded time or frequency domain. Preserve applicable
  extracted plane extents. Re-read the original planes if a series
  previously appeared empty or truncated. (#467)
- Correct real 2D polynomial baselines trace by trace with the explicit
  `axis` argument to `proc_bl.poly_fd` and `proc_bl.poly_fd_auto`. Share a
  mask along the processing axis or give each trace its own mask. (#461)
- Preserve NumPy scalars, flat arrays, and tuples in Bruker JCAMP
  parameter files. Unsupported parameter values raise `TypeError`.
  Bare `yes` and `no` in arrays are decoded as booleans. Use `<yes>` and
  `<no>` for literal text. Rewrite affected files from the original metadata. (#468)
- Select signal-free regions automatically for a polynomial 1D baseline
  with `proc_bl.poly_fd_auto`. Supply a window width and optional exclusions.
  The correction returns the fitted baseline and selected mask for
  inspection. (#460)
- Preserve fractional apodization weights on integer input, including
  partial NMRPipe windows. Use the returned floating-point array for
  integer input. Wide integer samples beyond available floating-point
  precision raise an error. Reprocess affected traces from the original FIDs. (#469)
- Fit and subtract a polynomial baseline from a real 1D spectrum with
  `proc_bl.poly_fd`. Set the degree and a boolean mask of signal-free
  points, and optionally return the fitted baseline. The former one-argument
  stub now requires both parameters. (#459)
- Export real Bruker FIDs as real arrays in `convert.converter.to_bruker`.
  Regenerate affected FIDs from their original samples to remove
  the extraneous interleaved zeros. (#470)

## 1.6.4 - 2027-01-01

### Axes and processing

- Rebuild axes and conversions based on generic Tecmag universal
  dictionaries. TNMR stores sweep half-widths, so the generic reader now
  doubles them to report full spectral widths. The qualified processed 1D
  axis retains its dwell-based width. Observation and carrier conventions
  and multidimensional qualification remain separate. Adapted from
  jjhelmus/nmrglue#302. (#449)
- Re-extract NMRPipe EXT regions whose direct-axis endpoints fall beyond
  the stored data or whose non-negative start rounds to zero. Upper limits
  are clipped before adjusting the extraction width, and a start rounding
  to zero selects the first point when the end is non-negative or default.
  The upper-bound fix adapts Chorispora's jjhelmus/nmrglue#310. (#451, #453)
- Reprocess NMRPipe ZD boxcar operations that use fractional half-widths.
  A half-width of 5.5 now rounds up to 6 points. Adapted from Shashank S.
  Harivyasi's jjhelmus/nmrglue#283. (#452)

### Fitting and simulation

- Refit bounded least-squares models that used integer or boolean starts,
  or started exactly at a bound and stopped there. Bounded fits transform
  starting estimates in double precision and can leave an initial bound
  when an inward step reduces the residual norm. Covariance for restarted
  interior fits uses the Jacobian at the final solution. A fitted parameter
  at a bound leaves joint covariance unavailable. (#456, #457)
- Use the public SciPy least-squares solver for bounded fitting. The wrapper
  retains Jacobian validation and external covariance handling. Adapted
  from aeiwz's jjhelmus/nmrglue#305. (#455)
- Speed up simulation of named multidimensional lineshapes with a bounded
  contraction workspace. Custom profiles retain the original simulation
  path, and empty peak lists produce zero-filled regions. Adapted from
  Woonghee Lee's jjhelmus/nmrglue#311. (#454)

### Documentation and validation

- Clarify the README workflows and point readers to the migration guide
  and versioned release notes. (#447)
- Describe AI-assisted development, maintainer responsibility, validation
  limitations and contributor disclosures. (#448)
- Document the existing scalar comparison tolerance and test its boundary
  for negative values. (#450)

## 1.6.3 - 2026-12-01

### Bug fixes: processing and analysis

- Return floating-point MED corrections for integer/boolean input and use the
  sole sample as the median on one-point traces. Preserve floating in-place
  behavior and the baseline estimator. (#388, #390)
- Stabilize scale estimates when projections or small complex ratios overflow,
  preserving cancellation, masks and output dtypes. (#389)
- Honor diagonal connectivity when clustering positive and negative picked
  peaks; keep axial connectivity as the default. (#391)
- Accept default baseline nodes, preserve caller-owned node lists and support
  endpoint-only baselines; fewer than two nodes remain a no-op. (#379, #382)
- Calibrate NMRPipe shifts by their actual integer displacement and maintain
  time-domain apodization counts when shifting zero-filled data. (#378, #381)

### Bug fixes: Bruker metadata and storage

- Create QF acquisition metadata for real axes and honor explicit acquisition
  and processing file lists, including empty lists, in exports. Regenerate
  affected real exports from original arrays. (#375, #376)
- Infer indirect encoding from processing MC2 when FnMODE is missing or
  undefined, preserving explicit acquisition modes and unknown encodings. (#385, #387)
- Continue reading parameter files after blank records and stop incomplete
  strings/arrays at EOF instead of hanging. Warn without inventing incomplete
  values; retain completed parameters and comments. (#417, #418)
- Parse dpN and tab-separated phase arguments, retain trailing phase text and
  close pulse-program inputs on errors. Preserve symbolic loop bounds during
  shape inference so metadata reuse and program exports keep their meaning.
  No phase signs or multiplier semantics are inferred. (#423, #425, #443)

### Bug fixes: NMRPipe and Varian I/O

- Preserve detected byte order in all lazy NMRPipe readers and select the
  correct reader for isolated non-stream 2D planes. Reload affected files and
  recompute results derived from corrupted lazy reads. (#394, #395)
- Write complete complex slices without damaging unselected samples; initialize
  unwritten regions when creating partial 3D planes. Check actual one-based
  plane numbers in complete 4D file sets. (#392, #393, #396)
- Preserve Varian hypercomplex block headers and phase fields in both writers.
  Keep corrected structural headers consistent with payload sizes and close
  owned outputs on failure; correct=False still preserves supplied geometry.
  (#429, #430, #431)
- Read quoted Varian procpar values/enumerations by boundaries and counts,
  including zero-value strings. Escape quotes/backslashes on export and use
  UTF-8 with LF record separators while preserving embedded newlines on Windows.
  Regenerate damaged text exports from original dictionaries. (#404, #405, #406, #407, #408)
- Support explicit None in low-memory transpose calls, reversing axes without
  loading data and retaining existing singleton-squeeze behavior. (#416)

### Bug fixes: other readers and interop

- Normalize JCAMP-DX TITLE labels without confusing longer labels with block
  openings. Accept representable real dwell values in paired 2D FID modes and
  reject time steps rounded to zero before inversion. Close input files on
  decoding or parsing errors. (#413, #428, #437, #438)
- Reject missing/blank nmrML vocabulary references and empty 1D time-grid
  declarations instead of inferring undeclared references or uniform sampling.
  Explicit/nonuniform grids remain outside the 1D profile. (#419, #434)
- Reject contradictory Agilent 1D time-axis descriptions and JEOL observation
  frequencies lost to Hz/MHz conversion, preserving valid calibration and
  representable subnormal references. (#432, #440)
- Interpret scalar RS2D state/representation parameters consistently with
  one-element lists, including REAL float32 storage and invalid-state errors.
  This scalar consistency fix does not establish general native qualification. (#398)
- Preserve equals signs in Spinsolve parameter values, accept None for default
  parameter filenames and avoid false missing-carrier warnings when
  REFERENCEPOINT supplies the carrier. (#397, #403, #409)
- Keep Sparky save-file annotations local to each read, retain the final/sole
  peak and route view/peak sections correctly when other sections are empty.
  (#400, #401, #402)

### Bug fixes: text tables

- Preserve declared field names, complete long UTF-8 values and explicit UTF-8
  decoding. Reject unreadable column names or Unicode tokens before opening
  outputs, preserving existing files. Close owned inputs on decoding errors.
  (#410, #420, #421, #422, #426, #427)
- Infer integer widths exactly and handle empty, zero and nonfinite columns
  without logarithm errors. Insert structured single-field columns using their
  names, types and values; keep name/format overrides. (#386, #412, #415)

### Documentation

- Run full Read the Docs builds with bounded Sphinx/OpenBLAS concurrency while
  retaining notebook execution, API pages and warning failures. Preserve spaced
  build-directory paths across targets, recursive LaTeX and cleanup. (#424, #439)
- Group release notes by affected workflow and expand migration checks for
  corrected storage, metadata and normalization behavior. (#446)

### Validation and coverage

- Extend independent synthetic storage, geometry, dtype, endian, scalar-value,
  roundtrip and ownership checks across Bruker, Agilent, Varian, JCAMP-DX,
  nmrML, RS2D and NMRPipe export profiles. These checks do not imply general
  native acquisition or vendor-processing parity.
  (#377, #383, #384, #414, #433, #435, #441, #442, #444, #445)
- Cover structured peak-table editing with native/nonnative dtypes, strided,
  read-only and empty arrays, plus baseline/solvent wrappers with independent
  scalar mean and convolution expectations. (#380, #411)
- Include optional XML paths in the existing global coverage report and run
  every interop nmrML test module in the Python 3.10/3.14 XML jobs. Preserve the
  autonomous filter, single global badge and zero-skip gate. (#399, #436)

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
