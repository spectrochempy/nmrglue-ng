nmrglue.bruker
==============

.. automodule:: nmrglue.fileio.bruker

Use ``ng.bruker.read()`` on an acquisition directory containing a
``fid`` or ``ser`` file. Use ``write()`` to write raw data and
``read_lowmem()`` or ``write_lowmem()`` to work with raw data in
limited memory. Inspect shape warnings before processing indirect axes.
Use ``remove_digital_filter()`` for an approximate correction of the
direct dimension when the acquisition used a digital filter.

In ``write()``, ``acqus_files`` and ``procs_files`` select the acquisition
and processing status files to export. Each selected name must have a matching
key in the header dictionary; its non-status companion (for example,
``acqu`` for ``acqus``) is written with the same parameters. Pass an empty
list to omit a family, or leave ``None`` to select the available standard
files. Processing files also require ``write_procs=True``. These paired-file
options describe ``write()``, whose behavior differs from ``write_lowmem()``.

For processed spectra, point ``read_pdata()`` at the ``pdata/<n>``
directory. It detects standard 1D, 2D, and 3D files and applies the stored
intensity scaling by default. It returns the all-real component by
default. Set ``all_components=True`` to load the available component
files. The reader returns one array if it finds a single component and
a list of arrays if it finds several. Use
``guess_udic(dic, data, pdata=True)`` on a component array to use the
processed axis calibration when both acquisition and processing
metadata are available.

``write_pdata()`` writes the real part of the supplied array and can
write processing parameter files. Low-memory reading applies to raw
data only.

Synthetic header-to-axis tests cover acquisition/processing reference selection,
missing-reference warnings, extracted coordinates and the existing FnMODE/MC2
encoding mappings. A licensed native COSY fixture independently checks processed
axis fields. These contracts do not establish general indirect phase ordering
or native 3D/4D acquisition qualification. An absent or undefined acquisition FnMODE
uses the matching processing MC2 when it names a defined mode. An explicit
FnMODE keeps priority; without a defined MC2, the encoding remains unknown.

User Information
----------------

User Functions
^^^^^^^^^^^^^^

.. autosummary::
    :toctree: generated/

    read
    write
    read_pdata
    write_pdata
    remove_digital_filter
    read_lowmem
    write_lowmem
    read_binary
    write_binary
    read_pdata_binary
    scale_pdata
    read_binary_lowmem
    write_binary_lowmem
    read_jcamp
    write_jcamp
    read_pprog
    write_pprog
    guess_udic
    create_dic
    read_nuslist


Developer Information
---------------------

See :ref:`developer-bruker-format-notes` for storage and parser details.

``create_dic`` and ``create_acqus_dic`` declare real axes as single-channel
QF (``AQ_mod=0``) and complex axes as DQD (``AQ_mod=3``). Earlier versions
incorrectly declared real axes as simultaneous quadrature (``AQ_mod=1``).
This corrects metadata generation; it does not add padding or qualify general
pulse-program and multidimensional acquisition semantics.

Developer Functions
^^^^^^^^^^^^^^^^^^^

These functions are typically not used directly by users.  Developers who want
fine control over Bruker files may be interested in these functions.

.. autosummary::
    :toctree: generated/

    create_data
    add_axis_to_udic
    create_acqus_dic
    guess_shape
    guess_shape_and_submatrix_shape
    get_data
    put_data
    complexify_data
    uncomplexify_data
    reorder_submatrix
    rm_dig_filter
    parse_jcamp_line
    parse_jcamp_value
    write_jcamp_pair
    read_acqus_file
    read_procs_file


Developer Classes
^^^^^^^^^^^^^^^^^

.. autosummary::
    :toctree: generated/

    bruker_nd
