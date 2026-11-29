JCAMP-DX migration details
==========================

These profiles make acquisition and reference choices explicit. Reading a file
does not by itself qualify its full processing workflow. See the
:doc:`migration overview </migration>` for installation and general checks.

.. contents:: On this page
   :local:
   :depth: 2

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
