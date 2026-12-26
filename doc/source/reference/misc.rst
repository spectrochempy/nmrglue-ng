nmrglue.misc
============

These helpers compare data arrays and metadata dictionaries. Array comparison
checks dtype and shape as well as values, using NumPy's ``allclose`` convention
with the supplied ``atol`` and ``rtol``. The default tolerances are broad
historical comparison defaults, not scientific acceptance criteria; set them
explicitly for a validation task. Non-broadcastable shapes currently raise
``ValueError`` rather than returning ``False``.

Metadata comparison checks matching keys and value types and compares nested
dictionaries and lists recursively. ``dtol`` is the absolute tolerance for
Python integer and floating point values. ``ignore_pipe_display=True`` ignores
only the five NMRPipe display fields, without changing either input dictionary.
``pair_similar`` returns the array and metadata comparison results separately.

``isitemsimilar`` requires matching types. For finite Python ``int`` and
``float`` values, it accepts an absolute difference less than or equal to
``dtol``. Lists and dictionaries are compared recursively; other values use
ordinary equality.

.. automodule:: nmrglue.util.misc

This modules is imported as nmrglue.misc and can be called as such.

Functions
---------

.. autosummary::
    :toctree: generated/

    pair_similar
    isdatasimilar
    isdicsimilar
    islistsimilar
    isitemsimilar
