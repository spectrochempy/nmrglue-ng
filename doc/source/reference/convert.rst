nmrglue.convert
===============

.. automodule:: nmrglue.fileio.convert

This modules is imported as nmrglue.convert and can be called as such.

Real-valued low-memory conversions
----------------------------------

An imaginary-channel factor applies only to complex-valued source data.
Real-valued data retain their real channel and any configured indirect sign
alternation, matching in-memory conversion. In particular, requesting
``to_rnmrtk(agilent_compatible=True)`` from a real NMRPipe low-memory object
does not create an imaginary channel. Earlier versions could raise
``TypeError`` when applying the imaginary factor to real-valued slices.

User Information
----------------

User Classes
^^^^^^^^^^^^

This class is targeted for users of nmrglue.

.. autoclass:: converter
    :members:

Developer Information
---------------------

Developer Classes
^^^^^^^^^^^^^^^^^

These classes are typically not used directly by users.  Developers who want
fine control over file conversion will be interested in these classes

.. autoclass:: udata_nd
