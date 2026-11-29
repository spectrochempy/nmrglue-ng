nmrglue-ng analysis of TopSpin spectra
======================================

For new scripts on a recent TopSpin installation with the Bruker Python API,
prefer the vendor-supplied ``xpy3`` command. Keep :doc:`../reference/xcpy`
for existing scripts and installations that need its argument-based bridge.
``xcpy`` remains supported; this recommendation does not deprecate it.

Read the current TopSpin spectrum with nmrglue-ng
-------------------------------------------------

The integration point is the dataset currently selected in TopSpin. The
Bruker API supplies its directory; nmrglue-ng reads the saved NMR data and
performs the numerical analysis. ``xpy3`` is only the launcher.

For a valid full, saved 1D ``1r`` spectrum whose ppm range contains 1 to 4,
the essential calculation is:

.. code-block:: python

   import nmrglue as ng
   from bruker.api.topspin import Topspin

   top = Topspin()
   pdata = top.getDataProvider().getCurrentDatasetIdentifier()
   parameters, spectrum = ng.bruker.read_pdata(pdata, bin_files=["1r"])
   procs = parameters["procs"]
   carrier_hz = procs["OFFSET"] * procs["SF"] - procs["SW_p"] / 2
   ppm_axis = ng.fileiobase.unit_conversion(
       spectrum.size, False, procs["SW_p"], procs["SF"], carrier_hz
   )
   area = ng.integration.integrate(
       spectrum, ppm_axis, [1.0, 4.0], unit="ppm"
   )[0]
   print(area)

The numerical work in this example is performed by nmrglue-ng:

* ``ng.bruker.read_pdata`` reads ``1r`` and the Bruker parameter files and
  applies stored ``NC_proc`` intensity scaling.
* ``ng.fileiobase.unit_conversion`` maps between point indices and the
  processed ppm coordinates, using ``OFFSET``, ``SW_p``, ``SF`` and the
  stored point count.
* ``ng.integration.integrate`` sums the selected NMR samples with their ppm
  bin width. The result is a signed area in intensity units times ppm.

The short calculation assumes valid inputs. Download the complete
:download:`integrate_current_1d.py <../../../examples/topspin_python/integrate_current_1d.py>`
for a standalone version with explicit checks and JSON output. The reading,
calibration and integration calls are visible in that one file. From TopSpin::

   xpy3 /path/to/integrate_current_1d.py --limits 1.0 4.0 --output-dir /path/to/reports/integral

``integral.json`` records the dataset, nmrglue version, point count, ppm
endpoints, requested limits, actual half-open index window and area. The
script rejects unsupported dimensions, extracted spectra, invalid axes and
non-finite data or results. It writes outside the source experiment.
The stop index is excluded. No phase/baseline correction, uncertainty or
reference normalization is applied; this is not a quantitative NMR protocol.

.. literalinclude:: ../../../examples/topspin_python/integrate_current_1d.py
   :language: python

Runtime setup in TopSpin
------------------------

.. list-table::
   :header-rows: 1
   :widths: 15 35 50

   * - Command
     - Script runtime
     - Access to the dataset
   * - ``xpy``
     - Embedded Jython, Python 2.7 syntax
     - TopSpin functions such as ``CURDATA``, ``RE`` and ``MSG``.
   * - ``xcpy``
     - External CPython selected in ``xcpy.cfg``
     - Dataset directory, EXPNO and PROCNO passed as three arguments.
   * - ``xpy3``
     - External Python 3 selected in TopSpin
     - Bruker Python API; dataset arguments are not added automatically.

The ``xpy3`` launcher itself is a Bruker Jython script, but the scientific
script executes in a separate CPython process. Bruker's
`Python interface documentation
<https://www.bruker.com/pt/products-and-solutions/mr/nmr-software/topspin/topspin-python-interface.html>`_
describes the API and its connection to TopSpin's local network service.

Prepare the environment
-----------------------

1. Create a separate Python environment compatible with both nmrglue-ng
   (Python 3.10 or later) and the Bruker API supplied with your TopSpin version.
   Install ``nmrglue-ng`` and ``matplotlib`` there. The import stays
   ``import nmrglue``; do not install the historical ``nmrglue`` distribution
   into the same environment.
2. Install Bruker's Python API packages into that environment using the
   instructions and wheels supplied with TopSpin. In the tested 4.5.0 Linux
   installation these are ``bruker_nmr_api-*.whl`` and
   ``ts_remote_api-*.whl`` under ``<TOPSPIN>/python/examples``.
3. In TopSpin Setup, use **Select Python 3+ Environment** to select the
   environment's Python executable. Do not assume the interpreter under
   ``<TOPSPIN>/python/bin/python3`` exists: it was absent on the tested Linux
   installation.
4. Enable the TopSpin network interface if it is not running. The examples
   use the local API connection, ``localhost:3081``.
5. Open a processed 1D spectrum in TopSpin. Save any pending changes first:
   these examples read the spectrum and parameters from disk, not an unsaved
   display buffer.

You can check the environment from a terminal before using ``xpy3``::

   /path/to/env/bin/python -c "import nmrglue; from bruker.api.topspin import Topspin; print(Topspin().getVersion())"

How the tools complement each other
-----------------------------------

Use TopSpin to inspect, phase, reference and prepare spectra, then use
nmrglue-ng to express the next analysis as a reproducible Python recipe.
The useful connection is between saved NMR arrays and your sample lists,
experimental variables, numerical models and report formats.

.. list-table::
   :header-rows: 1
   :widths: 25 35 40

   * - Task
     - TopSpin input
     - nmrglue-ng contribution
   * - Follow regions across a series
     - Consistently prepared and referenced 1D spectra.
     - Apply the same named ppm windows to every listed sample, join areas to
       a condition such as delay or concentration, and export one table.
   * - Fit overlapping resonances
     - A phased, baseline-corrected region and explicit initial peak guesses.
     - Use ``linesh.fit_NDregion`` with selected lineshapes and bounds;
       retain the model, fitted parameters and residuals in a script.
   * - Extract relaxation trajectories
     - A series with known acquisition delays and controlled preprocessing.
     - Extract intensities or volumes at consistent locations, then fit a
       stated model with the Python numerical tools appropriate to the study.
   * - Exchange data with another analysis pipeline
     - Saved vendor-format data and known acquisition conventions.
     - Use the readers and qualified conversions described in
       :doc:`converting-formats` to prepare input for another tool.

These are choices for organizing an analysis, not claims that TopSpin lacks
integration, fitting or automation. Keep the role and assumptions of each
step explicit.

Worked example: region monitoring across a series
-------------------------------------------------

Suppose spectra from a reaction, titration or relaxation experiment have
already been prepared in TopSpin. You want one reproducible table of areas
for several spectral regions, linked to the condition for each sample.
Each listed input must be a separate full 1D ``1r`` dataset; this example
does not extract rows from a pseudo-2D ``2rr`` experiment.

Download :download:`integrate_series.py <../../../examples/topspin_python/integrate_series.py>`
and :download:`_common.py <../../../examples/topspin_python/_common.py>`
into the same directory. Start with the editable input templates
:download:`series.csv <../../../examples/topspin_python/series.csv>` and
:download:`regions.csv <../../../examples/topspin_python/regions.csv>`.
The templates contain placeholder paths and example intervals; select the
actual paths and regions for your experiment.

The sample manifest has three columns::

   sample,pdata,condition
   sample_A,/data/sample_A/1/pdata/1,0
   sample_B,/data/sample_B/1/pdata/1,5
   sample_C,/data/sample_C/1/pdata/1,10

``condition`` is a number supplied by the user, not an experiment number
interpreted as a time. Give its physical meaning and units with
``--condition-label``. Paths may also be relative to the manifest directory.
Sample identifiers and resolved dataset paths must be distinct.

The region file contains named ppm windows::

   region,low_ppm,high_ppm
   aliphatic,1.0,2.0
   second_region,3.0,4.0

From the TopSpin command line::

   xpy3 /path/to/examples/integrate_series.py --manifest /path/to/series.csv --regions /path/to/regions.csv --condition-label "Delay (s)" --output-dir /path/to/reports/series --plot

The script writes:

* ``region_areas.csv``: one row per sample and region, with the signed area,
  requested bounds, actual half-open index window, ppm bin width, and NS/RG
  acquisition metadata when available.
* ``series_summary.json``: the input manifest paths, package version,
  condition label and processing/normalization assumptions.
* ``region_trends.png`` when ``--plot`` is supplied: areas against the
  user-supplied condition, one curve per region. Matplotlib is optional
  without this flag. Connecting lines are visual guides, not fitted models.

The batch calculation itself uses files listed in the manifest; it does not
change the displayed dataset or require the Bruker API. It can also run from
a terminal with the same arguments, using ``python integrate_series.py``.
This makes the analysis recipe reusable outside the interactive session.

Use comparable acquisition and processing conditions. The script requires
matching positive NS and RG values when present, and rejects a mixture of
present and absent values. If all files omit one of these metadata fields,
that field cannot establish comparability. Matching NS/RG alone does not
establish identical processing or quantitative acquisition conditions.
Stored intensities retain ``NC_proc`` scaling; no scan/gain normalization,
phase or baseline correction is applied. No peak alignment is performed:
each region is measured on that spectrum's own processed ppm grid. Inspect
shifts before choosing windows, and keep every interval inside every input
spectrum. The output is not a kinetic fit or a concentration calibration.

The batch wrapper handles sample lists and reports. Its shared numerical
functions expose the same nmrglue calls used above:

.. code-block:: python

   import nmrglue as ng

.. literalinclude:: ../../../examples/topspin_python/_common.py
   :language: python
   :pyobject: read_processed_1d

.. literalinclude:: ../../../examples/topspin_python/_common.py
   :language: python
   :pyobject: measure_interval

Further numerical examples
--------------------------

For fitting peak shapes, start with :doc:`../reference/linesh` and
:doc:`../examples/simulate_lineshapes_1d`; :doc:`../examples/peakpick`
shows the peak-picking interface. Choosing a model, bounds, baseline treatment
and fit acceptance criteria remains part of the scientific analysis.
No fitted result on the TopSpin example dataset is claimed here.

The historical :doc:`../examples/fitting_t1_data` and
:doc:`../jbnmr_examples/s12-s15_relaxation_analysis` illustrate the useful
sequence of extracting trajectories, fitting a model and inspecting reports.
They use NMRPipe data and legacy scripts; they are background examples,
not validated ``xpy3`` commands. A TopSpin-specific relaxation workflow would
need its own data, model and validation.

Connection and single-spectrum checks
-------------------------------------

These two smaller scripts are diagnostics for the connection and export.
The standalone nmrglue analysis above is the numerical integration example.
Download the following files together:

* :download:`current_dataset.py <../../../examples/topspin_python/current_dataset.py>`
* :download:`export_current_1d.py <../../../examples/topspin_python/export_current_1d.py>`
* :download:`_common.py <../../../examples/topspin_python/_common.py>`

Use absolute paths. The commands below are entered at the TopSpin command
line, with your own script and report paths. Reports are written to the
specified directory rather than to the source experiment. Repeating an
example replaces its report files; choose a fresh report directory when you
want to preserve a previous run. These scripts do not process or write data
inside TopSpin.

1. Identify the current dataset
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

::

   xpy3 /path/to/examples/current_dataset.py --output-dir /path/to/reports/info

``current_dataset.json`` records the selected dataset, TopSpin version,
Python executable and nmrglue-ng version. An absent or inaccessible current
dataset produces an error rather than silently selecting another experiment.

.. literalinclude:: ../../../examples/topspin_python/current_dataset.py
   :language: python

2. Plot and export a processed spectrum
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

::

   xpy3 /path/to/examples/export_current_1d.py --output-dir /path/to/reports/spectrum

This creates ``spectrum.png`` and ``spectrum.csv`` (ppm, intensity). The example
reads the real ``1r`` component and constructs its axis explicitly from the
validated processing parameters with ``fileiobase.unit_conversion``. This
does not depend on the presence of acquisition or nucleus metadata, and
avoids a heuristic fallback to an unrelated default axis. The ppm axis follows the
processed convention: first point ``OFFSET``, bin width ``SW_p / (SF * SI)``.
The plot shows the usual descending NMR ppm axis.
Display-only custom-axis overrides are not reproduced.

Only a full finite 1D spectrum is supported: the stored length must equal ``SI``.
Extracted strips, 2D components and raw FIDs need a separate workflow. Bruker
intensity scaling is applied by ``read_pdata``; the intensities remain in
arbitrary units.

.. literalinclude:: ../../../examples/topspin_python/export_current_1d.py
   :language: python

JEOL and Agilent data
---------------------

TopSpin also supplies native ``jconv`` (JEOL) and ``vconv`` (Varian/Agilent)
converters. Both executables are present in the tested TopSpin 4.5.0
installation. A possible raw-data workflow is native conversion to a new
Bruker experiment, TopSpin processing, then analysis of the saved result with
these scripts. See Bruker's
`processing reference <https://nmr.chem.ucsb.edu/docs/Bruker_NMR_Manuals/processing-reference_v007.pdf>`_
and `AU programming manual <https://chemistry.beloit.edu/classes/instruments/Manuals/Bruker_au-programming%202018.pdf>`_
for converter syntax and supported input profiles.

The presence of a converter, or a successful read in nmrglue-ng, does not
qualify every vendor file for conversion. Frequency calibration, dimension
ordering, quadrature, time origin and digital filtering must be checked on
real files before a converted FID is used for scientific processing. The
examples here have not validated JEOL/Agilent conversion or subsequent
TopSpin processing. A processed-spectrum exchange also does not reconstruct
the original raw FID.

Validation scope
----------------

The initial native ``xpy3`` smoke check used TopSpin 4.5.0 on Linux, Python
3.14.7 and nmrglue-ng 1.6.0: it imported the package, checked a synthetic
zero-fill and obtained the displayed Cyclosporine dataset through the Bruker
API. The interpreter was selected temporarily and the original setting was
restored afterward. This verifies that installation, not every TopSpin
version, operating system or external Python environment.

The current-spectrum reading, export and integration scripts were executed
through native ``xpy3``
launcher on a copy of the installed Cyclosporine 1D example (32768 points).
CSV intensities matched the TopSpin API points; the ppm grid matched its
processed parameters. The reported integration window and area were checked
independently from those parameters and exported points. Both the selected
experiment and the installed example were checked for unchanged file hashes.
The temporary Python setting was restored. Autonomous synthetic tests also
check an independently specified ppm grid, signed half-open-bin areas,
invalid inputs and output locations; plotting requires optional Matplotlib.

The batch example was also launched through native ``xpy3`` on a controlled
series of three amplitude-scaled copies of the Cyclosporine real spectrum,
using two named regions. The six reported areas matched independent sums
from the stored integer data, ``NC_proc`` scaling and processed ppm bin
width. All source and control file hashes were unchanged, as were the
displayed dataset and the restored interpreter settings. This is an explicit
synthetic control, not an experimental reaction, titration or relaxation
series; no fitted kinetic or relaxation parameter is claimed.

The numerical examples above read full 1D processed spectra and save external
reports. They do not validate raw-data processing, quantitative NMR,
multidimensional acquisition modes or a general foreign-vendor import path.
