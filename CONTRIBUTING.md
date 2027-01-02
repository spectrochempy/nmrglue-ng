# Contributing to nmrglue-ng

Thank you for helping maintain `nmrglue-ng`.

## Project Scope

`nmrglue-ng` is an independent continuation of
[`nmrglue`](https://github.com/jjhelmus/nmrglue). Its goals are to preserve the
established API where practical, provide active maintenance, improve
reproducibility, protect scientific correctness, and evolve the project
carefully.

The distribution name is intended to be `nmrglue-ng`, while the Python import
remains compatible with existing code:

```python
import nmrglue as ng
```

Large redesigns and general style rewrites are not initial project goals.

## AI-assisted development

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

## Development Setup

The repository uses `pyproject.toml` with setuptools as its build backend. A
development environment can be created with:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[test]'
```

On Windows, activate the environment with the appropriate script under
`.venv\Scripts`.

Install the documentation extra in the same environment to build the docs:

```bash
python -m pip install -e '.[docs]'
```

The [documentation build guide](https://nmrglue-ng.readthedocs.io/latest/contribute/documentation.html)
shows the HTML preview and the full Read the Docs build.

Avoid adding a mandatory dependency unless it is necessary and justified.
Features based on optional libraries should remain optional when reasonably
possible.

## Commit and pull-request prefixes

Use the SpectroChemPy prefix vocabulary for commit subjects and pull-request
titles:

| Prefix   | Usage                              |
| -------- | ---------------------------------- |
| `ENH:`   | User-facing enhancement or feature |
| `FIX:`   | Bug fix                            |
| `DOC:`   | Documentation changes              |
| `TEST:`  | Test addition or modification      |
| `CI:`    | CI/CD and workflow changes         |
| `DEV:`   | Developer tooling                  |
| `PERF:`  | Performance improvement            |
| `MAINT:` | Refactoring, cleanup, maintenance  |
| `REL:`   | Release-related work               |

Use the uppercase prefix followed by a colon, for example:

```text
ENH: add a validated reader profile
FIX: preserve the source axis order
```

`feat:` and other Conventional Commit prefixes are not part of this vocabulary.
Branch names are separate; names such as `feat/reader-profile` remain valid.

The `check-prefix` workflow validates pull-request titles. As in SpectroChemPy,
Dependabot pull requests are exempt, and the `non-standard-prefix` label
explicitly bypasses title validation for an intentional exception.

## Running Tests

The test suite distinguishes external requirements with three pytest markers:

- `dataset` requires files under the repository's external `data/` directory;
- `external_software` requires non-Python software such as NMRPipe;
- `optional_dependency` requires an optional Python package.

### Self-contained tests

The `Coverage` GitHub Actions workflow measures this profile on Ubuntu with
Python 3.13 using coverage.py with branch measurement enabled. It installs
`.[test]`, `coverage`, `xmltodict` and `lxml` so the autonomous nmrML and RS2D
XML tests contribute to the same global report. Other optional dependencies
outside the test extra are not installed. The README badge links to Codecov's report for `master` under the
`autonomous` flag. Dataset and external-software tests are excluded.

To reproduce the report in a development environment:

```bash
python -m pip install '.[test]' coverage xmltodict lxml
python -m coverage run --branch --source=nmrglue -m pytest -m "not dataset and not external_software" --strict-markers --strict-config -ra
python -m coverage report
python -m coverage xml
```

Optional packages already installed locally may enable additional tests, so
compare results from environments with the same dependencies.
Reports produced before the XML dependencies were installed omit these optional
reader paths. Part of the increase after enabling them reflects existing XML
tests becoming measurable; the marker filter, `autonomous` flag and badge remain
the same.

To inspect the processing modules separately after the same run:

```bash
python -m coverage report --include="nmrglue/process/*"
python -m coverage json -o coverage.json
```

The report combines statements and branches. In the JSON report, compare
`covered_lines / num_statements` and `covered_branches / num_branches`
separately. About 80% is an indicative processing-coverage goal, not a CI gate;
numerical assertions and independent expected values take priority over the
percentage. These autonomous numerical tests do not validate GUI interactions
or replace external-software comparisons.

Codecov uploads use GitHub OIDC, without a `CODECOV_TOKEN` secret. The Codecov
GitHub App must have access to this repository. Fork and Dependabot pull
requests run the measurement and print the report, but do not upload it.
Coverage status checks are informational and PR comments are disabled.
An upload failure fails the coverage job rather than silently leaving an
outdated badge.

Run every test that needs neither external datasets nor external software with:

```bash
python -m pytest -m "not dataset and not external_software"
```

This is the standard CI profile. All tests live under `tests/`, including
strict expected failures that track known autonomous defects.

Run focused tests for the code you change as well. For example:

```bash
python -m pytest tests/fileio/test_pipe.py
python -m pytest tests/analysis/test_peakpick.py
```

### Utility and TopSpin bridge tests

Run autonomous comparisons and simulated TopSpin interactions with:

```bash
python -m pytest tests/util -m "not external_software" --strict-markers --strict-config -ra
```

The tests also exercise real CPython subprocesses. The TopSpin host functions
and dialogs in this profile are simulated. To check the installed Jython 2.7
runtime separately, without a running TopSpin session:

```bash
TOPSPIN_HOME=/opt/topspin4.5.0 python -m pytest tests/util/test_topspin_jython.py -ra
```

To validate inside an already running TopSpin with its local API enabled, use
an existing Python environment with Bruker's `bruker.api.topspin` package:

```bash
TOPSPIN_HOME=/opt/topspin4.5.0 \
TOPSPIN_API_PYTHON=/path/to/bruker-api-env/bin/python \
python -m pytest tests/util/test_topspin_host.py -ra
```

This second test runs `xpy` in TopSpin, uses real host functions and current-data
arguments, and launches CPython. It operates on a temporary copy of the installed
Cyclosporine example and verifies that the source is unchanged. Dialog functions
are simulated to avoid modal windows; their appearance is a manual check.
Both tests carry `external_software` and skip explicitly unless their environment
variables are set. An explicitly configured but incomplete installation or
unavailable API fails the test. Adjust paths for your installation. Use a
disk-backed `TMPDIR` for temporary Java files and dataset copies where appropriate.

### Dataset-dependent tests

Run the tests marked as requiring the external `data/` directory with:

```bash
python -m pytest -m dataset
```

When `data/` is absent, these tests are skipped with an explicit reason. When
it is present, the tests run normally so missing or invalid individual files
remain visible as failures. The project does not yet provide automated dataset
installation.

### External-software tests

Documentation Makefile integration tests require a POSIX shell and GNU make. Run them with
`python -m pytest tests/infrastructure/test_doc_makefile.py -m external_software`.
They check Sphinx argument forwarding with a recorder and use disposable
files for cleanup checks; they do not compile Sphinx or LaTeX output.
CI executes them separately on Ubuntu/Python 3.13 and rejects skipped runs.

NMRPipe comparison tests use the `external_software` marker. Run them with:

```bash
python -m pytest -m external_software
```

They are skipped explicitly unless `nmrPipe` and `/bin/csh` are available.
`nmrPipe` is not on `PATH` by default, so expose the NMRPipe binary directory
first. The reference workstation uses:

```bash
export PATH="$HOME/pipe/nmrbin.linux239_64:$PATH"
```

Adjust the `nmrbin.*` directory to the installed platform build. Document the
external software and version used when reporting their results.

Tests that use an optional Python package also carry the
`optional_dependency` marker and skip explicitly when that package is absent.
Optional dependencies are not installed by the ordinary autonomous matrix.
The XML and coverage jobs explicitly install their XML dependencies; CSDM has
its own dedicated job.

### Continuous integration

The CI workflow runs on pull requests and pushes to `master`, weekly, and on
manual dispatch. It has five validation profiles:

| Profile | Environment | Contract |
|---|---|---|
| Autonomous | Linux Python 3.10–3.14; Windows/macOS Python 3.14 | The standard self-contained suite; optional packages are not installed. |
| CSDM | Linux Python 3.13 with `csdmpy` | Existing synthetic CSDM conversion tests must execute and pass, with no skips. |
| XML | Linux Python 3.10 and 3.14 with `xmltodict` and `lxml` | Self-contained nmrML and RS2D XML/binary tests must execute and pass, with no skips. Existing nmrML check names are preserved. |
| Distribution | Linux Python 3.13, fresh virtual environment | Build an sdist and a wheel from that sdist, check metadata, run CI report tests from the extracted sdist, then verify installed imports and packaged NMRPipe/Bruker tests outside the checkout. |
| Pre-commit | Linux Python 3.13 | Run the configured hooks on all tracked files; structural and text-hygiene checks must pass. |

The Python 3.10 autonomous job pins the declared NumPy and SciPy minimums.

The existing Linux check names `build (3.10)` through `build (3.14)` are
preserved. New check requirements must be configured separately in repository
branch protection after their first successful runs.

All pytest invocations use strict marker/configuration validation and `-ra` to
report skips. JUnit reports are generated for in-job validation but are not
retained after the job finishes. Reports can be absent if installation or
collection fails before they are produced. These profiles do not validate the
external corpus or NMRPipe executable comparisons.

To reproduce the CSDM job in a disposable development environment:

```bash
python -m pip install '.[test]' csdmpy astropy matplotlib
python -c "import csdmpy"
python -m pytest tests/fileio/test_convert_csdm.py --strict-markers --strict-config -ra --junitxml=csdm.xml
python .github/scripts/check_test_report.py csdm.xml
```

Astropy and Matplotlib are explicit CI dependencies because CSDMpy 0.7.0
imports them without declaring them in its runtime requirements. They remain
optional for nmrglue-ng.

The wheel is runtime-only: it deliberately contains neither `tests` nor
fixtures, and no longer exposes `nmrglue.fileio.tests` or
`nmrglue.analysis.tests`. Build with `python -m build` (without separate
`--sdist --wheel` flags, so the wheel is built from the sdist), run
`python -m twine check --strict dist/*`, and install the wheel plus pytest and
packaging into a fresh virtual environment. Extract that exact sdist outside
the checkout, then use the environment's Python with `-I` to run its
`.github/scripts/check_installed_wheel.py`, passing the extracted sdist root
and an absolute JUnit output path. The harness stages the 45 NMRPipe and 28
Bruker functional tests from the sdist, requires all 73 cases to execute, and
verifies `nmrglue` imports from site-packages inside pytest. Run
`check_test_report.py wheel.xml 73` as well.

The sdist contains all `tests/`, fixtures, `pytest.ini`, the manifest and their
infrastructure dependencies. The packaging job separately extracts it outside
the checkout and executes `tests/infrastructure/test_ci_validation.py` and
`tests/infrastructure/test_testdata_manifest.py` with the fresh environment's
Python (`-I -m pytest`). It requires all 73 cases through the extracted
`check_test_report.py sdist.xml 73`. This focused check does not claim that the
complete repository test suite runs from the sdist.

### Migration notes for each release

Before tagging a release, review **Check results affected by fixes** in
[`doc/source/migration.rst`](doc/source/migration.rst) against the release's
changelog entries. Add a short entry for fixes that can change scientific
results or reproducibility. Explain what changes and which results users may
need to recompute. Leave the version unspecified for changes that have yet
to be released. If no entry is warranted, record that the section was
reviewed in the release preparation PR.

After publication, verify that the tagged source contains the change before
adding its first released version to the migration note.

### Release artifact dry run

The `release artifacts` workflow is manual-only and does not publish. Use it to
build release-candidate or final-release files for review:

1. Run the workflow with `expected_version` set to the exact version derived
   from the checked-out Git tag (for example `1.0.0rc1`).
2. The workflow verifies `pyproject.toml`, the dated `CHANGELOG.md` heading,
   and, when run on a tag, that the tag is `v<version>`.
3. It builds the sdist and runtime-only wheel from the checked-out ref, checks
   their metadata and required contents, and runs `twine check --strict` without
   retaining the built files as workflow artifacts.

This workflow intentionally has only read permissions. It does not create tags,
GitHub releases, PyPI/TestPyPI uploads, workflow artifacts, or any other
publication. PyPI releases use the separate manual `publish PyPI` workflow with
Trusted Publishing. Pushing a tag named `vX.Y.Z` (or `vX.Y.ZrcN`) starts
publication automatically; the workflow derives the version from the tag,
validates the tagged source and changelog, publishes to PyPI, and then creates
or updates the matching GitHub Release with those same files and notes. The
workflow can also be dispatched manually with an existing tag to retry a failed
publication. Tag creation and publication remain explicit maintainer actions.
The workflow uses the tagged source while retaining the current checked-in
workflow scripts, so it also supports tags created before a workflow update.

### Pre-commit

The repository uses [pre-commit](https://pre-commit.com) with a minimal,
incremental configuration in `.pre-commit-config.yaml`. Hooks cover trailing
whitespace, final newlines, line endings, YAML/TOML syntax, merge conflicts,
Python AST validation, a large-file guard, Codespell, and Ruff's unused-import
and undefined-name rules (`F401`, `F821`) for maintained package code. Ruff
formatting and broader lint rules remain deferred to separately scoped work.
The Ruff hook excludes only the TopSpin Jython bridge, whose globals are
injected by the TopSpin host at runtime.

The CI `quality` job runs `pre-commit run --all-files` on Python 3.13. Run the
same command locally before opening a pull request:

```bash
python -m pip install pre-commit
pre-commit install
pre-commit run --all-files
```

The first run downloads hook environments; subsequent runs are fast. The
configuration deliberately excludes historical example scripts under
`examples/`, documentation under `doc/`, binary and text fixtures under
`tests/fixtures/fileio/data/`, `tests/fixtures/fileio/bruker_test_data/`, and
`tests/fixtures/process/pipe_proc_tests/`, and common binary or data extensions (`.fid`,
`.ft2`, `.ft3`, `.ft4`, `.ser`, `.acqus`, `.procs`, `.jdf`, `.ucsf`, `.par`,
`.sec`, `.1r`, `.2r`, `.in`, `.com`, `.tab`, `.png`, `.zip`, `.txt`, `.dat`,
`.jdx`). These exclusions prevent hooks from modifying scientific fixtures or
historical example material.

Codespell runs through pre-commit with the conservative project vocabulary in
`.codespellrc`. Its scope excludes the same historical examples, documentation
and scientific fixtures protected from rewriting hooks.

## Maintainer records

Current development priorities are summarized in the [developer roadmap](doc/source/contribute/roadmap.rst).
Keep execution details in task records and PR discussions. A routine PR or
review does not require a separate audit file. Durable decisions, important
scientific qualifications and reusable campaign conclusions belong in a
maintained shared document, preferably an existing topic synthesis. The
canonical private source for curated reports is
[`spectrochempy_maintainer`](https://github.com/spectrochempy/spectrochempy_maintainer).
Shared reports must distinguish historical checks from new validation and
include the evidence needed to assess their conclusions without local-only
notes. Public PRs must explain their changes and validation without requiring
access to private reports or local task tracking.

## Test Data

Prefer the smallest fixture that demonstrates the required behavior. Every
new external dataset should have documented:

- provenance and acquisition or generation details;
- the basis for access/test use and, separately, redistribution rights or their
  unresolved/restricted status (rights must be established before distribution);
- a checksum;
- the format and relevant software or instrument version;
- instructions for obtaining or regenerating it.

Do not commit large datasets to Git when a small fixture is sufficient. Do not
add automatic multi-gigabyte downloads to the standard CI. If data must remain
external, document how contributors can obtain and verify it.

### Local validation and redistribution

The maintainer accepts the identified nmrglue v0.5 test archive for local
validation even where its data redistribution status remains unresolved.
See [`doc/source/contribute/testdata-policy.md`](doc/source/contribute/testdata-policy.md) for the
2026-10-08 decision, source/checksum and validation-evidence requirements.
This acceptance does not claim an explicit license for all archive contents.

Files or groups with documented public-domain status or an applicable license
permitting redistribution may be distributed as fixtures, respecting any
conditions. Public download availability alone does not establish that status.
Keep other payloads local or in an authorized private validation environment;
do not publish them through distributions or CI artifacts.

Documented local critical-test results are acceptable release evidence. They
must identify the code, data, reference software, results and integrity checks.
The absence of public dataset CI is not by itself a release blocker; missing
critical data or unexecuted critical tests remain unvalidated. Local-use
acceptance alone waives no scientific requirement. Separate maintainer-approved
first-release scope decisions are recorded in the policy; their implementation
in the machine-readable contract requires its own reviewed change.

### Test-data manifest and verification

The release-critical external corpus is documented in
`tests/testdata-manifest.toml`, which is tracked in Git. Both scripts
require Python >= 3.11 (for `tomllib`); on Python 3.10, install `tomli`.

The data comes from the upstream nmrglue v0.5 release archive. The repository
has a BSD-3-Clause license, but no explicit data license was specified for
release assets. Redistribution status for each group is therefore recorded as
`UNRESOLVED` pending explicit redistribution evidence; this field does not
encode the accepted local-use decision above. Historical JEOL test data was
not found in the nmrglue repository, the v0.5 release archive, or the local corpus;
PR #228 added code and tests only. Tests referencing `data/jeol/` fail with
`FileNotFoundError` when the data is absent (the conftest skip checks for
the `data/` directory, not `data/jeol/` specifically).

The manifest records, for each logical group:

- format and provenance;
- repository license and redistribution status (`UNRESOLVED`,
  `NOT_AVAILABLE`, or `CLEAR`);
- evidence supporting the redistribution assessment;
- every file with its SHA-256 checksum, size, and provenance class
  (`original` from the v0.5 archive, or `derived` from local generation);
- required components (see below) and the derived availability
  (`complete`, `partial`, or `not_available`) with a missing-component
  summary;
- groups and reference sets that are not present in the local corpus
  (`[missing.*]`).

Required components are the reference paths the dataset tests consume:
raw datasets, NMRPipe conversion outputs such as `test.fid`, RNMRTK `.sec`
files with their `.par` parameter files, processed datasets, or encoding
outputs. Each component lists its paths, the tests that need it
(`required_by`), and a status:

- `present` — every listed path is inventoried with a checksum;
- `replaced` — historical corpus paths remain absent, but an explicit versioned
  fixture replacement is inventoried under `[fixtures]`, with checksums and
  non-empty license/provenance declarations;
- `absent` — explicitly declared missing; no file matches the paths.

The verifier checks replacement fixtures separately under `FIXTURES`.
Successful fixture verification supplies availability coverage for `replaced`
components; it does not report their historical corpus files as `present`.
The corresponding tests are listed in `required_by` and must preserve the
approved capability contract. See the replacement rules in the test-data policy.

Two independent controls keep the declarations honest, each with a stated
scope:

- **declaration closure** — every `required_by` id must resolve to a real
  test in a scanned module, and all first-release and deferred contract test
  ids must appear in at least one component; the manifest is not written
  otherwise;
- **reference cross-check** — a static extractor collects the `DATA_DIR`
  references it recognizes (joins and `Path` division with literal
  segments, f-strings interpolating a resolved alias, alias assignments,
  and loop variables bound to `x.append(...)` lists, as used by the
  JCAMP-DX tests), and the manifest is not written while a recognized
  reference is neither inventoried nor declared absent.

The extractor is a complementary control limited to those constructions:
references built at runtime — from parameters, from a literal list
iterated directly, from glob or temporary paths — are not recognized.
Declaring all contract test ids therefore does not, by itself, prove that every
file a test consumes is declared. The exact scope of the automated
controls, and the independent review that confronted the extractor with
every `DATA_DIR` use of the current modules, are recorded in
the canonical `spectrochempy_maintainer/notes/audits/nmrglue-ng/2026-10-critical-corpus.md` report.

A component is `critical` when at least one consumer belongs to the
first-release critical contract, `deferred` when it has no critical consumer
but at least one consumer whose test is deferred from that contract by the
maintainer decisions of 2026-10-08 (RNMRTK/Sparky and JEOL historical
references; see
[`doc/source/contribute/testdata-policy.md`](doc/source/contribute/testdata-policy.md)), and
`extended` otherwise. The two contract sets are recorded as
`critical_tests` and `deferred_tests` in the manifest; deferred tests,
their component declarations and the format support remain in the tree.
Group availability is derived from its components and is never asserted by
hand. A component with a verified replacement counts as covered; an unfilled,
unreplaced reference still makes a group `partial`, not `complete`, when other
components are covered. References consumed only by
extended-validation or low-priority tests are recorded under
`[missing.extended_test_references]` so no consumed path stays silent;
promoting any of them into the release-critical contract is a maintainer
decision.

Two scripts support this manifest:

```bash
# Regenerate the manifest from the current data/ directory
python scripts/generate_testdata_manifest.py

# Verify local data against the manifest
python scripts/verify_testdata.py
```

The verifier reports two result axes that must not be conflated:

- **integrity** — every inventoried file exists with the expected checksum
  and size, no extra file sits under `data/`, and the declared counters form
  a consistent chain;
- **availability** — every required component is present, explicitly replaced,
  or declared absent, the statuses match the corpus and fixture evidence, and the
  declared group availability follows from the components.

`INTEGRITY: PASSED` never claims that the critical corpus is complete; read
the `AVAILABILITY` section or the exit code for that. Exit codes are:

- `0` — corpus and fixture integrity OK and every release-critical component
  is present or covered by a verified replacement
  (deferred and extended-only absences are listed but do not change the exit
  code);
- `1` — error: structural inconsistency, integrity failure, or a component
  whose declaration does not match the corpus;
- `2` — integrity OK and every declaration consistent, but at least one
  release-critical component is explicitly declared absent (files conform,
  critical corpus incomplete).

The archive reference for the upstream v0.5 test data is:

- URL: `https://github.com/jjhelmus/nmrglue/releases/download/v0.5/test_data_v0.5-dev.zip`
- SHA-256: `dbff258fe08a19f1cd08f44b731d3d19e20e54fbb1415d904cd6d03f25209dae`

To identify missing or partially available corpus groups, see the
`[missing.*]` sections and the `availability` / `missing_components`
fields in the [test-data manifest](tests/testdata-manifest.toml).

## Bug Fixes

A bug-fix contribution should provide:

- a minimal reproducer;
- the current behavior;
- the expected behavior;
- a regression test that fails before the fix;
- a scientific justification when the expected result depends on an NMR or
  file-format convention.

Avoid changing expected test values without explaining and supporting the new
expectation.

## File-Format Contributions

For a reader or writer change:

- identify the format and, when applicable, its version;
- cite a format specification, vendor manual, or other reliable reference;
- provide a small legally redistributable fixture when possible;
- test relevant metadata, dimensions, dtype, endianness, axis ordering,
  quadrature, and units;
- test malformed or unsupported input where relevant;
- add a `read -> write -> read` or equivalent round trip for writer changes
  when practical.

Synthetic files are welcome, but vendor-specific conventions may also require
validation against a verified real file or vendor software.

## Scientific Changes

Changes to scientific conventions require an explicit rationale and regression
tests. This includes, in particular:

- observation frequency (`obs`);
- reference frequency (`ref`);
- carrier frequency (`car`);
- spectral width;
- point, Hz, and ppm coordinates;
- quadrature and complex-data conventions;
- dimension and axis ordering.

Suitable evidence may include a format specification, vendor documentation,
verified software behavior, a real reference file, or a scientific
publication. Scientific correctness can justify a compatibility change, but
the impact must be identified, tested, documented, and accompanied by
migration guidance when needed.

## Pull Requests

Keep pull requests small and focused. Explain the problem, the proposed
solution, the tests performed, and any limitations. Avoid unrelated cleanup.

In particular, keep these concerns separate unless there is a clear technical
reason to combine them:

- infrastructure;
- packaging;
- documentation;
- bug fixes;
- scientific or API changes;
- performance.

Before submitting, run the relevant tests and:

```bash
git diff --check
git status --short
```

Every pull request with user- or developer-visible changes must update the
`Unreleased` section of `CHANGELOG.md`. Organize entries around changes a
reader can use or needs to know about. Extend an existing entry when the
pull request builds on the same capability. Give changes requiring migration
a separate entry. Cite contributing pull requests using `(#NNN)` so readers
can find the implementation details.

For a purely internal change, give the reason in the pull request description
with `Changelog: not required`.

## Relationship With Upstream nmrglue

The historical upstream project remains
[`jjhelmus/nmrglue`](https://github.com/jjhelmus/nmrglue); `nmrglue-ng`
continues it rather than replacing it, and does not seek to compete with it. A
generic fix made for `nmrglue-ng` may also be suitable for upstream, but
contributing here does not automatically create or authorize an upstream
contribution.

When work is shared or adapted between the projects, preserve authorship,
reference the original issue or pull request, and explain substantial changes.
Branding, packaging, governance, and roadmap decisions unique to
`nmrglue-ng` normally remain in this project.

## Compatibility

Compatibility with existing `nmrglue` code is a priority. Preserve public API
and behavior when that does not conflict with scientific correctness. Clearly
identify and document unavoidable incompatibilities and provide a migration
path where appropriate.
