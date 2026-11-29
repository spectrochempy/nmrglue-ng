nmrglue.table
==============

.. automodule:: nmrglue.fileio.table

This modules is imported as nmrglue.table and can be called as such.

User Information
----------------

``insert_column`` and ``append_column`` accept a single-field structured array
as a column. They infer that field's name and dtype, including its byte
order and any subarray or nested fields, rather than the enclosing record's
void dtype. Supply ``name`` or ``format`` to rename or convert it. Plain arrays
still require a column name.

User Functions
^^^^^^^^^^^^^^

.. autosummary::
    :toctree: generated/

    read
    write
    insert_row
    append_row
    delete_row
    reorder_rows
    insert_column
    append_column
    delete_column
    reorder_columns
    pipe2glue
    glue2pipe
    guess_pformat
