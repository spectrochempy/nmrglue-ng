Coming from nmrglue?
====================

nmrglue-ng is an independent continuation of nmrglue, preserving its history,
attribution, ``import nmrglue`` and established reader interfaces. It also
corrects I/O, processing and analysis defects: unchanged calls can produce
different, corrected numerical results.

.. _install-in-a-separate-environment:

Start with a separate environment
---------------------------------

1. Record your existing package versions, scripts and reference results.
   Keep original data so affected workflows can be repeated.
2. Install ``nmrglue-ng`` using the :doc:`installation guide <install>`.
   Both distributions install the same ``nmrglue`` package: use one distribution
   per environment. Keep ``import nmrglue as ng`` and existing reader calls;
   for example, ``ng.pipe.read(path)`` still returns a header dictionary and array.
3. Compare the workflows you use against known data before replacing the old
   environment. The :doc:`first-spectrum notebook <getting-started/index>`
   provides a downloadable FID and a complete example.

.. _what-changes-beyond-installation:

What to expect
--------------

* **Reading and conversion:** corrected spectral axes, dimension order,
  numeric storage and metadata; additional format and interop profiles.
* **Processing:** complete complex results for real-input transforms, corrected
  quadrature and shifts, restored filters and linear prediction.
* **Analysis:** corrected fitting covariance, uncertainty estimates,
  integration, baselines and peak segmentation.

See :doc:`release notes <whats-new>` for the changes in each installed version.
Development notes and the proposed next release are not published capabilities.
The :doc:`API reference <reference/index>` describes individual interfaces.

Check results affected by fixes
-------------------------------

Choose the domains relevant to your scripts. The detailed checklist explains
what to reload, regenerate or recompute, including changed exceptions and
unavailable uncertainties.

.. list-table:: Migration checklist
   :header-rows: 1
   :widths: 35 65

   * - Workflow
     - Main checks
   * - :ref:`Recent corrections <migration-recent-results>`
     - Recheck kHz axes, NMRPipe planes and streams, Bruker files, integer
       apodization and polynomial baselines.
   * - :ref:`Axes and coordinates <migration-axes>`
     - Rebuild calibrated axes and check dimension order, peak positions and
       domains. Recheck NMRPipe EXT calls that start at zero or extend beyond
       the direct axis.
   * - :ref:`Storage and conversion <migration-storage>`
     - Reload affected files or regenerate exports from original metadata/samples.
   * - :ref:`Transforms and quadrature <migration-transforms>`
     - Reprocess affected spectra; inspect complex channels before selecting real data.
   * - :ref:`Windows and filters <migration-windows>`
     - Recompute affected smoothing, baselines and fractional ZD boxcar filters.
   * - :ref:`Prediction <migration-prediction>`
     - Retry failed models and check prediction windows, stabilization and saved sizes.
   * - :ref:`Fitting <migration-fitting>`
     - Refit affected models and recompute errors; covariance can remain unavailable.
   * - :ref:`Integration and peaks <migration-peaks>`
     - Recheck selected bins, signed uncertainty, thresholds and segment labels.
   * - :ref:`Tables and validation <migration-tables>`
     - Regenerate affected schemas and Unicode text; recheck metadata comparisons.

.. toctree::
   :maxdepth: 1

   migration/results

Limits still outside this correction campaign
---------------------------------------------

Regression coverage varies by format and operation; it does not establish
complete parity with every vendor recipe or NMRPipe operation. Fractional or
complex-input FSH can differ from NMRPipe; the historical GM coefficient remains
``0.6``. Automatic quadrature estimation is unsuitable at extreme channel
imbalance and for some symmetric signals. Native Varian multi-trace and general
4D acquisition qualification remain separate from synthetic storage checks.
Varian phase-angle fields are not exposed by repacking; retain the raw word
with ``repack=False`` when those bits are needed.

See :ref:`the storage checklist <migration-storage>` for corrected Bruker
real-axis metadata and explicit file-list exports, as well as RNMRTK byte-order
and 1D low-memory paths.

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

Keep format readers and the universal dictionary for existing processing and
conversion workflows. Use ``nmrglue.interop`` when another library needs named
components, physical axes, acquisition domains and normalization provenance.
Decoding a format does not qualify its complete processing workflow.

The first published profile, in 1.1.0, reads processed Bruker/TopSpin 1D data.
Check the :ref:`profile table <interop-profile-table>` and :doc:`interop guide
<tutorials/interop>` for the API of this documentation version; the
`stable reference <https://nmrglue-ng.readthedocs.io/stable/reference/interop.html>`_
describes the latest published release.

JCAMP-DX workflows
------------------

.. _raw-jcamp-dx-and-two-dimensional-processing:

**Raw FIDs:** declared acquisition modes, explicit dwell/sign choices and
pair confirmation determine the supported normalization. Reading applies no
implicit digital-filter correction, FFT, phase or chemical-shift reference.

.. _real-2d-jcamp-dx-spectra-exported-by-topspin:
.. _explicit-ppm-calibration-of-processed-2d-spectra:

**Processed 2D spectra:** the exported real plane and declared coordinates
are retained. Optional ppm calibration requires references for both axes;
missing quadrature components and vendor intensity scaling are not inferred.

.. _explicit-physical-dwell-for-qf-jcamp-fids:
.. _declared-tppi-and-qseq-jcamp-fids:

**QF, TPPI and QSEQ:** declared grids and physical evolution steps are distinct.
Native qualification, filter-delay and phase limits are described with the
specific examples in the detailed guide.

.. toctree::
   :maxdepth: 1

   migration/jcampdx
