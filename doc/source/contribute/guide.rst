Contributor Guide
=================

Use this guide to work on nmrglue-ng code, tests, or documentation. If you
want to report a problem, start with :doc:`issues`.

.. _key-points:
.. _project-layout:
.. _development-install:

:doc:`setup` covers the repository layout and the development environment.

.. _testing:
.. _data-and-provenance:

:doc:`testing` covers test selection, fixtures, and scientific validation.

.. _documentation-builds:

:doc:`documentation` covers the HTML preview and the full documentation build.

:doc:`readers` describes where to document format support and conventions.

:doc:`testdata-policy` describes the test-data sources and redistribution rules.

:doc:`roadmap` summarizes development priorities and links to open issues.

.. _pull-requests:

:doc:`pull-requests` explains what to include when submitting a change.

.. toctree::
   :hidden:
   :maxdepth: 1

   setup
   testing
   documentation
   readers
   testdata-policy
   roadmap
   pull-requests

AI-assisted development
-----------------------

AI tools are used to assist with development and maintenance of nmrglue-ng,
including code changes, tests, documentation, and investigation of potential
defects.

Responsibility for accepting and releasing changes remains with the human
maintainers. AI-generated code and explanations can contain errors; generated
tests alone do not establish scientific correctness. Validation should use
independent references where appropriate, such as analytical expectations,
documented format specifications, experimental datasets, or comparisons with
established NMR software. Release notes and documentation describe known
limitations and the scope of validation.

Contributors using AI tools should review and understand their submissions,
verify technical claims and references, and explain how their changes were
tested. Please disclose substantial AI assistance in pull request descriptions,
particularly when it affects numerical algorithms, scientific interpretation,
or validation.

The repository's `CONTRIBUTING.md
<https://github.com/spectrochempy/nmrglue-ng/blob/master/CONTRIBUTING.md>`_
also covers repository checks and specialized validation workflows.
