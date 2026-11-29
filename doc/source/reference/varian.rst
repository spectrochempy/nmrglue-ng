.. _varian_module:

nmrglue.varian
==============

.. automodule:: nmrglue.fileio.varian

Use ``ng.varian.read()`` on an Agilent/Varian acquisition directory
containing the binary ``fid`` and text ``procpar`` files. Use
``write()`` to create these files from an acquisition dictionary and
array. Existing files are protected unless you pass ``overwrite=True``.
The same functions are available under ``ng.agilent``.

The reader infers the array shape and, for 3D and 4D data, the mapping
from stored traces to indirect dimensions. Supply ``shape`` or
``torder`` when this metadata does not describe your acquisition.
Set ``as_2d=True`` to read the stored traces as rows. If reordering
fails, the reader warns and returns the flat trace matrix. Verify
the layout before assigning indirect axes.

Use ``read_lowmem()`` to slice acquisitions with one trace per block
and ``write_lowmem()`` to write data trace by trace. Both writers use
one trace per block. Use the regular reader for FIDs with multiple
traces per block.

The ``nbheaders`` dictionary entry retains the encoded file-header word.
Only its low four bits count physical headers; higher bits carry metadata,
including OpenVnmrJ's ``S_NI3`` flag. Binary readers and writers use that
physical count for offsets and block sizes while preserving the encoded word.
Earlier versions treated flags as additional headers, which could consume
sample data or produce incorrect block sizes. This correction does not add
low-memory support for multi-trace blocks or qualify complete 4D processing.

Generated block headers preserve the six supported common file flags
(``S_DATA``, ``S_SPEC``, ``S_32``, ``S_FLOAT``, ``S_COMPLEX`` and
``S_HYPERCOMPLEX``). Explicit flag entries take precedence; missing entries
are decoded from ``status``, or use the float-data defaults if no status is
provided. ``make_blockheader()`` without a file dictionary uses these defaults.
Earlier versions reversed this selection, raising an error for the default
call and using real floating-point flags even for supplied integer/complex
file dictionaries. The common flag definitions are specified by
`OpenVnmrJ data.h <https://github.com/OpenVnmrJ/OpenVnmrJ/blob/0f6b0a4664def0cdf2ee9eb37cb2df7369f38ca3/src/vnmr/data.h>`_.

User Information
----------------

User Functions
^^^^^^^^^^^^^^

.. autosummary::
    :toctree: generated/

    read
    write
    write_lowmem
    read_lowmem
    read_fid
    write_fid
    read_fid_lowmem
    write_fid_lowmem
    read_fid_ntraces
    read_procpar
    write_procpar
    guess_udic
    create_dic


Developer Information
---------------------

.. _agilent-varian-file-format-information:

See :ref:`developer-varian-format-notes` for storage and parser details.

Developer Functions
^^^^^^^^^^^^^^^^^^^

These functions are typically not used directly by users.  Developers who
want fine control over Agilent/Varian files will be interested in these
functions.

With an explicit ``blockheader`` list and ``repack=True``, both writers repack
the flag fields of each block's own header. Block indices, phases, counters,
scale and drift metadata stay with their corresponding samples. Earlier
versions reused the first header for every block in this mode. The
``repack=False`` path retains its existing behavior.

NI2 phase, absolute-value and power modes use masks ``0x800``, ``0x1000``
and ``0x2000``, respectively, as defined by OpenVnmrJ ``data.h``.
``blockheader2dic`` and ``repack_blockheader`` use these positions. Earlier
versions shifted these three fields by one bit. Phase-angle mode fields are
not exposed or preserved by repacking; use ``repack=False`` to retain a raw
mode word containing unrepresented bits. This correction does not establish
general 4D acquisition compatibility.

.. autosummary::
    :toctree: generated/

    create_data
    create_pdic_param
    find_torder
    torder2i2t
    torder2t2i
    reorder_data
    order_data
    get_nblocks
    get_block
    get_nblocks_ntraces
    get_block_ntraces
    get_trace
    get_fileheader
    get_blockheader
    skip_blockheader
    get_hyperheader
    put_block
    put_trace
    put_fileheader
    put_blockheader
    put_hyperheader
    hyperheader2dic
    repack_hyperheader
    dic2hyperheader
    make_blockheader
    blockheader2dic
    repack_blockheader
    dic2blockheader
    fileheader2dic
    repack_fileheader
    dic2fileheader
    find_shape
    find_cdtype
    find_dtype
    uninterleave_data
    interleave_data
    get_parameter


Developer Classes
^^^^^^^^^^^^^^^^^

.. autosummary::
    :toctree: generated/

    fid_nd
